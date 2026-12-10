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

from datetime import UTC, datetime

from opentelemetry.sdk.metrics.export import NumberDataPoint

from powerapi.database.codec import CodecOptions, ReportEncoder, ReportEncoderRegistry
from powerapi.report import PowerReport

_UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class PowerReportEncoder(ReportEncoder[PowerReport, NumberDataPoint]):
    """
    Encode power reports as timestamped OpenTelemetry gauge points.
    """

    @staticmethod
    def encode(report: PowerReport, opts: CodecOptions | None = None) -> NumberDataPoint:
        # Convert to Unix nanoseconds without floating-point rounding.
        elapsed = report.timestamp.astimezone(UTC) - _UNIX_EPOCH
        timestamp_ns = (elapsed.days * 86_400 + elapsed.seconds) * 1_000_000_000 + elapsed.microseconds * 1_000

        return NumberDataPoint(
            attributes=report.metadata | {'sensor': report.sensor, 'target': report.target},
            start_time_unix_nano=0,
            time_unix_nano=timestamp_ns,
            value=report.power,
        )


class ReportEncoders(ReportEncoderRegistry):
    """
    OpenTelemetry database encoders registry.
    """


ReportEncoders.register(PowerReport, PowerReportEncoder)
