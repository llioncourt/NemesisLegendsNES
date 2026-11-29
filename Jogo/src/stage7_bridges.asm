; Bank changes execute from a permanent window. All normal objects share the
; twelve MSX actor slots, including the shots fired by the fortress cannon.
seventh_tick:
 lda #SEVENTH_BANK
 sta $9000
 jmp s7_tick
seventh_enemy:
 lda #SEVENTH_BANK
 sta $9000
 jmp s7_actor
seventh_rank:
 lda #SIXTH_BANK
 sta $9000
 jsr s6_rank_init
 jmp seventh_return
seventh_groups:
 lda #THIRD_BANK
 sta $9000
 jsr s4_sector_tick
 jmp seventh_return
seventh_alloc:
 ldy #ACTOR_BANK
 sty $9000
 jsr s2_alloc
seventh_return:
 ldy #SEVENTH_BANK
 sty $9000
 rts
seventh_reload:
 lda #FIFTH_BANK
 sta $9000
 jsr s5_mount_clock_init
 jmp seventh_return
seventh_fighter_fire:
 lda #ACTOR_BANK
 sta $9000
 jsr s2_shoot
 jmp seventh_return
seventh_move:
 lda #FIFTH_BANK
 sta $9000
 jsr s5_move
 jmp seventh_return
seventh_bolt_probe:
 jsr field_wall
 ldx s5_slot
 ldy #SEVENTH_BANK
 sty $9000
 rts
seventh_draw:
 lda #SEVENTH_BANK
 sta $9000
 jsr s7_draw
 lda #ACTOR_BANK
 sta $9000
 rts
seventh_hatch_draw:
 lda room
 cmp #6
 bne @done
 lda flow_state
 ora secret_run
 bne @done
 lda s7_hatch_hp
 beq @done
 lda #SEVENTH_BANK
 sta $9000
 jmp s7_draw_hatch
@done:
 rts

; Local pose numbers 49..58 belong to the shared mounted-gun logic.
seventh_pose:
 lda s2_pose,x
 ldy enemy,x
 cpy #17
 bne @selected
 sec
 sbc #49-8
@selected:
 tay
 rts
