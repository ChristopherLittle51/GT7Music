// SPDX-License-Identifier: GPL-2.0-only
.intel_syntax noprefix
.text
.global query,wave
#ifndef MULTI
wave:
    mov eax,edi
    ret
#endif
query:
    push rbp
    mov rbp,rsp
    push rbx
    push r14
    sub rsp,160
    mov [rbp-0xa0],rdx
    mov rbx,rdi
    mov r14,rsi
    call credits
    add rsp,160
    pop r14
    pop rbx
    pop rbp
    ret
.comm last_stream,4,4
.section .note.GNU-stack,"",@progbits
