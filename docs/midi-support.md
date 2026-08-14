# Supported MIDI behavior

Midiscope is a strict reader for bounded local Standard MIDI Files. It is designed for review, not repair or playback.

## Parsed file layer

| Item | Behavior |
| --- | --- |
| Header chunk | Requires `MThd` with a six-byte header payload. |
| File formats | Accepts format `0`, `1`, and `2`; format `0` must declare one track. |
| Track chunks | Requires exactly the number of declared `MTrk` chunks and rejects trailing bytes. |
| Time division | Retains PPQN ticks-per-beat or SMPTE frames/ticks facts. It does not convert SMPTE to beats. |
| Size | Refuses files over 64 MiB before parsing. |
| Running status | Handles channel-event running status within a track. |
| Meta events | Retains event counts; reads track name (`0x03`), tempo (`0x51`), time signature (`0x58`), and end-of-track (`0x2F`) for reports. |
| Channel events | Counts notes, control changes, program changes, pitch bend, polyphonic aftertouch, and channel pressure. |
| System-exclusive | Counts `F0`/`F7` event payloads without interpreting or transmitting them. |

## Report interpretation

- Tempo BPM is calculated from the three-byte `0x51` microseconds-per-quarter value exactly as declared.
- Meter denominator is calculated as `2^dd` from a valid four-byte `0x58` payload. Unsupported denominator exponents remain a review flag.
- Note pairing is local to a track, MIDI channel, and pitch. For overlapping same-pitch notes, Midiscope pairs the newest active note first. This is an analysis rule, not an assertion of a performer’s or device’s behavior.
- Track names are decoded as UTF-8 with replacement for invalid bytes. Raw event payloads are not emitted to output reports.
- CSV track-name fields beginning with `=`, `+`, `-`, or `@` receive a leading apostrophe so opening a report in a spreadsheet does not treat them as formulas. JSON and Markdown retain the decoded text.

## Deliberate non-features

Midiscope does not:

- rewrite, quantize, normalize, repair, export, upload, or send MIDI;
- connect to MIDI devices, a DAW, a network, or a browser;
- interpret vendor-specific SysEx, map CCs to hardware parameters, or validate routing;
- render audio, inspect sounds, test clock stability, or verify a musical/performance outcome;
- treat missing tempo/meter, warning-free parsing, or matching notes as performance readiness.
