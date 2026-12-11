# Copyright (c) 2026, Inria
# All rights reserved.
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# * Redistributions of source code must retain the above copyright notice, this
#   list of conditions and the following disclaimer.
#
# * Redistributions in binary form must reproduce the above copyright notice,
#   this list of conditions and the following disclaimer in the documentation
#   and/or other materials provided with the distribution.
#
# * Neither the name of the copyright holder nor the names of its
#   contributors may be used to endorse or promote products derived from
#   this software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

import pickle
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

pytest.importorskip('opentelemetry.sdk')
pytest.importorskip('opentelemetry.exporter.otlp.proto.http')

from opentelemetry.sdk.metrics.export import MetricExporter, MetricExportResult, MetricsData

from powerapi.database.exceptions import DatabaseConnectionError
from powerapi.database.opentelemetry import driver
from powerapi.database.opentelemetry.driver import OpenTelemetryOutput, OpenTelemetryOutputFactory
from powerapi.report import FormulaReport, HWPCReport, PowerReport, Report


class RecordingMetricExporter(MetricExporter):
    """
    Capture exported metrics in memory for assertions.
    """

    def __init__(self) -> None:
        super().__init__()
        self.batches: list[MetricsData] = []

    def export(self, metrics_data: MetricsData, timeout_millis: float = 10_000, **kwargs) -> MetricExportResult:
        self.batches.append(metrics_data)
        return MetricExportResult.SUCCESS

    def force_flush(self, timeout_millis: float = 10_000) -> bool:
        return True

    def shutdown(self, timeout_millis: float = 30_000, **kwargs) -> None:
        pass


@pytest.mark.parametrize('report_type', [PowerReport])
def test_create_opentelemetry_output(report_type: type[Report]) -> None:
    """
    Factory should create an OpenTelemetry output for supported report types.
    """
    endpoint = 'http://collector:4318/v1/metrics'
    factory = OpenTelemetryOutputFactory(report_type, endpoint)

    output = factory.create()

    assert isinstance(output, OpenTelemetryOutput)
    assert output.endpoint == endpoint


@pytest.mark.parametrize('report_type', [Report, HWPCReport, FormulaReport])
def test_create_factory_with_unsupported_report_type(report_type: type[Report]) -> None:
    """
    Factory should reject report types unsupported by the OpenTelemetry output.
    """
    with pytest.raises(ValueError, match=f'Unsupported report type: {report_type.__name__}'):
        OpenTelemetryOutputFactory(report_type, 'http://collector:4318/v1/metrics')


def test_opentelemetry_output_factory_is_picklable() -> None:
    """
    Factory arguments should be picklable so it can be passed to an actor running in a separate process.
    """
    factory = OpenTelemetryOutputFactory(PowerReport, 'http://collector:4318/v1/metrics')

    pickle.dumps(factory)


def test_connect_closes_exporter_when_reader_creation_fails(monkeypatch) -> None:
    """
    A reader initialization error should close the exporter.
    """
    exporter = Mock(spec=RecordingMetricExporter)
    monkeypatch.setattr(driver, 'OTLPMetricExporter', Mock(return_value=exporter))
    monkeypatch.setattr(driver, 'PeriodicExportingMetricReader', Mock(side_effect=ValueError('invalid interval')))
    output = OpenTelemetryOutputFactory(PowerReport).create()

    with pytest.raises(DatabaseConnectionError, match='invalid interval'):
        output.connect()

    exporter.shutdown.assert_called_once_with()


def test_connect_shuts_down_reader_when_provider_creation_fails(monkeypatch) -> None:
    """
    A provider initialization error should let the reader close its own exporter.
    """
    exporter = Mock(spec=RecordingMetricExporter)
    reader = Mock(spec=driver.PeriodicExportingMetricReader)
    monkeypatch.setattr(driver, 'OTLPMetricExporter', Mock(return_value=exporter))
    monkeypatch.setattr(driver, 'PeriodicExportingMetricReader', Mock(return_value=reader))
    monkeypatch.setattr(driver, 'MeterProvider', Mock(side_effect=ValueError('invalid exemplar filter')))
    output = OpenTelemetryOutputFactory(PowerReport).create()

    with pytest.raises(DatabaseConnectionError, match='invalid exemplar filter'):
        output.connect()

    reader.shutdown.assert_called_once_with()
    exporter.shutdown.assert_not_called()


def test_disconnect_flushes_pending_report(monkeypatch) -> None:
    """
    A report queued during a write should reach the exporter when the driver disconnects.
    """
    monkeypatch.setenv('OTEL_METRIC_EXPORT_INTERVAL', 'inf')
    monkeypatch.setenv('OTEL_PYTHON_SDK_INTERNAL_METRICS_ENABLED', 'false')  # Keep SDK diagnostics out of the captured metrics.
    exporter = RecordingMetricExporter()
    monkeypatch.setattr(driver, 'OTLPMetricExporter', lambda endpoint: exporter)

    output = OpenTelemetryOutputFactory(PowerReport).create()
    report = PowerReport(datetime(2026, 1, 1, tzinfo=UTC), 'sensor', 'target', 42.5)

    output.connect()
    try:
        output.write([report])
        assert not exporter.batches
    finally:
        output.disconnect()

    batch, = exporter.batches
    metric = batch.resource_metrics[0].scope_metrics[0].metrics[0]
    point, = metric.data.data_points
    assert point.value == report.power
