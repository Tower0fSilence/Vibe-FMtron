# VIBE FMTRON

**A Mellotron-style tape rompler groovebox for VIBE FM** — the native port of
[FMtron](https://github.com/Tower0fSilence/FMtron) (M-VAVE FM-1) to the
[VIBE FM SDK](https://github.com/Vibe-FM-SDK/vibe-fm-sdk), built for the
[VIBE Box Challenge](https://thefirmwarehub.com/lab/) (submissions until
**18 December 2026, 23:59 CET**).

Free and open source (**GPL-3.0**), based on Felucca / SLOOP by Leo Kuroshita
(@kurogedelic), Hügelton Instruments. Built with the VIBE FM SDK (Apache-2.0,
vendored under `sdk/` — see `sdk/NOTICE`).

## What it is

FMtron turns the machine into a tape groovebox: Mellotron tape instruments and
a fixed Cassette drum kit in a step sequencer. On the FM-1 it was squeezed into
12 single-sample instruments and 3 melodic tracks by the 1 MiB flash. On
VIBE FM the limits lift:

- **All 24 DecenTron instruments**, truly **multisampled** from the library's
  35 recorded notes per instrument (nearest recorded root per key, looped with
  crossfades — no more single-sample pitch stretching everywhere).
- **6 sequencer tracks**: 5 tape tracks + Cassette drums, plus an
  **audio-in tape track** (line/mic/guitar IN 1 through the tape machine —
  only possible on VIBE FM).
- **Per-track tape speed**: each tape track runs at ½×, 1× or 2× tape speed
  (plus the continuous ±10 % varispeed), like separate machines running at
  different speeds.
- **The full Sloop workflow** (see [`PORT.md`](PORT.md)): PLAY/TRACKS, SOUND,
  ENV, LFO, ARP, FX and SEQ layers; sections A–D with bar-accurate switching;
  a song arrangement with SONG REC; 64-step patterns with per-track lengths
  (16/32/48/64); per-step **parameter locks** (tune/level/filter), **micro
  nudges**, and **fill conditions**; punch-in FX throws.
- **Broken Machine** — a damaged-tape section with four parameters:
  - *Filter* — the old damaged tape strip: low-pass muffling with random
    dropouts where the strip is hurt,
  - *Saturation* — tape saturation drive,
  - *Noise* — hiss bed and crackle pops that grow with the damage,
  - *Motor* — random motor speed, a **Chua double-scroll chaotic wander**
    (up to ±1.5 semitones). The randomise mode is selectable: **KEY** draws
    the speed at the key press and holds it through the attack, **AFTER**
    keeps the attack steady and lets the motor wander afterwards, **FREE**
    wanders all the time.
- Tape hiss (TEXTURE bed, melodic tracks only, never on the drums), reverb,
  delay, drive, chorus, HP/LP filters — as in FMtron.
- VIBE features used: the **480 × 320 colour screen**, the **16 RGB pads**
  (drum lanes / step entry), **audio in**, **MIDI out**, the **DAW song
  position** (sequencer follows the host tempo/loops), named parameters with
  an Editor view, and touch (tabs, track letters, steps).

## Status / roadmap

- [x] **M0 skeleton** — builds and passes `vibe-check`; playable tape voices
      (demo tone), the Broken Machine with Chua motor (KEY/AFTER/FREE), DAW
      parameters, encoders, FOCUS, HOME controls overview.
- [x] **M1 sample bank** — `tools/gen_samples.py` packs all 24 DecenTron
      instruments (7 recorded roots each, every 6 semitones, IMA ADPCM at
      16 kHz with crossfaded loops) + Cassette drums + tape hiss loop into a
      generated bank compiled into the `.wasm` (3.6 MB, under the 4 MB limit).
      Voices play the nearest recorded root; F5 cycles the 24 instruments.
      Pitch verified by rendered-audio spectrum checks.
- [x] **M2 sequencer** — 5 tape tracks + Cassette drums (16 steps each) plus
      the audio-in tape track; per-track instrument (24) and ½/1/2 tape speed;
      internal transport that follows the DAW/MIDI-clock song position when a
      host plays; sample-exact MIDI out per track (drums on ch. 10); SDK-11
      mixer parameters (`mix_<n>_level/pan/mute/solo`, `mix_select`); patterns
      saved via `vibe_store_*` (double-buffered publish to the audio flow);
      SEQ page edited with keys, pads, touch and encoders. Verified:
      vibe-check PASSED (storage + MIDI exercised), default groove renders
      and plays in wasmtest.
- [x] **M3 pages** — house layout on K1–K6 + a tappable tab row: SOUND
      (24-instrument browser, per-track ½/1/2 speed + ±10 % varispeed) ·
      BROKEN (the tape-damage page) · MIXER (level/pan/mute/solo rows) ·
      GLOBAL (tempo/master/hiss/aux-in, clear/default pattern) · PATTERN
      (slots A–D in `vibe_store_*`) · SEQ (step grid). Pad LEDs mirror the
      playing drum step. **Stage view** (960×540): rotating tape reels over a
      big clickable step grid. FOCUS (`vf_*`) on every page.
- [x] **M4** — icon, full `vibe-check` (PASSED incl. Stage/Touch/Storage/MIDI
      checks), emulator load test, release tag `v0.3.0`. Submission fields and
      checklist: see [`SUBMIT.md`](SUBMIT.md) — submit on the hub by
      **18 Dec 2026, 23:59 CET**.
- [x] **Sloop workflow port** (`sloop-port` branch, merged): PLAY/SOUND/ENV/
      LFO/ARP/FX/SEQ layers, sections + song + SONG REC, locks/micro/fills,
      punch FX — see [`PORT.md`](PORT.md). Released as **v0.5.0**.

## Samples and rights

Tape samples are from the **DecenTron library** (user-owned) and Cassette
drums likewise converted. As with FMtron on the FM-1, the generated sample
bank (`vibe-fmtron/samples_data.h`) is **build output**: it is generated
locally from your own DecenTron library by `tools/gen_samples.py` and is not
committed to this repo. The released `.wasm` embeds loops derived from those
samples. If you fork this project, use your own licensed samples.

> Samples are from the DecenTron library.

## Building

Needs **Zig 0.13.0** (the SDK's toolchain), Node 18+ (for `vibe-check`) and
Python 3 (for packing / sample generation). The SDK subset is vendored in
this repo (`sdk/`, Apache-2.0), so no separate SDK clone is needed.

Windows (Git Bash):

```sh
export ZIG=/c/path/to/zig.exe   # or put zig on PATH
export HOME=/c/Users/You        # vibe-check expects $HOME
sh tools/build.sh vibe-fmtron   # -> build/vibe-fmtron.wasm + .zip
node tools/vibe-check.mjs build/vibe-fmtron.wasm
```

(`tools/build.sh` also packs the `.zip` with `python3` when `zip` is absent;
on Windows make sure `python3` resolves to a real Python, not the Store stub.)

## Licence

GPL-3.0-only — see `LICENSE`. The vendored VIBE FM SDK under `sdk/` is
Apache-2.0 (see `sdk/LICENSE` / `sdk/NOTICE`) and remains under its own licence.

Unofficial firmware, without warranty: you use it at your own risk.
