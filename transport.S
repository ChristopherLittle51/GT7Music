// SPDX-License-Identifier: GPL-2.0-only
# Game ABI is SysV. Use player one's already-mapped RyGT pad.
.intel_syntax noprefix
.text
.global read_music_pad, mix_request, mix_fade
read_music_pad:
    cmp edi,1
    jne regular_pad
    push rbx
    mov rbx,rsi
    call read_pad
    test eax,eax
    jne return_pad
    test rbx,rbx
    jz return_pad
    mov ecx,[rbx]
    and ecx,0xa0
    jz released
    test byte ptr [rbx],2
    jnz chord
    cmp byte ptr [rip+held],0
    je return_pad
    # Don't leak the remaining D-pad press if L3 was released first.
    and dword ptr [rbx],-161
    jmp return_pad
chord:
    and dword ptr [rbx],-163
    mov dl,1
    xchg [rip+held],dl
    test dl,dl
    jne return_pad
    cmp ecx,0xa0
    je return_pad
    cmp byte ptr [rip+ready],0
    je return_pad
    lea rdi,[rip+player]
    cmp qword ptr [rdi+0xa0],0
    je return_pad
    cmp dword ptr [rdi+0xc0],3
    ja return_pad
    cmp ecx,0x20
    jne previous
    call next_song
    jmp success
previous:
    call back_song
success:
    xor eax,eax
    jmp return_pad
released:
    mov byte ptr [rip+held],0
return_pad:
    pop rbx
    ret
regular_pad:
    jmp read_pad

# The normal and crossfade call sites pass volume and fade in different registers.
mix_request:
    lea r11,[rip+stock]
    jmp choose
mix_fade:
    lea r11,[rip+stock_fade]
choose:
    sub rsp,88
    mov [rsp],rdi
    mov [rsp+8],rsi
    mov [rsp+16],rdx
    mov [rsp+24],r11
    movups [rsp+32],xmm0
    movups [rsp+48],xmm1
    movups [rsp+64],xmm2
    mov rdi,rbx
    call resolve_track
    test rax,rax
    jz retry_stock
    mov rsi,rax
    mov rdi,[rsp]
    mov rdx,[rsp+16]
    mov r11,[rsp+24]
    movups xmm0,[rsp+32]
    movups xmm1,[rsp+48]
    movups xmm2,[rsp+64]
    lea rax,[rip+stock_fade]
    cmp r11,rax
    je fading
    movaps xmm2,xmm0
    movaps xmm0,xmm1
    movaps xmm1,xmm2
    jmp custom
fading:
    movaps xmm0,xmm2
custom:
    call remember
    test eax,eax
    jz retry_stock
    add rsp,88
    ret
retry_stock:
    mov rdi,[rsp]
    mov rsi,[rsp+8]
    mov rdx,[rsp+16]
    mov r11,[rsp+24]
    movups xmm0,[rsp+32]
    movups xmm1,[rsp+48]
    movups xmm2,[rsp+64]
    add rsp,88
original:
    mov dword ptr [rip+last_stream],0
unchanged:
    jmp r11
.section .note.GNU-stack,"",@progbits
