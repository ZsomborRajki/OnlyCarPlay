    .syntax unified
    .thumb
    .text
    .globl soft_mark
    .p2align 2
    .thumb_func
soft_mark:
    mov     r12, sp
    stmia   r0!, {r4-r12, lr}
    vstmia  r0, {d8-d15}
    movs    r0, #0
    bx      lr

    .globl soft_back
    .p2align 2
    .thumb_func
soft_back:
    ldmia   r0!, {r4-r12, lr}
    vldmia  r0, {d8-d15}
    mov     sp, r12
    movs    r0, #1
    bx      lr
