; Resident code must restore the caller's $C000 page before each RTS.
fourth_fliers:
 lda #ACTOR_BANK
 sta $9000
 jsr stage4_fliers
 jmp fourth_return
fourth_ground:
 ldy #ACTOR_BANK
 sty $9000
 jsr stage4_ground_spawn
fourth_return:
 lda #THIRD_BANK
 sta $9000
 rts

fourth_tick:
 lda #THIRD_BANK
 sta $9000
 jmp s4_tick
fourth_hit:
 lda #THIRD_BANK
 sta $9000
 jmp s4_hit

fourth_bounds:
 lda #THIRD_BANK
 sta $9000
 jsr s4_bounds
 jmp fourth_combat_return
fourth_row:
 lda #THIRD_BANK
 sta $9000
 jsr s4_row
fourth_combat_return:
 lda #COMBAT_BANK
 sta $9000
 rts
