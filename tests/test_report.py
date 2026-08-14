"""Portable report-packet output expectations."""

from __future__ import annotations

import csv
import hashlib
import json

import pytest

from midiscope.analysis import analyze
from midiscope.parser import parse_midi
from midiscope.report import analysis_document, write_bundle
from tests.helpers import standard_midi_bytes, warning_midi_bytes, write_midi


def test_writes_a_hashed_report_packet_with_escaped_declared_track_text(tmp_path):
    path = write_midi(tmp_path, standard_midi_bytes(b"Lead & <Wire>"))
    before = path.read_bytes()
    analysis = analyze(parse_midi(path))

    bundle = write_bundle(analysis, tmp_path / "packet")

    assert path.read_bytes() == before
    assert {entry.name for entry in bundle.output_path.iterdir()} == {
        "MIDISCOPE_REPORT.md",
        "controller-summary.csv",
        "manifest.json",
        "midiscope.json",
        "track-summary.csv",
    }
    manifest = json.loads(bundle.manifest_path.read_text(encoding="utf-8"))
    generated = {entry["path"]: entry for entry in manifest["generated_files"]}
    assert set(generated) == {
        "MIDISCOPE_REPORT.md",
        "controller-summary.csv",
        "midiscope.json",
        "track-summary.csv",
    }
    for name, entry in generated.items():
        artifact = bundle.output_path / name
        assert artifact.stat().st_size == entry["bytes"]
        assert hashlib.sha256(artifact.read_bytes()).hexdigest() == entry["sha256"]
    report = bundle.markdown_path.read_text(encoding="utf-8")
    assert "ANALYZED — PERFORMANCE, DEVICE, AND MUSICAL-INTENT STATUS UNVERIFIED" in report
    assert "Lead &amp; &lt;Wire&gt;" in report
    with bundle.track_csv_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[1]["name"] == "Lead & <Wire>"


def test_refuses_to_overwrite_an_existing_report_packet(tmp_path):
    analysis = analyze(parse_midi(write_midi(tmp_path, standard_midi_bytes())))
    output = tmp_path / "packet"
    write_bundle(analysis, output)

    with pytest.raises(FileExistsError, match="already exists"):
        write_bundle(analysis, output)


def test_serializes_warning_tracks_with_human_one_based_numbers(tmp_path):
    analysis = analyze(parse_midi(write_midi(tmp_path, warning_midi_bytes())))

    document = analysis_document(analysis)

    assert {warning["track"] for warning in document["warnings"]} == {1}


def test_neutralizes_formula_like_track_names_only_in_csv_output(tmp_path):
    analysis = analyze(parse_midi(write_midi(tmp_path, standard_midi_bytes(b"=SUM(1,1)"))))
    bundle = write_bundle(analysis, tmp_path / "packet")

    with bundle.track_csv_path.open(encoding="utf-8", newline="") as handle:
        tracks = list(csv.DictReader(handle))
    with bundle.controller_csv_path.open(encoding="utf-8", newline="") as handle:
        controllers = list(csv.DictReader(handle))

    assert tracks[1]["name"] == "'=SUM(1,1)"
    assert {row["name"] for row in controllers} == {"'=SUM(1,1)"}
