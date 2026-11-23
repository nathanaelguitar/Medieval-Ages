/* Lockstep building blocks as freestanding C99 -> wasm32 (no libc). Benchmark prototype for docs/mp/C_WASM_VS_JS.md.
 * Deliberately NOT mp-core: these are the generic pieces any lockstep design needs, written the simplest way, to
 * measure what C-wasm buys over the equivalent JS. Float rules: only + - * / and comparisons (no libm), so the
 * results are bit-identical on every engine (build with -ffp-contract=off). */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef int i32; typedef unsigned long long u64;
#define EXPORT __attribute__((visibility("default")))

/* ------------------------------------------------------------------ canonical state buffer + hashes */
static u8 g_buf[1 << 20];            /* 1 MiB: 64k records of 16 bytes (x i32, y i32, hp i16, team u8, type u8, order u16, target u16) */
EXPORT u8 *buf_ptr(void) { return g_buf; }
EXPORT u32 buf_cap(void) { return sizeof g_buf; }

EXPORT u32 fnv1a_bytes(u32 n) {      /* FNV-1a 32, byte at a time (the textbook version) */
  u32 h = 2166136261u;
  for (u32 i = 0; i < n; i++) { h ^= g_buf[i]; h *= 16777619u; }
  return h;
}
EXPORT u32 fnv1a_words(u32 nwords) { /* word-at-a-time variant: h=(h^w)*prime; h^=h>>15 */
  const u32 *w = (const u32 *)g_buf; u32 h = 2166136261u;
  for (u32 i = 0; i < nwords; i++) { h ^= w[i]; h *= 16777619u; h ^= h >> 15; }
  return h;
}
static inline u32 rotl(u32 x, int r) { return (x << r) | (x >> (32 - r)); }
#define P1 2654435761u
#define P2 2246822519u
#define P3 3266489917u
#define P4 668265263u
#define P5 374761393u
EXPORT u32 xxh32(u32 len) {          /* XXH32, seed 0, len must be a multiple of 16 (record buffers are) */
  const u32 *p = (const u32 *)g_buf; u32 v1 = P1 + P2, v2 = P2, v3 = 0, v4 = 0u - P1;
  for (u32 i = 0; i < len / 16; i++, p += 4) {
    v1 = rotl(v1 + p[0] * P2, 13) * P1; v2 = rotl(v2 + p[1] * P2, 13) * P1;
    v3 = rotl(v3 + p[2] * P2, 13) * P1; v4 = rotl(v4 + p[3] * P2, 13) * P1;
  }
  u32 h = rotl(v1, 1) + rotl(v2, 7) + rotl(v3, 12) + rotl(v4, 18) + len;
  h ^= h >> 15; h *= P2; h ^= h >> 13; h *= P3; h ^= h >> 16;
  return h;
}

/* ------------------------------------------------------------------ command codec */
typedef struct { u8 kind, player; u16 n; u32 tick; i32 tx, ty; u16 ids[8]; } Cmd; /* 32 bytes */
static Cmd g_cmd[512], g_cmd2[512];
static u8 g_wire[512 * 32];
EXPORT Cmd *cmd_ptr(void) { return g_cmd; }
EXPORT Cmd *cmd2_ptr(void) { return g_cmd2; }
EXPORT u8 *wire_ptr(void) { return g_wire; }
static inline void le16(u8 *p, u32 v) { p[0] = v; p[1] = v >> 8; }
static inline void le32(u8 *p, u32 v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }
static inline u32 rd16(const u8 *p) { return p[0] | (p[1] << 8); }
static inline u32 rd32(const u8 *p) { return p[0] | (p[1] << 8) | (p[2] << 16) | ((u32)p[3] << 24); }
EXPORT u32 encode_batch(u32 count) { /* wire: kind,player,n(le16),tick(le32),tx(le32),ty(le32), n*le16 ids */
  u8 *o = g_wire;
  for (u32 i = 0; i < count; i++) {
    const Cmd *c = &g_cmd[i];
    o[0] = c->kind; o[1] = c->player; le16(o + 2, c->n); le32(o + 4, c->tick); le32(o + 8, (u32)c->tx); le32(o + 12, (u32)c->ty);
    o += 16; for (u32 k = 0; k < c->n; k++, o += 2) le16(o, c->ids[k]);
  }
  return (u32)(o - g_wire);
}
EXPORT u32 decode_batch(u32 bytes) {
  const u8 *p = g_wire, *end = g_wire + bytes; u32 count = 0;
  while (p + 16 <= end && count < 512) {
    Cmd *c = &g_cmd2[count++];
    c->kind = p[0]; c->player = p[1]; c->n = rd16(p + 2); c->tick = rd32(p + 4); c->tx = (i32)rd32(p + 8); c->ty = (i32)rd32(p + 12);
    p += 16; for (u32 k = 0; k < c->n && k < 8; k++, p += 2) c->ids[k] = rd16(p);
  }
  return count;
}

/* ------------------------------------------------------------------ turn buffer: canonical order + hash */
EXPORT u32 turn_sort_hash(u32 count) { /* order commands by (player, tick&0xff, arrival index): insertion sort on keys, then FNV-1a of the sorted records */
  u32 key[512];
  for (u32 i = 0; i < count; i++) key[i] = ((u32)g_cmd[i].player << 24) | ((g_cmd[i].tick & 0xff) << 16) | i;
  for (u32 i = 1; i < count; i++) { u32 v = key[i], j = i; while (j > 0 && key[j - 1] > v) { key[j] = key[j - 1]; j--; } key[j] = v; }
  u32 h = 2166136261u;
  for (u32 i = 0; i < count; i++) { const u8 *b = (const u8 *)&g_cmd[key[i] & 0xffff]; for (u32 k = 0; k < sizeof(Cmd); k++) { h ^= b[k]; h *= 16777619u; } }
  return h;
}

/* ------------------------------------------------------------------ RNG */
static u32 s0 = 0x9e3779b9u, s1 = 0x243f6a88u, s2 = 0xb7e15162u, s3 = 0xdeadbeefu;
EXPORT void rng_seed(u32 a) { s0 = a ^ 0x9e3779b9u; s1 = a * 2654435761u + 1; s2 = a ^ 0xb7e15162u; s3 = a * 40503u + 7; }
EXPORT u32 rng_next(void) { /* xoshiro128** */
  u32 r = rotl(s1 * 5, 7) * 9, t = s1 << 9;
  s2 ^= s0; s3 ^= s1; s1 ^= s2; s0 ^= s3; s2 ^= t; s3 = rotl(s3, 11);
  return r;
}
EXPORT u32 rng_bulk(u32 n) { u32 acc = 0; for (u32 i = 0; i < n; i++) acc += rng_next(); return acc; }
EXPORT u32 rng_range_bulk(u32 n, u32 range) { u32 acc = 0; for (u32 i = 0; i < n; i++) acc += (u32)(((u64)rng_next() * range) >> 32); return acc; }

/* ------------------------------------------------------------------ deterministic math (+ - * / only) */
#define TWO_PI 6.283185307179586
#define PI 3.141592653589793
#define HALF_PI 1.5707963267948966
static inline double dfloor(double v) { double t = (double)(long long)v; return t > v ? t - 1.0 : t; }
EXPORT double dsin(double x) {
  double k = dfloor(x * (1.0 / TWO_PI) + 0.5), r = x - k * TWO_PI;
  if (r > HALF_PI) r = PI - r; else if (r < -HALF_PI) r = -PI - r;
  double r2 = r * r;
  return r * (1.0 + r2 * (-1.0 / 6 + r2 * (1.0 / 120 + r2 * (-1.0 / 5040 + r2 * (1.0 / 362880 + r2 * (-1.0 / 39916800 + r2 * (1.0 / 6227020800.0)))))));
}
EXPORT double dcos(double x) { return dsin(x + HALF_PI); }
EXPORT double datan2(double y, double x) { /* Abramowitz-Stegun 4.4.49 polynomial, |err| < 1e-5 rad */
  double ax = x < 0 ? -x : x, ay = y < 0 ? -y : y;
  if (ax == 0.0 && ay == 0.0) return 0.0;
  int swap = ay > ax; double t = swap ? ax / ay : ay / ax, t2 = t * t;
  double a = t * (0.99997726 + t2 * (-0.33262347 + t2 * (0.19354346 + t2 * (-0.11643287 + t2 * (0.05265332 + t2 * (-0.0117212))))));
  if (swap) a = HALF_PI - a;
  if (x < 0) a = PI - a;
  return y < 0 ? -a : a;
}
EXPORT double dsqrt(double x) { return __builtin_sqrt(x); } /* single wasm f64.sqrt instruction */
/* bulk drivers: inputs from a counter, result = running sum (bits comparable across engines) */
EXPORT double sin_bulk(u32 n) { double s = 0; for (u32 i = 0; i < n; i++) s += dsin(((double)(i & 65535) - 32768.0) * (1.0 / 5215.189)); return s; }
EXPORT double cos_bulk(u32 n) { double s = 0; for (u32 i = 0; i < n; i++) s += dcos(((double)(i & 65535) - 32768.0) * (1.0 / 5215.189)); return s; }
EXPORT double atan2_bulk(u32 n) { double s = 0; for (u32 i = 0; i < n; i++) s += datan2((double)((i * 7) & 1023) - 512.0, (double)((i * 13) & 1023) - 512.0); return s; }
EXPORT double sqrt_bulk(u32 n) { double s = 0; for (u32 i = 0; i < n; i++) s += dsqrt((double)(i & 65535) + 1.0); return s; }
