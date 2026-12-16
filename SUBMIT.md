# Submitting VIBE FMTRON to the VIBE Box Challenge

Hub form: https://thefirmwarehub.com/submit/?device=vibe#send
Deadline: **18 December 2026, 23:59 CET** (voting 19â€“26 Dec, winners 27 Dec).

## Form fields

- **Device:** VIBE FM â€” tick **"Enter it in the VIBE Box Challenge"**
- **Name:** VIBE FMTRON
- **One-line description:** A Mellotron-style tape rompler groovebox for VIBE FM â€” a faithful port
  of the FM-1 FMtron/Sloop workflow (layers, sections Aâ€“D, song arrangement + SONG REC, parameter
  locks, micro nudges, fills) with 33 multisampled CC0 tape instruments, 5 tape tracks +
  6 switchable drum kits + audio-in tape track, a Broken Machine (damaged-tape filter, saturation,
  crackle, Chua-chaotic motor wander) and per-track tape character (saturation/wow/flutter/wear).
- **VIBE features used:** 480Ã—320 colour screen (6 pages + tappable tab row) Â· 16 RGB pads
  (drum lanes, step editing, live drum colours) Â· **audio in** (IN 1 as a tape track through the
  Broken Machine) Â· **stage** (960Ã—540: rotating tape reels + a big clickable step grid) Â·
  DAW song position + MIDI clock sync Â· MIDI out (per-track, sample-exact) Â· 7 encoders + FOCUS Â·
  extra memory (all 33 instruments multisampled, 3.9 MB `.wasm`) Â· 147 named parameters + Editor cards Â·
  `vibe_store_*` patterns/slots.
- **Repository:** https://github.com/Tower0fSilence/Vibe-FMtron (GPL-3.0, source of the entered version)
- **Release:** tag `v0.15.15` with `vibe-fmtron.zip` attached (from `build/` after
  `sh tools/build-vibe.sh` â€” the zip contains the `.wasm`, `firmware.json` and `icon.png`).
  A screenshot beside it helps: `assets/seq.png` / `assets/sound.png` are in the repo root listing below.
- **Credits line:** Port of FMtron, based on Felucca / SLOOP by Leo Kuroshita (HÃ¼gelton Instruments),
  GPL-3.0. Built with the VIBE FM SDK. Tape samples are CC0-1.0 (VSCO 2 CE / VCSL + CC0 extras,
  generated locally by `tools/gen_samples.py`, not redistributed as source audio).

## Checklist

- [ ] `node tools/vibe-check.mjs build/vibe-fmtron.wasm` ends with **PASSED**
- [ ] Played in the emulator (`python3 tools/emulator.py`, http://127.0.0.1:8766) and/or the
      VIBE FM plugin (drop `vibe-fmtron.zip` on the window)
- [ ] GitHub Release created from tag `v0.15.15` with `vibe-fmtron.zip` uploaded
- [ ] Submitted on the hub before **18 Dec 2026, 23:59 CET**; entry updates are allowed until close
