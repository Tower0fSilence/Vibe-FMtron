#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# VIBE FMTRON sample bank generator. Adapted from FMtron's tools/gen_fmtron_samples.py
# (FMtron is based on Felucca / SLOOP by Leo Kuroshita, GPL-3.0; wav/ADPCM helpers in sampleio.py).
"""Build the VIBE FMTRON sample bank: 33 multisampled CC0 instruments + CC0 drums + tape hiss.

Unlike the FM-1 build (one A3 sample per instrument), Vibe FM has the memory for all 33 instruments
with several recorded roots each: up to 7 roots evenly spaced across each source's recorded range
(the nearest root then plays within a few semitones, looped with 30 ms aligned predecessor morphs
at both splices, as in FMtron's packer). Output: vibe-fmtron/samples_data.h (gitignored build output):

    VB_BLOB[]    IMA ADPCM payload (4 bit, low nibble first)
    VB_ZONES[]   vb_zone_t {off, n, ls, le, sr, root, looped, pred@ls, idx@ls}
    VB_INSTS[]   vb_inst_t {name, z0, nz}   (33 instruments, then the 6 drum kits, then tape hiss)
    VB_NINST, VB_DRUM_INST (index of the drum pseudo-instrument), VB_HISS_INST

Sources (override the root with FMTRON_CC0; every source is CC0-1.0, see ../CLEARED_BANKS.md):
    VSCO-2-CE/<...>/<articulation>/   sustain samples, note in the file name
    VCSL/<...>/<articulation>/        sustain samples, note in the file name
    stecman-375984-tape-hiss.wav      CC0 cassette hiss (Freesound 375984), texture loop
"""
import math
import os
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sampleio as sio  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "vibe-fmtron" / "samples_data.h"

CC0 = Path(os.environ.get("FMTRON_CC0", r"C:\Users\User\cc0-sources"))
VS = "VSCO-2-CE"
VC = "VCSL"
TAPE_HISS_WAV = Path(os.environ.get("FMTRON_TAPE", str(CC0 / "stecman-375984-tape-hiss.wav")))

_VEL_PREF = ("_vl2_", "_v2_", "_mf", "_vl3_", "_v3_", "_vl1_", "_v1_", "_f1", "_v4_", "_vl4_")


def _vel_rank(name):
    n = name.lower()
    for i, tok in enumerate(_VEL_PREF):
        if tok in n:
            return i
    return 99


def _note_any(stem):
    """Note number from a file name, uppercase (sampleio) or lowercase (Karoryfer-style names)."""
    n = sio.note_from_name(stem, -1)
    if n >= 0:
        return n
    m = re.search(r"(?<![A-Za-z])([a-g])([#b]?)(-?\d)(?!\d)", stem)
    if not m:
        return -1
    pc = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}[m.group(1)]
    pc += 1 if m.group(2) == "#" else -1 if m.group(2) == "b" else 0
    return max(0, min(127, (int(m.group(3)) + 1) * 12 + pc))


# (source folder under CC0, display name, file-name exclude) - a 33-instrument subset of FMtron's editor catalog
CATALOG = [
    (f"{VS}/Woodwinds/Flute/susvib", "FLUTE", ""),
    (f"{VS}/Woodwinds/Oboe/Sus", "OBOE", ""),
    (f"{VS}/Woodwinds/Clarinet/susLong", "CLARINET", ""),
    (f"{VS}/Woodwinds/Bassoon/sus", "BASSOON", ""),
    (f"{VS}/Strings/Violin Section/susVib", "VIOLINS", ""),
    (f"{VS}/Strings/Viola Section/susvib", "VIOLAS", ""),
    (f"{VS}/Strings/Cello Section/susvib", "CELLOS", ""),
    (f"{VS}/Strings/Solo Violin/Arco Vib", "SOLO VLN", ""),
    (f"{VS}/Strings/Solo Contrabass/SusVib", "BASS", ""),
    (f"{VS}/Brass/F Horn/sus", "HORN", ""),
    (f"{VS}/Brass/Trumpet/sus", "TRUMPET", ""),
    (f"{VS}/Brass/Tenor Trombone/sus", "TROMBONE", ""),
    (f"{VS}/Brass/Tuba/sus", "TUBA", ""),
    (f"{VS}/Strings/Harp", "HARP", ""),
    (f"{VS}/Percussion/Glock", "GLOCK", ""),
    (f"{VS}/Percussion/Marimba", "MARIMBA", ""),
    (f"{VC}/Aerophones/Reed Aerophones/Tenor Saxophone/Vibrato", "TENOR SAX", ""),
    (f"{VC}/Aerophones/Edge-blown Aerophones/Baroque Alto Recorder/Sustain", "RECORDER", ""),
    (f"{VC}/Aerophones/Edge-blown Aerophones/Pipe Organ/Loud", "ORGAN", ""),
    (f"{VC}/Chordophones/Zithers/Upright Piano, Yamaha", "PIANO", "_Rel_"),
    (f"{VC}/Chordophones/Zithers/Psaltery, Bowed and Plucked/LongBow", "PSALTERY", ""),
    (f"{VC}/Idiophones/Friction Idiophones/Wine Glasses/Sustains/Slow", "GLASSES", ""),
    (f"{VC}/Idiophones/Plucked Idiophones/Kalimba, Kenya", "KALIMBA", ""),
    # extra/ single-recording CC0 sources (see ../CLEARED_BANKS.md); 5-tuples: (rel, name, excl, include, max_roots)
    ("extra/vibraphone-bowed", "VIBES", "", "", 5),
    ("extra/harmonium", "HARMONIUM", "", "", 1),
    ("extra/duduk", "DUDUK", "", "", 1),
    ("extra/choir", "CHOIR", "", "", 1),
    ("extra/bear-sax/Bear_Sax/Samples", "BARI SAX", "", "looped", 5),
    ("extra/erhu/Samples/sus", "ERHU", "", "", 5),
    ("extra/hang-full", "HANG", "", "", 5),
    ("extra/tanpura", "TANPURA", "", "", 1),
    ("extra/conch", "CONCH", "", "", 1),
    ("extra/dist-guitar", "DIST GTR", "", "", 4),
]

MELLO_RATE = 16000
MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S = 0.50, 2.00, 0.03, 2.80
MELLO_PEAK, MELLO_RMS = 30000, 0.085
DRUM_RATE, DRUM_MAX_S = 8000, 0.70
TAPE_RATE = 12000

DRUM_LANES = [  # (lane, GM note, file under CC0, name, peak dBFS) – the FM-1 kit order, CC0 sources (VSCO 2 CE / VCSL). The TAPE kit.
    (0, 36, f"{VC}/Membranophones/Struck Membranophones/Bass Drum 1/BDrumNew_hit_v3_rr1_Sum.wav", "KICK", -1.0),
    (1, 35, f"{VC}/Membranophones/Struck Membranophones/Bass Drum 2/bassdrum_hit_mf1.wav", "KICK 2", -1.0),
    (2, 38, f"{VS}/Percussion/Snare2-HitSN_v3_rr1_Sum.wav", "SNARE", -1.0),
    (3, 39, f"{VS}/Percussion/Snare2-taps_v2_rr1_Sum.wav", "FLAM", -2.0),
    (4, 42, f"{VC}/Idiophones/Struck Idiophones/Hi-Hat Cymbal/HiHat_Close_rr1_Mid.wav", "HAT", -9.0),
    (5, 46, f"{VC}/Idiophones/Struck Idiophones/Hi-Hat Cymbal/HiHat_HitO_rr1_Mid.wav", "OPEN HAT", -9.0),
    (6, 44, f"{VS}/Percussion/Snare2-rollSN_v3_rr1_Sum.wav", "SNR LONG", -3.0),
    (7, 37, f"{VS}/Percussion/Claves1_Hit_v2_rr1_Sum.wav", "RIM", -4.0),
    (8, 40, f"{VS}/Percussion/Snare2-taps_v1_rr1_Sum.wav", "SNR SHT", -3.0),
    (9, 43, f"{VC}/Membranophones/Struck Membranophones/Tom 1/Stick/TomH_HitS_v3_rr1_Mid.wav", "TOM 1", -4.0),
    (10, 48, f"{VC}/Membranophones/Struck Membranophones/Tom 2/Stick/TomL_HitS_v3_rr1_Mid.wav", "TOM 2", -4.0),
    (11, 49, f"{VS}/Percussion/cymbal-crash1_mf_rr1.wav", "CRASH", -7.0),
    (12, 51, f"{VS}/Percussion/susCymb1-hit_f_rr1.wav", "RIDE", -9.0),
    (13, 70, f"{VS}/Percussion/susCymb1-hit-bell_mf.wav", "RIDE EDGE", -9.0),
    (14, 63, f"{VS}/Percussion/cymbal-crashshort_v1.wav", "SPLASH", -7.0),
    (15, 56, f"{VS}/Percussion/cymbal-crash1_ff_rr1.wav", "CRASH 2", -7.0),
]

# The other rhythm sections (same lanes/GM order; the drum_kit parameter picks one at runtime).
KIT_ETHNIC = [  # world hand percussion
    (0, 36, f"{VC}/Membranophones/Struck Membranophones/Frame Drum/HDrumL_Hit_v3_rr1_Sum.wav", "KICK", -1.0),
    (1, 35, f"{VC}/Membranophones/Struck Membranophones/Darbuka/Darbuka_5_hit_vl2_rr1.wav", "KICK 2", -2.0),
    (2, 38, f"{VC}/Membranophones/Struck Membranophones/Darbuka/Darbuka_1_hit_vl2_rr1.wav", "SNARE", -1.0),
    (3, 39, f"{VC}/Membranophones/Struck Membranophones/Conga/Conga_HitN_v2_rr1_Sum.wav", "FLAM", -2.0),
    (4, 42, f"{VS}/Percussion/Guiro-Hit_v1_rr1_Sum.wav", "HAT", -9.0),
    (5, 46, f"{VS}/Percussion/Guiro-Slow_v1_Sum.wav", "OPEN HAT", -9.0),
    (6, 44, f"{VC}/Membranophones/Struck Membranophones/Frame Drum/HDrumL_Hand_rr1_Sum.wav", "SNR LONG", -3.0),
    (7, 37, f"{VS}/Percussion/Claves1_Hit_v2_rr1_Sum.wav", "RIM", -4.0),
    (8, 40, f"{VC}/Idiophones/Struck Idiophones/Woodblock/wood_click3_vl2.wav", "SNR SHT", -4.0),
    (9, 43, f"{VC}/Membranophones/Struck Membranophones/Bongos/BongoH_Hit1_v2_rr1_Mid.wav", "TOM 1", -4.0),
    (10, 48, f"{VC}/Membranophones/Struck Membranophones/Bongos/BongoL_Hit1_v2_rr1_Mid.wav", "TOM 2", -4.0),
    (11, 49, f"{VC}/Idiophones/Struck Idiophones/Clash Cymbals 1/cymbal_crash1_mf1.wav", "CRASH", -7.0),
    (12, 51, f"{VS}/Percussion/susCymb1-bow-1.wav", "RIDE", -9.0),
    (13, 70, f"{VS}/Percussion/susCymb1-hit-bell_mf.wav", "RIDE EDGE", -9.0),
    (14, 63, f"{VC}/Idiophones/Struck Idiophones/Tambourine 1/Tamb1_Hit_v2_rr1_Mid.wav", "SPLASH", -7.0),
    (15, 56, f"{VS}/Percussion/gongHit_mf.wav", "CRASH 2", -7.0),
]
KIT_FOUND = [  # found / metal
    (0, 36, f"{VS}/Percussion/BrakeDrum1_Hammer_v2_Sum.wav", "KICK", -1.0),
    (1, 35, f"{VS}/Percussion/LogDrumLo_MedM_v2_rr1_Sum.wav", "KICK 2", -2.0),
    (2, 38, f"{VS}/Percussion/Anvil_Hit1_v2_Sum.wav", "SNARE", -1.0),
    (3, 39, f"{VS}/Percussion/BrakeDrum1_Hammer_v3_Sum.wav", "FLAM", -2.0),
    (4, 42, f"{VS}/Percussion/Ratchet1-Fast_v1_rr1_Sum.wav", "HAT", -9.0),
    (5, 46, f"{VS}/Percussion/Ratchet1-Crank_v1_rr1_Sum.wav", "OPEN HAT", -9.0),
    (6, 44, f"{VS}/Percussion/Sleighbells_Hit_v1_rr1_Mid.wav", "SNR LONG", -3.0),
    (7, 37, f"{VS}/Percussion/Claves1_Hit_v3_rr1_Sum.wav", "RIM", -4.0),
    (8, 40, f"{VS}/Percussion/Cowbell1_Hit_v2_rr1_Sum.wav", "SNR SHT", -4.0),
    (9, 43, f"{VS}/Percussion/LogDrumHi_MedM_v2_rr1_Sum.wav", "TOM 1", -4.0),
    (10, 48, f"{VS}/Percussion/LogDrumLo_MedM_v3_rr1_Sum.wav", "TOM 2", -4.0),
    (11, 49, f"{VC}/Idiophones/Struck Idiophones/Clash Cymbals 1/cymbal_crash1_ff2.wav", "CRASH", -7.0),
    (12, 51, f"{VS}/Percussion/BellTree_Stroke1_v1_Sum.wav", "RIDE", -9.0),
    (13, 70, f"{VS}/Percussion/Triangle6-HitFM_v2_rr1_Sum.wav", "RIDE EDGE", -9.0),
    (14, 63, f"{VS}/Percussion/Sleighbells_Hit_v1_rr2_Mid.wav", "SPLASH", -7.0),
    (15, 56, f"{VS}/Percussion/gongscrape_mf.wav", "CRASH 2", -7.0),
]
KIT_ORCHESTRAL = [  # concert percussion: timpani / bass drum / snare / triangles / suspended cymbal / gong
    (0, 36, f"{VS}/Percussion/BDrumNewhit_v3_rr1_Sum.wav", "KICK", -1.0),
    (1, 35, f"{VS}/Percussion/bassdrum_rub2_v1.wav", "KICK 2", -3.0),
    (2, 38, f"{VC}/Membranophones/Struck Membranophones/Snare Drum, Modern 1/Snare2_HitNS_v2_rr1_Mid.wav", "SNARE", -1.0),
    (3, 39, f"{VS}/Percussion/Snare2-taps_v2_rr1_Sum.wav", "FLAM", -2.0),
    (4, 42, f"{VS}/Percussion/Triangle3-HitM_v2_rr1_Sum.wav", "HAT", -9.0),
    (5, 46, f"{VS}/Percussion/susCymb1-cresc-Median_v1.wav", "OPEN HAT", -9.0),
    (6, 44, f"{VS}/Percussion/Snare2-rollSN_v3_rr1_Sum.wav", "SNR LONG", -3.0),
    (7, 37, f"{VS}/Percussion/Claves1_Hit_v3_rr1_Sum.wav", "RIM", -4.0),
    (8, 40, f"{VS}/Percussion/Snare2-taps_v1_rr1_Sum.wav", "SNR SHT", -3.0),
    (9, 43, f"{VC}/Membranophones/Struck Membranophones/Timpani 1/Hit/Timpani1_Hit_v2_rr1_Sum.wav", "TOM 1", -4.0),
    (10, 48, f"{VC}/Membranophones/Struck Membranophones/Timpani 2/Hit/Timpani1A_hit_v2_rr1_main.wav", "TOM 2", -4.0),
    (11, 49, f"{VS}/Percussion/cymbal-crash1_mf_rr1.wav", "CRASH", -7.0),
    (12, 51, f"{VS}/Percussion/susCymb1-bow-2.wav", "RIDE", -9.0),
    (13, 70, f"{VS}/Percussion/susCymb1-hitstick_f_rr1.wav", "RIDE EDGE", -9.0),
    (14, 63, f"{VS}/Percussion/Triangle6-Hit_v2_rr1_Sum.wav", "SPLASH", -7.0),
    (15, 56, f"{VS}/Percussion/gongHit_fff.wav", "CRASH 2", -7.0),
]

KIT_GHANA = [  # Karoryfer Gogodze Phu Vol I: Ghanaian bobobo drums (bass / tenor / treble skins)
    (0, 36, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_bass_vl3_rr1.wav", "KICK", -1.0),
    (1, 35, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_bass_vl2_rr1.wav", "KICK 2", -2.0),
    (2, 38, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_tenor_s_vl3_rr1.wav", "SNARE", -1.0),
    (3, 39, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_tenor_s_vl2_rr1.wav", "FLAM", -2.0),
    (4, 42, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_treble_s_vl2_rr1.wav", "HAT", -9.0),
    (5, 46, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_tenor_l_vl2_rr1.wav", "OPEN HAT", -9.0),
    (6, 44, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_tenor_l_vl3_rr1.wav", "SNR LONG", -3.0),
    (7, 37, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_treble_s_vl1_rr1.wav", "RIM", -4.0),
    (8, 40, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_treble_s_vl3_rr1.wav", "SNR SHT", -3.0),
    (9, 43, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_tenor_l_vl3_rr2.wav", "TOM 1", -4.0),
    (10, 48, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_bass_vl3_rr2.wav", "TOM 2", -4.0),
    (11, 49, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_treble_l_vl3_rr1.wav", "CRASH", -7.0),
    (12, 51, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_treble_l_vl2_rr1.wav", "RIDE", -9.0),
    (13, 70, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_treble_s_vl3_rr2.wav", "RIDE EDGE", -9.0),
    (14, 63, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_treble_s_vl1_rr2.wav", "SPLASH", -7.0),
    (15, 56, "extra/gogodze1/Gogodze_Phu_vol_I/Samples/bobobo/bobobo_bass_vl2_rr2.wav", "CRASH 2", -7.0),
]

KIT_RUSTY = [  # Karoryfer Big Rusty Drums (1980s Polish kit): the 16 lane picks, decoded to extra/rusty-lanes/
    (0, 36, "extra/rusty-lanes/lane00.wav", "KICK", -1.0),
    (1, 35, "extra/rusty-lanes/lane01.wav", "KICK 2", -1.0),
    (2, 38, "extra/rusty-lanes/lane02.wav", "SNARE", -1.0),
    (3, 39, "extra/rusty-lanes/lane03.wav", "FLAM", -2.0),
    (4, 42, "extra/rusty-lanes/lane04.wav", "HAT", -9.0),
    (5, 46, "extra/rusty-lanes/lane05.wav", "OPEN HAT", -9.0),
    (6, 44, "extra/rusty-lanes/lane06.wav", "SNR LONG", -3.0),
    (7, 37, "extra/rusty-lanes/lane07.wav", "RIM", -4.0),
    (8, 40, "extra/rusty-lanes/lane08.wav", "SNR SHT", -3.0),
    (9, 43, "extra/rusty-lanes/lane09.wav", "TOM 1", -4.0),
    (10, 48, "extra/rusty-lanes/lane10.wav", "TOM 2", -4.0),
    (11, 49, "extra/rusty-lanes/lane11.wav", "CRASH", -7.0),
    (12, 51, "extra/rusty-lanes/lane12.wav", "RIDE", -9.0),
    (13, 70, "extra/rusty-lanes/lane13.wav", "RIDE EDGE", -9.0),
    (14, 63, "extra/rusty-lanes/lane14.wav", "SPLASH", -7.0),
    (15, 56, "extra/rusty-lanes/lane15.wav", "CRASH 2", -7.0),
]
KIT_SWIRLY = [  # Karoryfer Swirly Drums (CC0): the brushed soft-jazz kit -- the 16 lane picks in extra/swirly-lanes/
    (0, 36, "extra/swirly-lanes/lane00_kick.wav", "KICK", -1.0),
    (1, 35, "extra/swirly-lanes/lane01_kick2.wav", "KICK 2", -1.0),
    (2, 38, "extra/swirly-lanes/lane02_snare.wav", "SNARE", -1.0),
    (3, 39, "extra/swirly-lanes/lane03_flam.wav", "FLAM", -2.0),
    (4, 42, "extra/swirly-lanes/lane04_hat.wav", "HAT", -9.0),
    (5, 46, "extra/swirly-lanes/lane05_openhat.wav", "OPEN HAT", -9.0),
    (6, 44, "extra/swirly-lanes/lane06_snrlg.wav", "SNR LONG", -3.0),
    (7, 37, "extra/swirly-lanes/lane07_rim.wav", "RIM", -4.0),
    (8, 40, "extra/swirly-lanes/lane08_snrsh.wav", "SNR SHT", -3.0),
    (9, 43, "extra/swirly-lanes/lane09_tom1.wav", "TOM 1", -4.0),
    (10, 48, "extra/swirly-lanes/lane10_tom2.wav", "TOM 2", -4.0),
    (11, 49, "extra/swirly-lanes/lane11_crash.wav", "CRASH", -7.0),
    (12, 51, "extra/swirly-lanes/lane12_ride.wav", "RIDE", -9.0),
    (13, 70, "extra/swirly-lanes/lane13_rdedge.wav", "RIDE EDGE", -9.0),
    (14, 63, "extra/swirly-lanes/lane14_splash.wav", "SPLASH", -7.0),
    (15, 56, "extra/swirly-lanes/lane15_crash2.wav", "CRASH 2", -7.0),
]
KIT_RUSTYBRUSH = [  # Karoryfer Big Rusty brush articulations -- the 16 lane picks, decoded to extra/rustybrush-lanes/
    (0, 36, "extra/rustybrush-lanes/lane00_kick.wav", "KICK", -1.0),
    (1, 35, "extra/rustybrush-lanes/lane01_kick2.wav", "KICK 2", -1.0),
    (2, 38, "extra/rustybrush-lanes/lane02_snare.wav", "SNARE", -1.0),
    (3, 39, "extra/rustybrush-lanes/lane03_flam.wav", "FLAM", -2.0),
    (4, 42, "extra/rustybrush-lanes/lane04_hat.wav", "HAT", -9.0),
    (5, 46, "extra/rustybrush-lanes/lane05_openhat.wav", "OPEN HAT", -9.0),
    (6, 44, "extra/rustybrush-lanes/lane06_snrlg.wav", "SNR LONG", -3.0),
    (7, 37, "extra/rustybrush-lanes/lane07_rim.wav", "RIM", -4.0),
    (8, 40, "extra/rustybrush-lanes/lane08_snrsh.wav", "SNR SHT", -3.0),
    (9, 43, "extra/rustybrush-lanes/lane09_tom1.wav", "TOM 1", -4.0),
    (10, 48, "extra/rustybrush-lanes/lane10_tom2.wav", "TOM 2", -4.0),
    (11, 49, "extra/rustybrush-lanes/lane11_crash.wav", "CRASH", -7.0),
    (12, 51, "extra/rustybrush-lanes/lane12_ride.wav", "RIDE", -9.0),
    (13, 70, "extra/rustybrush-lanes/lane13_rdedge.wav", "RIDE EDGE", -9.0),
    (14, 63, "extra/rustybrush-lanes/lane14_splash.wav", "SPLASH", -7.0),
    (15, 56, "extra/rustybrush-lanes/lane15_crash2.wav", "CRASH 2", -7.0),
]
KITS = [("DRUMS", DRUM_LANES), ("ETHNIC", KIT_ETHNIC), ("ORCHESTRAL", KIT_ORCHESTRAL), ("FOUND", KIT_FOUND),
        ("GHANA", KIT_GHANA), ("RUSTY", KIT_RUSTY), ("SWIRLY", KIT_SWIRLY), ("RUSTY BRUSH", KIT_RUSTYBRUSH)]


def trim(x, sr, rel=0.02, pre_s=0.006, tail_s=0.04):
    if not x:
        return x
    pk = sio.peak(x)
    thr = rel * pk
    start = next((i for i, v in enumerate(x) if abs(v) > thr), 0)
    start = max(0, start - int(pre_s * sr))
    end = len(x)
    while end > start and abs(x[end - 1]) <= thr:
        end -= 1
    end = min(len(x), end + int(tail_s * sr))
    return x[start:end]


def rms(x):
    return math.sqrt(sum(v * v for v in x) / len(x)) if x else 0.0


def normalize_rms(x, target, ceiling=0.95):
    if not x:
        return x
    r = rms(x)
    if r <= 1e-12:
        return x
    g = target / r
    pk = sio.peak(x) * g
    if pk > ceiling:
        g *= ceiling / pk
    return [v * g for v in x]


def to_i16(x, peak=MELLO_PEAK):
    return [max(-32768, min(32767, int(round(v * peak)))) for v in x]


def to_i16_peak(x, db):
    pk = sio.peak(x)
    if pk <= 1e-12:
        return [0] * len(x)
    g = (10 ** (db / 20.0)) * 32767.0 / pk
    return [max(-32768, min(32767, int(round(v * g)))) for v in x]


def _mean_sq(x):
    return sum(v * v for v in x) / len(x) if x else 0.0


def _detect_period(x, sr, start=0):
    a = max(0, int(start))
    W = x[a:a + int(0.12 * sr)]
    if len(W) < int(0.04 * sr):
        W = x[max(0, len(x) - int(0.12 * sr)):]
    if len(W) < 160:
        return 0, 0.0
    lo = max(16, int(sr / 800)); hi = min(int(sr / 50), len(W) // 2)
    best_p, best_c = 0, -1.0
    for p in range(lo, hi + 1):
        A = W[:len(W) - p]; B = W[p:]; n = len(A)
        ma = sum(A) / n; mb = sum(B) / n
        num = da = db = 0.0
        for i in range(n):
            va = A[i] - ma; vb = B[i] - mb
            num += va * vb; da += va * va; db += vb * vb
        c = num / math.sqrt(da * db) if da > 1e-12 and db > 1e-12 else 0.0
        if c > best_c: best_c, best_p = c, p
    return (best_p, best_c) if best_c > 0.6 and best_p > 0 else (0, 0.0)

def _smooth_rms(x, sr, win_s=0.04):
    win = max(32, int(win_s * sr)); hop = max(8, win // 4)
    out = []
    for i in range(0, len(x), hop):
        seg = x[i:i + win]
        out.append(math.sqrt(sum(v * v for v in seg) / max(1, len(seg))))
    return out, hop

def pack_mellotron(x, sr, name=None):
    """Attack + loop -> (int16 samples, (ls, le) or None).
    Per-instrument loop start, 8s Mellotron-style playback handled in firmware.
    Builds a 2s loop by mixing a normal phase-aligned loop with an x4-oversampled
    pitch-preserving stretched (4s) layer, seams offset so they do not align.
    Wide crossfades; diagnostics-friendly (no step at wrap/junction)."""
    if not x:
        raise ValueError("pack_mellotron: empty clip")
    src = list(x)
    total_target = int(MELLO_ATTACK_S * sr) + int(MELLO_LOOP_S * sr)

    def _srms(v):
        return math.sqrt(sum(t * t for t in v) / max(1, len(v)))

    def _smooth(v, win):
        win = max(8, int(win))
        if len(v) <= win: return list(v)
        out=[]; s=sum(v[:win]); out.extend([s/win]* (win//2))
        for i in range(win, len(v)):
            s += v[i]-v[i-win]; out.append(s/win)
        out.extend([out[-1]]*(len(v)-len(out)))
        return out[:len(v)]

    # --- per-instrument attack/loop start ---
    if len(src) < total_target + 1:
        attack = min(int(MELLO_ATTACK_S * sr), max(int(0.05 * sr), len(src) // 3))
        loop_len = min(int(MELLO_LOOP_S * sr), max(int(0.2 * sr), len(src) - attack - 1))
    else:
        env, hop = _smooth_rms(src, sr, 0.03)
        sustain = _srms(src[int(0.4*sr):int(1.2*sr)]) if len(src) > int(1.2*sr) else _srms(src[len(src)//3:])
        attack = int(MELLO_ATTACK_S * sr)
        for i, e in enumerate(env):
            t = i * hop
            if t < int(0.12 * sr): continue
            if t > int(1.0 * sr): break
            if sustain > 1e-9 and e > 0.5 * sustain:
                attack = t
                break
        _LS_MIN = {
            'HARP':0.80,'PIANO':0.80,'GRAND PIANO':0.90,'HONKY-TONK':0.70,
            'TENOR SAX':0.75,'ALTO SAX':0.75,'SOPRANO SAX':0.75,'BARITONE SAX':0.75,
            'CLARINET':0.70,'OBOE':0.70,'BASSOON':0.70,'FLUTE':0.60,'OBOE FLUTE':0.60,
            'VIOLINS':0.70,'VIOLAS':0.70,'CELLOS':0.70,'STRING ENSEMBLE':0.70,'PIZZ SOLO':0.60,
            'TRUMPET':0.70,'TROMBONE':0.70,'FRENCH HORN':0.70,'TUBA':0.70,'BRASS SECTION':0.70,
            'GUITAR':0.70,'STEEL GUITAR':0.70,'NYLON GUITAR':0.70,'BASS':0.60,
            'VIBES':0.50,'GLOCK':0.25,'MARIMBA':0.50,'XYLOPHONE':0.45,'CELESTA':0.45,
            'MUSIC BOX':0.50,'KALIMBA':0.60,'STEEL DRUM':0.50,'HARP LUTE':0.70,'KOTO':0.60,'SITAR':0.70,
            'ORGAN':0.40,'PIPE ORGAN':0.40,'ACCORDION':0.50,'CONCERTINA':0.50,'HARMONICA':0.50,
            'BANDONEON':0.50,'OUD':0.60,'SHAMISEN':0.50,
            'CHOIR':0.60,'GIRLS CHOIR':0.60,'WIND CHOIR':0.60,
            'SAW':0.50,'SINE':0.20,'SQUARE':0.20,'GLASS':0.50,'BELL':0.50,'GONG':0.40,'ECHO':0.50,
        }
        _min_ls_s = 0.35
        if name:
            nm = str(name).upper()
            for k,v in _LS_MIN.items():
                if k == nm or k in nm or nm in k:
                    _min_ls_s = max(_min_ls_s, v)
        _min_ls = int(_min_ls_s * sr)
        attack = max(_min_ls, min(int(0.90 * sr), attack))
        p0, _pc0 = _detect_period(src, sr, start=max(0, attack - int(0.05*sr)))
        if p0 > 0:
            attack = max(_min_ls, int(round(attack / p0)) * p0)
        loop_len = (int(MELLO_ATTACK_S * sr) + int(MELLO_LOOP_S * sr)) - attack
        loop_len = max(int(1.0 * sr), loop_len)
    xf = max(8, int(MELLO_XFADE_S * sr))
    need = min(loop_len, len(src))

    # --- helpers ---
    def _period(sig, start):
        p, _ = _detect_period(sig, sr, start=max(0, start))
        return p

    def _crossfade_into_end(body, N):
        # blend end into start region; keep start intact. N small.
        N = max(8, min(N, len(body)//8))
        for i in range(N):
            t = (i + 1) / N
            a = math.cos(t * math.pi * 0.5)
            b = math.sin(t * math.pi * 0.5)
            body[len(body)-N+i] = body[len(body)-N+i] * a + body[i] * b
        # micro-fix last sample to exact start to avoid 1-sample pop
        m = min(16, len(body)//16)
        for i in range(m):
            t = (i+1)/m
            j = len(body)-m+i
            body[j] = body[j]*(1-t) + body[0]*t
        return body

    def _rotate_best(body, p):
        Nsrch = min(int(0.05*sr), max(80, len(body)//10))
        end_seg = body[-Nsrch:]
        ref = _srms(end_seg) + 1e-9
        best_k, best_d = 0, 1e18
        stepk = max(1, (p//4) if p and p>0 else 16)
        for k in range(0, min(len(body)-Nsrch, int(0.5*sr)), stepk):
            ss = body[k:k+Nsrch]
            if len(ss) < Nsrch: break
            d = _srms([end_seg[i]-ss[i] for i in range(Nsrch)]) / ref
            d += 0.3 * abs(end_seg[-1]-ss[0]) / ref
            if d < best_d: best_d, best_k = d, k
        if best_k > 0:
            body = body[best_k:] + body[:best_k]
        return body

    def _flatten(body, ref_level):
        if not body: return body
        tgt = max(ref_level, _srms(body[:max(1,int(0.2*sr))]), _srms(body)*0.9, 1e-6)
        hopf = max(8, int(0.01*sr)); winf = max(32, int(0.05*sr))
        gains=[]
        for s0 in range(0, len(body), hopf):
            seg = body[s0:s0+winf]; r=_srms(seg)
            gains.append(max(0.5, min(6.0, tgt/r)) if r>1e-12 else 1.0)
        for _ in range(8):
            gains = [sum(gains[max(0,i-4):i+5])/len(gains[max(0,i-4):i+5]) for i in range(len(gains))]
        out=[]
        for i,v in enumerate(body):
            gi=i/hopf; i0=int(gi); fr=gi-i0
            g=gains[i0]*(1-fr)+gains[min(i0+1,len(gains)-1)]*fr
            out.append(v*g)
        return out

    def _normalize(body, target_rms):
        r=_srms(body)
        if r>1e-9:
            g=target_rms/r
            body=[v*g for v in body]
        return body

    # --- normal loop body (continuous from attack) ---
    o = min(attack, max(0, len(src)-need))
    normal = list(src[o:o+loop_len])
    if len(normal) < loop_len:
        normal = normal + [normal[-1] if normal else 0.0] * (loop_len - len(normal))
    p = _period(normal, min(len(normal)//3, int(0.3*sr)))
    normal = _rotate_best(normal, p)
    ref_level = _srms(src[int(0.15*sr):min(len(src), int(0.5*sr))]) if len(src) > int(0.2*sr) else _srms(src)
    normal = _flatten(normal, ref_level)

    # --- stretched x4-oversampled, 4s pitch-preserving, then take offset window ---
    # build 4s worth by OLA time-stretch (2x) of a 2s source region
    base = list(src[o:o+loop_len])
    if len(base) < loop_len: base = base + [base[-1] if base else 0.0]*(loop_len-len(base))
    # oversample x4 for processing
    def _upsample4(v):
        out=[0.0]*(len(v)*4)
        for i in range(len(v)):
            v0=v[i]; v1=v[i+1] if i+1<len(v) else v[i]
            for k in range(4):
                t=k/4.0
                out[i*4+k]=v0*(1-t)+v1*t
        return out
    def _downsample4(v):
        return [v[i] for i in range(0,len(v),4)]
    up = _upsample4(base)
    sr4 = sr*4
    # OLA stretch 2x (make ~4s)
    grain = int(0.08*sr4)
    hop_in = grain//4
    hop_out = grain//2  # 2x stretch
    out_len = len(up)*2 + grain*2
    stretched_up = [0.0]*out_len
    win = [0.5 - 0.5*math.cos(2*math.pi*i/max(1,grain-1)) for i in range(grain)]
    pos_in = 0; pos_out = 0
    while pos_in + grain < len(up) and pos_out + grain < len(stretched_up):
        for i in range(grain):
            stretched_up[pos_out+i] += up[pos_in+i]*win[i]
        pos_in += hop_in
        pos_out += hop_out
    # normalize overlap gain
    # approximate: divide by window sum factor
    norm = [0.0]*len(stretched_up)
    pos_out=0; pos_in=0
    while pos_in + grain < len(up) and pos_out + grain < len(norm):
        for i in range(grain): norm[pos_out+i]+=win[i]
        pos_in += hop_in; pos_out += hop_out
    for i in range(len(stretched_up)):
        if norm[i]>1e-6: stretched_up[i]/=norm[i]
    stretched = _downsample4(stretched_up)
    # take 4s worth then make a 2s loop window offset so seam doesn't align
    if len(stretched) < loop_len*2:
        stretched = stretched + [stretched[-1] if stretched else 0.0]*(loop_len*2-len(stretched))
    # build stretched loop as 2s then rotate seam to middle (so it doesn't align with normal boundary seam)
    stA = stretched[:loop_len]
    if len(stA) < loop_len: stA = stA + [stA[-1] if stA else 0.0]*(loop_len-len(stA))
    stA = _rotate_best(stA, p)
    # rotate by half loop so seam is in middle, not at boundary
    half = loop_len//2
    stretched_mix = stA[half:] + stA[:half]
    # wide crossfade at the middle seam point
    Nmid = min(int(0.12*sr), loop_len//4)
    for i in range(Nmid):
        t=(i+1)/Nmid
        a=math.cos(t*math.pi*0.5); b=math.sin(t*math.pi*0.5)
        idxm = (half - Nmid//2 + i) % loop_len
        srcm = (idxm + half) % loop_len
        stretched_mix[idxm] = stretched_mix[idxm]*a + stretched_mix[srcm]*b
    # also smooth edges so no seam at boundary
    stretched_mix = _flatten(stretched_mix, ref_level)

    # --- mix normal + stretched (seams don't align) ---
    # normal seam at boundary; stretched_mix has been blended so its seam is not at boundary
    n_r=_srms(normal); s_r=_srms(stretched_mix)
    if n_r<1e-9: n_r=1.0
    if s_r<1e-9: s_r=1.0
    mix=[]
    for i in range(loop_len):
        mix.append(0.6*normal[i] + 0.4*stretched_mix[i]*(n_r/s_r))
    mix = _normalize(mix, max(n_r, 1e-6))

    # --- wide crossfade at wrap (boundary) with phase alignment ---
    p2 = _period(mix, min(len(mix)//3, int(0.3*sr)))
    mix = _rotate_best(mix, p2)
    # wide crossover but land exactly on start
    N = min(int(0.08*sr), max(int(0.02*sr), (p2*2 if p2>0 else int(0.03*sr))), loop_len//6)
    for i in range(N):
        t=(i+1)/N
        a=math.cos(t*math.pi*0.5); b=math.sin(t*math.pi*0.5)
        mix[loop_len-N+i] = mix[loop_len-N+i]*a + mix[i]*b
    # micro exact landing
    mfix=min(32, loop_len//64)
    for i in range(mfix):
        t=(i+1)/mfix
        j=loop_len-mfix+i
        mix[j]=mix[j]*(1-t)+mix[0]*t

    # --- assemble attack + loop ---
    atk = list(src[:attack])
    if len(atk) < attack: atk = atk + [0.0]*(attack-len(atk))
    # junction: wide crossfade attack tail into loop end (which now lands on loop[0])
    jf = min(max(int(0.35*sr), xf), attack, loop_len//2)
    for i in range(jf):
        w=i/max(1,jf-1)
        fi=math.sin(w*math.pi*0.5); fo=math.cos(w*math.pi*0.5)
        src_idx = loop_len-jf+i
        atk[attack-jf+i] = atk[attack-jf+i]*fo + mix[src_idx]*fi
    # ensure junction ends exactly on loop start
    mend=min(16, attack//16)
    for i in range(mend):
        t=(i+1)/mend
        j=attack-mend+i
        atk[j]=atk[j]*(1-t)+mix[0]*t

    out = atk + mix
    target_len = attack + loop_len
    if len(out) < target_len:
        out = out + [out[-1] if out else 0.0]*(target_len-len(out))
    out = out[:target_len]

    # --- normalize ---
    peak = max((abs(v) for v in out), default=0.0)
    if peak < 1e-9:
        return [0]*len(out), None
    # gain to healthy level
    ref = max(_srms(out[:attack]) if attack>0 else 0.0, _srms(out[attack:]), 1e-9)
    g = 0.12 / ref
    if peak*g > 0.98: g = 0.98/peak
    out = [max(-1.0, min(1.0, v*g)) for v in out]

    # dither to int16
    s_i16 = [max(-32768, min(32767, int(round(v*32767.0)))) for v in out]
    ls = attack
    le = len(s_i16)-1
    return s_i16, (ls, le)

def resample_hq(x, sr, to):
    """Windowed-sinc resample (FMtron's drums path), for the Cassette kit."""
    if sr == to or not x:
        return list(x)
    from fractions import Fraction
    from operator import mul
    ratio = sr / to
    W = 24
    K = int(math.ceil(W * ratio))
    fc = 0.45
    den = Fraction(sr, to).denominator
    kernels = []
    for q in range(den):
        frac = q / den
        kern = []
        for m in range(-K, K + 1):
            u = (frac - m) / ratio
            if abs(u) >= W:
                kern.append(0.0)
                continue
            sinc = 1.0 if u == 0.0 else math.sin(math.pi * 2 * fc * u) / (math.pi * 2 * fc * u)
            win = 0.42 + 0.5 * math.cos(math.pi * u / W) + 0.08 * math.cos(2 * math.pi * u / W)
            kern.append(sinc * win)
        s = sum(kern) or 1.0
        kernels.append([v / s for v in kern])
    xp = [0.0] * K + list(x) + [0.0] * K
    n_out = int((len(x) - 1) / ratio) + 1
    out = []
    for n in range(n_out):
        p = n * ratio
        c = int(p)
        q = int(round((p - c) * den)) % den
        out.append(sum(map(mul, xp[c:c + 2 * K + 1], kernels[q])))
    return out


class Bank:
    def __init__(self):
        self.zones = []      # dicts: off, n, ls, le, sr, root, looped, pred, idx
        self.insts = []      # (name, z0, nz)
        self.blob = bytearray()
        self._rng = random.Random(20261212)   # seeded TPDF dither: reproducible builds

    def add_adpcm(self, s_i16, loop_start):
        tri = self._rng.triangular
        dithered = [max(-32768, min(32767, v + round(tri(-1.0, 1.0)))) for v in s_i16]
        enc, st = sio.ima_encode(dithered, loop_start)
        off = len(self.blob)
        self.blob += enc
        if len(self.blob) & 1:
            self.blob.append(0)
        return off, st

    def add_zone(self, s_i16, loop, sr, root):
        ls, le = loop if loop else (len(s_i16), len(s_i16))
        off, st = self.add_adpcm(s_i16, ls)
        self.zones.append(dict(off=off, n=len(s_i16), ls=ls, le=le, sr=sr, root=root,
                               looped=bool(loop), pred=st[0], idx=st[1]))
        return len(self.zones) - 1

    def add_instrument(self, rel, name, excl="", include="", max_roots=7):
        # measured per instrument (FMtron audit 2026-12-15): VSCO/VCSL default +12 (Yamaha
        # numbering); HARP and SOLO VLN in that tree are scientific (+0), DUDUK +1, ERHU -12.
        off = {"VIBES": 12, "CONCH": 4, "HARP": 0, "SOLO VLN": 0, "DUDUK": 1}.get(name, 12 if (rel.startswith("VSCO-2-CE/") or rel.startswith("VCSL/") or name in ("BARI SAX",)) else (-12 if name == "ERHU" else 0))
        by_note = {}                       # sounding note -> (velocity rank key, path): the best take per note
        for p in (CC0 / rel).rglob("*.wav"):
            if include and include not in p.name:
                continue
            if excl and excl in p.name:
                continue
            note = _note_any(p.stem)
            if note >= 0:
                note += off
            if note < 0:
                continue
            key = (_vel_rank(p.name), str(p))
            if note not in by_note or key < by_note[note][0]:
                by_note[note] = (key, p)
        notes = sorted(by_note)
        if not notes:
            raise SystemExit(f"no note wavs in {CC0 / rel}")
        if len(notes) > 1 and max_roots > 1:   # up to max_roots roots, evenly spaced across the range
            idxs = sorted(set(round(i * (len(notes) - 1) / (max_roots - 1)) for i in range(max_roots)))
        elif len(notes) > 1:                   # max_roots == 1: the middle recorded note
            idxs = [(len(notes) - 1) // 2]
        else:
            idxs = [0]
        roots = [(notes[i], by_note[notes[i]][1]) for i in idxs]
        z0 = len(self.zones)
        for note, p in roots:
            sr, x = sio.read_any_wav(p)
            x = trim(x, sr)
            x = sio.resample(x, sr, MELLO_RATE)
            s_i16, loop = pack_mellotron(x, MELLO_RATE, name=name)
            self.add_zone(s_i16, loop, MELLO_RATE, note)
        self.insts.append((name, z0, len(self.zones) - z0))
        return roots

    def add_drums(self, lanes, kit_name):
        z0 = len(self.zones)
        for lane, gm, fname, _name, peak in lanes:
            p = CC0 / fname
            sr, x = sio.read_any_wav(p)
            x = trim(x, sr)
            x = resample_hq(x, sr, DRUM_RATE)
            s_i16 = to_i16_peak(x, peak)
            cap = int(DRUM_MAX_S * DRUM_RATE)
            if len(s_i16) > cap:
                s_i16 = s_i16[:cap]
                fade = min(int(0.05 * DRUM_RATE), len(s_i16) // 2)
                for i in range(fade):
                    t = (i + 1) / fade
                    s_i16[-fade + i] = int(s_i16[-fade + i] * 0.5 * (1.0 + math.cos(math.pi * t)))
            self.add_zone(s_i16, None, DRUM_RATE, gm)
        self.insts.append((kit_name, z0, len(self.zones) - z0))
        return len(self.insts) - 1

    def add_hiss(self):
        sr, x = sio.read_any_wav(TAPE_HISS_WAV)
        x = trim(x, sr, rel=0.01)
        x = sio.resample(x, sr, TAPE_RATE)
        global MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S
        old = (MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S)
        MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S = 0.30, 1.50, 0.200, 99.0
        try:
            s_i16, loop = pack_mellotron(x, TAPE_RATE, name='TAPE HISS')
        finally:
            MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S = old
        z0 = len(self.zones)
        self.add_zone(s_i16, loop, TAPE_RATE, 60)
        self.insts.append(("TAPE HISS", z0, 1))
        return len(self.insts) - 1

    def header(self):
        blob = bytes(self.blob)
        L = ["/* generated by tools/gen_samples.py – VIBE FMTRON sample bank (build output, gitignored)",
             f" * {len(CATALOG)} multisampled CC0 instruments (up to 7 roots each) + CC0 drums + tape hiss.",
             " * IMA ADPCM, low nibble first. pred/idx = decoder state at the loop start (zone restart). */",
             "#pragma once", "#include <stdint.h>", "",
             "typedef struct {",
             "  uint32_t off, n, ls, le;   /* byte offset, sample count, loop start/end (samples) */",
             "  uint16_t sr;               /* sample rate of the stored audio */",
             "  uint8_t root, looped, idx; /* root note, loops 0/1, ADPCM step index at loop start */",
             "  int16_t pred;              /* ADPCM predictor at loop start */",
             "} vb_zone_t;",
             "typedef struct { const char *name; uint16_t z0, nz; } vb_inst_t;", "",
             f"static const uint8_t VB_BLOB[{max(1, len(blob))}] = {{"]
        for i in range(0, len(blob), 32):
            L.append("    " + ",".join(map(str, blob[i:i + 32])) + ",")
        if not blob:
            L.append("    0,")
        L += ["};", "static const vb_zone_t VB_ZONES[] = {"]
        for z in self.zones:
            L.append(f"    {{ {z['off']}, {z['n']}, {z['ls']}, {z['le']}, {z['sr']}, {z['root']}, "
                     f"{1 if z['looped'] else 0}, {z['idx']}, {z['pred']} }},")
        L += ["};", "static const vb_inst_t VB_INSTS[] = {"]
        for name, z0, nz in self.insts:
            L.append(f'    {{ "{name}", {z0}, {nz} }},')
        L += ["};",
              f"static const int VB_NINST = {len(self.insts)};",
              f"static const int VB_DRUM_INST = {len(CATALOG)};",
              f"static const int VB_NKITS = {len(KITS)};",
              f"static const int VB_HISS_INST = {len(self.insts) - 1};", ""]
        return "\n".join(L)


def main():
    bank = Bank()
    total_roots = 0
    for entry in CATALOG:
        rel, name, excl = entry[:3]
        include, maxr = (list(entry[3:5]) + ["", 7])[:2]
        roots = bank.add_instrument(rel, name, excl, include, maxr)
        total_roots += len(roots)
        print(f"{name:12} roots {[n for n, _ in roots]}")
    for kit_name, lanes in KITS:
        bank.add_drums(lanes, kit_name)
        print(f"{kit_name:12} drum kit (16 lanes)")
    bank.add_hiss()
    OUT.write_text(bank.header(), encoding="utf-8")
    print(f"\nzones {len(bank.zones)} (instrument roots {total_roots})  blob {len(bank.blob)} B "
          f"({len(bank.blob) / 1048576:.2f} MiB)  -> {OUT}")


if __name__ == "__main__":
    main()
