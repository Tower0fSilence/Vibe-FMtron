# VIBE FMTRON

**A Mellotron-style tape groovebox for VIBE FM** — real tape-style instruments, a full sequencer, and hands-on tape controls in one `.wasm` that runs in the VIBE FM plugin (DAW), browser, and hardware.

Free and open source (**GPL-3.0**), based on Felucca / SLOOP by Leo Kuroshita (@kurogedelic), Hügelton Instruments. Built with the VIBE FM SDK (Apache-2.0, vendored under `sdk/`).

<p align="center">
<a href="https://tower0fsilence.github.io/Vibe-FMtron/cheat.html"><b>Cheat sheet</b></a> ·
<a href="https://tower0fsilence.github.io/Vibe-FMtron/emulator.html"><b>Emulator</b></a> ·
<a href="https://tower0fsilence.github.io/Vibe-FMtron/editor.html"><b>Editor &amp; Installer</b></a> ·
<a href="https://github.com/Tower0fSilence/Vibe-FMtron/releases/tag/v0.15.51"><b>Download v0.15.51</b></a>
</p>

**Why it’s strong:**
- **33 multisampled CC0 tape instruments + 8 drum kits** in one firmware (no sample hunting needed).
- **6 tracks + audio in:** 5 tape tracks, 1 drum track, and external audio through the tape/Broken Machine chain.
- **Real tape character:** per-track SAT / WOW / FLUT / WEAR, varispeed, tape hiss, and Broken Machine (filter/sat/noise/motor).
- **Performance controls:** Darkness, Context, Clouding/Stress, Weight/Focus, Looming swell, tape stop/start, half-speed, 8s/loop end, delay/reverb freeze, linger restart, and MIDI pitch-bend tape-stop.
- **Groovebox workflow:** 64-step sequencing, song/sections, locks/nudges/fills, arp, mixer, and DAW sync/MIDI out.
- **Easy to use:** browser emulator, custom Editor page, and bank editor for custom WAV/imported banks.

## Vibe FM additions

Everything below is only possible (or much better) on VIBE FM:

- **All 33 CC0 instruments, multisampled** — up to 7 recorded roots each
  (16 kHz IMA ADPCM, crossfaded loops; nearest root per key), where the FM-1
  squeezed in 12 single samples (its editor catalog carries all 125). Plus
  **eight drum kits** — the device cycles the defaults TAPE / ETHNIC / ORCHESTRAL;
  FOUND (brake drum, anvil, log drum, ratchet), GHANA (bobobo drums), RUSTY
  (Karoryfer Big Rusty), SWIRLY (Karoryfer brushed soft-jazz kit) and RUSTY BRUSH
  (Big Rusty played with brushes) join them in the Editor — via the `drum_kit`
  parameter (Editor dropdown, or INST/ENTER/strip with DRMS selected), a real
  tape-hiss loop, all generated into the `.wasm` (just under the 4 MB limit).
- **Per-track tape character**: SAT / WOW / FLUT / WEAR per tape track (LFO page
  encoders + touch bars, and Editor sliders) — saturation, slow wow, fast flutter,
  worn-tape dropouts/jitter/crackle, all off at zero.
- **6 tracks + audio in**: 5 tape tracks + the drum kit as sequencer tracks,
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
  grid, drum lanes, 2-octave keyboard, Broken/ENV/send/tape-character sliders, mirrored
  device display) — see `vibe-fmtron/editor/`.
- **Bank editor**: [`docs/bank-editor.html`](docs/bank-editor.html) — pick which
  instruments the `.wasm` carries (or upload your own WAVs, packed with the same
  standardizer as the bank) and download a patched `vibe-fmtron.wasm` to drop on
  the VIBE FM window. The bank tables are patched in place; the firmware is unchanged.
- **Cheat sheet**: [`cheat.html`](cheat.html) — the dedicated control sheet
  shown beside the device in the emulator (and summarized on the Editor page).
- **DAW integration**: 147 named parameters with Editor cards (incl. the
  SDK-11 mixer: `mix_<n>_level/pan/mute/solo`, `mix_select`), song-position
  sync (the sequencer follows the DAW/MIDI clock when a host plays), and
  sample-exact **MIDI out** per track (drums on ch. 10, 24 ppq clock out).

## The workflow (the FM-1 Sloop groovebox, faithfully ported)

See [`PORT.md`](PORT.md) for the full FM-1 → Vibe mapping. In short:

- **Layers**: PLAY (tracks, sections, song) · SOUND (instrument, tape speed
  ½/1/2×, varispeed ±10%, HP/LP) · ENV (per-track ADSR) · LFO (pitch wander + tape character) ·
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

Separately, every tape track carries its own **tape character** — SAT (saturation),
WOW (slow 0.45 Hz pitch wander), FLUT (6 Hz flutter) and WEAR (random dropouts,
pitch jitter and crackle) — on the LFO page (ENC3/ENC4 + touch bars) and in the
Editor. All default off; the master Broken Machine above still applies on top.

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

## Credits (samples and rights)

`vibe-fmtron/samples_data.h` is **generated locally** by `tools/gen_samples.py`
(not committed) from CC0 1.0 sources. Every sample in the bank is CC0 1.0 �
free for any use, no attribution required (sources named below):

- **Versilian Studios � VSCO 2 CE + VCSL (CC0 1.0)** (23 of 33 instruments, plus TAPE/ETHNIC/ORCHESTRAL/FOUND drum kits):
  - VSCO 2 CE: flute, oboe, clarinet, bassoon, violin/viola/cello sections, horn, trumpet, trombone, tuba, harp, glockenspiel, marimba, xylophone, tubular bells.
  - VCSL: tenor sax, pipe organ, Yamaha upright, bowed vibraphone (VCSL raw files), plus VCSL kit lanes.
- **Karoryfer Samples (CC0)**: Bear Sax (baritone sax), erhu. Drum kits: Gogodze I (GHANA), Big Rusty (RUSTY), Swirly Drums brushed kit (SWIRLY), Big Rusty brush articulations (RUSTY BRUSH).
- **FreePats (CC0)**: distorted electric guitar, hang.
- **Individual CC0 singles (Freesound)**: harmonium, duduk, choir, tanpura, conch.
- **Tape hiss**: stecman, CC0 (Freesound 375984).

Full inventory in [`CLEARED_BANKS.md`](CLEARED_BANKS.md).

The Vibe platform SDK, `vendor/` libs and the original SLOOP/Felucca code are
covered by their own GPL-3.0-compatible terms.

## Building

Needs **Zig 0.13.0**, Node 18+ (for `vibe-check`) and Python 3 (packing +
sample generation). The SDK subset is vendored (`sdk/`, Apache-2.0) — no
separate SDK clone needed. The CC0 source checkouts (VSCO 2 CE + VCSL) are
needed for the sample bank (`FMTRON_CC0` root override; see `CLEARED_BANKS.md`).

Windows (Git Bash):

```sh
export ZIG=/c/path/to/zig.exe    # or put zig on PATH
export HOME=/c/Users/You         # vibe-check expects $HOME
sh tools/build-vibe.sh           # generates the sample bank if missing, then builds
                                 # -> build/vibe-fmtron.wasm + .zip (Editor page included)
node tools/vibe-check.mjs build/vibe-fmtron.wasm   # must end with PASSED
python tools/emulator.py         # play it in the browser (emulator lives in a vibe-fm-sdk clone, not this repo)
```

(`tools/build-vibe.sh` packs the `.zip` with `python3` when `zip` is absent;
on Windows make sure `python3` resolves to a real Python, not the Store stub.
The emulator copies `build/*.wasm` at startup — restart it after rebuilding.)

## Licence

GPL-3.0-only — see `LICENSE`. The vendored VIBE FM SDK under `sdk/` is
Apache-2.0 (see `sdk/LICENSE` / `sdk/NOTICE`) and remains under its own licence.

Unofficial firmware, without warranty: you use it at your own risk.
