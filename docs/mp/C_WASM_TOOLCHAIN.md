# Compiling C to WebAssembly (what works on the Spark)

Verdict: **`zig cc` from the single Zig tarball** is the simplest working path. One 51 MB download, no root, no LLVM install, no emscripten, no sysroot.
`zig cc` is clang + wasm-ld (bundled), so the C is ordinary C99 and the flags are clang flags.

## Install (user dir only, nothing system-wide)
```
mkdir -p ~/wt/rustbench/tools/zig && cd ~/wt/rustbench/tools/zig
curl -sLO https://ziglang.org/download/0.16.0/zig-aarch64-linux-0.16.0.tar.xz     # x86_64 host: zig-x86_64-linux-0.16.0.tar.xz ; macOS: zig-aarch64-macos-0.16.0.tar.xz
tar xf zig-aarch64-linux-0.16.0.tar.xz        # -> zig-aarch64-linux-0.16.0/zig   (also works from the Mac, but heavy builds go on the Spark)
```
Already on the Spark: `~/wt/rustbench/tools/zig/zig-aarch64-linux-0.16.0/zig` (version 0.16.0). The Spark has no clang/emcc/wasm-ld of its own (only gcc, which has no wasm target).

## Build line (freestanding, zero imports)
```
ZIG=~/wt/rustbench/tools/zig/zig-aarch64-linux-0.16.0/zig
$ZIG cc --target=wasm32-freestanding -O3 -ffp-contract=off -fno-builtin -nostdlib \
   -Wl,--no-entry -Wl,--export-dynamic -Wl,-z,stack-size=65536 -Wl,--initial-memory=2621440 \
   -o blocks.wasm lockstep_blocks.c
```
Reference script: `docs/mp/bench/c/build.sh`, sample source `docs/mp/bench/c/lockstep_blocks.c`.
* `-ffp-contract=off`: forbids fused multiply-add contraction, so float code gives the same bits as JS/other compilers. (wasm itself has no FMA unless you opt into relaxed-simd.) Keep it for any C that touches floats in the sim.
* `-fno-builtin -nostdlib`: no libc. Use only `+ - * /` and `__builtin_sqrt` (a single `f64.sqrt`); do not call `sin/cos/pow/exp` from a libm: use the deterministic routines in the sample file.
* Export functions with `__attribute__((visibility("default")))` and link with `--export-dynamic`. Memory is exported as `memory`.
* `--initial-memory` must cover static arrays (the module does not grow memory itself); `-z stack-size` sets the shadow stack (default 1 MiB in zig/wasm-ld is wasteful).
* `-msimd128` also works (validated in node, Chromium and WebKit) but gave no gain on these kernels; not needed.
* If the optimizer lowers a loop to `memcpy`/`memset` you get an undefined-symbol link error: either add `-mbulk-memory` (memory.copy/fill, Safari 15+) or define the function yourself.
* zig 0.16 emits `i64.trunc_sat_*` for float->int casts (non-trapping float-to-int, Safari 15+, Chrome 75+). Add `-mno-nontrapping-fptoint` if an older engine matters.

## Size and post-processing
| build | bytes | gzip |
| --- | --- | --- |
| `-O3` (what is benchmarked) | 19,006 | 7,951 |
| `-Os` | 3,251 | 1,705 |
| `-O3` + `wasm-opt -O3` (binaryen v133) | 14,772 | 4,671 |
`wasm-opt` (binaryen `version_133` `aarch64-linux` tarball from github.com/WebAssembly/binaryen/releases, extracted to `~/wt/rustbench/tools/binaryen-version_133/bin/wasm-opt`) works but must be told about the features zig emits (`--enable-nontrapping-float-to-int`) when run on `-Os` output. It is optional; the zig output is already small.

## Loading (no glue code, no imports)
```
const {instance} = await WebAssembly.instantiate(bytes, {});     // bytes from fetch(...).arrayBuffer() or inlined base64
const X = instance.exports;  const u8 = new Uint8Array(X.memory.buffer);  const p = X.buf_ptr();
```
Create typed-array views *after* every call that may grow memory (`memory.buffer` is detached on growth). With a fixed `--initial-memory` and static buffers, memory never grows.
Do not call `WebAssembly.Module(bytes)` synchronously on the main thread for large modules (Chromium refuses > 4 KB); use `WebAssembly.compile`/`instantiate`.

## Alternatives checked
* emscripten: pulls a full sysroot + node + python toolchain, unnecessary for freestanding C99. 
* wasi-sdk: ships a clang + wasi-libc tarball (~100 MB); a fine fallback if libc is needed (`--target=wasm32-wasi`), but then the module imports WASI functions and needs a shim in the browser.
* plain `clang --target=wasm32 -nostdlib` + `wasm-ld`: same result as `zig cc` but neither tool is installed on the Spark and an apt install needs root.
* Rust (`wasm32-unknown-unknown` + wasm-bindgen): works (installed and compiled earlier) but is no longer in scope (owner direction: C for the multiplayer components).

## Verified
The blocks module compiled by this recipe instantiates and gives identical results in node 22 (V8), Chromium 149 (V8) and Playwright WebKit 26.4 (JavaScriptCore): see docs/mp/C_WASM_VS_JS.md.
