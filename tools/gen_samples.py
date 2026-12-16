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
    """Attack + a crossfaded sustain loop -> (int16 samples, (ls, le) or None).

    Every sound loops. The loop is a per-sound chosen 2 s window from that sound's
    own source (unique loop point per instrument), with envelope flattened to a
    steady sustain level so there is no decay-sawtooth/pumping and no stop/gating.
    Seam/junction are phase-aware crossfades. (No tiny repeated micro-cell: that
    causes beating.)"""
    # per-instrument loop start/end/length
    total_target = int(MELLO_ATTACK_S * sr) + int(MELLO_LOOP_S * sr)
    if len(x) < total_target + 1:
        attack = min(int(MELLO_ATTACK_S * sr), max(int(0.05 * sr), len(x) // 3))
        loop_len = min(int(MELLO_LOOP_S * sr), max(int(0.2 * sr), len(x) - attack - 1))
    else:
        # choose attack/loop start per sound: after onset, when signal is stable
        srms = lambda v: math.sqrt(sum(t*t for t in v)/max(1,len(v)))
        env, hop = _smooth_rms(src if 'src' in locals() else list(x), sr, 0.03)
        ref = max(env) if env else 1.0
        # find first point where energy is near sustained level
        sustain = srms((src if 'src' in locals() else list(x))[int(0.4*sr):int(1.2*sr)]) if len(x) > int(1.2*sr) else srms((src if 'src' in locals() else list(x))[len(x)//3:])
        attack = int(MELLO_ATTACK_S * sr)
        for i, e in enumerate(env):
            t = i * hop
            if t < int(0.12 * sr): continue
            if t > int(1.0 * sr): break
            if sustain > 1e-9 and e > 0.5 * sustain:
                attack = t
                break
        # per-instrument hand-tuned minimum loop start (seconds) to skip attack/transient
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
        # align to period
        p0, _pc0 = _detect_period(list(x), sr, start=max(0, attack - int(0.05*sr)))
        if p0 > 0:
            attack = max(_min_ls, int(round(attack / p0)) * p0)
        # FM fixed slot: keep total 40000 samples (20000B). Loop length varies with attack.
        loop_len = (int(MELLO_ATTACK_S * sr) + int(MELLO_LOOP_S * sr)) - attack
        loop_len = max(int(1.0 * sr), loop_len)
    xf = max(8, int(MELLO_XFADE_S * sr))
    if not x:
        raise ValueError("pack_mellotron: empty clip")
    def _srms(v):
        return math.sqrt(sum(t * t for t in v) / max(1, len(v)))
    src = list(x)

    # --- per-sound period (for seam alignment / short-source tiling) ---
    p, pc = _detect_period(src, sr, start=min(max(0, len(src) - int(0.12 * sr)), int(0.25 * sr)))
    if p <= 0:
        p, pc = _detect_period(src, sr, start=min(max(0, len(src) - int(0.12 * sr)), attack))

    # --- choose loop start o (unique per sound) ---
    if len(src) >= attack + loop_len + 1:
        wlen = int(0.25 * sr)
        jf0 = min(int(0.03 * sr), attack)
        r_atk = _srms(src[max(0, attack - wlen):attack])
        atk30 = _srms(src[max(0, attack - jf0):attack])
        def _coh(a0, b0, n):
            if a0 < 0 or b0 < 0 or a0 + n > len(src) or b0 + n > len(src): return 1.0
            return math.sqrt(sum((src[a0 + i] - src[b0 + i]) ** 2 for i in range(n)) / n)
        def _leak(cand):
            h30 = _srms(src[cand:cand + jf0]); l30 = _srms(src[cand + int(0.2 * sr):cand + int(0.2 * sr) + jf0])
            return max(0.0, math.log(h30 / l30)) if h30 > 1e-12 and l30 > 1e-12 else 0.0
        def _jhead(cand):
            h30 = _srms(src[cand:cand + jf0]); p30 = _srms(src[cand - jf0:cand]) if cand - jf0 >= 0 else r_atk
            if h30 <= 1e-12: return 0.0
            j = abs(math.log(h30 / p30)) if p30 > 1e-12 else 0.0
            if atk30 > 1e-12: j += 1.5 * abs(math.log(h30 / atk30))
            return j
        lo_cand = max(jf0, attack)
        hi_cand = min(attack + int(1.0 * sr), len(src) - loop_len)
        best_sc, best_o = None, attack
        for cand in range(lo_cand, max(lo_cand + 1, hi_cand + 1), 80):
            rs, re_ = _srms(src[cand:cand + wlen]), _srms(src[cand + loop_len - wlen:cand + loop_len])
            if rs < 1e-9 or re_ < 1e-9: continue
            den = r_atk if r_atk > 1e-9 else rs
            seam = abs(src[cand + loop_len - 1] - src[cand]) / den
            lev = abs(math.log(re_ / rs))
            coh = _coh(cand + loop_len - jf0, cand - jf0, jf0) / den
            jlev = abs(math.log(rs / r_atk)) if r_atk > 1e-9 else 0.0
            jcoh = (_coh(attack - jf0, cand - jf0, jf0) / den) if cand < attack else 0.0
            sc = 0.3 * seam + coh + 0.7 * lev + 2.0 * jlev + 0.7 * jcoh + _leak(cand) + _jhead(cand)
            if best_sc is None or sc < best_sc: best_sc, best_o = sc, cand
        # only move loop point if clearly better than plain continuous
        if best_o != attack and best_sc is not None:
            rs, re_ = _srms(src[attack:attack + wlen]), _srms(src[attack + loop_len - wlen:attack + loop_len])
            base_sc = None
            if rs > 1e-9 and re_ > 1e-9:
                den = r_atk if r_atk > 1e-9 else rs
                base_sc = (0.3 * abs(src[attack + loop_len - 1] - src[attack]) / den
                           + _coh(attack + loop_len - jf0, attack - jf0, jf0) / den
                           + 0.7 * abs(math.log(re_ / rs)) + _leak(attack) + _jhead(attack)
                           + 2.0 * (abs(math.log(rs / r_atk)) if r_atk > 1e-9 else 0.0))
            if base_sc is None or best_sc > 0.7 * base_sc: best_o = attack
        if 0 < abs(best_o - attack) <= int(0.1 * sr): best_o = attack
        o = best_o
        loop_body = list(src[o:o + loop_len])
    else:
        # short source: build a long loop by tiling a stable period-aligned chunk (>= ~0.4s) to avoid beating
        o = max(0, min(attack, len(src) - 1))
        if p > 0:
            cl = max(p * 8, int(0.4 * sr))
            cl = (cl // p) * p
            cl = max(p * 4, cl)
        else:
            cl = int(0.4 * sr)
        cl = max(320, min(cl, max(320, len(src) - max(0, len(src)//6))))
        c0 = max(0, min(len(src) - cl, max(0, len(src) // 3)))
        cell = list(src[c0:c0 + cl]) if len(src) >= cl else list(src)
        if len(cell) < 320: cell = (cell + list(src) + [0.0]*320)[:320]
        ov = p if p > 0 else min(240, len(cell) // 4)
        ov = max(32, min(ov, len(cell)//2))
        body = [0.0] * (loop_len + ov)
        pos = 0; first = True; safety = 0
        while pos < len(body) and safety < 20000:
            safety += 1
            for i, v in enumerate(cell):
                j = pos + i
                if j >= len(body): break
                if (not first) and i < ov:
                    t = (i + 1) / ov
                    a = math.cos(t * math.pi * 0.5); b = math.sin(t * math.pi * 0.5)
                    body[j] = body[j] * a + v * b
                elif first or i >= ov:
                    body[j] = v
            pos = pos + (len(cell) - ov) if (len(cell) - ov) > 0 else pos + len(cell)
            first = False
        loop_body = body[:loop_len]
        # light seam for tiled short source
        seam = min(ov, xf)
        for i in range(seam):
            t = (i + 1) / seam
            a = math.cos(t * math.pi * 0.5); b = math.sin(t * math.pi * 0.5)
            j = loop_len - seam + i
            loop_body[j] = loop_body[j] * a + loop_body[i] * b

    # --- flatten loop envelope to steady sustain (no decay sawtooth/gating) ---
    atk_tail = src[max(0, attack - int(0.05 * sr)):attack] if len(src) >= attack else src[:max(1,len(src)//3)]
    atk30 = _srms(atk_tail)
    ref_level = _srms(src[int(0.15 * sr):min(len(src), int(0.5 * sr))]) if len(src) > int(0.2 * sr) else _srms(src)
    tgt = atk30 if atk30 > 1e-12 else ref_level
    # Target: steady sustain level. Use loop body's own median level so we flatten
    # the decay sawtooth without over-boosting silence/noise.
    head = _srms(loop_body[:int(0.2 * sr)])
    body_rms = _srms(loop_body)
    tgt = max(tgt, head, body_rms * 0.9)
    if tgt < 0.15 * ref_level: tgt = max(tgt, 0.55 * ref_level)
    if len(src) < int(1.5 * sr): tgt = max(tgt, 0.55 * ref_level)
    if tgt > 1e-12:
        hop = max(8, int(0.01 * sr)); winf = max(32, int(0.05 * sr))
        gains = []
        for s0 in range(0, len(loop_body), hop):
            seg = loop_body[s0:s0 + winf]
            r = _srms(seg)
            gains.append(max(0.5, min(6.0, tgt / r)) if r > 1e-12 else 1.0)
        for _ in range(10):
            gains = [sum(gains[max(0, i - 4):i + 5]) / len(gains[max(0, i - 4):i + 5]) for i in range(len(gains))]
        flat = [0.0] * len(loop_body)
        for i, v in enumerate(loop_body):
            gi = i / hop; i0 = int(gi); fr = gi - i0
            g = gains[i0] * (1 - fr) + gains[min(i0 + 1, len(gains) - 1)] * fr
            flat[i] = v * g
        loop_body = flat

    # --- assemble attack + loop ---
    atk = list(src[:attack])
    if len(atk) < attack: atk = atk + [0.0] * (attack - len(atk))

    # rotate loop so end->start is naturally continuous (per-sound phase alignment)
    Nsrch = min(int(0.05 * sr), max(80, loop_len // 10))
    end_seg = loop_body[-Nsrch:]
    ref = _srms(end_seg) + 1e-9
    best_k, best_d = 0, 1e18
    stepk = max(1, (p // 4) if p and p > 0 else 16)
    for k in range(0, min(loop_len - Nsrch, int(0.5 * sr)), stepk):
        ss = loop_body[k:k + Nsrch]
        if len(ss) < Nsrch: break
        d = _srms([end_seg[i] - ss[i] for i in range(Nsrch)]) / ref
        d += 0.3 * abs(end_seg[-1] - ss[0]) / ref
        if d < best_d: best_d, best_k = d, k
    if best_k > 0:
        loop_body = loop_body[best_k:] + loop_body[:best_k]

    # baked crossfade at wrap: blend loop end into loop start neighborhood.
    # Keep start unchanged so the wrap lands on a continuous waveform segment.
    N = min(128, max(32, (p * 2) if p and p > 0 else 64), loop_len // 8)
    for i in range(N):
        t = (i + 1) / N
        # equal-power-ish blend: end -> start region
        a = math.cos(t * math.pi * 0.5)
        b = math.sin(t * math.pi * 0.5)
        loop_body[loop_len - N + i] = loop_body[loop_len - N + i] * a + loop_body[i] * b

    # junction: wide crossfade attack tail into loop end predecessor
    jf = min(max(int(0.20 * sr), xf), attack, loop_len // 2)
    for i in range(jf):
        w = i / max(1, jf - 1)
        fi = math.sin(w * math.pi * 0.5)
        fo = math.cos(w * math.pi * 0.5)
        src_idx = loop_len - jf + i
        atk[attack - jf + i] = atk[attack - jf + i] * fo + loop_body[src_idx] * fi

    y = atk + loop_body
    total = attack + loop_len
    if len(y) < total: y = y + [0.0] * (total - len(y))
    y = y[:total]
    y = [0.0 if not math.isfinite(v) else v for v in y]
    if (max(abs(v) for v in y) or 0.0) < 1e-9: y = [0.0] * total
    ls = attack
    le = attack + loop_len - 1
    if os.environ.get("FMTRON_PACK_DEBUG"):
        print(f"pack: sr={sr} len={len(src)} attack={attack} o={o if 'o' in locals() else -1} p={p} pc={pc:.3f}")
    return to_i16(normalize_rms(y, MELLO_RMS), MELLO_PEAK), (ls, le)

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
