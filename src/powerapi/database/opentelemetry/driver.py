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

from collections.abc import Iterable
from contextlib import ExitStack

from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import OTELResourceDetector, Resource

from powerapi.database.driver import WritableDatabase, WritableDatabaseFactory
from powerapi.database.exceptions import DatabaseConnectionError, DatabaseWriteError
from powerapi.database.opentelemetry.codecs import ReportEncoders
from powerapi.database.opentelemetry.metric_producer import MetricProducerFactory
from powerapi.report import Report


class OpenTelemetryOutput(WritableDatabase):
    """
    Export reports as OpenTelemetry metrics over OTLP/HTTP.
    """

    def __init__(self, report_type: type[Report], endpoint: str | None = None):
        """
        :param report_type: Type of report to export
        :param endpoint: Full OTLP/HTTP metrics URL or None to use SDK configuration
        """
        self.endpoint = endpoint

        self._report_encoder = ReportEncoders.get(report_type)
        self.metric_producer = MetricProducerFactory.create_producer(report_type)
        self.meter_provider = None

    def connect(self) -> None:
        """
        Start collecting metrics with an OpenTelemetry meter provider.
        """
        if self.meter_provider is not None:
            return

        try:
            with ExitStack() as rollback:
                exporter = OTLPMetricExporter(endpoint=self.endpoint)
                rollback.callback(exporter.shutdown)

                reader = PeriodicExportingMetricReader(exporter, metric_producers=(self.metric_producer,))
                rollback.pop_all()  # The reader handles the exporter shutdown.
                rollback.callback(reader.shutdown)

                resource = Resource.create({'service.name': 'powerapi'}).merge(OTELResourceDetector().detect())
                self.meter_provider = MeterProvider(metric_readers=(reader,), resource=resource, shutdown_on_exit=False)
                rollback.pop_all()
        except (OSError, RuntimeError, ValueError) as exn:
            raise DatabaseConnectionError(f'Failed to initialize the OpenTelemetry output: {exn}') from exn

    def disconnect(self) -> None:
        """
        Export pending reports and shutdown the metric reader and exporter.
        """
        if self.meter_provider is None:
            return

        try:
            self.meter_provider.force_flush()
        finally:
            self.meter_provider.shutdown()
            self.meter_provider = None

    @staticmethod
    def supported_write_types() -> Iterable[type[Report]]:
        """
        Return the report types that can be exported to OpenTelemetry.
        """
        return ReportEncoders.supported_types()

    def write(self, reports: Iterable[Report]) -> None:
        """
        Queue reports for export by the OpenTelemetry metric reader.
        """
        try:
            points = [self._report_encoder.encode(report) for report in reports]
            self.metric_producer.submit(points)
        except (AttributeError, OSError, OverflowError, TypeError, ValueError) as exn:
            raise DatabaseWriteError(f'Failed to encode reports for the OpenTelemetry output: {exn}') from exn


class OpenTelemetryOutputFactory(WritableDatabaseFactory):
    """
    OpenTelemetry output database driver factory.
    """

    def __init__(self, report_type: type[Report], endpoint: str | None = None):
        """
        :param report_type: Type of report to export
        :param endpoint: Full OTLP/HTTP metrics URL or None to use SDK configuration
        """
        if report_type not in OpenTelemetryOutput.supported_write_types():
            raise ValueError(f'Unsupported report type: {report_type.__name__}')

        self.report_type = report_type
        self.endpoint = endpoint

    def create(self) -> WritableDatabase:
        """
        Create an OpenTelemetry output database driver.
        """
        return OpenTelemetryOutput(self.report_type, self.endpoint)
