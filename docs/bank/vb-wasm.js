/* VIBE FMTRON bank patcher: reads and rewrites the sample bank tables inside a
   built vibe-fmtron.wasm (VB_BLOB / VB_ZONES / VB_INSTS are exported globals).
   The build uses shared memory, so the data lives in passive segments that the
   start function copies at boot: the tables are located by content fingerprints
   from the build's bank-layout.json, then patched in place.
   Plain JS, no dependencies: the bank editor page and the Node tests share it. */
"use strict";

function leb(bytes, o) {                    /* unsigned LEB128 -> [value, next] */
  let v = 0, s = 0, b;
  do { b = bytes[o++]; v |= (b & 0x7f) << s; s += 7; } while (b & 0x80);
  return [v >>> 0, o];
}
function sleb(bytes, o) {                   /* signed LEB128 */
  let v = 0, s = 0, b;
  do { b = bytes[o++]; v |= (b & 0x7f) << s; s += 7; } while (b & 0x80);
  if (b & 0x40) v |= -1 << s;
  return [v | 0, o];
}
function rdU16(b, o) { return b[o] | (b[o + 1] << 8); }
function rdU32(b, o) { return (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0; }
function rdI16(b, o) { const v = rdU16(b, o); return v >= 0x8000 ? v - 0x10000 : v; }
function wrU16(b, o, v) { b[o] = v & 0xff; b[o + 1] = (v >> 8) & 0xff; }
function wrU32(b, o, v) { b[o] = v & 0xff; b[o + 1] = (v >>> 8) & 0xff; b[o + 2] = (v >>> 16) & 0xff; b[o + 3] = (v >>> 24) & 0xff; }
function wrI16(b, o, v) { if (v < 0) v += 0x10000; wrU16(b, o, v); }

/* exported global (a data symbol's address) from a wasm module, statically */
function exportedAddress(bytes, name) {
  const b = bytes;
  let o = 8;
  const exports = {}, globals = [];
  while (o < b.length) {
    const id = b[o++];
    const [size, o2] = leb(b, o);
    const end = o2 + size;
    let p = o2;
    if (id === 6) {
      let [cnt, q] = leb(b, p);
      for (let i = 0; i < cnt; i++) {
        const type = b[q++]; q++;              /* type, mutability */
        let init = null;
        if (b[q] === 0x41) { const r = sleb(b, q + 1); init = r[0]; q = r[1]; }
        while (b[q] !== 0x0b) q++;
        q++;
        globals.push({ type, init });
      }
    } else if (id === 7) {
      let [cnt, q] = leb(b, p);
      for (let i = 0; i < cnt; i++) {
        const r = leb(b, q); const n = r[0]; q = r[1];
        let nm = "";
        for (let k = 0; k < n; k++) nm += String.fromCharCode(b[q + k]);
        q += n;
        const kind = b[q++];
        const r2 = leb(b, q); q = r2[1];
        exports[nm] = { kind, index: r2[0] };
      }
    }
    o = end;
  }
  const e = exports[name];
  if (!e || e.kind !== 3) throw new Error(`wasm: ${name} is not an exported global`);
  const g = globals[e.index];
  if (g.init == null) throw new Error(`wasm: ${name} has no i32.const address`);
  return g.init >>> 0;
}

function b64(s) {
  if (typeof atob === "function") { const t = atob(s); const u = new Uint8Array(t.length); for (let i = 0; i < t.length; i++) u[i] = t.charCodeAt(i); return u; }
  return new Uint8Array(Buffer.from(s, "base64"));
}
function findBytes(hay, needle, from) {
  outer: for (let i = from || 0; i <= hay.length - needle.length; i++) {
    for (let j = 0; j < needle.length; j++) if (hay[i + j] !== needle[j]) continue outer;
    return i;
  }
  return -1;
}

/* Open a wasm and anchor its bank tables by the layout's content fingerprints.
   layout: { blob: {addr, len, head, tail}, zones: {...}, insts: {...} } */
function openBank(bytes, layout) {
  const b = new Uint8Array(bytes);
  const anchors = {};
  for (const key of ["blob", "zones", "insts"]) {
    const t = layout[key];
    const head = b64(t.head), tail = b64(t.tail);
    const addr = t.addr !== undefined ? t.addr : exportedAddress(b, { blob: "VB_BLOB", zones: "VB_ZONES", insts: "VB_INSTS" }[key]);
    const at = findBytes(b, head);
    if (at < 0) throw new Error(`wasm: ${key} table not found (wrong or unpatched build?)`);
    if (findBytes(b.subarray(at + t.len - tail.length, at + t.len), tail, 0) < 0) throw new Error(`wasm: ${key} table fingerprint mismatch at ${at}`);
    anchors[key] = { addr, file: at, len: t.len };
  }
  const range = (addr, len) => {
    for (const a of Object.values(anchors)) {
      if (addr >= a.addr && addr + len <= a.addr + a.len) return { file: a.file + (addr - a.addr) };
    }
    throw new Error(`wasm: address ${addr} (+${len}) outside the anchored bank tables`);
  };
  return {
    bytes: b,
    layout,
    addr: { blob: anchors.blob.addr, zones: anchors.zones.addr, insts: anchors.insts.addr },
    read(addr, len) { return b.subarray(range(addr, len).file, range(addr, len).file + len).slice(); },
    write(addr, data) { b.set(data, range(addr, data.length).file); },
    toBytes() { return b; },
  };
}

/* The bank tables: 42 inst entries (33 instruments, 8 kits, hiss), zones, blob. */
function vbBank(w) {
  const ZONE_SZ = 24, INST_SZ = 16;
  function inst(i) {
    const raw = w.read(w.addr.insts + i * INST_SZ, INST_SZ);
    let name = "";
    for (let k = 0; k < 12 && raw[k]; k++) name += String.fromCharCode(raw[k]);
    return { name, z0: rdU16(raw, 12), nz: rdU16(raw, 14) };
  }
  function instCount() {                     /* walk while z0 keeps adding up */
    let n = 0, expect = 0;
    for (;;) {
      const it = inst(n);
      if (!it.name || it.z0 !== expect) break;
      expect += it.nz; n++;
    }
    return n;
  }
  const nInst = w.layout && w.layout.nInst ? w.layout.nInst : instCount();
  let nZones = 0;
  for (let i = 0; i < nInst; i++) nZones += inst(i).nz;
  function zone(i) {
    const raw = w.read(w.addr.zones + i * ZONE_SZ, ZONE_SZ);
    return { off: rdU32(raw, 0), n: rdU32(raw, 4), ls: rdU32(raw, 8), le: rdU32(raw, 12),
             sr: rdU16(raw, 16), root: raw[18], looped: raw[19], idx: raw[20], pred: rdI16(raw, 22) };
  }
  function setZone(i, z) {
    const raw = new Uint8Array(ZONE_SZ);
    wrU32(raw, 0, z.off); wrU32(raw, 4, z.n); wrU32(raw, 8, z.ls); wrU32(raw, 12, z.le);
    wrU16(raw, 16, z.sr); raw[18] = z.root; raw[19] = z.looped; raw[20] = z.idx; wrI16(raw, 22, z.pred);
    w.write(w.addr.zones + i * ZONE_SZ, raw);
  }
  function setName(i, name) {
    const raw = new Uint8Array(12);
    const s = name.slice(0, 11).toUpperCase();
    for (let k = 0; k < s.length; k++) raw[k] = s.charCodeAt(k);
    w.write(w.addr.insts + i * INST_SZ, raw);
  }
  function blobAt(off, len) { return w.read(w.addr.blob + off, len); }
  function setBlobAt(off, data) { w.write(w.addr.blob + off, data); }
  return { nInst, nZones, inst, zone, setZone, setName, blobAt, setBlobAt };
}

/* Replace instrument slot `slot` with packed roots [{adpcm, n, ls, le, sr, root, idx, pred}].
   Each slot zone keeps its fixed blob offset; n never grows past the next zone's offset. */
function replaceInstrument(bank, slot, name, roots) {
  const it = bank.inst(slot);
  const caps = [];
  for (let j = 0; j < it.nz; j++) {
    const z = bank.zone(it.z0 + j);
    caps.push((it.z0 + j + 1 < bank.nZones ? bank.zone(it.z0 + j + 1).off : z.off + Math.ceil(z.n / 2)) - z.off);
  }
  let truncated = 0;
  for (let j = 0; j < it.nz; j++) {
    const z = bank.zone(it.z0 + j);
    let best = roots[0], bd = 1e9;
    for (const r of roots) { const d = Math.abs(r.root - z.root); if (d < bd) { bd = d; best = r; } }
    if (roots.length <= it.nz && j < roots.length) best = roots[j];
    let data = best.adpcm, n = best.n, ls = best.ls, le = best.le;
    if (data.length > caps[j]) { data = data.subarray(0, caps[j]); n = Math.min(n, caps[j] * 2); truncated++; }
    bank.setBlobAt(z.off, data);
    bank.setZone(it.z0 + j, { off: z.off, n, ls: Math.min(ls, n - 1), le: Math.min(le, n - 1),
                              sr: best.sr, root: best.root, looped: best.looped === undefined ? 1 : best.looped,
                              idx: best.idx, pred: best.pred });
  }
  bank.setName(slot, name);
  return { name, zones: it.nz, dropped: Math.max(0, roots.length - it.nz), truncated };
}

if (typeof module !== "undefined") module.exports = { openBank, vbBank, replaceInstrument, exportedAddress };
