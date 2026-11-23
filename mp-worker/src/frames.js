// @ts-check
// Binary frames for turn data (all integers little-endian). The relay never looks inside `payload`:
// it is the opaque command packet produced by the client's C codec (mp-core).
// JSON text frames carry control messages. See docs/mp/PROTOCOL.md.

export const F_TURN = 0x01; // client -> relay
export const F_TURNS = 0x02; // relay -> client
export const F_SNAPSHOT = 0x03; // both directions (host -> relay -> guest)

export const NO_HASH = 0xffffffff;
export const NO_RTT = 0xffff;
export const TURN_HDR = 19; // type(1) n(4) ack1(4) cmdSeq(4) rtt(2) hashTurn(4)

/**
 * @typedef {{n:number, ack1:number, cmdSeq:number, rtt:number, hashTurn:number, hash:Uint8Array|null, payload:Uint8Array}} TurnFrame
 */

/** @param {{n:number, ack?:number, cmdSeq?:number, rtt?:number, hashTurn?:number, hash?:Uint8Array, payload?:Uint8Array}} t */
export function encodeTurn(t) {
  const payload = t.payload || new Uint8Array(0);
  const hasHash = t.hashTurn !== undefined && t.hash;
  const out = new Uint8Array(TURN_HDR + (hasHash ? 8 : 0) + payload.length);
  const dv = new DataView(out.buffer);
  out[0] = F_TURN;
  dv.setUint32(1, t.n, true);
  dv.setUint32(5, (t.ack === undefined ? -1 : t.ack) + 1, true); // ack1 = lastApplied+1, 0 = none
  dv.setUint32(9, t.cmdSeq || 0, true);
  dv.setUint16(13, t.rtt === undefined ? NO_RTT : Math.min(t.rtt, 0xfffe), true);
  dv.setUint32(15, hasHash ? /** @type {number} */ (t.hashTurn) : NO_HASH, true);
  let o = TURN_HDR;
  if (hasHash) {
    out.set(/** @type {Uint8Array} */ (t.hash).subarray(0, 8), o);
    o += 8;
  }
  out.set(payload, o);
  return out;
}

/** @param {Uint8Array} b @returns {TurnFrame|null} */
export function decodeTurn(b) {
  if (b.length < TURN_HDR || b[0] !== F_TURN) return null;
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
  const hashTurn = dv.getUint32(15, true);
  const hasHash = hashTurn !== NO_HASH;
  if (b.length < TURN_HDR + (hasHash ? 8 : 0)) return null;
  const o = TURN_HDR + (hasHash ? 8 : 0);
  return {
    n: dv.getUint32(1, true),
    ack1: dv.getUint32(5, true),
    cmdSeq: dv.getUint32(9, true),
    rtt: dv.getUint16(13, true),
    hashTurn: hasHash ? hashTurn : NO_HASH,
    hash: hasHash ? b.slice(TURN_HDR, TURN_HDR + 8) : null,
    payload: b.slice(o),
  };
}

/** @param {{n:number,h:Uint8Array,g:Uint8Array}[]} recs */
export function encodeTurns(recs) {
  let size = 3;
  for (const r of recs) size += 8 + r.h.length + r.g.length;
  const out = new Uint8Array(size);
  const dv = new DataView(out.buffer);
  out[0] = F_TURNS;
  dv.setUint16(1, recs.length, true);
  let o = 3;
  for (const r of recs) {
    dv.setUint32(o, r.n, true);
    dv.setUint16(o + 4, r.h.length, true);
    dv.setUint16(o + 6, r.g.length, true);
    out.set(r.h, o + 8);
    out.set(r.g, o + 8 + r.h.length);
    o += 8 + r.h.length + r.g.length;
  }
  return out;
}

/** @param {Uint8Array} b @returns {{n:number,host:Uint8Array,guest:Uint8Array,h:Uint8Array,g:Uint8Array}[]|null} */
export function decodeTurns(b) {
  if (b.length < 3 || b[0] !== F_TURNS) return null;
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
  const cnt = dv.getUint16(1, true);
  const out = [];
  let o = 3;
  for (let i = 0; i < cnt; i++) {
    if (o + 8 > b.length) return null;
    const n = dv.getUint32(o, true);
    const hl = dv.getUint16(o + 4, true);
    const gl = dv.getUint16(o + 6, true);
    if (o + 8 + hl + gl > b.length) return null;
    const host = b.slice(o + 8, o + 8 + hl), guest = b.slice(o + 8 + hl, o + 8 + hl + gl);
    // {n, host, guest} is the shape PE_MP.turns() takes (ARCH doc); h/g are kept as short aliases
    out.push({ n, host, guest, h: host, g: guest });
    o += 8 + hl + gl;
  }
  return out;
}

export function encodeSnapshot(/** @type {number} */ turn, /** @type {Uint8Array} */ data) {
  const out = new Uint8Array(5 + data.length);
  out[0] = F_SNAPSHOT;
  new DataView(out.buffer).setUint32(1, turn, true);
  out.set(data, 5);
  return out;
}
export function decodeSnapshot(/** @type {Uint8Array} */ b) {
  if (b.length < 5 || b[0] !== F_SNAPSHOT) return null;
  return { turn: new DataView(b.buffer, b.byteOffset, b.byteLength).getUint32(1, true), data: b.slice(5) };
}
