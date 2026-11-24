/* mp-core implementation. See mp_core.h. C99, no libc. Build: -ffp-contract=off -fno-builtin (build.sh). */
#include "mp_core.h"

#ifdef __wasm__
#define EXPORT __attribute__((visibility("default")))
void *memcpy(void *d, const void *s, unsigned long n) { uint8_t *a = d; const uint8_t *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int c, unsigned long n) { uint8_t *a = d; while (n--) *a++ = (uint8_t)c; return d; }
int memcmp(const void *x, const void *y, unsigned long n) { const uint8_t *a = x, *b = y; for (; n; n--, a++, b++) if (*a != *b) return *a - *b; return 0; }
#else
#define EXPORT
#endif
#define CP(d, s, n) mp_cp((d), (s), (n))
static void mp_cp(void *d, const void *s, int n) { uint8_t *a = d; const uint8_t *b = s; while (n-- > 0) *a++ = *b++; }
static void mp_zero(void *d, int n) { uint8_t *a = d; while (n-- > 0) *a++ = 0; }
static int mp_eq(const void *x, const void *y, int n) { const uint8_t *a = x, *b = y; while (n-- > 0) if (*a++ != *b++) return 0; return 1; }

static uint8_t g_io[MP_IO_BYTES] __attribute__((aligned(8)));
static double g_f64[MP_F64_N];
static uint8_t g_snap[MP_SNAP_MAX];
EXPORT uint32_t mp_version(void) { return MP_VERSION; }
EXPORT uint8_t *mp_io(void) { return g_io; }
EXPORT double *mp_f64(void) { return g_f64; }
EXPORT uint8_t *mp_snapbuf(void) { return g_snap; }
static int32_t *io32(void) { return (int32_t *)(void *)g_io; }

/* ---------------------------------------------------------------- hash + crc */
static uint32_t ha, hb;
static uint32_t fmix(uint32_t h) { h ^= h >> 16; h *= 0x85ebca6bu; h ^= h >> 13; h *= 0xc2b2ae35u; h ^= h >> 16; return h; }
EXPORT void mp_hash_begin(void) { ha = 2166136261u; hb = 0x9e3779b9u; }
static void hbyte(uint32_t b) { ha = (ha ^ b) * 16777619u; hb = (hb ^ (b + 0x7fu)) * 0x01000193u + (hb >> 15); }
EXPORT void mp_hash_u32(uint32_t v) { hbyte(v & 255); hbyte((v >> 8) & 255); hbyte((v >> 16) & 255); hbyte(v >> 24); }
static uint32_t f64lo(double v, uint32_t *hi) { union { double d; uint64_t u; } c; c.d = v; *hi = (uint32_t)(c.u >> 32); return (uint32_t)c.u; }
EXPORT void mp_hash_f64(double v) { uint32_t hi, lo = f64lo(v, &hi); mp_hash_u32(lo); mp_hash_u32(hi); }
static int32_t qround(double v, double scale) {
  double x = v * scale; x = x < 0 ? -(double)(int64_t)(-x + 0.5) : (double)(int64_t)(x + 0.5);
  if (x > 2147483647.0) x = 2147483647.0; if (x < -2147483648.0) x = -2147483648.0; return (int32_t)x;
}
EXPORT void mp_hash_f64q(double v, double scale) { mp_hash_u32((uint32_t)qround(v, scale)); }
EXPORT void mp_hash_f64s(int n, double scale) { int i; if (n > MP_F64_N) n = MP_F64_N; for (i = 0; i < n; i++) { if (scale == 0) mp_hash_f64(g_f64[i]); else mp_hash_f64q(g_f64[i], scale); } }
EXPORT void mp_hash_i32s(int n) { int i; if (n > MP_IO_BYTES / 4) n = MP_IO_BYTES / 4; for (i = 0; i < n; i++) mp_hash_u32((uint32_t)io32()[i]); }
EXPORT void mp_hash_bytes(int n) { int i; if (n > MP_IO_BYTES) n = MP_IO_BYTES; for (i = 0; i < n; i++) hbyte(g_io[i]); }
EXPORT uint32_t mp_hash_end(void) { return fmix(ha); }
EXPORT uint32_t mp_hash_end_hi(void) { return fmix(hb ^ (ha << 7)); }
static uint32_t crc_buf(const uint8_t *p, int n) {
  uint32_t c = 0xffffffffu; int i, k;
  for (i = 0; i < n; i++) { c ^= p[i]; for (k = 0; k < 8; k++) c = (c >> 1) ^ (0xedb88320u & (0u - (c & 1u))); }
  return ~c;
}
EXPORT uint32_t mp_crc32(int n) { return crc_buf(g_io, n > MP_IO_BYTES ? MP_IO_BYTES : n); }

/* ---------------------------------------------------------------- PCG32 */
static uint64_t pst = 0x853c49e6748fea9bULL, pinc = 0xda3e39cb94b95bdbULL; static uint32_t pcalls;
EXPORT uint32_t mp_rng_u32(void) {
  uint64_t old = pst; uint32_t xs, rot;
  pst = old * 6364136223846793005ULL + pinc;
  xs = (uint32_t)(((old >> 18u) ^ old) >> 27u); rot = (uint32_t)(old >> 59u); pcalls++;
  return (xs >> rot) | (xs << ((0u - rot) & 31u));
}
EXPORT void mp_rng_seed(uint32_t lo, uint32_t hi) {
  uint64_t seed = ((uint64_t)hi << 32) | lo;
  pst = 0; pinc = (0xda3e39cb94b95bdbULL << 1u) | 1u; pcalls = 0;
  mp_rng_u32(); pst += seed ^ 0x853c49e6748fea9bULL; mp_rng_u32(); pcalls = 0;
}
EXPORT double mp_rand(void) { uint32_t a = mp_rng_u32() >> 5, b = mp_rng_u32() >> 6; return ((double)a * 67108864.0 + (double)b) / 9007199254740992.0; }
EXPORT uint32_t mp_rng_calls(void) { return pcalls; }
static void put64(uint8_t *p, uint64_t v) { int i; for (i = 0; i < 8; i++) p[i] = (uint8_t)(v >> (8 * i)); }
static uint64_t get64(const uint8_t *p) { uint64_t v = 0; int i; for (i = 7; i >= 0; i--) v = (v << 8) | p[i]; return v; }
static void put32(uint8_t *p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24); }
static uint32_t get32(const uint8_t *p) { return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24); }
EXPORT void mp_rng_save(void) { put64(g_io, pst); put64(g_io + 8, pinc); put32(g_io + 16, pcalls); }
EXPORT void mp_rng_load(void) { pst = get64(g_io); pinc = get64(g_io + 8) | 1u; pcalls = get32(g_io + 16); }

/* ---------------------------------------------------------------- deterministic math */
#define PI 3.14159265358979323846
#define PIO2 1.57079632679489655800
static double kern_sin(double x) {
  const double S1 = -1.66666666666666324348e-01, S2 = 8.33333333332248946124e-03, S3 = -1.98412698298579493134e-04,
    S4 = 2.75573137070700676789e-06, S5 = -2.50507602534068634195e-08, S6 = 1.58969099521155010221e-10;
  double z = x * x, v = z * x, r = S2 + z * (S3 + z * (S4 + z * (S5 + z * S6)));
  return x + v * (S1 + z * r);
}
static double kern_cos(double x) {
  const double C1 = 4.16666666666666019037e-02, C2 = -1.38888888888741095749e-03, C3 = 2.48015872894767294178e-05,
    C4 = -2.75573143513906633035e-07, C5 = 2.08757232129817482790e-09, C6 = -1.13596475577881948265e-11;
  double z = x * x, r = z * (C1 + z * (C2 + z * (C3 + z * (C4 + z * (C5 + z * C6)))));
  return 1.0 - (0.5 * z - z * r);
}
/* reduce x to r in [-pi/4, pi/4] and quadrant n (mod 4) */
static int reduce(double x, double *r) {
  const double inv = 0.63661977236758134308, p1 = 1.57079632673412561417e+00, p1t = 6.07710050650619224932e-11;
  double k; int n;
  if (x > 1.0e5 || x < -1.0e5) { double t = x / (2.0 * PI); t = t < 0 ? -(double)(int64_t)(-t) : (double)(int64_t)t; x = x - t * (2.0 * PI); }
  k = x * inv; k = k < 0 ? -(double)(int64_t)(-k + 0.5) : (double)(int64_t)(k + 0.5);
  n = (int)(int64_t)k; *r = (x - k * p1) - k * p1t; return n & 3;
}
EXPORT double mp_sin(double x) {
  double r; int q; if (x != x || x > 1e300 || x < -1e300) return x - x;
  q = reduce(x, &r);
  switch (q) { case 0: return kern_sin(r); case 1: return kern_cos(r); case 2: return -kern_sin(r); default: return -kern_cos(r); }
}
EXPORT double mp_cos(double x) {
  double r; int q; if (x != x || x > 1e300 || x < -1e300) return x - x;
  q = reduce(x, &r);
  switch (q) { case 0: return kern_cos(r); case 1: return -kern_sin(r); case 2: return -kern_cos(r); default: return kern_sin(r); }
}
static double atan01(double t) {   /* t in [0,1] */
  double z, p; int i;
  t = t / (1.0 + mp_hypot(1.0, t)); t = t / (1.0 + mp_hypot(1.0, t));   /* two half-angle steps: t <= 0.199 */
  z = t * t; p = 0.0;
  for (i = 10; i >= 0; i--) p = p * z + ((i & 1) ? -1.0 : 1.0) / (double)(2 * i + 1);
  return 4.0 * t * p;
}
EXPORT double mp_atan2(double y, double x) {
  double ay, ax, a, r;
  if (x != x || y != y) return x + y;
  ay = y < 0 ? -y : y; ax = x < 0 ? -x : x;
  if (ax == 0 && ay == 0) return x < 0 || (x == 0 && 1.0 / x < 0) ? (y < 0 || 1.0 / y < 0 ? -PI : PI) : y;
  if (ay <= ax) { a = atan01(ay / ax); r = a; } else { a = atan01(ax / ay); r = PIO2 - a; }
  if (x < 0) r = PI - r;
  return y < 0 ? -r : r;
}
EXPORT double mp_hypot(double x, double y) { double z = x * x + y * y; return __builtin_sqrt(z); }
EXPORT double mp_log(double x) {
  union { double d; uint64_t u; } c; int e; double m, f, s, p;
  if (x != x || x < 0) return (x - x) / (x - x);
  if (x == 0) return -1.0 / 0.0;
  if (x > 1.7e308) return x;
  c.d = x; e = (int)((c.u >> 52) & 0x7ff);
  if (e == 0) { c.d = x * 18014398509481984.0; e = (int)((c.u >> 52) & 0x7ff) - 54; }
  e -= 1023; c.u = (c.u & 0x000fffffffffffffULL) | 0x3ff0000000000000ULL; m = c.d;
  if (m > 1.4142135623730951) { m *= 0.5; e += 1; }
  f = (m - 1.0) / (m + 1.0); s = f * f;
  p = 1.0 / 21.0; p = p * s + 1.0 / 19.0; p = p * s + 1.0 / 17.0; p = p * s + 1.0 / 15.0; p = p * s + 1.0 / 13.0;
  p = p * s + 1.0 / 11.0; p = p * s + 1.0 / 9.0; p = p * s + 1.0 / 7.0; p = p * s + 1.0 / 5.0; p = p * s + 1.0 / 3.0; p = p * s + 1.0;
  return (double)e * 0.693147180559945309417 + 2.0 * f * p;
}
EXPORT double mp_exp(double x) {
  double k, r, v; int n, i; union { double d; uint64_t u; } c;
  if (x != x) return x; if (x > 709.0) return 1.0 / 0.0; if (x < -745.0) return 0.0;
  k = x * 1.4426950408889634074; k = k < 0 ? -(double)(int64_t)(-k + 0.5) : (double)(int64_t)(k + 0.5);
  r = (x - k * 0.693147180369123816490) - k * 1.90821492927058770002e-10;
  { double t = 1.0, sum = 1.0; for (i = 1; i <= 13; i++) { t = t * r / (double)i; sum += t; } v = sum; }
  n = (int)k; if (n < -1000) n = -1000;
  if (n > 1023) { v *= 2.0; n -= 1; }
  if (n >= -1022) { c.u = (uint64_t)(n + 1023) << 52; return v * c.d; }
  c.u = (uint64_t)(n + 1023 + 100) << 52; return v * c.d * 7.888609052210118e-31;   /* 2^-100 */
}
EXPORT double mp_pow(double x, double y) {
  int n, i; double r = 1.0, b;
  if (y == 0) return 1.0;
  if (x != x || y != y) return x + y;
  if (y == (double)(int)y && y >= -64 && y <= 64) {   /* integer exponent: binary powering, fixed order */
    n = (int)y; if (n < 0) n = -n; b = x;
    for (i = 0; i < 7; i++) { if (n & 1) r *= b; b *= b; n >>= 1; }
    return y < 0 ? 1.0 / r : r;
  }
  if (x <= 0) return (x - x) / (x - x);
  return mp_exp(y * mp_log(x));
}

/* ---------------------------------------------------------------- varints, commands, packets */
static int wv(uint8_t *p, int at, int cap, uint32_t v) { while (v >= 128) { if (at >= cap) return -1; p[at++] = (uint8_t)(v | 128); v >>= 7; } if (at >= cap) return -1; p[at++] = (uint8_t)v; return at; }
static int rv(const uint8_t *p, int *at, int len, uint32_t *v) { uint32_t r = 0; int sh = 0; while (*at < len && sh < 35) { uint8_t b = p[(*at)++]; r |= (uint32_t)(b & 127) << sh; if (!(b & 128)) { *v = r; return 1; } sh += 7; } return 0; }
static uint32_t zz(int32_t v) { return ((uint32_t)v << 1) ^ (uint32_t)(v >> 31); }
static int32_t unzz(uint32_t u) { return (int32_t)(u >> 1) ^ -(int32_t)(u & 1); }

typedef struct { int32_t turn; uint16_t len, ncmd; uint8_t data[MP_TURN_BYTES]; } Slot;
static Slot slots[MP_MAXSEATS][MP_RING];
static int n_seats = 2, my_seat = 0, delay = 2, tpt = 3;
static int cur_turn, tick_in_turn, g_tick, announced, closed_to, stall;
static uint32_t applied_id[MP_MAXSEATS], next_id = 1;
static int epoch, relay_mode;
static struct { int32_t turn; uint16_t len; uint8_t data[MP_TURN_BYTES + 8]; } own_ring[MP_RING];   /* relay mode: our own payloads, for a resend after a reconnect */
static uint8_t pend[MP_TURN_BYTES]; static int pend_len, pend_n;
static uint8_t outp[MP_IO_BYTES / 2]; static int outlen;
static uint8_t outpay[MP_TURN_BYTES + 8]; static int outpay_len, out_turn_n = -1; static uint32_t out_last_id;   /* relay mode: the payload of the last closed turn */
/* open-turn iteration cursor */
static int it_seat, it_off, it_left;
/* hashes */
typedef struct { int32_t turn; uint32_t lo[MP_MAXSEATS], hi[MP_MAXSEATS]; uint8_t have; } HRec;
static HRec hrec[64]; static int bad_turn = -1, bad_seat = -1; static uint32_t last_aux, last_ack;
static int hash_marked;

static Slot *slot(int seat, int turn) { return &slots[seat][turn & (MP_RING - 1)]; }
static int validate_cmds(const uint8_t *p, int len, int ncmd) {
  int at = 0, i, a; uint32_t v;   /* argc is bounded by MP_MAX_ARGS: a peer cannot make the decoder read past the io words */
  for (i = 0; i < ncmd; i++) {
    if (at >= len) return 0; at++;                          /* type */
    if (!rv(p, &at, len, &v)) return 0;                      /* id */
    if (at >= len) return 0; a = p[at++];                    /* argc */
    if (a > MP_MAX_ARGS) return 0;
    while (a--) if (!rv(p, &at, len, &v)) return 0;
  }
  return at == len;
}
EXPORT int mp_tb_put(int seat, int turn, int ncmd, int len) {
  Slot *s; if (seat < 0 || seat >= n_seats) return MP_SEAT;
  if (len < 0 || len > MP_TURN_BYTES || ncmd < 0) return MP_BIG;
  if (turn < cur_turn) return MP_OLD;
  if (turn >= cur_turn + MP_RING) return MP_FAR;
  if (!validate_cmds(g_io, len, ncmd)) return MP_BAD;
  s = slot(seat, turn);
  if (s->turn == turn) return (s->len == len && s->ncmd == ncmd && mp_eq(s->data, g_io, len)) ? MP_DUP : MP_CONFLICT;
  s->turn = turn; s->len = (uint16_t)len; s->ncmd = (uint16_t)ncmd; CP(s->data, g_io, len); return MP_OK;
}
EXPORT int mp_tb_have(int turn) { int i; for (i = 0; i < n_seats; i++) if (slot(i, turn)->turn != turn) return 0; return 1; }

static void fill_empty(int turn) { int i; for (i = 0; i < n_seats; i++) { Slot *s = slot(i, turn); if (s->turn != turn) { s->turn = turn; s->len = 0; s->ncmd = 0; } } }
EXPORT void mp_run_init(int seats, int local_seat, int delay_turns, int ticks_per_turn) {
  int i, j;
  n_seats = seats < 1 ? 1 : seats > MP_MAXSEATS ? MP_MAXSEATS : seats; my_seat = local_seat; delay = delay_turns < 1 ? 1 : delay_turns > 8 ? 8 : delay_turns;
  tpt = ticks_per_turn < 1 ? 1 : ticks_per_turn; cur_turn = tick_in_turn = g_tick = announced = stall = 0; epoch = 0; pend_len = pend_n = 0; next_id = 1; outlen = 0;
  for (i = 0; i < MP_MAXSEATS; i++) { applied_id[i] = 0; for (j = 0; j < MP_RING; j++) slots[i][j].turn = -1; }
  for (i = 0; i < 64; i++) hrec[i].turn = -1;
  bad_turn = bad_seat = -1; hash_marked = -1; relay_mode = 0;
  for (i = 0; i < MP_RING; i++) own_ring[i].turn = -1;
  for (i = 0; i < delay; i++) fill_empty(i);   /* turns 0..delay-1 are empty for everyone, no network needed */
  closed_to = delay - 1;
}
/* Resume at `turn` after a snapshot resync (both sides call it with the same turn and a new epoch): slots are cleared, turns turn..turn+delay-1 are empty for everyone. Command ids keep counting. */
EXPORT void mp_run_seek(int turn, int new_epoch) {
  int i, j;
  for (i = 0; i < MP_MAXSEATS; i++) { applied_id[i] = 0; for (j = 0; j < MP_RING; j++) slots[i][j].turn = -1; }
  for (i = 0; i < 64; i++) hrec[i].turn = -1;
  epoch = new_epoch & 255; cur_turn = turn; tick_in_turn = 0; announced = 0; stall = 0; pend_len = pend_n = 0; outlen = 0; bad_turn = bad_seat = -1; hash_marked = turn;
  for (i = 0; i < delay; i++) fill_empty(turn + i);
  closed_to = turn + delay - 1;
}
EXPORT int mp_epoch(void) { return epoch; }
EXPORT int mp_cmd(int type, int argc) {
  int at = pend_len, i;
  if (argc < 0 || argc > MP_MAX_ARGS) return -1;
  if (at >= MP_TURN_BYTES) return -1;
  pend[at++] = (uint8_t)type; at = wv(pend, at, MP_TURN_BYTES, next_id); if (at < 0 || at >= MP_TURN_BYTES) return -1;
  pend[at++] = (uint8_t)argc;
  for (i = 0; i < argc; i++) { at = wv(pend, at, MP_TURN_BYTES, zz(io32()[i])); if (at < 0) return -1; }
  pend_len = at; pend_n++; return (int)next_id++;
}
/* TURN packet: 'M', (ver<<4|kind), seat, turn varint, ncmd varint, cmds..., crc16 (low half of crc32) */
static int build_turn(uint8_t *o, int cap, int seat, int turn, int ncmd, const uint8_t *cmds, int len) {
  int at = 0; uint32_t c;
  if (cap < len + 16) return -1;
  o[at++] = 'M'; o[at++] = (uint8_t)((MP_VERSION << 4) | MP_K_TURN); o[at++] = (uint8_t)epoch; o[at++] = (uint8_t)seat;
  at = wv(o, at, cap, (uint32_t)turn); at = wv(o, at, cap, (uint32_t)ncmd); CP(o + at, cmds, len); at += len;
  c = crc_buf(o, at); o[at++] = (uint8_t)c; o[at++] = (uint8_t)(c >> 8); return at;
}
static void close_local(void) {
  int t = cur_turn + delay; Slot *s;
  if (t <= closed_to) return;
  /* a gap left by a delay increase was filled empty at apply time; otherwise this turn is ours to close */
  s = slot(my_seat, t);
  /* relay mode: our own commands come back in the relay's TURNS record (it may have emptied them: cmdSeq rule, ignored resend), so we never fill our own slot */
  if (!relay_mode && s->turn != t) { s->turn = t; s->len = (uint16_t)pend_len; s->ncmd = (uint16_t)pend_n; CP(s->data, pend, pend_len); }
  closed_to = t;
  { int at = wv(outpay, 0, (int)sizeof outpay, (uint32_t)pend_n); CP(outpay + at, pend, pend_len); outpay_len = at + pend_len; out_turn_n = t; out_last_id = next_id - 1;
    own_ring[t & (MP_RING - 1)].turn = t; own_ring[t & (MP_RING - 1)].len = (uint16_t)outpay_len; CP(own_ring[t & (MP_RING - 1)].data, outpay, outpay_len); }
  outlen = build_turn(outp, (int)sizeof outp, my_seat, t, pend_n, pend, pend_len); pend_len = pend_n = 0;
}
EXPORT int mp_run_poll(void) {
  int f = MP_R_TICK;
  if (tick_in_turn == 0) {
    if (!mp_tb_have(cur_turn)) return MP_R_WAIT;
    if (!announced) {
      announced = 1; f |= MP_R_TURN; it_seat = 0; it_off = 0; it_left = slot(0, cur_turn)->ncmd; stall = 0;
      close_local(); if (outlen > 0) f |= MP_R_PACKET;
    }
  }
  return f;
}
/* ---- relay mode (docs/mp/PROTOCOL.md): the relay merges turns, the client sends one payload per turn and applies the relay's TURNS records ---- */
EXPORT int mp_payload_take(void) { CP(g_io, outpay, outpay_len); return outpay_len; }   /* after MP_R_PACKET: the opaque payload (varint ncmd + commands) to put in the TURN frame */
EXPORT int mp_payload_turn(void) { return out_turn_n; }
EXPORT int mp_payload_get(int turn) { int i = turn & (MP_RING - 1); if (own_ring[i].turn != turn) return -1; CP(g_io, own_ring[i].data, own_ring[i].len); return own_ring[i].len; }   /* resend our payload for a turn (reconnect) */
EXPORT void mp_run_relay(int on) { relay_mode = on ? 1 : 0; }   /* call right after mp_run_init */
/* relay mode after a snapshot load: the state is the START of `turn`; the relay replays real payloads from there, so nothing is filled; we have already submitted turns < expect */
EXPORT void mp_run_relay_resume(int turn, int expect, int new_epoch) {
  int i, j;
  for (i = 0; i < MP_MAXSEATS; i++) { applied_id[i] = 0; for (j = 0; j < MP_RING; j++) slots[i][j].turn = -1; }
  for (i = 0; i < 64; i++) hrec[i].turn = -1;
  epoch = new_epoch & 255; cur_turn = turn; tick_in_turn = 0; announced = 0; stall = 0; outlen = 0; bad_turn = bad_seat = -1; hash_marked = turn; closed_to = expect - 1;
  /* The delay turns at the very start of a match (0..firstTurn-1) are implicit: they are never sent and the relay
     never replays them, so both seats' empty slots must exist here or mp_tb_have() fails and the match never runs a
     single tick (measured 2026-11-23: both clients sat at turn 0 with zero packets for minutes). A mid-match resync
     starts at a real turn and must stay unfilled: the relay replays its payloads from there. */
  if (turn == 0) for (i = turn; i < expect && i < delay; i++) fill_empty(i);
}
EXPORT uint32_t mp_payload_cmdseq(void) { return out_last_id; }                       /* the TURN frame's cmdSeq (id of the last command issued so far) */
EXPORT int mp_payload_in(int seat, int turn, int len) {                                /* a seat's payload from a TURNS record, bytes in mp_io() */
  int at = 0; uint32_t n; if (len < 0 || len > MP_TURN_BYTES + 8) return MP_BIG;
  if (len == 0) { return mp_tb_put(seat, turn, 0, 0); }
  if (!rv(g_io, &at, len, &n)) return MP_BAD;
  CP(g_io, g_io + at, len - at); return mp_tb_put(seat, turn, (int)n, len - at);
}
EXPORT int mp_pkt_take(void) { int n = outlen; if (n > 0) { CP(g_io, outp, n); outlen = 0; } return n; }
EXPORT int mp_turn_next(void) {
  while (it_seat < n_seats) {
    Slot *s = slot(it_seat, cur_turn);
    while (it_left > 0) {
      int at = it_off, a, i; uint32_t id, v, type; int32_t *o = io32();
      type = s->data[at++]; rv(s->data, &at, s->len, &id); a = s->data[at++];
      o[0] = it_seat; o[1] = (int32_t)type; o[2] = (int32_t)id; o[3] = a;
      for (i = 0; i < a; i++) { rv(s->data, &at, s->len, &v); o[4 + i] = unzz(v); }
      it_off = at; it_left--;
      if (id <= applied_id[it_seat]) continue;           /* a re-sent command is never applied twice */
      applied_id[it_seat] = id;
      if (type == MP_CMD_DELAY && a >= 1) {              /* handled in the core so every client changes together */
        int nd = o[4]; if (nd < 1) nd = 1; if (nd > 8) nd = 8;
        if (relay_mode) nd = delay;                        /* relay mode: the relay owns the delay (it accepts only turn == expected) */
        if (nd > delay) { int t; for (t = cur_turn + delay + 1; t <= cur_turn + nd; t++) fill_empty(t); if (closed_to < cur_turn + nd) closed_to = cur_turn + nd; }
        delay = nd;
      }
      return a;
    }
    it_seat++; it_off = 0; if (it_seat < n_seats) it_left = slot(it_seat, cur_turn)->ncmd;
  }
  return -1;
}
EXPORT void mp_run_tick_done(void) {
  g_tick++; tick_in_turn++;
  if (tick_in_turn >= tpt) { tick_in_turn = 0; cur_turn++; announced = 0; }
}
EXPORT int mp_run_turn(void) { return cur_turn; }
EXPORT int mp_run_at_boundary(void) { return tick_in_turn == 0 && !announced; }   /* safe point for a snapshot: before a turn's commands are applied */
EXPORT int mp_run_tick(void) { return g_tick; }
EXPORT int mp_run_delay(void) { return delay; }
EXPORT int mp_run_hash_due(int every) {
  if (every < 1 || tick_in_turn != 0 || cur_turn == 0 || cur_turn == hash_marked) return 0;
  if (cur_turn % every) return 0; hash_marked = cur_turn; return 1;
}
EXPORT void mp_run_stall(int dt) { stall += dt; }
EXPORT int mp_stall_ms(void) { return stall; }
EXPORT int mp_sched_delay(int rtt, int jit, int turn_ms) {
  int need = (rtt / 2 + 2 * jit + turn_ms - 1) / (turn_ms < 1 ? 1 : turn_ms) + 1;
  return need < 2 ? 2 : need > 8 ? 8 : need;
}
EXPORT int mp_pkt_turn(int seat, int turn) {
  Slot *s; int n; if (seat < 0 || seat >= n_seats) return -1;
  s = slot(seat, turn); if (s->turn != turn) return -1;
  n = build_turn(g_io, MP_IO_BYTES, seat, turn, s->ncmd, s->data, s->len); return n;
}

/* ---------------------------------------------------------------- hashes */
static HRec *hr(int turn, int create) { HRec *h = &hrec[turn & 63]; if (h->turn != turn) { if (!create) return 0; h->turn = turn; h->have = 0; } return h; }
static void check_turn(int turn) {
  HRec *h = hr(turn, 0); int i, j; if (!h) return;
  for (i = 0; i < n_seats; i++) if (h->have & (1 << i)) for (j = i + 1; j < n_seats; j++) if ((h->have & (1 << j)) && (h->lo[i] != h->lo[j] || h->hi[i] != h->hi[j])) {
    if (bad_turn < 0 || turn < bad_turn) { bad_turn = turn; bad_seat = (i == my_seat) ? j : i; } }
}
static void put_hash(int seat, int turn, uint32_t lo, uint32_t hi) { HRec *h = hr(turn, 1); h->lo[seat] = lo; h->hi[seat] = hi; h->have |= (uint8_t)(1 << seat); check_turn(turn); }
EXPORT void mp_desync_reset(void) { bad_turn = bad_seat = -1; }
EXPORT int mp_desync_turn(void) { return bad_turn; }
EXPORT int mp_desync_seat(void) { return bad_seat; }
EXPORT int mp_hash_known(int turn) { HRec *h = hr(turn, 0); int i; if (!h) return 0; for (i = 0; i < n_seats; i++) if (!(h->have & (1 << i))) return 0; return bad_turn < 0 || turn < bad_turn; }
EXPORT int mp_pkt_hash(int turn, uint32_t lo, uint32_t hi) {
  int at = 0; uint32_t c; uint8_t *o = g_io;
  o[at++] = 'M'; o[at++] = (uint8_t)((MP_VERSION << 4) | MP_K_HASH); o[at++] = (uint8_t)epoch; o[at++] = (uint8_t)my_seat; at = wv(o, at, 64, (uint32_t)turn);
  put32(o + at, lo); at += 4; put32(o + at, hi); at += 4; c = crc_buf(o, at); o[at++] = (uint8_t)c; o[at++] = (uint8_t)(c >> 8);
  put_hash(my_seat, turn, lo, hi); return at;
}
EXPORT int mp_pkt_ping(uint32_t token, int pong) {
  int at = 0; uint32_t c; uint8_t *o = g_io;
  o[at++] = 'M'; o[at++] = (uint8_t)((MP_VERSION << 4) | (pong ? MP_K_PONG : MP_K_PING)); put32(o + at, token); at += 4; put32(o + at, (uint32_t)cur_turn); at += 4;   /* + the next turn this seat needs (ack) */
  c = crc_buf(o, at); o[at++] = (uint8_t)c; o[at++] = (uint8_t)(c >> 8); return at;
}

/* ---------------------------------------------------------------- snapshot framing */
static int snap_len, snap_n, snap_crc, snap_have; static uint8_t snap_bm[MP_SNAP_MAX / MP_SNAP_CHUNK / 8 + 1];
EXPORT void mp_snap_reset(void) { snap_len = snap_n = snap_have = 0; mp_zero(snap_bm, (int)sizeof snap_bm); }
EXPORT int mp_snap_seal(int len) {
  if (len < 0 || len > MP_SNAP_MAX) return -1;
  snap_len = len; snap_n = (len + MP_SNAP_CHUNK - 1) / MP_SNAP_CHUNK; snap_crc = (int)crc_buf(g_snap, len); return snap_n;
}
/* SNAP chunk: 'M', ver|3, idx u16, n u16, total u32, crc u32, plen u16, payload, crc16 */
EXPORT int mp_snap_pkt(int idx) {
  int at = 0, off = idx * MP_SNAP_CHUNK, pl; uint32_t c; uint8_t *o = g_io;
  if (idx < 0 || idx >= snap_n) return -1;
  pl = snap_len - off; if (pl > MP_SNAP_CHUNK) pl = MP_SNAP_CHUNK;
  o[at++] = 'M'; o[at++] = (uint8_t)((MP_VERSION << 4) | MP_K_SNAP); o[at++] = (uint8_t)idx; o[at++] = (uint8_t)(idx >> 8); o[at++] = (uint8_t)snap_n; o[at++] = (uint8_t)(snap_n >> 8);
  put32(o + at, (uint32_t)snap_len); at += 4; put32(o + at, (uint32_t)snap_crc); at += 4; o[at++] = (uint8_t)pl; o[at++] = (uint8_t)(pl >> 8);
  CP(o + at, g_snap + off, pl); at += pl; c = crc_buf(o, at); o[at++] = (uint8_t)c; o[at++] = (uint8_t)(c >> 8); return at;
}
static int snap_in(const uint8_t *p, int len) {
  int at = 2, idx, n, tot, pl, off; uint32_t crc;
  if (len < 16) return -3;
  idx = p[at] | (p[at + 1] << 8); n = p[at + 2] | (p[at + 3] << 8); tot = (int)get32(p + at + 4); crc = get32(p + at + 8); pl = p[at + 12] | (p[at + 13] << 8); at += 14;
  if (tot < 0 || tot > MP_SNAP_MAX || n != (tot + MP_SNAP_CHUNK - 1) / MP_SNAP_CHUNK || idx >= n || pl > MP_SNAP_CHUNK || at + pl + 2 != len) return -3;
  if (snap_n != n || snap_len != tot || (uint32_t)snap_crc != crc) { mp_snap_reset(); snap_len = tot; snap_n = n; snap_crc = (int)crc; }
  off = idx * MP_SNAP_CHUNK; if (pl != (tot - off < MP_SNAP_CHUNK ? tot - off : MP_SNAP_CHUNK)) return -3;
  if (!(snap_bm[idx >> 3] & (1 << (idx & 7)))) { snap_bm[idx >> 3] |= (uint8_t)(1 << (idx & 7)); snap_have++; CP(g_snap + off, p + at, pl); }
  return MP_K_SNAP;
}
EXPORT int mp_snap_missing(void) { int i; if (!snap_n) return 0; for (i = 0; i < snap_n; i++) if (!(snap_bm[i >> 3] & (1 << (i & 7)))) return i; return -1; }
EXPORT int mp_snap_len(void) { return snap_len; }
EXPORT int mp_snap_done(void) { return snap_n > 0 && snap_have == snap_n && crc_buf(g_snap, snap_len) == (uint32_t)snap_crc; }

/* ---------------------------------------------------------------- packet in */
EXPORT uint32_t mp_pkt_aux(void) { return last_aux; }
EXPORT uint32_t mp_pkt_ack(void) { return last_ack; }
EXPORT int mp_pkt_in(int len) {
  int at, seat, turn_i, ncmd, st, kind; uint32_t turn, nc, c, want; const uint8_t *p = g_io;
  if (len < 5 || len > MP_IO_BYTES) return -3;
  if (p[0] != 'M' || (p[1] >> 4) != MP_VERSION) return -1;
  c = crc_buf(p, len - 2); want = (uint32_t)p[len - 2] | ((uint32_t)p[len - 1] << 8);
  if ((c & 0xffff) != want) return -2;
  kind = p[1] & 15;
  switch (kind) {
    case MP_K_TURN: {
      at = 2; if (p[at++] != (uint8_t)epoch) return 100 + MP_OLD; seat = p[at++];
      if (!rv(p, &at, len - 2, &turn) || !rv(p, &at, len - 2, &nc)) return -3;
      turn_i = (int)turn; ncmd = (int)nc;
      { int clen = len - 2 - at; if (clen < 0 || clen > MP_TURN_BYTES) return -4 - MP_BIG; CP(g_io, g_io + at, clen); st = mp_tb_put(seat, turn_i, ncmd, clen); }
      return st == MP_OK ? MP_K_TURN : st == MP_DUP ? 100 + MP_DUP : -4 - st;
    }
    case MP_K_HASH: {
      at = 2; if (p[at++] != (uint8_t)epoch) return 100 + MP_OLD; seat = p[at++]; if (seat >= n_seats || !rv(p, &at, len - 2, &turn) || at + 8 != len - 2) return -3;
      put_hash(seat, (int)turn, get32(p + at), get32(p + at + 4)); return MP_K_HASH;
    }
    case MP_K_SNAP: return snap_in(p, len);
    case MP_K_PING: case MP_K_PONG: if (len != 12) return -3; last_aux = get32(p + 2); last_ack = get32(p + 6); return kind;
    default: return -3;
  }
}
