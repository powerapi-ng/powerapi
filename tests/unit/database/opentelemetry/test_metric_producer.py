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

import pytest

pytest.importorskip('opentelemetry.sdk')

from opentelemetry.sdk.metrics.export import Gauge, NumberDataPoint

from powerapi.database.opentelemetry.metric_producer import MetricProducerFactory, PowerReportMetricProducer
from powerapi.report import HWPCReport, PowerReport


def test_produce_without_pending_points() -> None:
    """
    An empty producer should emit no metrics.
    """
    producer = PowerReportMetricProducer()

    assert tuple(producer.produce()) == ()


def test_produce_drains_pending_power_points() -> None:
    """
    The registered power producer should emit queued batches in order and drain them once.
    """
    producer = MetricProducerFactory.create_producer(PowerReport)
    first_point = NumberDataPoint(attributes={'target': 'pod-a'}, start_time_unix_nano=0, time_unix_nano=1, value=42.5)
    second_point = NumberDataPoint(attributes={'target': 'pod-b'}, start_time_unix_nano=0, time_unix_nano=2, value=43.5)
    producer.submit([first_point])
    producer.submit([second_point])

    scope_metrics, = producer.produce()
    metric, = scope_metrics.metrics

    assert (metric.name, metric.unit) == ('power_estimation', 'W')
    assert metric.data == Gauge([first_point, second_point])
    assert tuple(producer.produce()) == ()


def test_create_producer_for_unsupported_report_type() -> None:
    """
    The factory should reject report types without a registered producer.
    """
    with pytest.raises(ValueError, match='No metric producer available for report type: HWPCReport'):
        MetricProducerFactory.create_producer(HWPCReport)
