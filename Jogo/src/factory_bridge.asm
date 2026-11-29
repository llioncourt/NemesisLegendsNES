p5_foreign:
 sty $9000
 jsr p4_indirect
 ldy #SEVENTH_BANK
 sty $9000
 rts

; A carries the argument; Y selects an entry in either title-bank extension.
p4_gate:
 pha
 lda #1
 sta $9000
 pla
 jmp p4_dispatch
p4_bgate:
 pha
 lda #2
 sta $9000
 pla
 jmp p4_bdispatch
p4_out:
 sty $9000
 jsr p4_indirect
 ldy #1
 sty $9000
 rts
p4_bout:
 sty $9000
 jsr p4_indirect
 ldy #2
 sty $9000
 rts
p4_indirect:
 jmp (p4_target)
