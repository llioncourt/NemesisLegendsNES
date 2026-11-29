; Entry points in the permanent flight bank. Helpers called by the fortress
; program restore its $C000 window before returning.
eighth_tick:
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_tick
eighth_enemy:
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_actor
eighth_aim:
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_aim
eighth_rank:
 jsr seventh_rank
 jmp eighth_return
eighth_groups:
 jsr seventh_groups
 jmp eighth_return
eighth_alloc:
 jsr seventh_alloc
eighth_return:
 ldy #EIGHTH_BANK
 sty $9000
 rts
eighth_mount:
 ldy #SEVENTH_BANK
 sty $9000
 jsr s7_mount_flags
 jmp eighth_return
eighth_stone:
 lda #ACTOR_BANK
 sta $9000
 jsr s2_stone
 jmp eighth_return
eighth_move:
 jsr seventh_move
 jmp eighth_return
eighth_pose:
 lda s2_pose,x
 ldy enemy,x
 cpy #17
 bne @selected
 sec
 sbc #49-12
@selected:
 tay
 rts
eighth_draw:
 lda #EIGHTH_BANK
 sta $9000
 jsr s8_draw
 lda #ACTOR_BANK
 sta $9000
 rts
eighth_block_hit:
 lda #EIGHTH_BANK
 sta $9000
 jsr s8_damage_block
 lda #COMBAT_BANK
 sta $9000
 rts
field_family_test:
 lda room
 cmp #P6_ROOM
 bcc @old
 cmp room
 rts
@old:
 cmp #P5_ROOM
 beq @done
 cmp #P4_ROOM
@done:
 rts
cr_far:
 sty $9000
 jsr p4_indirect
 ldy #P6_BANK
 sty $9000
 rts
fort_clear:
 lda #0
 ldx #$18
@clear:
 sta fort_state,x
 dex
 bpl @clear
 lda #0
 sta p4_family
 lda room
 cmp #P6_ROOM
 bcc @before_crystal
 lda #3
 sta p4_family
 ldy #1
 jmp cr_bridge
@before_crystal:
 cmp #P5_ROOM
 beq @organic
 cmp #P4_ROOM
 bne @not_factory
 inc p4_family
@organic:
 inc p4_family
 ldy #1
 jmp p4_gate
@not_factory:
 cmp #P3_ROOM
 beq @ruin
 cmp #P3_CAVE
 bne @previous
@ruin:
 lda #P3_SCENE
 sta $9000
 jmp p3_reset
@previous:
 cmp #P2_ROOM
 beq @outbound
 cmp #SECOND_ROOM
 bne @old
@outbound:
 lda #PLANET_BANK
 sta $9000
 jmp n2_reset
@old:
 cmp #7
 bne @done
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_reset
@done:
 rts
fort_step:
 lda room
 cmp #7
 bne @done
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_fort_step
@done:
 rts
fort_column:
 lda room
 cmp #7
 bne @done
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_fort_column
@done:
 rts
fort_hit:
 jsr p4_room_test
 bne @old
 ldy #2
 jmp p4_gate
@old:
 cmp #P3_ROOM
 beq @ruin
 cmp #P3_CAVE
 bne @previous
@ruin:
 lda boss
 bne @miss
 lda #P3_SCENE
 sta $9000
 jmp p3_hit
@previous:
 cmp #P2_ROOM
 bne @first_planet
 lda boss
 bne @miss
 lda #PLANET_SCENE
 sta $9000
 jmp p2_plant_hit
@first_planet:
 lda room
 cmp #SECOND_ROOM
 bne @prior
 lda boss
 bne @miss
 lda #PLANET_BANK
 sta $9000
 jmp n2_hatch_hit
@prior:
 cmp #7
 bne @miss
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_hit
@miss:
 clc
 rts
p5_redraw_column:
 jsr prepare_column
 ldy #SIXTH_BANK
 sty $9000
 rts

fort_overlay:
 jsr p4_room_test
 bne @old
 ldy #3
 jmp p4_gate
@old:
 cmp #P3_ROOM
 beq @ruin
 cmp #P3_CAVE
 bne @previous
@ruin:
 lda #P3_SCENE
 sta $9000
 jmp p3_column
@previous:
 cmp #P2_ROOM
 bne @first_planet
 lda #PLANET_SCENE
 sta $9000
 jmp p2_column
@first_planet:
 cmp #SECOND_ROOM
 bne @prior
 lda #PLANET_SCENE
 sta $9000
 jmp np_column
@prior:
 cmp #7
 bne @done
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_column
@done:
 rts
fort_refresh:
 jsr p4_room_test
 bne @old
 ldy #4
 jmp p4_gate
@old:
 cmp #P3_ROOM
 beq @ruin
 cmp #P3_CAVE
 bne @previous
@ruin:
 lda boss
 ora flow_state
 ora column_flag
 ora ending_mode
 bne @done
 lda #P3_SCENE
 sta $9000
 jmp p3_flush
@previous:
 cmp #P2_ROOM
 bne @first_planet
 lda boss
 ora flow_state
 ora ending_mode
 bne @done
 lda #P2_BOSS_BANK
 sta $9000
 jsr p2_anim_prepare
 lda column_flag
 bne @done
 lda #PLANET_SCENE
 sta $9000
 jsr p2_dirty
 jmp @publish
@first_planet:
 cmp #SECOND_ROOM
 bne @prior
 lda boss
 ora column_flag
 ora flow_state
 ora ending_mode
 bne @done
 lda #PLANET_BANK
 sta $9000
 jsr n2_dirty
 jmp @publish
@prior:
 cmp #7
 bne @done
 lda column_flag
 ora flow_state
 ora ending_mode
 bne @done
 lda #EIGHTH_BANK
 sta $9000
 jsr s8_dirty_column
@publish:
 bcc @done
 lda #1
 sta column_flag
 jmp prepare_column
@done:
 rts
