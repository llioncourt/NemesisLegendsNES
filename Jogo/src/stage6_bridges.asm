; These entry points remain visible across changes to the $C000 window.
sixth_tick:
 lda #SIXTH_BANK
 sta $9000
 jmp s6_tick
sixth_enemy:
 lda #SIXTH_BANK
 sta $9000
 jmp s6_fighter
sixth_draw_actor:
 lda #SIXTH_BANK
 sta $9000
 jsr s6_draw_actor
 lda #ACTOR_BANK
 sta $9000
 rts
sixth_shoot:
 lda #ACTOR_BANK
 sta $9000
 jsr s2_shoot
 jmp sixth_return
sixth_curves:
 lda #ACTOR_BANK
 sta $9000
 jmp s2_curves
sixth_squad:
 lda #COMBAT_BANK
 sta $9000
 jsr begin_squad
 jmp sixth_return
sixth_alloc:
 ldy #ACTOR_BANK
 sty $9000
 jsr s2_alloc
sixth_return:
 lda #SIXTH_BANK
 sta $9000
 rts
sixth_contact:
 lda #COMBAT_BANK
 sta $9000
 jsr arm_cockpit
 jmp sixth_return

; OAM and collisions use the same pose number. The common arc routine's
; four local poses start at four, immediately after its native tracker.
sixth_pose:
 lda s2_pose,x
 ldy enemy,x
 cpy #10
 bne @index
 clc
 adc #1
@index:
 tay
 rts

field_boss_enter:
 lda #0
 sta live_pending
 lda #2*BLAST_POSES
 sta fx_pose_base
 lda #FX_BANK
 sta $9000
 jsr arena_memory
 lda #SIXTH_BANK
 sta $9000
 jsr s6_prepare_sky
 jsr arena_still
 jsr draw_all
 ldx #31
@ink:
 lda scene_palette,x
 sta upload_palette,x
 dex
 bpl @ink
 lda #THIRD_BANK
 sta $9000
 lda #<sixth_sky_commit
 sta live_ptr
 lda #>sixth_sky_commit
 sta live_ptr+1
 lda #$80
 sta live_pending
@wait:
 lda live_pending
 bne @wait
 jsr live_music
 lda #<sixth_palette_commit
 sta live_ptr
 lda #>sixth_palette_commit
 sta live_ptr+1
 lda #$80
 sta live_pending
@palette_wait:
 lda live_pending
 bne @palette_wait
 jsr live_music
 jmp live_finished

; Translate the two alternating star inks and the current fine scroll into a
; fixed boss view in a single VBlank. The queued hull uses the following NMI.
sixth_sky_commit:
 jsr forge_nt_copy
 lda bg_page
 sta visible_chr
 sta $a000
 clc
 adc #1
 sta visible_chr+1
 sta $a010
 adc #1
 sta visible_chr+2
 sta $b000
 adc #1
 sta visible_chr+3
 sta $b010
 lda #BOSS_FX_PAGE
 sta $d010
 jmp live_open_oam

sixth_palette_commit:
 jsr write_scene_palette
 jmp live_first_hull
