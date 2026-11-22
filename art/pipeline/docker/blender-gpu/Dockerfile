# GPU Blender image: the runtime libraries of the CPU image plus the CUDA/OptiX build from build.sh.
#   docker build -t medieval-blender-gpu -f Dockerfile ~/blender-gpu-target     (context holds install/)
#   docker run --rm --gpus all ... medieval-blender-gpu blender -b ...          (needs CYCLES_DEVICE=GPU)
FROM medieval-blender
COPY install/ /opt/blender/
RUN ln -sf /opt/blender/blender /usr/local/bin/blender
