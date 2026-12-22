; Called only from the permanent windows or through a tail jump.
fifth_reset:
 lda flow_state
 bne @room
 lda shield
 cmp #1
 lda options
 adc missile_level
 sta s5_bonus_rank
@room:
 lda room
 cmp #6
 bne @fifth
 lda #0
 sta s7_cursor
 sta s7_hatch_hp
 rts
@fifth:
 cmp #4
 bne @done
 lda #FIFTH_BANK
 sta $9000
 jmp s5_reset
@done:
 rts
fifth_tick:
 lda #FIFTH_BANK
 sta $9000
 jmp s5_tick
fifth_common:
 lda #0
 sta s2_shot_latch
 sta s3_emitted
 lda #THIRD_BANK
 sta $9000
 jsr s4_sector_tick
 jmp fifth_restore
fifth_scene_step:
 lda #FIFTH_SCENE
 sta $9000
 jsr sc5_tick
fifth_restore:
 lda #FIFTH_BANK
 sta $9000
 rts
fifth_alloc:
 ldy #ACTOR_BANK
 sty $9000
 jsr s2_alloc
 ldy #FIFTH_BANK
 sty $9000
 bcc @done
 lda s2_x
 sta s5_native_x,x
@done:
 rts
fifth_enemy:
 lda #FIFTH_BANK
 sta $9000
 jmp s5_actor_step
fifth_draw_actor:
 lda #FIFTH_BANK
 sta $9000
 jsr s5_draw_actor
 lda #ACTOR_BANK
 sta $9000
 rts
fifth_guns:
 lda room
 cmp #4
 bne @done
 lda boss
 ora flow_state
 bne @done
 lda #FIFTH_SCENE
 sta $9000
 jmp sc5_guns_draw
@done:
 rts
fifth_probe:
 jsr field_wall
 lda #FIFTH_BANK
 sta $9000
 ldx s5_slot
 rts
fifth_bud_shot:
 lda #FIFTH_BANK
 sta $9000
 jsr s5_bud_shot
 lda #FIFTH_SCENE
 sta $9000
 rts
; Fields 1-4 recompute E111 before any producer of the update reads it
; (A = room on entry and on return). n1_velocity also serves fields 6-8.
first_rank:
 cmp #4
 bcs @done
 lda #SIXTH_BANK
 sta $9000
 jsr n1_rank
 jsr n1_velocity
 lda room
@done:
 rts
; Actor-bank callers of the stage 6 bank E111 routines (X is kept).
ring_speed:
 lda #SIXTH_BANK
 sta $9000
 jsr n1_ring_speed
 jmp actor_back
walker_clock:
 lda #SIXTH_BANK
 sta $9000
 jsr n1_walker_clock
actor_back:
 ldy #ACTOR_BANK
 sty $9000
 rts
