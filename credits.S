// SPDX-License-Identifier: GPL-2.0-only
# System V AMD64. MusicInfo result in rbx, matched library row in r14.
# Preserve original short/long string selection before changing any fields.
.intel_syntax noprefix
.text
.global credits,remember
credits:
    mov rax, [r14+0x38]
    lea rcx, [r14+0x38]
    cmp qword ptr [r14+0x50],16
    cmovb rax,rcx
    mov [rbx+0x18],rax
    mov rax, [r14+0x60]
    lea rcx, [r14+0x60]
    cmp qword ptr [r14+0x78],16
    cmovb rax,rcx
    mov [rbx+0x20],rax
    mov rdi,[rbp-0xa0]
    mov eax,[rdi+0x10]
    test eax,eax
    jz done
    cmp eax,[rip+last_stream]
    jne done
    lea rsi,[rdi+0x68]
    cmp qword ptr [rdi+0x80],16
    jb short_code
    mov rsi,[rsi]
short_code:
    mov rdi,[rbx+8]
    test rdi,rdi
    jz done
    test rsi,rsi
    jz done
compare:
    mov al,[rdi]
    cmp al,[rsi]
    jne done
    inc rdi
    inc rsi
    test al,al
    jne compare
    mov rax,[rip+active_title]
    mov [rbx+0x18],rax
    mov rax,[rip+active_artist]
    mov [rbx+0x20],rax
done:
    ret
.balign 16
remember:
    sub rsp,8
    call wave
    add rsp,8
    mov [rip+last_stream],eax
    ret
.section .note.GNU-stack,"",@progbits
