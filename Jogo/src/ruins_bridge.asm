; A is the argument and Y the target PRG bank. Both exits preserve carry.
p3_call:
 sty $9000
 jsr @indirect
 ldy #P3_BANK
 sty $9000
 rts
@indirect:
 jmp (p3_target)

