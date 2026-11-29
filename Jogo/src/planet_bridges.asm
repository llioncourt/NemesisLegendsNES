; These entry points run in the permanent flight window while the VRC7 remaps $C000.
planet_chr_vblank:
 lda room
 cmp #P2_ROOM
 bne @first
 lda flow_state
 ora boss
 bne @done
 lda cam_hi
 bne @second_far
 lda cam
 cmp #P2_SWITCH
 bcc @near
@second_far:
 lda #P2_UPPER
 bne @bind
@first:
 lda room
 cmp #SECOND_ROOM
 bne @done
 lda flow_state
 ora boss
 bne @done
 lda cam_hi
 bne @far
 lda cam
 cmp #PLANET_SWITCH
 bcc @near
@far:
 lda #PLANET_UPPER
 bne @bind
@near:
 lda bg_page
 clc
 adc #2
@bind:
 sta visible_chr+2
 sta $b000
@done:
 rts

p2_start_bridge:
 lda #P2_BOSS_BANK
 sta $9000
 jmp p2_start
p2_step_bridge:
 lda #P2_BOSS_BANK
 sta $9000
 jmp p2_boss_step
p2_hit_bridge:
 lda #P2_BOSS_BANK
 sta $9000
 jmp p2_boss_hit
p2_wall_bridge:
 ldy #P2_BOSS_BANK
 sty $9000
 jmp p2_boss_wall
p2_hull_bridge:
 ldx #P2_BOSS_BANK
 stx $9000
 jmp p2_hull_scan
p2_pickup_bridge:
 lda #PLANET_BANK
 sta $9000
 jsr p2_pickup_draw
 lda #ACTOR_BANK
 sta $9000
 ldx drop_index
 rts
p2_pattern_list:
 jsr arena_commands
 lda #0
 sta p2_anim_pending
 rts
p2_anim_reset_bridge:
 lda #P2_BOSS_BANK
 sta $9000
 jmp p2_anim_reset
p2_anim_column_bridge:
 lda #P2_BOSS_BANK
 sta $9000
 jmp p2_anim_column
p2_reset_bridge:
 lda #PLANET_SCENE
 sta $9000
 jmp p2_reset
p2_field_step:
 lda #PLANET_SCENE
 sta $9000
 jsr p2_features
 jmp planet_return
p2_emit_spit:
 lda #PLANET_BANK
 sta $9000
 jsr p2_spit
 ldy #PLANET_SCENE
 sty $9000
 rts
planet_tick:
 lda #PLANET_BANK
 sta $9000
 jmp n2_tick
planet_column_event:
 lda #PLANET_BANK
 sta $9000
 jmp n2_edge
planet_upgrade:
 lda #PLANET_BANK
 sta $9000
 ldy power_meter
 lda n2_rankfrac
 clc
 adc n2_rank_low,y
 sta n2_rankfrac
 lda n2_rank
 adc n2_rank_high,y
 cmp #16
 bcc @store
 lda #15
@store:
 sta n2_rank
 rts

planet_actor:
 lda room
 cmp #P3_ROOM
 bcc @old
 lda #P3_BANK
 sta $9000
 jmp p3_actor
@old:
 lda #PLANET_BANK
 sta $9000
 jmp n2_actor
planet_draw:
 lda room
 cmp #P3_ROOM
 bcc @old
 lda #P3_BANK
 sta $9000
 jsr p3_draw
 jmp @back
@old:
 lda #PLANET_BANK
 sta $9000
 jsr n2_draw
@back:
 lda #ACTOR_BANK
 sta $9000
 rts
planet_mask:
 lda room
 cmp #P3_ROOM
 bcc @old
 lda #P3_BANK
 sta $9000
 jsr p3_mask
 jmp @back
@old:
 lda #PLANET_BANK
 sta $9000
 jsr n2_copy_mask
@back:
 lda #COMBAT_BANK
 sta $9000
 ldx actor_i
 rts
planet_alloc:
 ldy #ACTOR_BANK
 sty $9000
 jsr s2_alloc
planet_return:
 ldy #PLANET_BANK
 sty $9000
 rts
planet_group:
 lda #COMBAT_BANK
 sta $9000
 jsr begin_squad
 jmp planet_return
planet_release:
 lda #COMBAT_BANK
 sta $9000
 jsr release_fighter
 jmp planet_return
planet_probe:
 jsr field_wall
 ldx n2_slot
 jmp planet_return
bridge_motion:
 lda #PLANET_BANK
 sta $9000
 jsr n2_cinema
 lda #END_CODE_BANK
 sta $9000
 rts
