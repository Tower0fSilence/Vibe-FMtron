// SPDX-License-Identifier: GPL-3.0-only
// VIBE FMTRON Editor page: everything through window.vibe (see EDITOR-PAGE.md). The firmware is the
// truth: parameters via vibe.set, notes via vibe.note, pattern/transport via vibe.send([cmd, ...]).
(async () => {
  if (typeof vibe === 'undefined') {           /* opened standalone, without the host bridge */
    const m = document.getElementById('bpmv');
    if (m) m.textContent = 'Editor bridge unavailable — open via the Vibe host';
    return;
  }
  await vibe.ready;
  const $ = (id) => document.getElementById(id);
  const P = (id) => vibe.byId(id);
  const norm = (p, v) => (v - p.min) / (p.max - p.min);
  const plain = (p, n) => p.min + n * (p.max - p.min);

  let sel = 0;                 // selected track 0..5 (from mix_select)
  const tapeSel = () => (sel < 5 ? sel : -1);   // -1 on DRMS: tape ENV/character/instrument controls unbind (no silent T1 edit)

  // ---- sliders bound to parameters (rebindable for the per-track pages) ----
  const bindings = [];
  function bind(elId, getParam) {
    const el = $(elId);
    const b = { el, getParam, p: getParam() || { i: -1, min: 0, max: 1 } };
    el.addEventListener('input', () => { if (b.p && b.p.i >= 0) vibe.set(b.p.i, plain(b.p, el.value / 1000)); });
    bindings.push(b);
    return b;
  }
  for (const id of ['brk_filter', 'brk_sat', 'brk_noise', 'brk_motor', 'hiss', 'aux_in'])
    bind(id, () => P(id));
  const bpmB = bind('bpm', () => P('bpm'));
  bind('master', () => P('master'));
  ['envA', 'envD', 'envS', 'envR'].forEach((el, i) =>
    bind(el, () => tapeSel() >= 0 ? P('t' + (tapeSel() + 1) + '_' + ['a', 'd', 's', 'r'][i]) : undefined));
  ['tSat', 'tWow', 'tFlut', 'tWear'].forEach((el, i) =>
    bind(el, () => tapeSel() >= 0 ? P(['sat_t', 'wow_t', 'flut_t', 'wear_t'][i] + (tapeSel() + 1)) : undefined));
  bind('revSend', () => P('rev_t' + (sel + 1)));
  bind('dlySend', () => P('dly_t' + (sel + 1)));

  function refreshBindings() { for (const b of bindings) b.p = b.getParam(); }

  // ---- transport ----
  $('playBtn').addEventListener('click', () => vibe.send([1]));

  // ---- track chips ----
  const chips = $('trackChips');
  const chipBtns = [];
  ['T1', 'T2', 'T3', 'T4', 'T5', 'DRMS'].forEach((nm, t) => {
    const b = document.createElement('button');
    b.textContent = nm;
    b.addEventListener('click', () => vibe.set(P('mix_select').i, t + 1));
    chips.appendChild(b); chipBtns.push(b);
  });

  // ---- instrument + motor-mode selects ----
  const instSel = $('instSel'), motorSel = $('motorMode');
  const instP = () => tapeSel() === 0 ? P('instrument') : (tapeSel() > 0 ? P('inst_t' + (tapeSel() + 1)) : undefined);
  for (const c of (instP()?.choices || [])) { const o = document.createElement('option'); o.textContent = c; instSel.appendChild(o); }
  instSel.addEventListener('change', () => { const p = instP(); if (p && p.i >= 0) vibe.set(p.i, instSel.selectedIndex); });
  for (const c of (P('motor_mode')?.choices || [])) { const o = document.createElement('option'); o.textContent = c; motorSel.appendChild(o); }
  motorSel.addEventListener('change', () => { const p = P('motor_mode'); if (p && p.i >= 0) vibe.set(p.i, motorSel.selectedIndex); });
  const drumKitSel = $('drumKitSel');
  for (const c of (P('drum_kit')?.choices || [])) { const o = document.createElement('option'); o.textContent = c; drumKitSel.appendChild(o); }
  drumKitSel.addEventListener('change', () => vibe.set(P('drum_kit').i, drumKitSel.selectedIndex));

  // ---- drum lanes ----
  const LANES = ['KICK', 'KICK2', 'SNARE', 'FLAM', 'HAT', 'OPEN', 'SNR LG', 'RIM',
                 'SNR SHT', 'TOM1', 'TOM2', 'CRASH', 'RIDE', 'RD EDGE', 'SPLASH', 'CRSH2'];
  const laneRow = $('laneRow');
  LANES.forEach((nm, lane) => {
    const b = document.createElement('button');
    b.textContent = nm;
    b.addEventListener('click', () => { window.__lane = lane; vibe.send([3, lane]); });
    laneRow.appendChild(b);
  });

  // ---- step grid (64) ----
  const grid = $('grid');
  const cells = [];
  for (let s = 0; s < 64; s++) {
    const b = document.createElement('button');
    b.addEventListener('click', () => vibe.send([2, s]));
    grid.appendChild(b); cells.push(b);
  }
  let playingStep = -1;
  function paintGrid() {
    cells.forEach((b, s) => {
      b.classList.toggle('playing', s === playingStep);
    });
  }

  // ---- keyboard ----
  let oct = 1;   // base = 36 + oct*12 -> C3 at oct 1 (48 is C3? MIDI 48 = C3 in Yamaha terms; keys start there)
  const keysEl = $('keys');
  function buildKeys() {
    keysEl.innerHTML = '';
    const base = 36 + oct * 12;
    $('octLabel').textContent = 'C' + (oct + 1);
    for (let n = base; n < base + 25; n++) {
      const b = document.createElement('button');
      if ([1, 3, 6, 8, 10].includes(n % 12)) b.className = 'black';
      b.addEventListener('pointerdown', (e) => { e.preventDefault(); b.classList.add('on'); vibe.note(n, 0.85); });
      for (const ev of ['pointerup', 'pointerleave', 'pointercancel'])
        b.addEventListener(ev, () => { if (b.classList.contains('on')) { b.classList.remove('on'); vibe.note(n, 0); } });
      keysEl.appendChild(b);
    }
  }
  buildKeys();
  $('octDn').addEventListener('click', () => { if (oct > 0) { oct--; buildKeys(); } });
  $('octUp').addEventListener('click', () => { if (oct < 4) { oct++; buildKeys(); } });

  // ---- values from the firmware ----
  vibe.onValues((v) => {
    const ns = Math.round(v[P('mix_select').i]) - 1;
    if (ns >= 0 && ns < 6 && ns !== sel) { sel = ns; refreshBindings(); vibe.send([9]); }
    chipBtns.forEach((b, t) => b.classList.toggle('on', t === sel));
    for (const id of ['envA', 'envD', 'envS', 'envR', 'tSat', 'tWow', 'tFlut', 'tWear']) { const el = $(id); if (el) el.disabled = tapeSel() < 0; }
    instSel.disabled = tapeSel() < 0;
    { const p = instP(); if (p && p.i >= 0 && v[p.i] !== undefined) instSel.selectedIndex = Math.round(v[p.i]); }
    { const p = P('motor_mode'); if (p && p.i >= 0 && v[p.i] !== undefined) motorSel.selectedIndex = Math.round(v[p.i]); }
    if (P('drum_kit')?.i >= 0) drumKitSel.selectedIndex = Math.round(v[P('drum_kit').i]);
    for (const b of bindings) {
      if (b.p && b.p.i >= 0 && v[b.p.i] !== undefined && document.activeElement !== b.el)
        b.el.value = Math.round(norm(b.p, v[b.p.i]) * 1000);
    }
    if (bpmB.p && bpmB.p.i >= 0 && v[bpmB.p.i] !== undefined) $('bpmv').textContent = Math.round(v[bpmB.p.i]);
  });

  // ---- pattern snapshot + playing state (poll) ----
  vibe.onData((d) => {
    if (d[0] === 9) {
      const t = d[1], len = d[2];
      window.__lane = d[3] & 15;                 /* firmware owns sel_lane: sync the displayed lane */
      laneRow.children.forEach((b, lane) => b.classList.toggle('on', lane === window.__lane));
      $('lenLabel').textContent = sel === 5 ? '(drums, len ' + len + ')' : '(len ' + len + ')';
      for (let s = 0; s < 64; s++) {
        const c = cells[s], o = 4 + s * 3;
        let on;
        if (t < 5) on = d[o] !== 0;
        else on = ((d[o] | (d[o + 1] << 8)) >> (window.__lane || 0)) & 1;
        c.classList.toggle('on', !!on);
        c.style.opacity = s >= len ? 0.25 : 1;
      }
    } else if (d[0] === 10) {
      playingStep = d[1];
      $('playBtn').textContent = d[3] ? 'STOP' : 'PLAY';
      $('playBtn').classList.toggle('on', !!d[3]);
      $('secLabel').textContent = 'SEC ' + 'ABCD'[d[2] & 3];
      paintGrid();
    }
  });
  setInterval(() => { vibe.send([9]); vibe.send([10]); }, 250);

  // ---- the device display, mirrored ----
  const disp = $('disp');
  vibe.onFrame((fb) => vibe.paint(disp, fb));
})();
