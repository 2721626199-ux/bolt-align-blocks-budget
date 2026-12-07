#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$project_root/.venv/bin:$PATH"

ninja -C "$project_root/build/release" llvm-bolt llvm-mc llvm-nm llvm-objdump lld FileCheck "${@}"

