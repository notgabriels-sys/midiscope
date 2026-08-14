"""Synthetic Standard MIDI File bytes used for isolated Midiscope tests."""

from __future__ import annotations

from pathlib import Path


def variable_length(value: int) -> bytes:
    """Encode one nonnegative value as a Standard MIDI File variable-length quantity."""

    if value < 0:
        raise ValueError("variable-length values must be nonnegative")
    parts = [value & 0x7F]
    while value > 0x7F:
        value >>= 7
        parts.append(0x80 | (value & 0x7F))
    return bytes(reversed(parts))


def event(delta: int, body: bytes) -> bytes:
    """Build one delta-prefixed track event."""

    return variable_length(delta) + body


def meta(delta: int, meta_type: int, payload: bytes) -> bytes:
    """Build one delta-prefixed meta event."""

    return event(delta, bytes([0xFF, meta_type]) + variable_length(len(payload)) + payload)


def track(events: list[bytes]) -> bytes:
    """Wrap serialized events in an MTrk chunk."""

    payload = b"".join(events)
    return b"MTrk" + len(payload).to_bytes(4, "big") + payload


def midi_file(format_type: int, division: int, tracks: list[bytes]) -> bytes:
    """Build a complete synthetic MIDI file from already-wrapped track chunks."""

    header = (
        b"MThd"
        + (6).to_bytes(4, "big")
        + format_type.to_bytes(2, "big")
        + len(tracks).to_bytes(2, "big")
        + division.to_bytes(2, "big")
    )
    return header + b"".join(tracks)


def standard_midi_bytes(track_name: bytes = b"Lead") -> bytes:
    """Return a valid two-track PPQN file with tempo, meter, notes, CCs, and running status."""

    timing = track(
        [
            meta(0, 0x03, b"Timing"),
            meta(0, 0x51, (500_000).to_bytes(3, "big")),
            meta(0, 0x58, bytes([4, 2, 24, 8])),
            meta(0, 0x2F, b""),
        ]
    )
    lead = track(
        [
            meta(0, 0x03, track_name),
            event(0, bytes([0xC0, 5])),
            event(0, bytes([0x90, 60, 100])),
            event(120, bytes([62, 100])),
            event(120, bytes([0x80, 60, 0])),
            event(0, bytes([62, 0])),
            event(0, bytes([0xB0, 1, 64])),
            event(0, bytes([74, 127])),
            event(0, bytes([0xE0, 0, 64])),
            meta(0, 0x2F, b""),
        ]
    )
    return midi_file(1, 480, [timing, lead])


def warning_midi_bytes() -> bytes:
    """Return a valid file whose notes expose unmatched-off and dangling-on warnings."""

    troubled = track(
        [
            meta(0, 0x03, b"Warnings"),
            event(0, bytes([0x80, 60, 0])),
            event(0, bytes([0x90, 62, 100])),
            meta(0, 0x2F, b""),
        ]
    )
    return midi_file(0, 480, [troubled])


def smpte_midi_bytes() -> bytes:
    """Return a valid SMPTE-division file whose timing cannot be expressed as PPQN beats."""

    only_track = track([meta(0, 0x2F, b"")])
    return midi_file(0, 0xE728, [only_track])


def format_two_midi_bytes() -> bytes:
    """Return a valid Format-2 pattern whose tracks have no inferred global timeline."""

    only_track = track([meta(0, 0x2F, b"")])
    return midi_file(2, 480, [only_track])


def write_midi(tmp_path: Path, data: bytes, name: str = "fixture.mid") -> Path:
    """Write one isolated synthetic MIDI fixture."""

    path = tmp_path / name
    path.write_bytes(data)
    return path
