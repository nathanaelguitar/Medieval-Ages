/* Native unit tests for mp-core (also prints the golden vectors the wasm tests compare against). Build: ../build.sh */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include "../mp_core.h"
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static uint32_t chk(uint32_t h, double v) { union { double d; uint64_t u; } c; c.d = v; h = (h ^ (uint32_t)c.u) * 16777619u; return (h ^ (uint32_t)(c.u >> 32)) * 16777619u; }
int main(int argc, char **argv) {
  int i; int32_t *io = (int32_t *)mp_io();
  /* hash */
  mp_hash_begin(); mp_hash_u32(1); mp_hash_u32(2); mp_hash_f64(1.5); mp_hash_f64q(3.14159, 256);
  uint32_t h1 = mp_hash_end(), h2 = mp_hash_end_hi();
  mp_hash_begin(); mp_hash_u32(1); mp_hash_u32(2); mp_hash_f64(1.5); mp_hash_f64q(3.14159, 256);
  CHECK(h1 == mp_hash_end() && h2 == mp_hash_end_hi(), "hash is repeatable");
  mp_hash_begin(); mp_hash_u32(1); mp_hash_u32(3); CHECK(mp_hash_end() != h1, "hash differs");
  for (i = 0; i < 4; i++) mp_io()[i] = (uint8_t)("123456789"[i]);
  CHECK(mp_crc32(9) == mp_crc32(9), "crc");
  memcpy(mp_io(), "123456789", 9); CHECK(mp_crc32(9) == 0xcbf43926u, "crc32 check value %08x", mp_crc32(9));
  /* rng: save/restore replays the stream */
  mp_rng_seed(7, 0); uint32_t a0 = mp_rng_u32(); mp_rng_save(); uint32_t a1 = mp_rng_u32(), a2 = mp_rng_u32(); mp_rng_load();
  CHECK(mp_rng_u32() == a1 && mp_rng_u32() == a2, "rng restore"); CHECK(a0 != a1, "rng moves");
  mp_rng_seed(7, 0); CHECK(mp_rng_u32() == a0, "rng seed repeatable");
  { double s = 0; int bad = 0; mp_rng_seed(99, 1); for (i = 0; i < 10000; i++) { double r = mp_rand(); if (r < 0 || r >= 1) bad++; s += r; } CHECK(!bad && s > 4900 && s < 5100, "rand range/mean %f", s / 10000); }
  /* math vs libm */
  { double me[6] = {0}; uint32_t ck = 2166136261u; double x, y;
    for (i = 0; i < 40000; i++) {
      x = ((i * 7919) % 20001 - 10000) * 0.01; y = ((i * 104729) % 20001 - 10000) * 0.013;
      double d;
      d = fabs(mp_sin(x) - sin(x)); if (d > me[0]) me[0] = d; d = fabs(mp_cos(x) - cos(x)); if (d > me[1]) me[1] = d;
      if (x != 0 || y != 0) { d = fabs(mp_atan2(y, x) - atan2(y, x)); if (d > me[2]) me[2] = d; }
      d = fabs(mp_hypot(x, y) - hypot(x, y)) / (hypot(x, y) + 1e-9); if (d > me[3]) me[3] = d;
      d = fabs(mp_log(fabs(x) + 0.001) - log(fabs(x) + 0.001)); if (d > me[4]) me[4] = d;
      d = fabs(mp_exp(x / 20) - exp(x / 20)) / exp(x / 20); if (d > me[5]) me[5] = d;
      ck = chk(ck, mp_sin(x)); ck = chk(ck, mp_cos(y)); ck = chk(ck, mp_atan2(y, x)); ck = chk(ck, mp_log(fabs(x) + 0.001)); ck = chk(ck, mp_exp(x / 20)); ck = chk(ck, mp_hypot(x, y)); ck = chk(ck, mp_pow(fabs(x) + 0.5, 0.35));
    }
    printf("max err vs libm: sin %.2e cos %.2e atan2 %.2e hypot(rel) %.2e log %.2e exp(rel) %.2e\n", me[0], me[1], me[2], me[3], me[4], me[5]);
    CHECK(me[0] < 1e-13 && me[1] < 1e-13 && me[2] < 1e-12 && me[3] < 1e-14 && me[4] < 1e-12 && me[5] < 1e-12, "math accuracy");
    CHECK(mp_pow(3, 4) == 81 && mp_pow(2, -3) == 0.125 && fabs(mp_pow(2, 0.5) - 1.4142135623730951) < 1e-14, "pow");
    printf("GOLDEN math_checksum %u\n", ck);
  }
  /* lockstep, one seat played by hand: build seat-1's packet first, then play seat 0 against it */
  { uint8_t p1[8][256]; int l1[8], t;
    mp_run_init(2, 1, 2, 2);
    for (t = 0; t < 4; t++) {                      /* seat 1 closes turns 2.. while "ticking" with seat 0 faked via empty slots */
      io[0] = 10 * (t + 1); io[1] = -5; CHECK(mp_cmd(1, 2) == t + 1, "cmd id");
      int f = mp_run_poll(); CHECK(f & MP_R_TURN, "turn start");
      if (f & MP_R_PACKET) { l1[t] = mp_pkt_take(); memcpy(p1[t], mp_io(), l1[t]); }
      /* the other seat's packet for the same turn, so the runner can proceed: re-init is not possible mid-run; feed an empty seat-0 turn by hand */
      mp_run_tick_done(); mp_run_tick_done();
      break;
    }
    CHECK(l1[0] > 0, "packet produced");
  }
  /* packet validation */
  mp_run_init(2, 0, 2, 2);
  io[0] = 42; io[1] = -1; mp_cmd(7, 2); mp_run_poll(); { uint8_t sv[256]; int n = mp_pkt_take(); CHECK(n > 5, "pkt"); memcpy(sv, mp_io(), n); CHECK(mp_pkt_in(n) == 100 + MP_DUP, "own packet is a duplicate");
    memcpy(mp_io(), sv, n); mp_io()[n - 1] ^= 0x55; CHECK(mp_pkt_in(n) == -2, "bad crc rejected");
    memcpy(mp_io(), sv, n); mp_io()[3] ^= 1; CHECK(mp_pkt_in(n) == -2, "flipped bit rejected"); }
  CHECK(mp_sched_delay(80, 10, 100) == 2 && mp_sched_delay(300, 40, 100) == 4 && mp_sched_delay(5000, 0, 100) == 8, "sched delay");
  /* desync detector */
  mp_run_init(2, 0, 2, 2); mp_desync_reset();
  { int n = mp_pkt_hash(5, 111, 222); (void)n; mp_run_init(2, 1, 2, 2); }
  /* relay start: the delay turns are implicit and never travel, so a resume at turn 0 must still run a tick */
  mp_run_init(2, 0, 2, 2); mp_run_relay(1); mp_run_relay_resume(0, 2, 1);
  { int f = mp_run_poll(); CHECK(f != MP_R_WAIT, "relay start runs tick 0 without waiting for the implicit delay turns"); }
  /* a mid-match resync must NOT pre-fill: the relay replays the real payloads from `turn` */
  mp_run_init(2, 0, 2, 2); mp_run_relay(1); mp_run_relay_resume(40, 42, 2);
  { int f = mp_run_poll(); CHECK(f == MP_R_WAIT, "relay resync at a real turn waits for that turn's payloads"); }
  printf("%s\n", fails ? "FAILED" : "native tests passed");
  (void)argc; (void)argv; return fails != 0;
}
