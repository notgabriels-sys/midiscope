# Midiscope

Midiscope is an offline, read-only Standard MIDI File (`.mid` / `.midi`) inspector. It parses a local file’s structural bytes and produces a concise report about its tracks, timing metadata, note ranges, note pairing, controller usage, program changes, pitch bends, system-exclusive event counts, and parser-visible structural flags.

It is useful when a clip, exported pattern, or hardware-sequencer file needs a factual check before you bring it into a live set, share it with a collaborator, or compare its actual contents with a control-map plan.

## What a successful analysis means

Every output carries this state:

```text
ANALYZED — PERFORMANCE, DEVICE, AND MUSICAL-INTENT STATUS UNVERIFIED
```

An exit code of `0` means Midiscope could parse the file and calculate its local structural report. It does **not** mean the file is musically correct, mapped to a device, routed correctly, clock-stable, sounding as intended, or performance-ready. Structural flags can still be present in a successful report.

Midiscope never changes the input MIDI file. `build` creates a **new** output directory and refuses to overwrite one that already exists.

## What it reads

- Standard MIDI File formats `0`, `1`, and `2`.
- PPQN headers, or SMPTE header facts without inventing a beat grid.
- Track names, tempo meta events, and time-signature meta events.
- Note-on/off events, including velocity-zero note-ons treated as note-offs.
- Channel running status, control changes, program changes, pitch bends, channel/polyphonic aftertouch, and system-exclusive event counts.
- Parser-visible structural observations: unmatched note-offs, dangling note-ons, missing end-of-track events, malformed tempo/meter payloads, SMPTE division, and Format-2 independent patterns.

See [supported MIDI behavior](docs/midi-support.md) for the exact boundary.

## What it creates

```text
midiscope-report/
├── MIDISCOPE_REPORT.md
├── track-summary.csv
├── controller-summary.csv
├── midiscope.json
└── manifest.json
```

`manifest.json` records the source file name, byte count, SHA-256 captured while parsing, and the byte count/SHA-256 for every generated report artifact. The packet is a review record, not delivery or performance evidence.

## Install

Requires Python 3.11 or later.

```sh
uv tool install .
```

For a local development checkout:

```sh
uv venv .venv
uv pip install --python .venv/bin/python -e '.[dev]'
```

## Use

Start with a copy of a MIDI file you are reviewing. The commands do not edit it.

```sh
# Read-only structural report in the terminal
midiscope check /path/to/pattern.mid

# The same report as JSON; still no output directory is created
midiscope check /path/to/pattern.mid --json

# Create a new portable review packet
midiscope build /path/to/pattern.mid --output ./review/pattern-midiscope
```

`build` succeeds only when its `--output` path does not already exist. It returns:

- `0` — parsing and local analysis completed; performance, device, and musical-intent status remain unverified.
- `1` — the file is missing/malformed/unsupported, cannot be read, or the output path already exists.

## How to read the report

- **Tempo and meter** are declarations embedded in the file. Midiscope reports their track/tick positions; it does not infer missing values or prove a DAW/device will follow them.
- **Note range and velocity** come from explicit note-on messages only. They are facts about the file, not a suitability recommendation for an instrument or sound.
- **Unmatched note-off** means the parser saw an off message without a prior matching on in the same track/channel/pitch sequence.
- **Hanging note-on** means a track ended with active notes under the same local pairing rule. It can be intentional in some workflows, so treat it as a review flag rather than an automatic failure.
- **Controller CSV** shows controller numbers and counts, not the target device parameter or an intended mapping.
- **SMPTE** and **Format 2** are explicitly flagged because Midiscope does not reduce them to a single inferred PPQN/global pattern timeline.

Read the full [scope boundary](docs/scope-boundary.md) before relying on a report in a live or collaborative workflow.

## Privacy and limits

Midiscope uses Python’s standard library only. It has no network, browser, MIDI-device, DAW, cloud-upload, or destructive-file capability. It reads one local file (capped at 64 MiB) and writes only the requested new report directory.

The generated JSON and Markdown contain source file **name**, size, hash, and calculated summaries. They do not include raw MIDI event payloads or an absolute source path. Treat the output directory as review material and choose its location accordingly.

## Development

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m compileall -q src
```

---

---

<!-- funnel-footer -->
Part of the Gabriel Tools + Code catalog — [browse all tools, products, repositories, and services](https://gabriel-tools-and-code.notgabriels960914.chatgpt.site/).

Free and open source: [theme-contrast](https://github.com/notgabriels-sys/theme-contrast) (WCAG contrast checking for colour themes) · [htmlshot](https://github.com/notgabriels-sys/htmlshot) (HTML → exact-size PNG/PDF) · [50 dark themes for Claude Code](https://github.com/notgabriels-sys/claude-code-50-dark-themes).

Hologram People soundware and Gabriel audio/product work are linked from the master catalog above.

Mixing and mastering enquiries — [public preview](https://gabriel-mixing-and-mastering-d1dmyt.v2.appdeploy.ai/).
