"""Bounded, read-only Standard MIDI File parsing for Midiscope."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

MAX_INPUT_BYTES = 64 * 1024 * 1024


class MidiParseError(ValueError):
    """Raised when local bytes are not a structurally supported Standard MIDI File."""


@dataclass(frozen=True)
class MidiHeader:
    """The exact file-header facts without inventing a beat-grid interpretation."""

    format_type: int
    track_count: int
    ticks_per_beat: int | None
    smpte_frames_per_second: int | None
    ticks_per_frame: int | None


@dataclass(frozen=True)
class MidiEvent:
    """One parsed event at an absolute track tick, retaining only raw event data."""

    tick: int
    kind: str
    channel: int | None
    data: bytes
    meta_type: int | None = None


@dataclass(frozen=True)
class MidiTrack:
    """One parsed track chunk and its declared name when present."""

    index: int
    name: str | None
    events: tuple[MidiEvent, ...]
    end_tick: int
    end_of_track: bool
    byte_length: int


@dataclass(frozen=True)
class MidiFile:
    """Read-only parsed file facts suitable for descriptive analysis."""

    source_path: Path
    source_bytes: int
    source_sha256: str
    header: MidiHeader
    tracks: tuple[MidiTrack, ...]


class Reader:
    """A small bounds-checking byte reader that gives malformed-file errors context."""

    def __init__(self, data: bytes, context: str) -> None:
        self.data = data
        self.context = context
        self.offset = 0

    @property
    def remaining(self) -> int:
        """Return unread local bytes."""

        return len(self.data) - self.offset

    def take(self, count: int, detail: str) -> bytes:
        """Read an exact number of bytes or raise a deterministic structural error."""

        if count < 0 or self.remaining < count:
            raise MidiParseError(f"{self.context}: unexpected end while reading {detail}")
        start = self.offset
        self.offset += count
        return self.data[start : start + count]

    def byte(self, detail: str) -> int:
        """Read one byte."""

        return self.take(1, detail)[0]

    def uint16(self, detail: str) -> int:
        """Read an unsigned big-endian 16-bit integer."""

        return int.from_bytes(self.take(2, detail), "big")

    def uint32(self, detail: str) -> int:
        """Read an unsigned big-endian 32-bit integer."""

        return int.from_bytes(self.take(4, detail), "big")

    def variable_length(self, detail: str) -> int:
        """Read a Standard MIDI File variable-length quantity of at most four bytes."""

        value = 0
        for _ in range(4):
            byte = self.byte(detail)
            value = (value << 7) | (byte & 0x7F)
            if not byte & 0x80:
                return value
        raise MidiParseError(f"{self.context}: {detail} exceeds the four-byte SMF limit")

    def data_byte(self, detail: str) -> int:
        """Read a MIDI channel-data byte, rejecting an unexpected status byte."""

        value = self.byte(detail)
        if value & 0x80:
            raise MidiParseError(f"{self.context}: unexpected status byte in {detail}")
        return value


def parse_header(reader: Reader) -> MidiHeader:
    """Parse the exact six-byte SMF header payload."""

    if reader.take(4, "header chunk type") != b"MThd":
        raise MidiParseError("file does not begin with an MThd Standard MIDI File header")
    header_length = reader.uint32("header chunk length")
    if header_length != 6:
        raise MidiParseError("MThd header length must be exactly 6 bytes")
    header = Reader(reader.take(header_length, "MThd payload"), "MThd header")
    format_type = header.uint16("format type")
    track_count = header.uint16("declared track count")
    division = header.uint16("time division")
    if format_type not in (0, 1, 2):
        raise MidiParseError(f"unsupported Standard MIDI File format {format_type}")
    if track_count == 0:
        raise MidiParseError("MThd declared track count must be positive")
    if format_type == 0 and track_count != 1:
        raise MidiParseError("format 0 Standard MIDI Files must declare exactly one track")
    if division & 0x8000:
        encoded_fps = division >> 8
        signed_fps = encoded_fps - 256
        frames_per_second = -signed_fps
        ticks_per_frame = division & 0xFF
        if frames_per_second <= 0 or ticks_per_frame == 0:
            raise MidiParseError("SMPTE time division must declare positive frame and tick values")
        return MidiHeader(
            format_type=format_type,
            track_count=track_count,
            ticks_per_beat=None,
            smpte_frames_per_second=frames_per_second,
            ticks_per_frame=ticks_per_frame,
        )
    if division == 0:
        raise MidiParseError("PPQN time division must be positive")
    return MidiHeader(
        format_type=format_type,
        track_count=track_count,
        ticks_per_beat=division,
        smpte_frames_per_second=None,
        ticks_per_frame=None,
    )


def channel_event_kind(status: int, data: bytes) -> str:
    """Name one standard channel event while treating velocity-zero note-ons as note-offs."""

    kind = status & 0xF0
    if kind == 0x80:
        return "note_off"
    if kind == 0x90:
        return "note_off" if data[1] == 0 else "note_on"
    return {
        0xA0: "poly_aftertouch",
        0xB0: "control_change",
        0xC0: "program_change",
        0xD0: "channel_pressure",
        0xE0: "pitch_bend",
    }[kind]


def parse_track(data: bytes, index: int) -> MidiTrack:
    """Parse one bounded MTrk payload, including channel running status."""

    reader = Reader(data, f"track {index + 1}")
    events: list[MidiEvent] = []
    tick = 0
    name: str | None = None
    end_of_track = False
    running_status: int | None = None
    while reader.remaining:
        tick += reader.variable_length("delta-time")
        first = reader.byte("event status or running-status data")
        if first < 0x80:
            if running_status is None:
                raise MidiParseError(f"track {index + 1}: data byte appears without running status")
            status = running_status
            data_values = [first]
        else:
            status = first
            data_values: list[int] = []
        if status == 0xFF:
            meta_type = reader.byte("meta event type")
            payload = reader.take(reader.variable_length("meta event length"), "meta event payload")
            events.append(MidiEvent(tick, "meta", None, payload, meta_type))
            if meta_type == 0x03 and name is None:
                decoded = payload.decode("utf-8", errors="replace").strip()
                name = decoded or None
            if meta_type == 0x2F:
                end_of_track = True
            continue
        if status in (0xF0, 0xF7):
            payload = reader.take(
                reader.variable_length("system-exclusive event length"), "system-exclusive payload"
            )
            events.append(MidiEvent(tick, "sysex", None, payload))
            running_status = None
            continue
        if not 0x80 <= status <= 0xEF:
            raise MidiParseError(f"track {index + 1}: unsupported system status 0x{status:02X}")
        running_status = status
        expected_data = 1 if status & 0xF0 in (0xC0, 0xD0) else 2
        while len(data_values) < expected_data:
            data_values.append(reader.data_byte("channel event data"))
        if len(data_values) > expected_data:
            raise MidiParseError(f"track {index + 1}: too many channel event data bytes")
        payload = bytes(data_values)
        events.append(
            MidiEvent(
                tick=tick,
                kind=channel_event_kind(status, payload),
                channel=(status & 0x0F) + 1,
                data=payload,
            )
        )
    return MidiTrack(
        index=index,
        name=name,
        events=tuple(events),
        end_tick=tick,
        end_of_track=end_of_track,
        byte_length=len(data),
    )


def parse_midi(path: Path) -> MidiFile:
    """Read and parse one local Standard MIDI File without writing or altering it."""

    try:
        data = path.read_bytes()
    except FileNotFoundError as error:
        raise MidiParseError(f"MIDI file does not exist: {path}") from error
    except OSError as error:
        raise MidiParseError(f"could not read MIDI file: {path}") from error
    if not data:
        raise MidiParseError("MIDI file is empty")
    if len(data) > MAX_INPUT_BYTES:
        raise MidiParseError(f"MIDI file exceeds the {MAX_INPUT_BYTES}-byte local analysis limit")
    reader = Reader(data, "file")
    header = parse_header(reader)
    tracks: list[MidiTrack] = []
    for index in range(header.track_count):
        if reader.remaining == 0:
            message = (
                f"header declares {header.track_count} tracks but file ended after "
                f"{index} track chunks"
            )
            raise MidiParseError(message)
        if reader.take(4, f"track {index + 1} chunk type") != b"MTrk":
            raise MidiParseError(f"track {index + 1} does not begin with an MTrk chunk")
        length = reader.uint32(f"track {index + 1} chunk length")
        tracks.append(parse_track(reader.take(length, f"track {index + 1} payload"), index))
    if reader.remaining:
        raise MidiParseError("file contains bytes after its declared MTrk chunks")
    return MidiFile(
        source_path=path.resolve(),
        source_bytes=len(data),
        source_sha256=hashlib.sha256(data).hexdigest(),
        header=header,
        tracks=tuple(tracks),
    )
