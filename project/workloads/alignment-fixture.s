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
  .rept 48
  nop
  .endr
  dec %ecx
loop_branch:
  jnz loop_body
loop_exit:
  sub $1000, %eax
  ret
.size hot_loop, .-hot_loop
.section .note.GNU-stack,"",@progbits
