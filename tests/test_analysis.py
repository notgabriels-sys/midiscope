"""Descriptive analysis expectations for parsed MIDI events."""

from __future__ import annotations

from midiscope.analysis import analyze
from midiscope.parser import parse_midi
from tests.helpers import (
    format_two_midi_bytes,
    smpte_midi_bytes,
    standard_midi_bytes,
    warning_midi_bytes,
    write_midi,
)


def test_describes_notes_controllers_programs_and_timing_without_a_readiness_claim(tmp_path):
    analysis = analyze(parse_midi(write_midi(tmp_path, standard_midi_bytes())))

    assert analysis.status == "analysis_performance_unverified"
    assert [(event.tick, event.bpm) for event in analysis.tempo_events] == [(0, 120.0)]
    signature_marks = [
        (event.tick, event.numerator, event.denominator) for event in analysis.time_signatures
    ]
    assert signature_marks == [(0, 4, 4)]
    lead = analysis.tracks[1]
    assert lead.name == "Lead"
    assert lead.channels == (1,)
    assert lead.note_on_count == 2
    assert lead.note_off_count == 2
    assert lead.unmatched_note_off_count == 0
    assert lead.hanging_note_on_count == 0
    assert (lead.lowest_note, lead.highest_note) == (60, 62)
    assert (lead.lowest_velocity, lead.highest_velocity) == (100, 100)
    assert (lead.shortest_note_ticks, lead.longest_note_ticks) == (120, 240)
    controllers = [(usage.controller, usage.events) for usage in lead.controller_usage]
    assert controllers == [(1, 1), (74, 1)]
    assert lead.program_change_count == 1
    assert lead.pitch_bend_count == 1
    assert analysis.warnings == ()


def test_reports_note_pairing_warnings_without_changing_the_file(tmp_path):
    path = write_midi(tmp_path, warning_midi_bytes())
    before = path.read_bytes()

    analysis = analyze(parse_midi(path))

    assert path.read_bytes() == before
    assert {warning.code for warning in analysis.warnings} == {
        "unmatched_note_off",
        "hanging_note_on",
    }


def test_marks_smpte_timing_as_unverified_for_beat_grid_interpretation(tmp_path):
    analysis = analyze(parse_midi(write_midi(tmp_path, smpte_midi_bytes())))

    assert [warning.code for warning in analysis.warnings] == ["smpte_time_division"]


def test_marks_format_two_tracks_as_independent_patterns(tmp_path):
    analysis = analyze(parse_midi(write_midi(tmp_path, format_two_midi_bytes())))

    assert [warning.code for warning in analysis.warnings] == ["format_2_independent_patterns"]
