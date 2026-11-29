; These entry points run above $E000 while changing the $C000 window.
big_presented:
 lda big_draw_age
 sta big_display_age
 bit big_final_frame
 bpl @done
 lda #0
 sta big_final_frame
@done:
 rts

live_enter:
 lda room
 cmp #5
 bne @normal
 jmp field_boss_enter
@normal:
 lda #0
 sta live_pending
 lda #2*BLAST_POSES
 sta fx_pose_base
 lda #FX_BANK
 sta $9000
 jsr arena_memory
 jsr arena_still
 jsr draw_all
 lda #THIRD_BANK
 sta $9000
 jmp live_show

live_music:
 lda music_off
 bne @effects
 jsr music_step
@effects:
 lda #FX_BANK
 sta $9000
 jsr field_audio
 lda #THIRD_BANK
 sta $9000
 rts

third_reset:
 lda #THIRD_BANK
 sta $9000
 jmp s3_reset

third_field_tick:
 jsr moai_step
 lda #THIRD_BANK
 sta $9000
 jmp s3_tick

third_field_hit:
 lda s2_storm
 bne @fleet
 jmp moai_hit
@fleet:
 lda #THIRD_BANK
 sta $9000
 jmp s3_fleet_hit

third_draw_fleet:
 lda #THIRD_BANK
 sta $9000
 jmp live_stage_draw

third_draw_actor:
 lda #THIRD_BANK
 sta $9000
 jsr fourth_actor_shape
 lda #ACTOR_BANK
 sta $9000
 rts

third_enemy:
 lda #THIRD_BANK
 sta $9000
 jmp s3_enemy_step

third_release:
 lda #COMBAT_BANK
 sta $9000
 jmp release_fighter

third_alloc:
 ldy #ACTOR_BANK
 sty $9000
 jsr s2_alloc
 ldy #THIRD_BANK
 sty $9000
 rts

third_squad:
 lda #COMBAT_BANK
 sta $9000
 jsr begin_squad
 lda #THIRD_BANK
 sta $9000
 rts

third_shoot:
 lda #ACTOR_BANK
 sta $9000
 jsr s2_shoot
 lda #THIRD_BANK
 sta $9000
 rts

p5_reflect_bridge:
 lda #SEVENTH_BANK
 sta $9000
 jsr p5_reflect_hit
 lda #COMBAT_BANK
 sta $9000
 rts
