#!/usr/bin/env bash
# Run inside the source image. A detached container keeps this process alive.
set -euo pipefail
PROJECT_BUILD_JOBS="${PROJECT_BUILD_JOBS:-3}"
cd /src/llvm-project
test "$(git rev-parse HEAD)" = 249c0fc18a453e69d8e016e1283377a7c4847074
cp /task/patches/bolt-optimization.patch /tmp/bolt-course.patch
if git apply --reverse --check /tmp/bolt-course.patch 2>/dev/null; then
  git apply --reverse /tmp/bolt-course.patch
fi
cmake -G Ninja -S llvm -B /build/llvm \
  -DLLVM_ENABLE_PROJECTS='bolt;lld' -DLLVM_TARGETS_TO_BUILD=X86 \
  -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_ASSERTIONS=ON \
  -DCMAKE_C_FLAGS_RELEASE='-O1 -DNDEBUG' -DCMAKE_CXX_FLAGS_RELEASE='-O1 -DNDEBUG' \
  -DLLVM_USE_LINKER=lld -DLLVM_PARALLEL_LINK_JOBS=1 \
  -DBOLT_CLANG_EXE=/usr/bin/clang -DBOLT_LLD_EXE=/usr/bin/ld.lld
# If a prior container built patched objects in the persistent volume, force
# recompilation of the pristine files before recording the upstream baseline.
touch bolt/lib/Passes/Aligner.cpp bolt/include/bolt/Passes/Aligner.h
ninja -C /build/llvm -j"$PROJECT_BUILD_JOBS" llvm-bolt merge-fdata llvm-mc llvm-nm llvm-objdump lld FileCheck
mkdir -p /opt/bolt-baseline/bin /opt/bolt/bin /opt/bolt/lib
cp /build/llvm/bin/llvm-bolt /opt/bolt-baseline/bin/
git apply --check /tmp/bolt-course.patch
git apply /tmp/bolt-course.patch
ninja -C /build/llvm -j"$PROJECT_BUILD_JOBS" llvm-bolt
cp /build/llvm/bin/llvm-bolt /build/llvm/bin/merge-fdata \
  /build/llvm/bin/llvm-mc /build/llvm/bin/llvm-nm /build/llvm/bin/llvm-objdump \
  /build/llvm/bin/lld /build/llvm/bin/FileCheck /opt/bolt/bin/
ln -s llvm-bolt /opt/bolt/bin/perf2bolt
ln -s lld /opt/bolt/bin/ld.lld
find /build/llvm/lib -name 'libbolt_rt*.a' -exec cp {} /opt/bolt/lib/ \;
printf 'BOLT Linux baseline and candidate build complete\n'
