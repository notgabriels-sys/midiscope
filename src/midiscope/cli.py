"""Command-line entry point for read-only Midiscope analysis and report packets."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from midiscope.analysis import MidiAnalysis, analyze
from midiscope.parser import MidiParseError, parse_midi
from midiscope.report import analysis_document, write_bundle


def build_parser() -> argparse.ArgumentParser:
    """Create explicit read-only check and new-directory build commands."""

    parser = argparse.ArgumentParser(
        prog="midiscope",
        description=(
            "Inspect Standard MIDI File structure without editing or validating "
            "performance readiness."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    midi_help = "Local Standard MIDI File (.mid or .midi)"
    for command in ("check", "build"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("midi", type=Path, help=midi_help)
        subparser.add_argument(
            "--json", action="store_true", help="Print machine-readable analysis"
        )
        if command == "build":
            subparser.add_argument(
                "--output",
                required=True,
                type=Path,
                help="New local report-packet directory",
            )
    return parser


def concise_text(analysis: MidiAnalysis) -> str:
    """Render a short report summary with the readiness boundary in view."""

    return "\n".join(
        [
            f"MIDI file: {Path(analysis.source_path).name}",
            "State: ANALYZED — PERFORMANCE, DEVICE, AND MUSICAL-INTENT STATUS UNVERIFIED",
            f"Declared tracks: {analysis.header.track_count}",
            f"Structural review flags: {len(analysis.warnings)}",
            "Midiscope does not validate routing, clock stability, sound, or show readiness.",
        ]
    )


def run(path: Path) -> MidiAnalysis:
    """Parse one local file without external connections or source mutation."""

    return analyze(parse_midi(path))


def main(argv: Sequence[str] | None = None) -> int:
    """Run a read-only check or build a new local report packet."""

    args = build_parser().parse_args(argv)
    try:
        analysis = run(args.midi)
        if args.command == "build":
            bundle = write_bundle(analysis, args.output)
            payload = analysis_document(analysis)
            payload["output_directory"] = str(bundle.output_path)
            if args.json:
                print(json.dumps(payload, indent=2, sort_keys=True))
            else:
                print(f"Wrote local Midiscope packet: {bundle.output_path}")
                print(concise_text(analysis))
        elif args.json:
            print(json.dumps(analysis_document(analysis), indent=2, sort_keys=True))
        else:
            print(concise_text(analysis))
        return 0
    except (MidiParseError, FileExistsError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
