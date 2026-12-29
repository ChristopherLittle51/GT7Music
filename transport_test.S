// SPDX-License-Identifier: GPL-2.0-only
.intel_syntax noprefix
.text
.global playtest
playtest:
    push rbx
    lea rbx,[rip+player]
    test ecx,ecx
    jnz fade
    call mix_request
    pop rbx
    ret
fade:
    call mix_fade
    pop rbx
    ret
.section .note.GNU-stack,"",@progbits
