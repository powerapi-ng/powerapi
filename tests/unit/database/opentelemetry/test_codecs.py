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

from datetime import datetime

import pytest

from powerapi.report import PowerReport

pytest.importorskip('opentelemetry.sdk')

from powerapi.database.opentelemetry.codecs import PowerReportEncoder


def test_encode_power_report() -> None:
    """
    Encoder should preserve the report timestamp and include its metadata as attributes.
    """
    report = PowerReport(
        datetime.fromisoformat('2026-01-01T01:00:00.123456+01:00'),
        'sensor',
        'target',
        42.5,
        {'k8s_pod_label_app_kubernetes_io_name': 'pytest', 'target': 'overridden'},
    )

    point = PowerReportEncoder.encode(report)

    assert point.attributes == {
        'sensor': 'sensor',
        'target': 'target',
        'k8s_pod_label_app_kubernetes_io_name': 'pytest',
    }
    assert point.time_unix_nano == 1_767_225_600_123_456_000
    assert point.value == 42.5
