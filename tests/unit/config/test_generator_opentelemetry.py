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
pytest.importorskip('opentelemetry.exporter.otlp.proto.http')

from powerapi.config.generator import PusherGenerator
from powerapi.database.opentelemetry.driver import OpenTelemetryOutputFactory
from powerapi.pusher import PusherActor
from powerapi.report import PowerReport


@pytest.fixture
def opentelemetry_config() -> dict:
    """
    Fixture that provides a configuration with an OpenTelemetry pusher.
    """
    return {
        'stream': True,
        'verbose': True,
        'output': {
            'pytest-opentelemetry-pusher': {
                'type': 'opentelemetry',
                'model': 'PowerReport',
                'endpoint': 'http://collector:4318/v1/metrics',
            },
        },
    }


def test_pusher_generator_with_valid_opentelemetry_config(opentelemetry_config):
    """
    The generator should wrap an OpenTelemetry output factory in a pusher actor.
    """
    generator = PusherGenerator()
    pushers = generator.generate(opentelemetry_config)

    assert len(pushers) == 1
    assert 'pytest-opentelemetry-pusher' in pushers

    pusher = pushers['pytest-opentelemetry-pusher']
    assert isinstance(pusher, PusherActor)
    factory = pusher.database_factory
    assert isinstance(factory, OpenTelemetryOutputFactory)

    expected_config = opentelemetry_config['output']['pytest-opentelemetry-pusher']
    assert factory.report_type is PowerReport
    assert factory.endpoint == expected_config['endpoint']
