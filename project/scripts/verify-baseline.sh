#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
llvm_src="$project_root/third_party/llvm-project"
expected_sha="249c0fc18a453e69d8e016e1283377a7c4847074"
minimum_date="2026-11-02"

actual_sha="$(git -C "$llvm_src" rev-parse HEAD)"
actual_date="$(git -C "$llvm_src" show -s --format=%cs HEAD)"

if [[ "$actual_sha" != "$expected_sha" ]]; then
  echo "baseline mismatch: expected $expected_sha, got $actual_sha" >&2
  exit 1
fi

if [[ "$actual_date" < "$minimum_date" ]]; then
  echo "baseline is too old: $actual_date < $minimum_date" >&2
  exit 1
fi

if [[ -n "$(git -C "$llvm_src" status --porcelain)" ]]; then
  echo "warning: LLVM worktree contains local changes" >&2
fi

printf 'baseline ok\ncommit: %s\ndate: %s\n' "$actual_sha" "$actual_date"

