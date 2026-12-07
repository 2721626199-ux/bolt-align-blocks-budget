# REQUIRES: system-linux
# RUN: llvm-mc -filetype=obj -triple=x86_64-linux %s -o %t.o
# RUN: ld.lld %t.o -o %t.exe -q
# RUN: link_fdata %s %t.o %t.fdata
# RUN: llvm-bolt %t.exe --data %t.fdata --align-blocks --lite=0 \
# RUN:   --align-blocks-budget-percent=1 --align-blocks-budget-min-function-size=0 \
# RUN:   -o %t.small | FileCheck %s --check-prefix=SMALL
# RUN: llvm-bolt %t.exe --data %t.fdata --align-blocks --lite=0 \
# RUN:   --align-blocks-budget-percent=100 --align-blocks-budget-min-function-size=0 \
# RUN:   -o %t.large | FileCheck %s --check-prefix=LARGE
# RUN: llvm-bolt %t.exe --data %t.fdata --align-blocks --lite=0 \
# RUN:   --reorder-blocks=none --align-blocks-budget-percent=25 \
# RUN:   --align-blocks-budget-min-function-size=0 --print-finalized \
# RUN:   --print-only=hot_loop -o %t.rank | FileCheck %s --check-prefix=RANK
# RUN: llvm-bolt %t.exe --data %t.fdata --align-blocks --lite=0 \
# RUN:   --align-blocks-budget-percent=1 -o %t.guarded | FileCheck %s --check-prefix=GUARD
# RUN: not llvm-bolt %t.exe --align-blocks-budget-percent=101 -o %t.bad 2>&1 \
# RUN:   | FileCheck %s --check-prefix=INVALID
# RUN: not llvm-bolt %t.exe --align-blocks-budget-percent=10 -o %t.bad 2>&1 \
# RUN:   | FileCheck %s --check-prefix=MISSING
# SMALL: budgeted alignment candidates=2 selected=0 reserved-bytes=0
# LARGE: budgeted alignment candidates=2 selected=2 reserved-bytes=7
# RANK: budgeted alignment candidates=2 selected=1 reserved-bytes=2
# RANK: .Ltmp{{[0-9]+}} (2 instructions, align : 1)
# RANK-NEXT: Secondary Entry Point: loop_body
# RANK: .Ltmp{{[0-9]+}} (1 instructions, align : 16)
# RANK-NEXT: Secondary Entry Point: loop_branch
# GUARD: budgeted alignment candidates=0 selected=0 reserved-bytes=0 size-fallback-functions={{[1-9][0-9]*}}
# INVALID: --align-blocks-budget-percent must be 0..100
# MISSING: --align-blocks-budget-percent requires --align-blocks
# FDATA: 0 [unknown] 0 1 hot_loop 0 0 1
# FDATA: 1 hot_loop #loop_branch# 1 hot_loop #loop_body# 0 999
# FDATA: 1 hot_loop #loop_branch# 1 hot_loop #loop_exit# 0 1
.text
.globl _start
.type _start,@function
_start:
  call hot_loop
  mov %eax, %edi
  mov $60, %eax
  syscall
.size _start, .-_start
.globl hot_loop
.type hot_loop,@function
hot_loop:
  mov $1000, %ecx
  xor %eax, %eax
loop_body:
  add $1, %eax
  dec %ecx
loop_branch:
  jnz loop_body
loop_exit:
  sub $1000, %eax
  ret
.size hot_loop, .-hot_loop
.section .note.GNU-stack,"",@progbits
