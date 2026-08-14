"""Command-line behavior for read-only MIDI inspection and packet creation."""

from __future__ import annotations

import json

from midiscope.cli import main
from tests.helpers import standard_midi_bytes, write_midi


def test_check_prints_machine_readable_analysis_without_writing_a_packet(tmp_path, capsys):
    path = write_midi(tmp_path, standard_midi_bytes())

    assert main(["check", str(path), "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "analysis_performance_unverified"
    assert payload["header"]["ticks_per_beat"] == 480
    assert not (tmp_path / "packet").exists()


def test_build_creates_packet_and_refuses_a_second_build(tmp_path, capsys):
    path = write_midi(tmp_path, standard_midi_bytes())
    output = tmp_path / "packet"

    assert main(["build", str(path), "--output", str(output)]) == 0
    assert (output / "MIDISCOPE_REPORT.md").is_file()
    assert main(["build", str(path), "--output", str(output)]) == 1
    assert "already exists" in capsys.readouterr().err


def test_invalid_midi_returns_a_concise_nonzero_error(tmp_path, capsys):
    path = write_midi(tmp_path, b"invalid-midi")

    assert main(["check", str(path)]) == 1
    assert capsys.readouterr().err.startswith("error:")
