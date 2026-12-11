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

from abc import abstractmethod
from collections.abc import Iterable
from threading import Lock
from typing import ClassVar

from opentelemetry.sdk.metrics.export import Gauge, Metric, MetricProducer, NumberDataPoint, ScopeMetrics
from opentelemetry.sdk.util.instrumentation import InstrumentationScope

from powerapi.report import PowerReport, Report


class ReportMetricProducer[PointT](MetricProducer):
    """
    OpenTelemetry metric producer that accepts encoded report points.
    """

    @abstractmethod
    def submit(self, points: list[PointT]) -> None: ...


class PowerReportMetricProducer(ReportMetricProducer[NumberDataPoint]):
    """
    Collect power gauge points submitted between OpenTelemetry exports.
    """

    def __init__(self):
        self._lock = Lock()
        self._points: list[NumberDataPoint] = []

    def submit(self, points: list[NumberDataPoint]) -> None:
        """
        Queue an encoded report batch for the next collection.
        """
        with self._lock:
            self._points.extend(points)

    def produce(self, timeout_millis: float = 10_000) -> Iterable[ScopeMetrics]:
        """
        Drain the pending power points for the metric reader.
        """
        with self._lock:
            points, self._points = self._points, []

        if not points:
            return ()

        metric = Metric('power_estimation', 'Estimated power consumption for a target', 'W', Gauge(points))
        return (ScopeMetrics(InstrumentationScope('powerapi'), (metric,), ''),)


class MetricProducerFactory:
    """
    Create an OpenTelemetry metric producer for a specific report type.
    """
    producers: ClassVar[dict[type[Report], type[ReportMetricProducer]]] = {
        PowerReport: PowerReportMetricProducer,
    }

    @classmethod
    def create_producer(cls, report_type: type[Report]) -> ReportMetricProducer:
        """
        Create the metric producer registered for the report type.
        """
        try:
            producer_cls = cls.producers[report_type]
        except KeyError as exn:
            raise ValueError(f'No metric producer available for report type: {report_type.__name__}') from exn

        return producer_cls()
