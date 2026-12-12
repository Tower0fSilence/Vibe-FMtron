/* SPDX-License-Identifier: GPL-3.0-only
 * VIBE FMTRON – a Mellotron-style tape rompler groovebox for VIBE FM, ported from FMtron (FM-1).
 *
 * FMtron is based on Felucca / SLOOP by Leo Kuroshita (@kurogedelic), Hügelton Instruments (GPL-3.0).
 * Tape instruments: DecenTron library samples (user-owned; the generated sample bank is built locally
 * by tools/gen_samples.py and is not part of this repo – see README). Cassette drums likewise converted.
 * Built with the VIBE FM SDK (Apache-2.0, (C) 2026 Sven Trogus); the note-queue / two-flow patterns
 * follow the SDK examples (example-synth).
 *
 * Milestone 0 (this file): playable tape voices + the Broken Machine (damaged-tape filter, saturation,
 * noise, Chua-style chaotic motor wander with KEY / AFTER / FREE randomise modes), DAW params, house
 * layout. The multisample bank, the 6-track sequencer and per-track tape speed follow (README "Roadmap").
 */
#include "vibe.h"
#include "vibe_dsp.h"
#include "vibe_gfx.h"

/* Two flows (a must): vibe_on_audio runs in its own thread. Shared data: the note queue (single writer
 * control, single reader audio, VIBE_RELEASE/ACQUIRE around the counters), param_req (counted up by the
 * control flow, compared by the audio; the audio then re-reads the parameter values). */
VIBE_PARALLEL_AUDIO

/* ---- parameters (ids are permanent: DAW automation hangs on them) -------------------------------- */
enum { P_MASTER, P_BPM, P_AUXIN, P_BFILT, P_BSAT, P_BNOISE, P_BMOTOR, P_MOTMODE, P_HISS, P_COUNT };
static const char *const MOTOR_MODES[3] = { "KEY", "AFTER", "FREE" };
static const vibe_param PARAMS[P_COUNT] = {
  { "master",  "Master",        0.0f, 1.0f,   0.8f,  "",   0, 0 },
  { "bpm",     "Tempo",         40.0f, 240.0f, 112.0f, "bpm", 0, 0 },
  { "aux_in",  "Audio in",      0.0f, 1.0f,   0.0f,  "",   0, 0 },
  { "brk_filter", "Broken filter", 0.0f, 1.0f, 0.0f, "",   0, 0 },
  { "brk_sat",    "Broken saturation", 0.0f, 1.0f, 0.0f, "", 0, 0 },
  { "brk_noise",  "Broken noise",    0.0f, 1.0f, 0.0f, "", 0, 0 },
  { "brk_motor",  "Motor wander",    0.0f, 1.0f, 0.0f, "", 0, 0 },
  { "motor_mode", "Motor mode",  0.0f, 2.0f,   0.0f,  "",   3, MOTOR_MODES },
  { "hiss",    "Tape hiss",     0.0f, 1.0f,   0.125f, "",  0, 0 },
};
static const char *const GROUPS[P_COUNT] = {
  "OUTPUT", "GLOBAL · TEMPO", "AUX IN · TAPE",
  "BROKEN · FILTER", "BROKEN · SATURATION", "BROKEN · NOISE", "BROKEN · MOTOR", "BROKEN · MOTOR", "TEXTURE · TAPE",
};
static volatile uint32_t param_req = 1;             /* control flow counts up; audio compares */

/* ---- voices (audio flow only) -------------------------------------------------------------------- */
#define VOICES 16
typedef struct {
  int note;                    /* -1 = never used */
  float phase, vel;
  vd_env env;
  unsigned age;
  uint32_t on_samp;            /* audio sample count at note-on */
  float motor_hold;            /* KEY mode: the random offset drawn at note-on */
  float motor_cur;             /* smoothed current offset (-1..1) */
  float cx, cy, cz;            /* this voice's Chua state */
  int seeded;
} voice;
static voice V[VOICES];
static float SR;
static unsigned age_ctr;
static uint32_t samp_ctr;

/* audio-side cached parameters (refreshed when param_req moves) */
static float a_master, a_bfilt, a_bsat, a_bnoise, a_bmotor, a_hiss, a_aux;
static int a_motmode;
static uint32_t param_done;
static vd_svf brk_f;           /* the Broken filter (post-voice, pre-sat) */
static vd_svf_c brk_c;
static vd_noise nz;            /* hiss + crackle source */
static float hiss_lp, pop_env, dip_env;   /* tape hiss smoothing, crackle pop, muffle dip */
static float motor_slew;       /* per-sample smoothing coefficient for the wander */
/* FREE mode: one global Chua wander, always evolving */
static float gx, gy, gz, gout;
static float gh;               /* Chua integration step (set from SR) */

/* The Chua double-scroll (Kennedy's piecewise-linear form), Euler-stepped per audio sample with a
 * small h so it wanders erratically at a few Hz. Returns x, clamped; a runaway state reseeds. */
static float chua_f(float x)
{
  const float m0 = -1.143f, m1 = -0.714f;      /* inner slope (mid), outer slope (wings) */
  if (x < -1.0f) return m1 * x - (m0 - m1);
  if (x >  1.0f) return m1 * x + (m0 - m1);
  return m0 * x;
}
static float chua_step(float *x, float *y, float *z)
{
  const float alpha = 15.6f, beta = 28.0f, h = gh;
  float dx = alpha * (*y - *x - chua_f(*x));
  float dy = -*x - *y + *z;
  float dz = -beta * *y;
  *x += h * dx; *y += h * dy; *z += h * dz;
  if (*x > 8.0f || *x < -8.0f || *y > 8.0f || *y < -8.0f || *z > 10.0f || *z < -10.0f) {
    *x = 0.7f; *y = 0.0f; *z = 0.0f;            /* a real Chua scroll stays bounded; never let it run away */
  }
  float o = *x * 0.35f;
  return o < -1.0f ? -1.0f : (o > 1.0f ? 1.0f : o);
}
static float rnd01(void) { return (float)(vd_rand() & 0xFFFFu) * (1.0f / 65535.0f); }

static void params_refresh(void)
{
  a_master  = vibe_param_get(P_MASTER);
  a_bfilt   = vibe_param_get(P_BFILT);
  a_bsat    = vibe_param_get(P_BSAT);
  a_bnoise  = vibe_param_get(P_BNOISE);
  a_bmotor  = vibe_param_get(P_BMOTOR);
  a_hiss    = vibe_param_get(P_HISS);
  a_aux     = vibe_param_get(P_AUXIN);
  int m = (int)(vibe_param_get(P_MOTMODE) + 0.5f);
  a_motmode = m < 0 ? 0 : (m > 2 ? 2 : m);
  float cut = 14000.0f * vd_exp2(-a_bfilt * 5.2f);          /* 14 kHz -> ~380 Hz, the damaged strip */
  vd_svf_set(&brk_c, cut, 0.7f + a_bfilt * 3.0f, SR);
}

static void audio_note_on(int note, float vel)
{
  int pick = 0;
  for (int i = 0; i < VOICES; i++) {
    if (V[i].env.stage == 0) { pick = i; break; }
    if (V[i].age < V[pick].age) pick = i;
  }
  voice *v = &V[pick];
  v->note = note; v->vel = vel; v->age = ++age_ctr; v->on_samp = samp_ctr;
  v->phase = 0.0f;
  vd_env_set(&v->env, 0.18f, 0.4f, 0.85f, 1.0f, SR);        /* tape attack, long sustain */
  vd_env_gate(&v->env, 1);
  v->cx = 0.7f; v->cy = 0.0f; v->cz = 0.0f; v->seeded = 0;
  v->motor_hold = (rnd01() * 2.0f - 1.0f);                  /* KEY mode draws its random speed now */
  v->motor_cur = (a_motmode == 0) ? v->motor_hold : 0.0f;
}
static void audio_note_off(int note)
{
  for (int i = 0; i < VOICES; i++)
    if (V[i].note == note && V[i].env.stage && V[i].env.stage != 3) vd_env_gate(&V[i].env, 0);
}

/* ---- the note queue (control -> audio) ----------------------------------------------------------- */
#define QN 128
static struct { int note; float vel; } q[QN];
static volatile uint32_t qw, qr;
static void queue_note(int note, float vel)
{
  uint32_t w = qw;
  if (w - qr >= QN) return;
  q[w % QN].note = note; q[w % QN].vel = vel;
  VIBE_RELEASE();
  qw = w + 1;
}

/* ---- control flow -------------------------------------------------------------------------------- */
static int help, last_note = -1;
static const char *const HELP[] = {
  "KEYS / MIDI / DAW", "play the tape instruments",
  "ENCODER 1..4",       "Broken: filter, saturation, noise, motor",
  "ENCODER A",          "master level",
  "ENCODER B",          "motor mode: KEY / AFTER / FREE",
  "DATA",               "tempo",
  "PADS",               "drum preview (next milestone)",
  "HOME",               "this overview",
};
static void bump_param(int p, float detents)
{
  const vibe_param *d = &PARAMS[p];
  float step = (d->max - d->min) / (d->steps ? (float)(d->steps - 1) : 60.0f);
  if (d->steps) step = 1.0f;
  vibe_param_set(p, vibe_param_get(p) + detents * step);
  param_req++;
}

void vibe_on_init(float sample_rate)
{
  SR = sample_rate;
  vibe_notes(VIBE_NOTES);
  vibe_params(PARAMS, P_COUNT);
  vibe_param_groups(GROUPS);
  vf_mode(VF_ON_HOLD);                 /* DATA has its own job (tempo): ENTER held 0.6 s = FOCUS */
  vf_clicks(1);
  vibe_label(VB_F1, "FILTER"); vibe_label(VB_F2, "SAT"); vibe_label(VB_F3, "NOISE");
  vibe_label(VB_F4, "MOTOR");  vibe_label(VB_F5, "MODE"); vibe_label(VB_F6, "SEQ");
  for (int i = 0; i < VOICES; i++) V[i].note = -1;
  nz.s = 0x9E3779B9u;
  gx = 0.7f; gy = 0.0f; gz = 0.0f; gout = 0.0f;
  gh = 10.0f / SR;                     /* Chua step: ~10 dimensionless time units per second (erratic scroll-switching ~1-3 Hz); fine Euler steps at audio rate track it */
  motor_slew = vd_coef(0.03f, SR);
  vibe_log("VIBE FMTRON started");
}

void vibe_on_event(const vibe_event *e)
{
  int fid, r = vf_event(e, &fid);      /* FIRST: FOCUS */
  (void)fid;
  if (r != VF_NO) { if (r == VF_CHANGED) param_req++; return; }
  if (e->type == VIBE_EV_BUTTON && e->down && (e->id == VB_HOME || e->id == VB_RETURN)) {
    help = e->id == VB_HOME ? !help : 0;
    return;
  }
  switch (e->type) {
  case VIBE_EV_NOTE:
    queue_note(e->id, e->down ? (e->value > 0.0f ? e->value : 0.01f) : 0.0f);
    if (e->down) last_note = e->id;
    break;
  case VIBE_EV_PARAM:
    param_req++;
    break;
  case VIBE_EV_ENCODER:
    if (e->id >= VE_1 && e->id <= VE_4) bump_param(P_BFILT + e->id, e->value);
    else if (e->id == VE_A) bump_param(P_MASTER, e->value);
    else if (e->id == VE_B) bump_param(P_MOTMODE, e->value >= 0 ? 1.0f : -1.0f);
    else if (e->id == VE_DATA) bump_param(P_BPM, e->value);
    break;
  default: break;
  }
}

void vibe_on_audio(const float *in, float *out_l, float *out_r, int frames)
{
  uint32_t req = param_req, w = qw;
  VIBE_ACQUIRE();
  if (req != param_done) { params_refresh(); param_done = req; }
  for (uint32_t k = qr; k != w; k++) {
    if (q[k % QN].vel > 0.0f) audio_note_on(q[k % QN].note, q[k % QN].vel);
    else audio_note_off(q[k % QN].note);
  }
  VIBE_RELEASE(); qr = w;

  const float drive = 1.0f + a_bsat * 6.0f;
  const float attack_samp = 0.25f * SR;                 /* the tape attack (AFTER mode waits it out) */
  for (int n = 0; n < frames; n++) {
    samp_ctr++;
    float mix = 0.0f;
    if (a_motmode == 2) gout = chua_step(&gx, &gy, &gz);   /* FREE: the wander never stops */
    for (int i = 0; i < VOICES; i++) {
      voice *v = &V[i];
      if (!v->env.stage) continue;
      float age_s = (float)(samp_ctr - v->on_samp);
      float target;
      if (a_motmode == 2) {
        target = gout;
      } else if (age_s < attack_samp) {
        target = (a_motmode == 0) ? v->motor_hold : 0.0f;  /* KEY: random from the key; AFTER: steady attack */
      } else {
        if (!v->seeded) { v->seeded = 1; v->cx = 0.7f; v->cy = 0.0f; v->cz = 0.0f; }
        target = chua_step(&v->cx, &v->cy, &v->cz);
      }
      v->motor_cur += (target - v->motor_cur) * motor_slew;
      float cents = v->motor_cur * a_bmotor * 150.0f;      /* up to +/- 1.5 semitones of wander */
      float dt = vd_mtof((float)v->note) / SR * vd_exp2(cents / 1200.0f);
      float s = vd_saw(v->phase, dt);                       /* demo tone until the sample bank lands */
      v->phase += dt; if (v->phase >= 1.0f) v->phase -= 1.0f;
      mix += s * vd_env_next(&v->env) * v->vel * 0.35f;
    }
    if (in && a_aux > 0.0f) mix += in[n] * a_aux;           /* the audio-in tape track */
    float x = vd_svf_tick(&brk_f, &brk_c, mix).lp;          /* Broken filter */
    /* damaged strip muffling: random dips swallow the top end for a few ms */
    float w1 = vd_noise_next(&nz);
    if (w1 > 0.9992f) dip_env = 1.0f;
    dip_env *= 0.998f;
    float lp_now = hiss_lp;
    hiss_lp += (w1 - hiss_lp) * 0.18f;                      /* hiss + crackle bed */
    if (w1 > 0.997f) pop_env = 1.0f;
    pop_env *= 0.92f;
    x = vd_tanh(x * drive) * (0.9f / (1.0f + a_bsat * 0.35f));   /* Broken saturation */
    x += ((hiss_lp - lp_now) * 6.0f * 0.6f + pop_env * (w1 > 0.0f ? 0.7f : -0.7f)) * a_bnoise * 0.35f;
    x *= (1.0f - dip_env * a_bfilt * 0.75f);
    x += hiss_lp * a_hiss * 0.18f;                          /* tape hiss texture (melodic path) */
    float o = vd_tanh(x * a_master * 1.6f) * 0.85f;         /* master + gentle limiter */
    out_l[n] = o; out_r[n] = o;
  }
}

/* ---- display (480x320, FMtron violet/lavender) ---------------------------------------------------- */
#define INK 0xECE9F4u
#define MUTED 0x9B96A8u
#define LAV 0x8B88B8u
#define ICE 0xA8D8EAu
#define CELL 0x1B1830u
static void bar_row(int y, const char *name, float v, int enc)
{
  char buf[16];
  vg_text(name, 16, y, VG_MED, MUTED, VG_LEFT);
  vg_rect(150, y + 3, 240, 13, CELL);
  vg_rect(150, y + 3, (int)(240.0f * vd_clamp(v, 0.0f, 1.0f)), 13, LAV);
  vg_text(vg_ftoa(v * 100.0f, 0, buf), 400, y, VG_MED, INK, VG_LEFT);
  vibe_led_ring(enc, v, 0);
}
void vibe_on_draw(uint16_t *fb)
{
  (void)fb;
  if (help) { vg_controls("VIBE FMTRON", HELP, sizeof HELP / sizeof HELP[0] / 2); return; }
  vg_clear(0x0B0A10);
  vg_text("VIBE FMTRON", 16, 10, VG_BIG, LAV, VG_LEFT);
  char buf[24];
  int bpm = (int)(vibe_param_get(P_BPM) + 0.5f);
  vg_text(vg_itoa(bpm, buf), 464, 10, VG_BIG, ICE, VG_RIGHT);
  vg_text("TAPE · BROKEN MACHINE", 16, 44, VG_SMALL, MUTED, VG_LEFT);

  bar_row(84, "FILTER", vibe_param_get(P_BFILT), VE_1);
  bar_row(118, "SAT", vibe_param_get(P_BSAT), VE_2);
  bar_row(152, "NOISE", vibe_param_get(P_BNOISE), VE_3);
  bar_row(186, "MOTOR", vibe_param_get(P_BMOTOR), VE_4);

  int mode = (int)(vibe_param_get(P_MOTMODE) + 0.5f);
  if (mode < 0) mode = 0; if (mode > 2) mode = 2;
  vg_text("MOTOR MODE", 16, 222, VG_MED, MUTED, VG_LEFT);
  vg_text(MOTOR_MODES[mode], 150, 222, VG_MED, ICE, VG_LEFT);
  vg_text(mode == 0 ? "random speed drawn at the key, held through the attack"
          : mode == 1 ? "steady attack, then the motor wanders"
                      : "the motor wanders all the time",
          16, 244, VG_SMALL, MUTED, VG_LEFT);
  if (last_note >= 0) {
    vg_text("NOTE", 392, 222, VG_MED, MUTED, VG_LEFT);
    vg_text(vg_itoa(last_note, buf), 448, 222, VG_MED, INK, VG_LEFT);
  }
  vg_text("Keys play · encoders = Broken Machine · DATA = tempo · HOME = controls", 16, 272, VG_SMALL, MUTED, VG_LEFT);

  vf_begin();                                  /* FOCUS: the four Broken bars stand for encoders 1-4 */
  vf_encoder(VE_1, 150, 84, 240, 20);
  vf_encoder(VE_2, 150, 118, 240, 20);
  vf_encoder(VE_3, 150, 152, 240, 20);
  vf_encoder(VE_4, 150, 186, 240, 20);
  vf_end(ICE);
}
