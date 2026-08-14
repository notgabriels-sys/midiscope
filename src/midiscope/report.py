"""Portable local Midiscope reports, CSV summaries, and integrity manifests."""

from __future__ import annotations

import csv
import hashlib
import html
import json
from dataclasses import dataclass
from pathlib import Path

from midiscope.analysis import MidiAnalysis, TrackSummary


@dataclass(frozen=True)
class MidiBundle:
    """A new local analysis packet whose reports do not establish readiness."""

    output_path: Path
    markdown_path: Path
    track_csv_path: Path
    controller_csv_path: Path
    document_path: Path
    manifest_path: Path


def display_number(value: int | None) -> str:
    """Render optional numeric facts as visible table cells."""

    return "—" if value is None else str(value)


def range_text(low: int | None, high: int | None) -> str:
    """Render a numeric range only when both endpoint facts exist."""

    if low is None or high is None:
        return "—"
    return f"{low}–{high}"


def markdown_cell(value: object) -> str:
    """Escape local file text so it cannot form an unintended Markdown table or HTML fragment."""

    return html.escape(str(value)).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula prefixes in untrusted local text fields."""

    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@")) else text


def header_document(analysis: MidiAnalysis) -> dict[str, object]:
    """Serialize exact header facts without deriving unsupported timing semantics."""

    header = analysis.header
    return {
        "format_type": header.format_type,
        "declared_track_count": header.track_count,
        "ticks_per_beat": header.ticks_per_beat,
        "smpte_frames_per_second": header.smpte_frames_per_second,
        "ticks_per_frame": header.ticks_per_frame,
    }


def track_document(track: TrackSummary) -> dict[str, object]:
    """Serialize one descriptive track summary."""

    return {
        "index": track.index + 1,
        "name": track.name,
        "end_tick": track.end_tick,
        "event_count": track.event_count,
        "channels": list(track.channels),
        "note_on_count": track.note_on_count,
        "note_off_count": track.note_off_count,
        "unmatched_note_off_count": track.unmatched_note_off_count,
        "hanging_note_on_count": track.hanging_note_on_count,
        "lowest_note": track.lowest_note,
        "highest_note": track.highest_note,
        "lowest_velocity": track.lowest_velocity,
        "highest_velocity": track.highest_velocity,
        "shortest_note_ticks": track.shortest_note_ticks,
        "longest_note_ticks": track.longest_note_ticks,
        "controller_usage": [
            {"controller": usage.controller, "events": usage.events}
            for usage in track.controller_usage
        ],
        "program_change_count": track.program_change_count,
        "pitch_bend_count": track.pitch_bend_count,
        "sysex_event_count": track.sysex_event_count,
        "end_of_track": track.end_of_track,
    }


def analysis_document(analysis: MidiAnalysis) -> dict[str, object]:
    """Return only parsed and calculated facts with an explicit scope boundary."""

    return {
        "schema_version": 1,
        "status": analysis.status,
        "source": {
            "file_name": Path(analysis.source_path).name,
            "bytes": analysis.source_bytes,
            "sha256": analysis.source_sha256,
        },
        "header": header_document(analysis),
        "tempo_events": [
            {
                "track": event.track_index + 1,
                "tick": event.tick,
                "microseconds_per_quarter": event.microseconds_per_quarter,
                "bpm": event.bpm,
            }
            for event in analysis.tempo_events
        ],
        "time_signature_events": [
            {
                "track": event.track_index + 1,
                "tick": event.tick,
                "numerator": event.numerator,
                "denominator": event.denominator,
                "clocks_per_click": event.clocks_per_click,
                "notated_32nds_per_quarter": event.notated_32nds_per_quarter,
            }
            for event in analysis.time_signatures
        ],
        "tracks": [track_document(track) for track in analysis.tracks],
        "warnings": [
            {
                "code": warning.code,
                "message": warning.message,
                "track": warning.track_index + 1 if warning.track_index is not None else None,
            }
            for warning in analysis.warnings
        ],
        "scope_boundary": (
            "Read-only Standard MIDI File structural analysis only; no device connectivity, "
            "routing, clock behavior, sound, musical intent, performance readiness, or "
            "show outcome is validated."
        ),
    }


def timebase_text(analysis: MidiAnalysis) -> str:
    """Render declared PPQN or SMPTE facts without turning one into the other."""

    header = analysis.header
    if header.ticks_per_beat is not None:
        return f"PPQN: {header.ticks_per_beat} ticks per quarter note"
    return (
        f"SMPTE: {header.smpte_frames_per_second} frames per second, "
        f"{header.ticks_per_frame} ticks per frame (no PPQN beat grid inferred)"
    )


def track_markdown_row(track: TrackSummary) -> str:
    """Render one short escaped Markdown table row."""

    pitch_range = range_text(track.lowest_note, track.highest_note)
    velocity_range = range_text(track.lowest_velocity, track.highest_velocity)
    cells = [
        track.index + 1,
        markdown_cell(track.name),
        track.end_tick,
        track.event_count,
        ", ".join(str(channel) for channel in track.channels) or "—",
        f"{track.note_on_count}/{track.note_off_count}",
        pitch_range,
        velocity_range,
        sum(usage.events for usage in track.controller_usage),
        track.program_change_count,
        track.pitch_bend_count,
        track.sysex_event_count,
    ]
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def render_markdown(analysis: MidiAnalysis) -> str:
    """Render a compact human review report that never calls a MIDI file performance-ready."""

    source_name = Path(analysis.source_path).name
    lines = [
        f"# Midiscope report — {markdown_cell(source_name)}",
        "",
        "**State:** ANALYZED — PERFORMANCE, DEVICE, AND MUSICAL-INTENT STATUS UNVERIFIED  ",
        f"**Source bytes:** {analysis.source_bytes:,}  ",
        f"**Source SHA-256:** `{analysis.source_sha256}`",
        "",
        "## Header",
        "",
        f"- Format: {analysis.header.format_type}",
        f"- Declared tracks: {analysis.header.track_count}",
        f"- Time division: {timebase_text(analysis)}",
        "",
        "## Declared tempo and meter metadata",
        "",
    ]
    if analysis.tempo_events:
        for event in analysis.tempo_events:
            lines.append(
                f"- Tempo — track {event.track_index + 1}, tick {event.tick}: "
                f"{event.bpm:.3f} BPM ({event.microseconds_per_quarter} μs/quarter)"
            )
    else:
        lines.append("- No tempo meta event was found; Midiscope does not insert a default tempo.")
    if analysis.time_signatures:
        for event in analysis.time_signatures:
            lines.append(
                f"- Meter — track {event.track_index + 1}, tick {event.tick}: "
                f"{event.numerator}/{event.denominator}"
            )
    else:
        lines.append("- No time-signature meta event was found; Midiscope does not infer one.")
    lines.extend(
        [
            "",
            "## Tracks",
            "",
            (
                "| # | Name | End tick | Events | Channels | Notes on/off | Pitch | Velocity | "
                "CC events | Programs | Bends | SysEx |"
            ),
            "| ---: | --- | ---: | ---: | --- | ---: | --- | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    lines.extend(track_markdown_row(track) for track in analysis.tracks)
    lines.extend(["", "## Controller usage", ""])
    controller_lines = 0
    for track in analysis.tracks:
        for usage in track.controller_usage:
            controller_lines += 1
            lines.append(
                f"- Track {track.index + 1} ({markdown_cell(track.name)}): "
                f"CC {usage.controller} — {usage.events} event(s)"
            )
    if not controller_lines:
        lines.append("- No control-change events were found.")
    lines.extend(["", "## Structural review flags", ""])
    if analysis.warnings:
        for warning in analysis.warnings:
            lines.append(f"- `{warning.code}` — {markdown_cell(warning.message)}")
    else:
        lines.append("- No structural flags were raised by this parser.")
    lines.extend(
        [
            "",
            "## Scope boundary",
            "",
            (
                "Midiscope parses local Standard MIDI File bytes and calculates descriptive event "
                "facts. It does not validate device routing, physical connectivity, "
                "clock stability, sound, musical intent, performance readiness, or a "
                "show outcome."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def write_track_csv(analysis: MidiAnalysis, path: Path) -> None:
    """Write transparent per-track facts without changing the input MIDI file."""

    fields = [
        "track",
        "name",
        "end_tick",
        "event_count",
        "channels",
        "note_on_count",
        "note_off_count",
        "unmatched_note_off_count",
        "hanging_note_on_count",
        "lowest_note",
        "highest_note",
        "lowest_velocity",
        "highest_velocity",
        "shortest_note_ticks",
        "longest_note_ticks",
        "controller_event_count",
        "program_change_count",
        "pitch_bend_count",
        "sysex_event_count",
        "end_of_track",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for track in analysis.tracks:
            writer.writerow(
                {
                    "track": track.index + 1,
                    "name": csv_cell(track.name),
                    "end_tick": track.end_tick,
                    "event_count": track.event_count,
                    "channels": ",".join(str(channel) for channel in track.channels),
                    "note_on_count": track.note_on_count,
                    "note_off_count": track.note_off_count,
                    "unmatched_note_off_count": track.unmatched_note_off_count,
                    "hanging_note_on_count": track.hanging_note_on_count,
                    "lowest_note": track.lowest_note,
                    "highest_note": track.highest_note,
                    "lowest_velocity": track.lowest_velocity,
                    "highest_velocity": track.highest_velocity,
                    "shortest_note_ticks": track.shortest_note_ticks,
                    "longest_note_ticks": track.longest_note_ticks,
                    "controller_event_count": sum(usage.events for usage in track.controller_usage),
                    "program_change_count": track.program_change_count,
                    "pitch_bend_count": track.pitch_bend_count,
                    "sysex_event_count": track.sysex_event_count,
                    "end_of_track": str(track.end_of_track).lower(),
                }
            )


def write_controller_csv(analysis: MidiAnalysis, path: Path) -> None:
    """Write a compact per-track CC usage table with original controller numbers."""

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["track", "name", "controller", "events"])
        writer.writeheader()
        for track in analysis.tracks:
            for usage in track.controller_usage:
                writer.writerow(
                    {
                        "track": track.index + 1,
                        "name": csv_cell(track.name),
                        "controller": usage.controller,
                        "events": usage.events,
                    }
                )


def sha256(path: Path) -> str:
    """Return the exact local fingerprint for a generated report artifact."""

    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_bundle(analysis: MidiAnalysis, output_path: Path) -> MidiBundle:
    """Create a new local report packet without overwriting an earlier review directory."""

    if output_path.exists():
        raise FileExistsError(f"output directory already exists: {output_path}")
    output_path.mkdir(parents=True)
    markdown_path = output_path / "MIDISCOPE_REPORT.md"
    track_csv_path = output_path / "track-summary.csv"
    controller_csv_path = output_path / "controller-summary.csv"
    document_path = output_path / "midiscope.json"
    manifest_path = output_path / "manifest.json"
    markdown_path.write_text(render_markdown(analysis), encoding="utf-8")
    write_track_csv(analysis, track_csv_path)
    write_controller_csv(analysis, controller_csv_path)
    document_path.write_text(
        json.dumps(analysis_document(analysis), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    generated_files = (markdown_path, track_csv_path, controller_csv_path, document_path)
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "status": analysis.status,
                "source": {
                    "file_name": Path(analysis.source_path).name,
                    "bytes": analysis.source_bytes,
                    "sha256": analysis.source_sha256,
                },
                "generated_files": [
                    {"path": path.name, "bytes": path.stat().st_size, "sha256": sha256(path)}
                    for path in generated_files
                ],
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return MidiBundle(
        output_path=output_path,
        markdown_path=markdown_path,
        track_csv_path=track_csv_path,
        controller_csv_path=controller_csv_path,
        document_path=document_path,
        manifest_path=manifest_path,
    )
