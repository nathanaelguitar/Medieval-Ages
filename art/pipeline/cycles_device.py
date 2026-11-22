"""Opt-in Cycles GPU switch shared by bake_sprites.py, bake_ship.py and bake_ship_gn.py.

    CYCLES_DEVICE=GPU    render on the GPU (OptiX, else CUDA); falls back to CPU with a clear message
    CYCLES_DENOISE=optix also turn on the OptiX denoiser (changes the look; default off so output matches CPU)
    CYCLES_TILE=2048     GPU tile size (default 2048: the sprite frames are small, one tile per frame)
    CYCLES_GPU_MEM_GB    advisory: the unified-memory budget declared in the spark-claim (-m); printed only,
                         the real cap is the heavy cgroup (MemoryMax)

Unset (or CPU) leaves the scripts exactly as they were, so running bakes and old commands are unaffected.
See docs/BAKE_GPU.md.
"""
import os


def wants_gpu():
    return os.environ.get("CYCLES_DEVICE", "").strip().upper() == "GPU"


def configure(scene, bpy):
    """Try to put `scene` on the GPU. Returns True if the GPU is in use, False (CPU fallback) otherwise."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue   # backend not compiled into this Blender
        try:
            prefs.get_devices()
        except Exception as e:
            print(f"   CYCLES_DEVICE=GPU: {backend} probe failed: {e}")
            continue
        gpus = [d for d in prefs.devices if d.type == backend]
        if not gpus:
            continue
        for d in prefs.devices:
            d.use = d.type == backend   # GPU only: the CPU device would steal tiles and oversubscribe cores
        scene.cycles.device = "GPU"
        scene.cycles.tile_size = int(os.environ.get("CYCLES_TILE", "2048"))
        print(f"   Cycles on {backend}: {[d.name for d in gpus]} (CYCLES_DEVICE=GPU)")
        if os.environ.get("CYCLES_DENOISE", "").lower() == "optix" and backend == "OPTIX":
            scene.cycles.use_denoising = True
            scene.cycles.denoiser = "OPTIX"
            print("   OptiX denoiser on (CYCLES_DENOISE=optix)")
        return True
    print("   CYCLES_DEVICE=GPU requested but this Blender has no usable OptiX/CUDA device "
          "(Ubuntu's blender is CPU-only; use the medieval-blender-gpu image with docker --gpus all). "
          "Falling back to CPU.")
    scene.cycles.device = "CPU"
    return False
