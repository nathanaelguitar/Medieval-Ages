# Cycles GPU bakes on the Spark (status: investigation, GPU build queued)

## Findings (2026-11-21)
- Bakes run in the `medieval-blender` Docker image: Ubuntu 24.04 `blender` 4.0.2, aarch64. That package is
  CPU only (no CUDA/OptiX/HIP/oneAPI devices, no OpenImageDenoise, no Embree on arm64). `get_devices_for_type`
  returns `[]` for every backend, and the containers are started without `--gpus`.
- Host: GB10 (sm_121), driver 580.173.02, CUDA 13.0 (`/usr/local/cuda-13.0`, nvcc 13.0.88 present), libnvoptix
  present. `docker run --gpus all` works (libcuda is injected).
- Blender.org publishes NO linux-arm64 build (5.3 and every 4.x/5.x release are linux-x64 only); the PyPI `bpy`
  wheels are x86_64/macOS/Windows only; there is no conda-forge aarch64 build either. So GPU Cycles on the Spark
  means building Blender from source with CUDA/OptiX. `art/pipeline/docker/blender-gpu/build.sh` does that from
  Ubuntu's own 4.0.2 source package (same patches and flags as the CPU image, so output should match) plus
  `-DWITH_CYCLES_CUDA_BINARIES=ON -DCYCLES_CUDA_BINARIES_ARCH=sm_121` and OptiX headers (NVIDIA/optix-dev v8.0.0).
  Risks: Blender 4.0 Cycles kernels against nvcc 13 (CUDA 13 dropped old SMs and some APIs) may need patches.

## Switch (added, default unchanged)
`CYCLES_DEVICE=GPU` read by `bake_sprites.py`, `bake_ship.py`, `bake_ship_gn.py` through `cycles_device.py`:
OptiX else CUDA, GPU device only, 2048 px tile; with a CPU-only Blender it prints a clear message and falls back to
CPU. Optional `CYCLES_DENOISE=optix` (changes the look; off by default so samples/output stay as on CPU),
`CYCLES_TILE`. Unset = identical behaviour to before (`OE_BAKE_CPU=1` in `run_ship_bake.sh` still forces CPU).
The container must be the GPU image run with `--gpus all` and `-e CYCLES_DEVICE=GPU`; the run_*.sh wrappers do
not pass that yet (they hard-code `medieval-blender`), so wrappers need `--gpus all -e CYCLES_DEVICE=GPU` and the
image name changed only once the GPU build is verified.

## Benchmarks
See the end of this file once the GPU build has run (not yet measured).
