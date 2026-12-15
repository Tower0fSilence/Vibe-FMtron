#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# VIBE FMTRON sample bank generator. Adapted from FMtron's tools/gen_fmtron_samples.py
# (FMtron is based on Felucca / SLOOP by Leo Kuroshita, GPL-3.0; wav/ADPCM helpers in sampleio.py).
"""Build the VIBE FMTRON sample bank: 24 multisampled Mellotron instruments + Cassette drums + tape hiss.

Unlike the FM-1 build (one A3 sample per instrument), Vibe FM has the memory for all 24 instruments
with several recorded roots each: DecenTron holds 35 chromatic notes per instrument, we pack every
4th semitone (nearest root then plays within +-2 semitones, looped with the FMtron 250 ms equal-power
crossfade). Output: vibe-fmtron/samples_data.h (gitignored build output):

    VB_BLOB[]    IMA ADPCM payload (4 bit, low nibble first)
    VB_ZONES[]   vb_zone_t {off, n, ls, le, sr, root, looped, pred@ls, idx@ls}
    VB_INSTS[]   vb_inst_t {name, z0, nz}   (24 instruments, then the drum kit, then tape hiss)
    VB_NINST, VB_DRUM_INST (index of the drum pseudo-instrument), VB_HISS_INST

Sources (env overrides FMTRON_DECENTRON / FMTRON_CASSETTE / FMTRON_TAPE):
    DecenTron 1.0.0/Samples/<instrument>/*.wav    35 chromatic notes each
    Cassette Drums (DS)/Samples/*.wav             one sample per drum lane
    DecenTron .../Samples/tape.wav                hiss texture loop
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

DECENTRON = Path(os.environ.get(
    "FMTRON_DECENTRON", r"C:\Users\User\Desktop\decent samples\DecenTron 1.0.0\Samples"))
CASSETTE = Path(os.environ.get(
    "FMTRON_CASSETTE", r"C:\Users\User\Desktop\decent samples\Cassette Drums (DS)\Samples"))
TAPE_HISS_WAV = Path(os.environ.get(
    "FMTRON_TAPE", r"C:\Users\User\Desktop\decent samples\DecenTron 1.0.0\Samples\tape.wav"))
# mojomills TAPE packs (Freesound, CC BY/CC0 per file): folder -> display name (no TAPE prefix), instruments 25-31
MOJOMILLS = Path(os.environ.get(
    "FMTRON_MOJOMILLS", r"C:\Users\User\Desktop\decent samples\mojomills"))
MOJOMILLS_CATALOG = [
    ("el_guitar", "EL GUITAR"), ("piano", "PIANO"), ("bass", "BASS GTR"),
    ("ac_guitar", "AC GUITAR"), ("slide_guitar", "SLIDE GTR"), ("kalimba", "KALIMBA"),
]

# (source folder, display name) – all 24 DecenTron instruments
CATALOG = [
    ("8 Choir", "CHOIR"), ("Bassoon", "BASSOON"), ("Cello", "CELLO"),
    ("Church Organ", "CHURCH ORG"), ("CombinedChoir", "CHOIR 2"),
    ("GC3Brass", "BRASS B"), ("ItalianAccordion", "ACCORDION"),
    ("M300A", "KEYS A"), ("M300B", "KEYS B"), ("Mixed Brass B", "MIXED BRS"),
    ("MkII Combined Brass", "COMB BRASS"), ("MkIIBrass", "BRASS A"),
    ("MkIIFlute", "FLUTE"), ("MKIIViolins", "VIOLINS"),
    ("Orchestra", "ORCHESTRA"), ("StringSection", "STRINGS A"),
    ("StringSession", "STRINGS B"), ("Tenor Sax", "TENOR SAX"),
    ("Tenor_Alto Sax", "TENOR/ALTO"), ("Trombone", "TROMBONE"),
    ("Trombone_Trumpet", "TROM/TRMP"), ("Trumpet", "TRUMPET"),
    ("Vibes", "VIBES"), ("Woodwind2", "WOODWIND"),
]

ROOT_STEP = 6            # semitones between packed roots (7 per instrument from 35 notes; keeps the .wasm under the 4 MB limit, nearest root plays within +-3 semitones)
MELLO_RATE = 16000
MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S = 0.50, 2.00, 0.250, 2.80
MELLO_PEAK, MELLO_RMS = 30000, 0.085
DRUM_RATE, DRUM_MAX_S = 8000, 0.70
TAPE_RATE = 12000

DRUM_LANES = [  # (lane, GM note, file, name, peak dBFS) – FMtron's Cassette kit order
    (0, 36, "CassetteDrums_Kick_L2_RR1.wav", "KICK", -1.0),
    (1, 35, "CassetteDrums_Kick_L3_RR1.wav", "KICK 2", -1.0),
    (2, 38, "CassetteDrums_Snare_L3_RR1.wav", "SNARE", -1.0),
    (3, 39, "CassetteDrums_Snare Flam_RR1.wav", "FLAM", -2.0),
    (4, 42, "CassetteDrums_HatsClosed_L2_RR1.wav", "HAT", -9.0),
    (5, 46, "CassetteDrums_HatsOpen_L2_RR1.wav", "OPEN HAT", -9.0),
    (6, 44, "CassetteDrums_Snare Long Press_RR2.wav", "SNR LONG", -3.0),
    (7, 37, "CassetteDrums_Cross-stick_L2_RR1.wav", "RIM", -4.0),
    (8, 40, "CassetteDrums_Snare Short Press_L2.wav", "SNR SHT", -3.0),
    (9, 43, "CassetteDrums_T1_L2_RR1.wav", "TOM 1", -4.0),
    (10, 48, "CassetteDrums_T2_L2_RR1.wav", "TOM 2", -4.0),
    (11, 49, "CassetteDrums_Crash_L2_RR1.wav", "CRASH", -7.0),
    (12, 51, "CassetteDrums_Ride_RR1.wav", "RIDE", -9.0),
    (13, 70, "CassetteDrums_Ride-Edge_RR1.wav", "RIDE EDGE", -9.0),
    (14, 63, "CassetteDrums_Splash-Edge_RR1.wav", "SPLASH", -7.0),
    (15, 56, "CassetteDrums_Crash_L3_RR1.wav", "CRASH 2", -7.0),
]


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


def envelope_decays(x, sr):
    a, b, c, d = int(0.45 * sr), int(0.75 * sr), int(1.15 * sr), int(1.45 * sr)
    if len(x) < d:
        return False
    early = math.sqrt(_mean_sq(x[a:b]))
    late = math.sqrt(_mean_sq(x[c:d]))
    return early > 1e-9 and late < 0.35 * early


def pack_mellotron(x, sr, force_loop=False):
    """Attack + crossfaded sustain loop -> (int16, (ls, le) or None). Same as FMtron."""
    if envelope_decays(x, sr) and not force_loop:
        s = x[:int(MELLO_ONESHOT_S * sr)]
        return to_i16(normalize_rms(s, MELLO_RMS)), None
    attack = int(MELLO_ATTACK_S * sr)
    loop_len = int(MELLO_LOOP_S * sr)
    xf = max(8, int(MELLO_XFADE_S * sr))
    if len(x) < attack + loop_len + 1:
        attack = max(xf + 1, len(x) // 3)
        loop_len = min(loop_len, len(x) - attack - 1)
    if loop_len <= xf * 2 or attack <= xf:
        s = x[:int(MELLO_ONESHOT_S * sr)]
        return to_i16(normalize_rms(s, MELLO_RMS)), None
    y = list(x[:attack + loop_len])
    ls = attack
    le = attack + loop_len - 1
    for i in range(xf):
        t = (i + 1) / xf
        a = math.cos(t * math.pi * 0.5)
        b = math.sin(t * math.pi * 0.5)
        j = le - xf + 1 + i
        y[j] = y[j] * a + y[ls - xf + i] * b
    return to_i16(normalize_rms(y, MELLO_RMS)), (ls, le)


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

    def add_instrument(self, folder, name):
        files = []
        for p in sorted((DECENTRON / folder).glob("*.wav")):
            note = sio.note_from_name(p.stem, default=-1)
            if note >= 0:
                files.append((note, p))
        files.sort()
        if not files:
            raise SystemExit(f"no note wavs in {DECENTRON / folder}")
        roots = files[0::ROOT_STEP]
        if roots[-1] != files[-1]:
            roots.append(files[-1])
        z0 = len(self.zones)
        for note, p in roots:
            sr, x = sio.read_any_wav(p)
            x = trim(x, sr)
            x = sio.resample(x, sr, MELLO_RATE)
            s_i16, loop = pack_mellotron(x, MELLO_RATE)
            self.add_zone(s_i16, loop, MELLO_RATE, note)
        self.insts.append((name, z0, len(self.zones) - z0))
        return roots

    def add_drums(self):
        z0 = len(self.zones)
        for lane, gm, fname, _name, peak in DRUM_LANES:
            p = CASSETTE / fname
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
        self.insts.append(("DRUMS", z0, len(self.zones) - z0))
        return len(self.insts) - 1

    def add_hiss(self):
        sr, x = sio.read_any_wav(TAPE_HISS_WAV)
        x = trim(x, sr, rel=0.01)
        x = sio.resample(x, sr, TAPE_RATE)
        global MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S
        old = (MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S)
        MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S = 0.30, 1.50, 0.200, 99.0
        s_i16, loop = pack_mellotron(x, TAPE_RATE, force_loop=True)
        MELLO_ATTACK_S, MELLO_LOOP_S, MELLO_XFADE_S, MELLO_ONESHOT_S = old
        z0 = len(self.zones)
        self.add_zone(s_i16, loop, TAPE_RATE, 60)
        self.insts.append(("TAPE HISS", z0, 1))
        return len(self.insts) - 1

    def header(self):
        blob = bytes(self.blob)
        L = ["/* generated by tools/gen_samples.py – VIBE FMTRON sample bank (build output, gitignored)",
             f" * 24 multisampled DecenTron instruments (roots every {ROOT_STEP} semitones) + Cassette drums + tape hiss.",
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
              f"static const int VB_DRUM_INST = {len(CATALOG) + len(MOJOMILLS_CATALOG)};",
              f"static const int VB_HISS_INST = {len(self.insts) - 1};", ""]
        return "\n".join(L)


def main():
    bank = Bank()
    total_roots = 0
    for folder, name in CATALOG:
        roots = bank.add_instrument(folder, name)
        total_roots += len(roots)
        print(f"{name:12} roots {[n for n, _ in roots]}")
    for folder, name in MOJOMILLS_CATALOG:          # instruments 25-31 (single-note zones; optional)
        d = MOJOMILLS / folder
        wavs = sorted(d.glob("*.wav")) if d.is_dir() else []
        if not wavs:
            print(f"  ! mojomills {folder}: no wavs in {d} (skipped)")
            continue
        def _num(p):
            m = re.search(r"-(\d+)\.wav$", p.name)
            return int(m.group(1)) if m else 1 << 30
        sr, x = sio.read_any_wav(min(wavs, key=_num))
        x = trim(x, sr)
        x = sio.resample(x, sr, MELLO_RATE)
        s_i16, loop = pack_mellotron(x, MELLO_RATE)
        bank.add_zone(s_i16, loop, MELLO_RATE, 57)
        bank.insts.append((name, len(bank.zones) - 1, 1))
        print(f"{name:12} roots [57] (mojomills/{folder})")
    bank.add_drums()
    bank.add_hiss()
    OUT.write_text(bank.header(), encoding="utf-8")
    print(f"\nzones {len(bank.zones)} (instrument roots {total_roots})  blob {len(bank.blob)} B "
          f"({len(bank.blob) / 1048576:.2f} MiB)  -> {OUT}")


if __name__ == "__main__":
    main()
