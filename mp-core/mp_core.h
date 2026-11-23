/* mp-core: the new multiplayer components for Medieval Ages (portable C99, no libc, no malloc, static memory).
 * Compiled to wasm32 (mp_core.wasm, loaded by ios/WebGame/mpcore.js) and natively (tests, a future server).
 * Everything crosses the JS boundary as numbers; bulk data goes through two buffers the host reads/writes in place:
 * mp_io() (8 KiB bytes, also viewed as int32) and mp_f64() (2048 doubles). Build with -ffp-contract=off: every
 * float result here is plain IEEE-754 (+ - * / sqrt), so wasm, JavaScriptCore and V8 agree bit for bit.
 * docs/MULTIPLAYER_REALTIME_ARCH.md has the protocol. */
#ifndef MP_CORE_H
#define MP_CORE_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define MP_VERSION 1
#define MP_MAXSEATS 4
#define MP_RING 64            /* turns kept per seat (retransmit window) */
#define MP_TURN_BYTES 480     /* max encoded command bytes per seat per turn */
#define MP_MAX_ARGS 24        /* args per command: one limit for encode, validate and decode */
#define MP_IO_BYTES 8192
#define MP_F64_N 2048
#define MP_SNAP_MAX 131072    /* compressed snapshot bytes */
#define MP_SNAP_CHUNK 1024
#define MP_CMD_DELAY 255      /* reserved command: args[0] = new input delay in turns (applied inside the core) */

/* packet kinds (byte 1 low nibble) */
enum { MP_K_TURN = 1, MP_K_HASH = 2, MP_K_SNAP = 3, MP_K_PING = 4, MP_K_PONG = 5 };
/* mp_run_poll flags */
enum { MP_R_WAIT = 0, MP_R_TICK = 1, MP_R_TURN = 2, MP_R_PACKET = 4 };
/* mp_tb_put / mp_pkt_in status */
enum { MP_OK = 0, MP_DUP = 1, MP_OLD = 2, MP_FAR = 3, MP_BIG = 4, MP_SEAT = 5, MP_CONFLICT = 6, MP_BAD = 7 };

uint32_t mp_version(void);
uint8_t *mp_io(void);
double *mp_f64(void);
uint8_t *mp_snapbuf(void);

/* state hash: two 32-bit lanes (FNV-1a style + fmix32). Fill and finish; quantised variant for floats. */
void mp_hash_begin(void);
void mp_hash_u32(uint32_t v);
void mp_hash_f64(double v);                   /* exact bits */
void mp_hash_f64q(double v, double scale);    /* round(v*scale) as int32 */
void mp_hash_f64s(int n, double scale);       /* n doubles from mp_f64(); scale 0 = exact bits */
void mp_hash_i32s(int n);                     /* n int32 from mp_io() */
void mp_hash_bytes(int n);                    /* n bytes from mp_io() */
uint32_t mp_hash_end(void);
uint32_t mp_hash_end_hi(void);
uint32_t mp_crc32(int n);                     /* over mp_io()[0..n) */

/* PCG32 (XSH-RR): explicit state save/restore */
void mp_rng_seed(uint32_t lo, uint32_t hi);
uint32_t mp_rng_u32(void);
double mp_rand(void);                         /* [0,1), 53 bits from two draws */
uint32_t mp_rng_calls(void);
void mp_rng_save(void);                       /* -> mp_io(): state u64, inc u64, calls u32 (little endian) */
void mp_rng_load(void);

/* deterministic math (only + - * / sqrt): replaces engine-divergent Math.sin/cos/atan2/log/hypot inside the sim */
double mp_sin(double x);
double mp_cos(double x);
double mp_atan2(double y, double x);
double mp_log(double x);
double mp_hypot(double x, double y);
double mp_exp(double x);
double mp_pow(double x, double y);            /* x>0: exp(y*log x); small integer y: repeated multiply (exact order) */

/* turn buffer + lockstep runner */
void mp_run_init(int seats, int local_seat, int delay_turns, int ticks_per_turn);
void mp_run_seek(int turn, int new_epoch);   /* resume at a turn after a snapshot resync */
int mp_epoch(void);
int mp_cmd(int type, int argc);               /* args = mp_io() int32[0..argc); returns the command id, or -1 (queue full) */
int mp_run_poll(void);                        /* MP_R_* flags; MP_R_WAIT = a seat's commands for this turn are missing */
int mp_payload_take(void);                    /* relay mode: payload of the turn just closed -> mp_io(); length. Pair with mp_payload_turn / mp_payload_cmdseq */
int mp_payload_turn(void);
int mp_payload_get(int turn);                 /* relay mode: our own payload for a retained turn -> mp_io(); length or -1 (resend after reconnect) */
void mp_run_relay(int on);                    /* relay mode: own commands come back from the relay's TURNS record; the relay owns the delay */
void mp_run_relay_resume(int turn, int expect, int new_epoch);   /* after a snapshot load in relay mode (welcome.expect = first turn the relay still needs from us) */
uint32_t mp_payload_cmdseq(void);
int mp_payload_in(int seat, int turn, int len); /* relay mode: a TURNS record's seat payload (empty = no commands); status like mp_tb_put */
int mp_pkt_take(void);                        /* after MP_R_PACKET: copies the outgoing TURN packet to mp_io(), returns length */
void mp_run_tick_done(void);                  /* call after update() ran for a MP_R_TICK */
int mp_turn_next(void);                       /* in MP_R_TURN: -> mp_io() int32 [seat,type,id,argc,args...]; returns argc, -1 at end */
int mp_run_turn(void);
int mp_run_at_boundary(void);                 /* 1 between turns, before the next turn's commands: the only point where a snapshot is exact */
int mp_run_tick(void);                        /* global tick count */
int mp_run_delay(void);
int mp_run_hash_due(int every_turns);         /* 1 once per `every` turns, right after a turn finished */
void mp_run_stall(int dt_ms);                 /* accumulate wait time; reset on progress */
int mp_stall_ms(void);
int mp_sched_delay(int rtt_ms, int jitter_ms, int turn_ms);   /* input delay in turns for the measured link */
int mp_tb_put(int seat, int turn, int ncmd, int len);         /* bytes in mp_io() */
int mp_tb_have(int turn);
int mp_pkt_turn(int seat, int turn);          /* rebuild a retained TURN packet into mp_io(); length or -1 */
int mp_pkt_hash(int turn, uint32_t lo, uint32_t hi);          /* local HASH packet into mp_io(); also records it */
int mp_pkt_ping(uint32_t token, int pong);
int mp_pkt_in(int len);                       /* decode mp_io()[0..len): >0 packet kind, <0 error; see docs */
uint32_t mp_pkt_aux(void);                    /* ping token of the last PING/PONG */
uint32_t mp_pkt_ack(void);                    /* the peer's current turn from the last PING/PONG: retransmit from there (mp_pkt_turn) */

/* desync detector */
void mp_desync_reset(void);
int mp_desync_turn(void);                     /* first turn whose hashes disagreed, -1 none */
int mp_desync_seat(void);                     /* the seat that disagreed with us */
int mp_hash_known(int turn);                  /* 1 if every seat's hash for the turn is in and equal */

/* resync snapshot framing (sender: write into mp_snapbuf(), seal, send chunks; receiver: feed chunks, check) */
int mp_snap_seal(int len);                    /* returns chunk count */
int mp_snap_pkt(int idx);                     /* chunk packet into mp_io(); length */
int mp_snap_missing(void);                    /* first missing chunk index, -1 when complete */
int mp_snap_done(void);                       /* 1 when complete and crc ok; length via mp_snap_len() */
int mp_snap_len(void);
void mp_snap_reset(void);
#ifdef __cplusplus
}
#endif
#endif
