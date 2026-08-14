# Scope boundary

Midiscope is a local byte-level review tool. It can tell you what the parser found in a Standard MIDI File; it cannot establish what will happen when that file is played back in a real production or live environment.

## The state is intentionally limited

```text
ANALYZED — PERFORMANCE, DEVICE, AND MUSICAL-INTENT STATUS UNVERIFIED
```

That label remains true even when no structural flags appear. A clean report means only that the current parser completed its bounded local analysis of the current file bytes.

## Check separately before relying on a file

- The actual target instrument, channel, program, controller mapping, and parameter ranges.
- Clock source, transport behavior, latency, sync loss recovery, and any Format-2 playback semantics.
- The musical arrangement, sound design, audible note tails, sustain behavior, choke groups, and automation meaning.
- Whether a sequence is appropriate for a rehearsal, recording, client delivery, or live performance.
- The real file you intend to use: the report records a SHA-256 so you can compare the reviewed bytes with a later copy.

No report, hash, or warning-free parse proves any of those external facts. Midiscope leaves the input untouched and cannot mark one as complete.
