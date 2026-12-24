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

import json

import pytest

from powerapi.database.exceptions import DatabaseConnectionError
from powerapi.database.json.driver import JsonInput
from powerapi.database.json.file_handlers import FileHandlerRegistry
from powerapi.report import HWPCReport


def test_json_input_connect_with_missing_file_raise_connection_failed(tmp_path) -> None:
    """
    JSON input should report a controlled connection failure when its input file cannot be opened.
    """
    json_input = JsonInput(HWPCReport, str(tmp_path / 'missing.jsonl'), 'auto')

    with pytest.raises(DatabaseConnectionError):
        json_input.connect()


@pytest.mark.parametrize('filename', ['reports.jsonl', 'reports.jsonl.gz', 'reports.jsonl.xz'])
@pytest.mark.parametrize('report_count', [0, 1, 3])
def test_json_input_read_stops_at_end_of_file(tmp_path, filename: str, report_count: int) -> None:
    """
    JSON input should yield every report of the file, then stop without error when the end of the file is reached.
    """
    input_filepath = tmp_path / filename
    targets = [f'target-{index}' for index in range(report_count)]
    with FileHandlerRegistry.get('auto', input_filepath).open(input_filepath, 'w') as file:
        for target in targets:
            report = {'timestamp': '2026-01-01T00:00:00+00:00', 'sensor': 'sensor', 'target': target, 'groups': {}, 'metadata': {}}
            file.write(json.dumps(report) + '\n')

    json_input = JsonInput(HWPCReport, str(input_filepath), 'auto')
    json_input.connect()
    try:
        reports = list(json_input.read())
    finally:
        json_input.disconnect()

    assert [report.target for report in reports] == targets
