#!/bin/bash
# Runs INSIDE an ubuntu:24.04 arm64 container (see README.md): Ubuntu's own blender 4.0.2 source package
# (same patches and flags as the CPU-only `medieval-blender` image) rebuilt with Cycles CUDA + OptiX.
# Mounts: /w (work dir, holds optix/ = NVIDIA/optix-dev v8.0.0), /usr/local/cuda-13.0 read-only.
set -e
export DEBIAN_FRONTEND=noninteractive
sed -i "s/^Types: deb$/Types: deb deb-src/" /etc/apt/sources.list.d/ubuntu.sources
apt-get update -qq
apt-get build-dep -y -qq blender >/dev/null
apt-get install -y -qq cmake ninja-build dpkg-dev >/dev/null
cd /w; rm -rf src build install; mkdir src && cd src
apt-get source -qq blender >/dev/null 2>&1
cd blender-4.0.2*/
mkdir -p /w/build && cd /w/build
cmake -G Ninja $OLDPWD \
 -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/w/install -DCMAKE_SKIP_RPATH=ON \
 -DFREETYPE_INCLUDE_DIRS=/usr/include/freetype2 -DPYTHON_VERSION=3.12 \
 -DWITH_CODEC_FFMPEG=ON -DWITH_CODEC_SNDFILE=ON -DWITH_CYCLES=ON -DWITH_CYCLES_EMBREE=OFF -DWITH_FFTW3=ON \
 -DWITH_IMAGE_OPENJPEG=ON -DWITH_INPUT_NDOF=ON -DWITH_INSTALL_PORTABLE=ON -DWITH_JACK=ON -DWITH_MOD_OCEANSIM=ON \
 -DWITH_OPENCOLORIO=ON -DWITH_OPENSUBDIV=ON -DWITH_OPENVDB=OFF -DWITH_PYTHON_INSTALL=OFF \
 -DWITH_SYSTEM_GLEW=ON -DWITH_SYSTEM_OPENJPEG=ON -DWITH_PLAYER=OFF -DWITH_DOC_MANPAGE=OFF \
 -DWITH_CYCLES_DEVICE_CUDA=ON -DWITH_CYCLES_CUDA_BINARIES=ON -DCYCLES_CUDA_BINARIES_ARCH=sm_121 \
 -DCUDA_TOOLKIT_ROOT_DIR=/usr/local/cuda -DCUDA_NVCC_EXECUTABLE=/usr/local/cuda/bin/nvcc \
 -DWITH_CYCLES_DEVICE_OPTIX=ON -DOPTIX_ROOT_DIR=/w/optix \
 -DWITH_CYCLES_DEVICE_HIP=OFF -DWITH_CYCLES_HIP_BINARIES=OFF -DWITH_CYCLES_DEVICE_ONEAPI=OFF \
 2>&1 | tail -60
[ -f build.ninja ] || { echo CMAKE_FAILED; exit 1; }
ninja -j${JOBS:-10} install 2>&1 | tail -40
echo BUILD_DONE
