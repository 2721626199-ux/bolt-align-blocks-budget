#!/bin/sh
# Scan the function-size guard on real-library profiles.
#
# Purpose: the main experiment only reaches the budget path on frontend-large.
# The design report lists "no size-guard curve on real libraries" as an open
# item.  This script answers it with the delivered candidate BOLT build: for
# each library and guard value it records candidate count, accepted blocks,
# reserved bytes and .text size.
#
# Run inside the submission image:
#   sh scripts/guard-scan-real-libs.sh /work/results/guard-scan
#
# Output: guard-scan.tsv plus one BOLT log per (library, guard) pair.
set -eu

OUT=${1:?usage: guard-scan-real-libs.sh <output-dir>}
LIBDIR=${LIBDIR:-/project/prepared}
BOLT=${BOLT:-/opt/bolt/bin/llvm-bolt}
BUDGET=${BUDGET:-2}

mkdir -p "$OUT"
printf 'library\tguard\tcandidates\tselected\treserved_bytes\tsize_fallback_functions\ttext_bytes\n' \
  > "$OUT/guard-scan.tsv"

for lib in sqlite zstd; do
  for guard in 16384 8192 4096 2048 0; do
    log="$OUT/$lib.guard-$guard.log"
    binary="$OUT/$lib.guard-$guard"
    "$BOLT" "$LIBDIR/$lib.original" \
      --data "$LIBDIR/$lib.fdata" \
      --reorder-blocks=ext-tsp --reorder-functions=cdsort --split-functions \
      --align-blocks \
      --align-blocks-budget-percent="$BUDGET" \
      --align-blocks-budget-min-function-size="$guard" \
      -o "$binary" > "$log" 2>&1
    stats=$(sed -n 's/.*budgeted alignment candidates=\([0-9]*\) selected=\([0-9]*\) reserved-bytes=\([0-9]*\) size-fallback-functions=\([0-9]*\).*/\1\t\2\t\3\t\4/p' "$log" | tail -1)
    if [ -z "$stats" ]; then
      stats=$(printf 'NA\tNA\tNA\tNA')
    fi
    text=$(size -A "$binary" | awk '$1 ~ /^\.text/ {s += $2} END {print s + 0}')
    printf '%s\t%s\t%s\t%s\n' "$lib" "$guard" "$stats" "$text" >> "$OUT/guard-scan.tsv"
    rm -f "$binary"
  done
done

cat "$OUT/guard-scan.tsv"
