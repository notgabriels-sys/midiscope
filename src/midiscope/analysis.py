"""Descriptive Standard MIDI File analysis with explicit performance-readiness boundaries."""

from __future__ import annotations

from dataclasses import dataclass

from midiscope.parser import MidiFile, MidiHeader, MidiTrack


@dataclass(frozen=True)
class ControllerUsage:
    """Count of one declared MIDI continuous-controller number in one track."""

    controller: int
    events: int


@dataclass(frozen=True)
class TempoEvent:
    """A tempo meta event as declared in file bytes at an exact tick."""

    track_index: int
    tick: int
    microseconds_per_quarter: int
    bpm: float


@dataclass(frozen=True)
class TimeSignatureEvent:
    """A valid time-signature meta event as declared in file bytes."""

    track_index: int
    tick: int
    numerator: int
    denominator: int
    clocks_per_click: int
    notated_32nds_per_quarter: int


@dataclass(frozen=True)
class WarningRecord:
    """A file-structure observation that needs human musical or device review."""

    code: str
    message: str
    track_index: int | None


@dataclass(frozen=True)
class TrackSummary:
    """Descriptive per-track event, note-pairing, and controller facts."""

    index: int
    name: str
    end_tick: int
    event_count: int
    channels: tuple[int, ...]
    note_on_count: int
    note_off_count: int
    unmatched_note_off_count: int
    hanging_note_on_count: int
    lowest_note: int | None
    highest_note: int | None
    lowest_velocity: int | None
    highest_velocity: int | None
    shortest_note_ticks: int | None
    longest_note_ticks: int | None
    controller_usage: tuple[ControllerUsage, ...]
    program_change_count: int
    pitch_bend_count: int
    sysex_event_count: int
    end_of_track: bool


@dataclass(frozen=True)
class MidiAnalysis:
    """A read-only summary that explicitly does not establish performance readiness."""

    source_path: str
    source_bytes: int
    source_sha256: str
    header: MidiHeader
    tracks: tuple[TrackSummary, ...]
    tempo_events: tuple[TempoEvent, ...]
    time_signatures: tuple[TimeSignatureEvent, ...]
    warnings: tuple[WarningRecord, ...]
    status: str


def track_label(track: MidiTrack) -> str:
    """Return a human-readable local track label without treating it as musical intent."""

    return track.name or f"Track {track.index + 1}"


def summarize_track(track: MidiTrack) -> tuple[TrackSummary, list[WarningRecord]]:
    """Pair notes within one track and count explicit MIDI events without altering the source."""

    active_notes: dict[tuple[int, int], list[int]] = {}
    channels: set[int] = set()
    controller_counts: dict[int, int] = {}
    durations: list[int] = []
    pitches: list[int] = []
    velocities: list[int] = []
    note_on_count = 0
    note_off_count = 0
    unmatched_note_off_count = 0
    program_change_count = 0
    pitch_bend_count = 0
    sysex_event_count = 0
    for event in track.events:
        if event.channel is not None:
            channels.add(event.channel)
        if event.kind == "note_on":
            note_on_count += 1
            note = event.data[0]
            velocity = event.data[1]
            pitches.append(note)
            velocities.append(velocity)
            active_notes.setdefault((event.channel or 0, note), []).append(event.tick)
        elif event.kind == "note_off":
            note_off_count += 1
            note = event.data[0]
            starts = active_notes.get((event.channel or 0, note), [])
            if starts:
                durations.append(event.tick - starts.pop())
            else:
                unmatched_note_off_count += 1
        elif event.kind == "control_change":
            controller = event.data[0]
            controller_counts[controller] = controller_counts.get(controller, 0) + 1
        elif event.kind == "program_change":
            program_change_count += 1
        elif event.kind == "pitch_bend":
            pitch_bend_count += 1
        elif event.kind == "sysex":
            sysex_event_count += 1
    hanging_note_on_count = sum(len(starts) for starts in active_notes.values())
    warnings: list[WarningRecord] = []
    label = track_label(track)
    if unmatched_note_off_count:
        warnings.append(
            WarningRecord(
                "unmatched_note_off",
                f"{label} has {unmatched_note_off_count} note-off event(s) "
                "without a prior note-on.",
                track.index,
            )
        )
    if hanging_note_on_count:
        warnings.append(
            WarningRecord(
                "hanging_note_on",
                f"{label} ends with {hanging_note_on_count} unmatched note-on event(s).",
                track.index,
            )
        )
    if not track.end_of_track:
        warnings.append(
            WarningRecord(
                "missing_end_of_track",
                f"{label} does not contain an end-of-track meta event.",
                track.index,
            )
        )
    return (
        TrackSummary(
            index=track.index,
            name=label,
            end_tick=track.end_tick,
            event_count=len(track.events),
            channels=tuple(sorted(channels)),
            note_on_count=note_on_count,
            note_off_count=note_off_count,
            unmatched_note_off_count=unmatched_note_off_count,
            hanging_note_on_count=hanging_note_on_count,
            lowest_note=min(pitches) if pitches else None,
            highest_note=max(pitches) if pitches else None,
            lowest_velocity=min(velocities) if velocities else None,
            highest_velocity=max(velocities) if velocities else None,
            shortest_note_ticks=min(durations) if durations else None,
            longest_note_ticks=max(durations) if durations else None,
            controller_usage=tuple(
                ControllerUsage(controller, controller_counts[controller])
                for controller in sorted(controller_counts)
            ),
            program_change_count=program_change_count,
            pitch_bend_count=pitch_bend_count,
            sysex_event_count=sysex_event_count,
            end_of_track=track.end_of_track,
        ),
        warnings,
    )


def timing_events(
    track: MidiTrack,
) -> tuple[list[TempoEvent], list[TimeSignatureEvent], list[WarningRecord]]:
    """Extract declared tempo and meter events, retaining malformed values as warnings."""

    tempo: list[TempoEvent] = []
    signatures: list[TimeSignatureEvent] = []
    warnings: list[WarningRecord] = []
    label = track_label(track)
    for event in track.events:
        if event.kind != "meta":
            continue
        if event.meta_type == 0x51:
            if len(event.data) != 3:
                warnings.append(
                    WarningRecord(
                        "invalid_tempo_meta_length",
                        f"{label} has a tempo meta event with {len(event.data)} "
                        "data byte(s), not 3.",
                        track.index,
                    )
                )
                continue
            microseconds = int.from_bytes(event.data, "big")
            if microseconds == 0:
                warnings.append(
                    WarningRecord(
                        "zero_tempo_value",
                        f"{label} has a zero-valued tempo meta event.",
                        track.index,
                    )
                )
                continue
            tempo.append(
                TempoEvent(
                    track_index=track.index,
                    tick=event.tick,
                    microseconds_per_quarter=microseconds,
                    bpm=60_000_000 / microseconds,
                )
            )
        if event.meta_type == 0x58:
            if len(event.data) != 4:
                warnings.append(
                    WarningRecord(
                        "invalid_time_signature_meta_length",
                        f"{label} has a time-signature event with {len(event.data)} "
                        "data byte(s), not 4.",
                        track.index,
                    )
                )
                continue
            exponent = event.data[1]
            if exponent > 7:
                warnings.append(
                    WarningRecord(
                        "unsupported_time_signature_denominator",
                        f"{label} uses time-signature denominator exponent {exponent}.",
                        track.index,
                    )
                )
                continue
            signatures.append(
                TimeSignatureEvent(
                    track_index=track.index,
                    tick=event.tick,
                    numerator=event.data[0],
                    denominator=1 << exponent,
                    clocks_per_click=event.data[2],
                    notated_32nds_per_quarter=event.data[3],
                )
            )
    return tempo, signatures, warnings


def timing_sort_key(event: TempoEvent | TimeSignatureEvent) -> tuple[int, int]:
    """Order declared timing events by their exact tick and then source track."""

    return event.tick, event.track_index


def analyze(midi: MidiFile) -> MidiAnalysis:
    """Describe exact local file facts without making device, performance, or musical claims."""

    warnings: list[WarningRecord] = []
    if midi.header.ticks_per_beat is None:
        warnings.append(
            WarningRecord(
                "smpte_time_division",
                "The file uses SMPTE time division; Midiscope does not infer a PPQN beat grid.",
                None,
            )
        )
    if midi.header.format_type == 2:
        warnings.append(
            WarningRecord(
                "format_2_independent_patterns",
                "Format 2 tracks are independent patterns; Midiscope does not infer "
                "one global timeline.",
                None,
            )
        )
    summaries: list[TrackSummary] = []
    tempo: list[TempoEvent] = []
    signatures: list[TimeSignatureEvent] = []
    for track in midi.tracks:
        summary, track_warnings = summarize_track(track)
        track_tempo, track_signatures, timing_warnings = timing_events(track)
        summaries.append(summary)
        warnings.extend(track_warnings)
        warnings.extend(timing_warnings)
        tempo.extend(track_tempo)
        signatures.extend(track_signatures)
    return MidiAnalysis(
        source_path=str(midi.source_path),
        source_bytes=midi.source_bytes,
        source_sha256=midi.source_sha256,
        header=midi.header,
        tracks=tuple(summaries),
        tempo_events=tuple(sorted(tempo, key=timing_sort_key)),
        time_signatures=tuple(sorted(signatures, key=timing_sort_key)),
        warnings=tuple(warnings),
        status="analysis_performance_unverified",
    )
