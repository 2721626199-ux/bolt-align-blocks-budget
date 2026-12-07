#!/usr/bin/env bash
# Execute every RUN group of the added upstream-style case with focused tools.
set -euo pipefail
fixture="${1:-/src/llvm-project/bolt/test/X86/align-blocks-budget.s}"
tools="${2:-/build/llvm/bin}"
test_dir="$(mktemp -d /tmp/bolt-course-case.XXXXXX)"
export PATH="$tools:$PATH"
llvm-mc -filetype=obj -triple=x86_64-linux "$fixture" -o "$test_dir/input.o"
ld.lld "$test_dir/input.o" -o "$test_dir/input.exe" -q
python3 /src/llvm-project/bolt/test/link_fdata.py "$fixture" "$test_dir/input.o" "$test_dir/input.fdata" --nmtool "$tools/llvm-nm"
common=("$test_dir/input.exe" --data "$test_dir/input.fdata" --align-blocks --lite=0)
llvm-bolt "${common[@]}" --align-blocks-budget-percent=1 --align-blocks-budget-min-function-size=0 -o "$test_dir/small" | FileCheck "$fixture" --check-prefix=SMALL
llvm-bolt "${common[@]}" --align-blocks-budget-percent=100 --align-blocks-budget-min-function-size=0 -o "$test_dir/large" | FileCheck "$fixture" --check-prefix=LARGE
llvm-bolt "${common[@]}" --reorder-blocks=none --align-blocks-budget-percent=25 --align-blocks-budget-min-function-size=0 --print-finalized --print-only=hot_loop -o "$test_dir/rank" | FileCheck "$fixture" --check-prefix=RANK
llvm-bolt "${common[@]}" --align-blocks-budget-percent=1 -o "$test_dir/guard" | FileCheck "$fixture" --check-prefix=GUARD
not llvm-bolt "$test_dir/input.exe" --align-blocks-budget-percent=101 -o "$test_dir/bad" 2>&1 | FileCheck "$fixture" --check-prefix=INVALID
not llvm-bolt "$test_dir/input.exe" --align-blocks-budget-percent=10 -o "$test_dir/bad" 2>&1 | FileCheck "$fixture" --check-prefix=MISSING
printf 'All six upstream-style RUN groups passed\n'
