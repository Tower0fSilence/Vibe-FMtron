# VIBE FMTRON

**A Mellotron-style tape rompler groovebox, native for VIBE FM** — the FM-1
[FMtron](https://github.com/Tower0fSilence/FMtron) firmware ported to a native
[VIBE FM SDK](https://github.com/Vibe-FM-SDK/vibe-fm-sdk) firmware: one `.wasm`
that runs in the VIBE FM plugin (DAW), in the browser, and on the VIBE FM
hardware.

Free and open source (**GPL-3.0**), based on Felucca / SLOOP by Leo Kuroshita
(@kurogedelic), Hügelton Instruments. Built with the VIBE FM SDK (Apache-2.0,
vendored under `sdk/`).

<p align="center">
<a href="https://tower0fsilence.github.io/Vibe-FMtron/cheat.html"><b>Cheat sheet</b></a> ·
<a href="https://tower0fsilence.github.io/Vibe-FMtron/emulator.html"><b>Emulator</b></a> ·
<a href="https://github.com/Tower0fSilence/Vibe-FMtron/releases/tag/v0.5.1"><b>Download v0.5.1</b></a>
</p>

## Vibe FM additions

Everything below is only possible (or much better) on VIBE FM:

- **All 24 DecenTron instruments, multisampled** — 7 recorded roots each
  (16 kHz IMA ADPCM, crossfaded loops; nearest root per key), where the FM-1
  squeezed in 12 single samples. Plus the Cassette drum kit and a real
  tape-hiss loop, all generated into the `.wasm` (3.7 MB, under the 4 MB limit).
- **6 tracks + audio in**: 5 tape tracks + Cassette drums as sequencer tracks,
  plus IN 1 (line/mic/guitar) as a tape track through the Broken Machine.
- **480 × 320 colour screen, house layout**: PLAY · SOUND · ENV · LFO · ARP ·
  FX · SEQ on K1–K6 (+ tappable tab row), softkey strip with live F1–F6
  captions, FOCUS (DATA+ENTER) on every page, and a **drawn hardware map**
  under HOME that labels every control for the current page.
- **Pads with lights** mirroring the playing drum step; **touch/click
  everywhere** — transport, track chips, instrument strip, tempo halves,
  M/S badges, draggable bars/dials, step cells, drum lanes — so Rack, Full
  and Editor views are all playable with a mouse.
- **Custom Editor page**: a full playable surface in the plugin/emulator
  Editor view (transport, track/instrument selectors, clickable 64-step
  grid, drum lanes, 2-octave keyboard, Broken/ENV/send sliders, mirrored
  device display) — see `editor/`.
- **Cheat sheet**: [`cheat.html`](cheat.html) — the dedicated control sheet
  shown beside the device in the emulator (and summarized on the Editor page).
- **DAW integration**: 126 named parameters with Editor cards (incl. the
  SDK-11 mixer: `mix_<n>_level/pan/mute/solo`, `mix_select`), song-position
  sync (the sequencer follows the DAW/MIDI clock when a host plays), and
  sample-exact **MIDI out** per track (drums on ch. 10, 24 ppq clock out).

## The workflow (the FM-1 Sloop groovebox, faithfully ported)

See [`PORT.md`](PORT.md) for the full FM-1 → Vibe mapping. In short:

- **Layers**: PLAY (tracks, sections, song) · SOUND (instrument, tape speed
  ½/1/2×, varispeed ±10%, HP/LP) · ENV (per-track ADSR) · LFO (pitch wander) ·
  ARP (mode/rate/octaves/gate over held keys) · FX (Broken Machine + sends) ·
  SEQ (steps)
- **Sections A–D** switch on the bar; a **song arrangement** (section × bars,
  loop) plays back, and **SONG REC** records your section switches into it live
- **64-step patterns** with per-track lengths (16/32/48/64); per-step
  **parameter locks** (tune/level/filter), **micro-nudges** (±⅛ step, drums
  included) and **fill conditions** (fill bar every 4th bar, or arm a FILL)
- **Punch-in FX throws**: hold THROW REV / DLY / BRK (touch, DATA push, or the
  pedal switch), expression pedal drives the motor amount

## Broken Machine

The damaged-tape section (FX page), four parameters:

- *Filter* — the old damaged tape strip: low-pass muffling with random dropouts
- *Saturation* — tape saturation drive
- *Noise* — crackle pops that grow with the damage
- *Motor* — random motor speed: a **Chua double-scroll chaotic wander**
  (±1.5 semitones). **KEY** draws the speed at the key press and holds it
  through the attack; **AFTER** keeps the attack steady, then wanders; **FREE**
  wanders all the time

Plus per-track reverb/delay sends with real engines (feedback delay + Schroeder
reverb), tape hiss (default **off**, gated to playback — raise it on the FX
page), and the audio-in tape track through it all.

## Controls at a glance

The full sheet is [`cheat.html`](cheat.html); on the device, **HOME** draws the
hardware map with every control labelled for the open page. Highlights:
encoders 1–4 are the four values shown above F1–F6; A and DATA always select
track/cursor; MENU toggles PLAY↔SEQ; ◀ ▶ cycle tracks; the instrument strip
on PLAY changes the sound you play (computer keyboard included); every F-key
does what its caption says.

## Samples and rights

Sample sources (converted and processed at build time):

- **Mellotron instruments** — Pianobook [DecenTron](https://www.pianobook.co.uk/packs/decentron/):
  Mellotron recordings by **Taijiguy** (leisureland.us), packaged by **Stefano Garuti**
- **Cassette drums** — Pianobook [Cassette Drums](https://www.pianobook.co.uk/packs/cassette-drums/)
  by **Dan Keen**
- **Tape instruments (EL GUITAR, PIANO, BASS GTR, AC GUITAR, SLIDE GTR, KALIMBA)** —
  the **mojomills TAPE** packs by **Jordan Daniel Mills** (Freesound, recorded on a
  Tascam Porta 02 mkII 4-track cassette; CC BY/CC0 per file — see `SAMPLE_SOURCES.md`)
- **Tape hiss** — CC0 by **stecman** (Freesound 375984), via the DecenTron pack

The generated bank (`vibe-fmtron/samples_data.h`) is
**build output**, produced locally from your own library by
`tools/gen_samples.py` and not committed to this repo; the released `.wasm`
embeds loops derived from those samples. If you fork this project, use your
own licensed samples.

> Samples are from the DecenTron library.

## Building

Needs **Zig 0.13.0**, Node 18+ (for `vibe-check`) and Python 3 (packing +
sample generation). The SDK subset is vendored (`sdk/`, Apache-2.0) — no
separate SDK clone needed. A local DecenTron library is needed for the sample
bank (`FMTRON_DECENTRON` / `FMTRON_CASSETTE` / `FMTRON_TAPE` overrides).

Windows (Git Bash):

```sh
export ZIG=/c/path/to/zig.exe    # or put zig on PATH
export HOME=/c/Users/You         # vibe-check expects $HOME
sh tools/build-vibe.sh           # generates the sample bank if missing, then builds
                                 # -> build/vibe-fmtron.wasm + .zip (Editor page included)
node tools/vibe-check.mjs build/vibe-fmtron.wasm   # must end with PASSED
python tools/emulator.py         # (in a vibe-fm-sdk clone) play it in the browser
```

(`tools/build-vibe.sh` packs the `.zip` with `python3` when `zip` is absent;
on Windows make sure `python3` resolves to a real Python, not the Store stub.
The emulator copies `build/*.wasm` at startup — restart it after rebuilding.)

## Licence

GPL-3.0-only — see `LICENSE`. The vendored VIBE FM SDK under `sdk/` is
Apache-2.0 (see `sdk/LICENSE` / `sdk/NOTICE`) and remains under its own licence.

Unofficial firmware, without warranty: you use it at your own risk.
