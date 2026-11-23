#!/bin/bash
# build lockstep_blocks.c -> wasm32 with zig cc (see docs/mp/C_WASM_TOOLCHAIN.md). usage: build.sh <zig-dir>
ZIG=${1:-$HOME/wt/rustbench/tools/zig/zig-aarch64-linux-0.16.0/zig}
cd "$(dirname "$0")"
$ZIG cc --target=wasm32-freestanding -O3 -ffp-contract=off -fno-builtin -nostdlib -Wl,--no-entry -Wl,--export-dynamic -Wl,-z,stack-size=65536 -Wl,--initial-memory=2621440 -o blocks.wasm lockstep_blocks.c
$ZIG cc --target=wasm32-freestanding -O3 -ffp-contract=off -fno-builtin -nostdlib -msimd128 -Wl,--no-entry -Wl,--export-dynamic -Wl,-z,stack-size=65536 -Wl,--initial-memory=2621440 -o blocks_simd.wasm lockstep_blocks.c
# native reference build of the same C (aarch64) is done by native_bench.c, see below
ls -l blocks.wasm blocks_simd.wasm; gzip -9 -k -f blocks.wasm && ls -l blocks.wasm.gz
