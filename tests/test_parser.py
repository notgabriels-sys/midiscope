"""Parser expectations for valid and malformed Standard MIDI File bytes."""

from __future__ import annotations

import pytest

from midiscope.parser import MidiParseError, parse_midi
from tests.helpers import smpte_midi_bytes, standard_midi_bytes, write_midi


def test_parses_ppqn_format_one_events_with_running_status_and_timing(tmp_path):
    path = write_midi(tmp_path, standard_midi_bytes())

    midi = parse_midi(path)

    assert midi.header.format_type == 1
    assert midi.header.track_count == 2
    assert midi.header.ticks_per_beat == 480
    assert midi.header.smpte_frames_per_second is None
    assert midi.tracks[0].name == "Timing"
    assert midi.tracks[1].name == "Lead"
    assert midi.tracks[1].end_tick == 240
    channel_events = [event for event in midi.tracks[1].events if event.channel == 1]
    assert [(event.kind, event.data) for event in channel_events] == [
        ("program_change", bytes([5])),
        ("note_on", bytes([60, 100])),
        ("note_on", bytes([62, 100])),
        ("note_off", bytes([60, 0])),
        ("note_off", bytes([62, 0])),
        ("control_change", bytes([1, 64])),
        ("control_change", bytes([74, 127])),
        ("pitch_bend", bytes([0, 64])),
    ]


def test_retains_smpte_header_facts_without_inventing_ppqn(tmp_path):
    midi = parse_midi(write_midi(tmp_path, smpte_midi_bytes()))

    assert midi.header.ticks_per_beat is None
    assert midi.header.smpte_frames_per_second == 25
    assert midi.header.ticks_per_frame == 40


def test_rejects_invalid_file_magic(tmp_path):
    path = write_midi(tmp_path, b"not-a-midi-file")

    with pytest.raises(MidiParseError, match="MThd"):
        parse_midi(path)


def test_rejects_header_track_count_mismatch(tmp_path):
    data = bytearray(standard_midi_bytes())
    data[10:12] = (3).to_bytes(2, "big")
    path = write_midi(tmp_path, bytes(data))

    with pytest.raises(MidiParseError, match="declares 3 tracks"):
        parse_midi(path)
