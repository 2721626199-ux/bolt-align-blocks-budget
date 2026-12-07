#!/usr/bin/env bash
# Run in bolt-course:built with its original persistent object-file volume.
set -euo pipefail
cd /src/llvm-project
test "$(git rev-parse HEAD)" = 249c0fc18a453e69d8e016e1283377a7c4847074
git apply --reverse --check /tmp/bolt-course.patch
git apply --reverse /tmp/bolt-course.patch
cp /task/patches/bolt-optimization.patch /tmp/bolt-course.patch
git apply --check /tmp/bolt-course.patch
git apply /tmp/bolt-course.patch
ninja -C /build/llvm -j3 llvm-bolt not
cp /build/llvm/bin/llvm-bolt /opt/bolt/bin/llvm-bolt
bash /task/scripts/test-upstream-case.sh
printf 'Updated Linux candidate build complete\n'
