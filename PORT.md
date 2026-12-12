# Port plan: FM-1 FMtron (Sloop workflow) → native VIBE FMTRON

Goal (per the FM-1 porting guide): **the engine and the workflow stay, the FM-1 layer goes.**
FMtron on the FM-1 is a Sloop groovebox — 3 tape tracks + Cassette drums with layered
editing (PLAY / SEL / ENV / LFO / ARP / FX / SAVE / GLO), sections A–D, a recorded/played
song arrangement, per-track sound parameters, step locks/nudges/fills. The VIBE port keeps
that workflow (adapted to 480×320, pads, K1–K6, encoders 1–4/A/B/DATA, touch and the stage)
and scales it to what Vibe FM affords: **5 tape tracks + drums + audio-in tape track,
all 24 DecenTron instruments multisampled**.

`main` (the M0–M4 simplified groovebox, v0.3.1) stays as the fallback submission.
This branch (`sloop-port`) rebuilds the workflow faithfully on top of the M1 sample bank.

## FM-1 → VIBE map

| FM-1 FMtron / Sloop | VIBE FMTRON (this branch) |
|---|---|
| HOME/TRACKS screen (track reels, meters) | **PLAY page**: 6 track rows (reel, instrument, level, meter, M/S), transport, sections A–D, song on/off |
| PLAY layer (live layers: mute/solo/fill, sections on the bar) | PLAY page + SEQ page section buttons (armed switch on the next bar) |
| SEL layer / STEP page | **SEQ page (K6)**: step grid (16 steps now, 64 planned), cursor, note/vel editing, pads = steps, touch |
| SOUND parameters (engine page: level/pan/tune/filter…) | **SOUND page (K1)**: instrument (24), tape speed ½/1/2, varispeed, HP/LP filter, (engine sample params) |
| ENV layer (amp env per track) | **ENV page (K2)**: per-track A/D/S/R |
| LFO 1/2 layers | **LFO page (K3)**: per-track rate/depth → pitch (shape planned) |
| ARP layer | **ARP page (K4)**: per-track mode/rate/octaves/gate, live-key arpeggiator |
| FX layer (sends, punch FX, master FX) | **FX page (K5)**: per-track reverb/delay sends, global reverb/delay, Broken Machine (filter/saturation/noise/Chua motor), hiss, aux-in level |
| SAVE layer (sections, projects) | Sections A–D on PLAY/SEQ (F1 = store section), `vibe_store_*` files; project = sections + song |
| GLO layer (global settings) | GLOBAL rows on FX/PLAY (tempo, master, hiss, aux-in, motor mode) |
| Sections A–D (projects 1–4) | 4 sections (`slot_a..d.bin`), switch on the bar, edited in SEQ |
| Song / arrangement (SONG REC + song order) | Song mode: arrangement list (section × bars, loop) played back; recorder planned |
| TEXTURE (tape hiss bed) | FX page hiss level (real loop from the bank) |
| Varispeed (per instrument, ±10 %) | Per-track varispeed (SOUND page) |
| Tape speed (this port's addition) | Per-track ½/1/2 (SOUND page) |
| Broken Machine (this port's addition) | FX page: filter / saturation / noise / Chua motor (KEY/AFTER/FREE) |
| 240×240, 1-bit, 7 knobs, key matrix | 480×320 colour, pads with LEDs, K1–K6 house keys, encoders 1–4/A/B/DATA, F1–F6, touch, FOCUS, stage |
| Flash sectors (storage.c A/B) | `vibe_store_*` named files (no erase cycles, no audio stalls) |
| Editor SysEx (backup objects) | DAW parameters (vibe_params, incl. SDK-11 mixer) + Editor cards; backup page stays FM-1 |

## What stays / goes (FROM-FM1.md)

- **Stays:** the sample engine concepts from `eng_sample.c` (multisample zones, loop
  crossfades — already in the generated bank), Cassette drums processing, the Sloop
  track/parameter/section/song model, FMtron's sound set (24 instruments, hiss, Broken Machine).
- **Goes:** HAL (`fm1_*`), flash driver, OTA/recovery, key matrix, 240×240 drawing,
  ISRs/main loop/timers. Sequencing stays sample-exact in `vibe_on_audio`.
- **New on Vibe:** two audio/control flows with queued notes and double-buffered patterns,
  host sample rate (44.1/48/96 kHz) instead of baked-in rates.

## Phases (each ends build + vibe-check green)

1. **P1 — Sloop model + sound pages** ✅ (branch `sloop-port`): PLAY/TRACKS page
   (track rows, M/S, sections A–D, song toggle), ENV/LFO/ARP/FX layers with
   per-track parameters wired into the audio engine (ADSR, LFO→pitch, per-track
   HP/LP, live ARP over held keys, reverb/delay sends + engines, Broken Machine
   on FX), sections A–D storage + bar switching, song arrangement playback
   (`song.bin`). Dead MIX/GLOBAL/PATTERN page draws from the simplified build
   are still in the file (unreachable) — removed in the P2 cleanup.
   Verified: vibe-check PASSED; wasmtest page/section/tap screenshots.
2. **P2 — 64-step patterns** ✅: per-track lengths 16/32/48/64 (master 64-step
   clock, musical bars every 16 steps), pattern format **v2** (`VFP2`, v1 files
   migrated), SEQ page shows the selected track's 64 steps (4×16) + mini
   overview of all tracks, length edited by tap/F3/F4, arrangement editor
   (tap ARR EDIT: section/bars/add/delete/loop, persisted to `song.bin`),
   dead simplified-build pages removed. Verified: vibe-check PASSED;
   wasmtest screenshots (64-grid, LEN tap, arrangement edit, section switch);
   caught+fixed a parse bug that wiped defaults when no file existed.
3. **P3 — Sloop step features** ✅: parameter locks per step (tune/level/filter,
   format **v3** with v1/v2 migration), micro-timing nudges ±1 step/8 (pending-trigger
   queue with lookahead for early notes, drums included), fill conditions
   (always / fill-bar only / not-in-fill, 4-bar cycle + armed FILL), **SONG REC**
   (REC button/tap records section switches into the arrangement, run-length merged),
   punch-in FX throws (hold REVERB/DELAY/BROKEN buttons on FX, or DATA push for BROKEN).
   Verified: vibe-check PASSED; wasmtest screenshots (lock edit TUNE/MICRO,
   arrangement append `05. B x1` after REC + section switch).
4. **P4 — polish + submission**: stage song/step views, Editor cards order, icon work,
   emulator + plugin play-through, release from this branch, hub submission
   (supersedes the M4 `main` entry if it qualifies better).

Deadline reality: the challenge closes **18 Dec 2026, 23:59 CET**. `main`/v0.3.1 is the
safe fallback; this branch replaces the submission only when it builds, checks and plays
at least as well.
