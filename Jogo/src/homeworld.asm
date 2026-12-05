; Return to Gradius. All source columns are incoming MSX columns (camera + 31).
vn_step=$6300
vn_clock=$6301
vn_gun_cursor=$6302
vn_mob_cursor=$6303
vn_core_hp=$6304
vn_shot_wait=$6305
vn_shot_port=$6306
vn_gate_i=$6307
vn_piece=$6308
vn_tile=$6309
vn_form=$630a
vn_ring_gap=$630b
vn_ring_i=$630c
vn_speed=$630d
vn_fraction=$630e
vn_ink=$630f
vn_gate_frame=$6310
vn_gate_time=$6320
vn_save_x=$6330
vn_save_y=$6331
vn_sweep=$6332
vn_delay_hi=$6333

vn_dispatch:
 lda vn_methods_lo,y
 sta p4_target
 lda vn_methods_hi,y
 sta p4_target+1
 jmp (p4_target)
vn_methods_lo:
 db <vn_tick,<vn_reset,<vn_hit,<vn_column,<vn_flush,<vn_actor,<vn_draw,<vn_mask,<vn_edge,<vn_end,<vn_gun,<vn_clear
vn_methods_hi:
 db >vn_tick,>vn_reset,>vn_hit,>vn_column,>vn_flush,>vn_actor,>vn_draw,>vn_mask,>vn_edge,>vn_end,>vn_gun,>vn_clear
vn_call:
 lda vn_calls_lo,y
 sta p4_target
 lda vn_calls_hi,y
 sta p4_target+1
 lda vn_banks,y
 tay
 lda vn_arg
 jmp vn_far
vn_arg=$6334
vn_calls_lo:
 db <cr_reset,<n2_alloc,<n2_generator,<n2_actor,<n2_draw,<n2_copy_mask,<cr_column,<cr_flush,<cr_write,<p7_seek_step,<n2_move,<cr_gun,<cr_aimed,<p2_rng,<n2_opening,<p2_vector
vn_calls_hi:
 db >cr_reset,>n2_alloc,>n2_generator,>n2_actor,>n2_draw,>n2_copy_mask,>cr_column,>cr_flush,>cr_write,>p7_seek_step,>n2_move,>cr_gun,>cr_aimed,>p2_rng,>n2_opening,>p2_vector
vn_banks:
 db P6_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,P6_BANK,P6_BANK,P6_BANK,38,PLANET_BANK,P6_BANK,P6_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK
vn_reset:
 ldy #0
 jsr vn_call
 lda #20
 sta p4_obj_index
 lda #1
 sta cr_return
 lda #N2_GATE_WAIT
 sta n2_grace
 lda #0
 sta p4_phase
 sta vn_step
 sta vn_gun_cursor
 sta vn_mob_cursor
 sta vn_ring_gap
 ldx #VN_GATES-1
@clear:
 sta vn_gate_frame,x
 sta vn_gate_time,x
 dex
 bpl @clear
 ldy player
 lda p7_ret,y
 bne @done
 lda #7
 sta n2_rank
@done:
 rts
vn_column:
 ldy #6
 jmp vn_call
vn_flush:
 ldy #7
 jmp vn_call
vn_gun:
 ldy #11
 jmp vn_call
vn_clear:
 clc
 rts

vn_edge:
 ldy vn_gun_cursor
@gun:
 lda vn_guns+1,y
 cmp distance_hi
 bcc @next_gun
 bne @mobiles
 lda vn_guns,y
 cmp distance
 bcc @next_gun
 bne @mobiles
 lda vn_guns+2,y
 sta vn_tile
 and #31
 asl a
 asl a
 asl a
 clc
 adc #40
 sta s2_y
 lda #248
 sta s2_x
 lda #7
 jsr vn_alloc
 bcc @older_gun
 lda vn_tile
 and #32
 beq @floor
 lda #5
@floor:
 sta enemy_origin,x
 clc
 adc #2
 sta enemy_phase,x
 lda vn_tile
 and #64
 beq @quiet
 lda vn_tile
 asl a
 lda #1
 adc #0
 sta enemy_drop,x
@quiet:
 lda #1
 sta enemy_vx,x
 sta n2_timer,x
 lda cr_mount_order
 clc
 adc #1
 and #3
 ; p01:$6667 returns A=0 for stage zero before halving.
 sta enemy_vy,x
@older_gun:
 ldy vn_gun_cursor
@next_gun:
 inc cr_mount_order
 iny
 iny
 iny
 sty vn_gun_cursor
 jmp @gun
@mobiles:
 ldy vn_mob_cursor
@mob:
 cpy #VN_MOBILE_BYTES
 bcs @done
 lda vn_mob+1,y
 and #3
 cmp distance_hi
 bcc @next
 bne @done
 lda vn_mob,y
 cmp distance
 bcc @next
 bne @done
 lda vn_mob+3,y
 clc
 adc #40
 sta s2_y
 lda vn_mob+1,y
 and #$fc
 beq @right
 cmp #4
 bne @middle
 lda #8
 bne @place
@middle:
 lda #136
 bne @place
@right:
 lda #248
@place:
 sta s2_x
 lda #47
 jsr vn_alloc
 bcc @older
 lda #1
 sta n2_clock,x
 lda #0
 sta s2_pose,x
@older:
 ldy vn_mob_cursor
@next:
 iny
 iny
 iny
 iny
 sty vn_mob_cursor
 jmp @mob
@done:
 rts
vn_alloc:
 sta vn_arg
 ldy #1
 jmp vn_call

vn_tick:
 lda vn_step
 beq @field
 jmp vn_battle
@field:
 jsr vn_gates
 lda n2_grace
 beq @waves
 dec n2_grace
 rts
@waves:
 inc n2_age
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 tay
 lda vn_sectors,y
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 jsr vn_wave
 pla
 ldx n2_rank
 cpx #10
 bcc @done
 and #15
 jmp vn_wave
@done:
 rts
vn_wave:
 cmp #7
 beq @ring
 sta vn_arg
 ldy #2
 jmp vn_call
@ring:
 lda vn_ring_gap
 dec vn_ring_gap
 cmp #0
 bne @done
 lda shipx
 sec
 sbc #$38
 cmp #$90
 bcs @done
 lda shipy
 cmp #$c8
 beq @done
 ldy #13
 jsr vn_call
 and #63
 clc
 adc #96
 sta vn_ring_gap
 lda #7
 sta vn_ring_i
@neighbor:
 ldy vn_ring_i
 lda shipx
 clc
 adc vn_ring_x,y
 sta s2_x
 lda shipy
 clc
 adc vn_ring_y,y
 sta s2_y
 lda #48
 jsr vn_alloc
 bcc @next
 lda #VN_RING_WAIT
 sta n2_timer,x
 lda #0
 sta enemy_phase,x
 lda #1
 sta s2_pose,x
 ; p02:$9C58 uses the same rank-indexed vector as the orbiting formation.
 ldy #15
 jsr vn_call
@next:
 dec vn_ring_i
 bpl @neighbor
@done:
 rts

vn_actor:
 lda enemy,x
 cmp #47
 beq @seeker
 cmp #48
 beq @ring
 ldy #3
 jmp vn_call
@seeker:
 inc actor_anim,x
 stx n2_slot
 ldy #9
 jmp vn_call
@ring:
 inc actor_anim,x
 lda n2_timer,x
 beq @move
 dec n2_timer,x
 lda s2_pose,x
 clc
 adc #1
 cmp #7
 bcc @color
 lda #1
@color:
 sta s2_pose,x
 lda n2_timer,x
 bne @move
 lda #2
 sta s2_pose,x
@move:
 ldy #10
 jmp vn_call
vn_draw:
 lda enemy,x
 cmp #47
 bcs @native
 ldy #4
 jmp vn_call
@native:
 lda oam_full
 bne @done
 ldy s2_pose,x
 lda vn_shape_lo,y
 sta shape_ptr
 lda vn_shape_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
vn_mask:
 lda enemy,x
 cmp #47
 bcs @native
 ldy #5
 jmp vn_call
@native:
 ldy s2_pose,x
 lda vn_mask_lo,y
 sta ink_ptr
 lda vn_mask_hi,y
 sta ink_ptr+1
 ldy #31
@copy:
 lda (ink_ptr),y
 sta n2_mask_copy,y
 dey
 bpl @copy
 lda #<n2_mask_copy
 sta ink_ptr
 lda #>n2_mask_copy
 sta ink_ptr+1
 rts

vn_gates:
 ldx #VN_GATES-1
@site:
 stx vn_gate_i
 lda vn_gate_frame,x
 cmp #4
 bcc @available
 jmp @next
@available:
 lda vn_gate_lo,x
 sec
 sbc cam
 sta vn_save_x
 lda vn_gate_hi,x
 sbc cam_hi
 bne @next
 lda vn_save_x
 cmp #32
 bcs @next
 asl a
 asl a
 asl a
 cmp vn_gate_limit,x
 bcs @next
 lda vn_gate_time,x
 beq @write
 dec vn_gate_time,x
 bne @next
@write:
 lda #VN_GATE_WAIT
 sta vn_gate_time,x
 lda vn_gate_frame,x
 asl a
 asl a
 asl a
 asl a
 sta vn_form
 inc vn_gate_frame,x
 inc fx_request+SND_05
 lda #0
 sta vn_piece
@cell:
 ldx vn_gate_i
 lda vn_piece
 and #3
 clc
 adc vn_gate_lo,x
 and #63
 sta cr_col
 lda vn_piece
 lsr a
 lsr a
 clc
 adc vn_gate_y,x
 sta cr_row
 lda vn_piece
 ora vn_form
 tay
 lda vn_gate_wall,y
 sta cr_mode
 lda cr_row
 and #24
 asl a
 asl a
 asl a
 ora vn_piece
 ora vn_form
 tay
 lda vn_gate_ink,y
 jsr vn_write
 inc vn_piece
 lda vn_piece
 cmp #16
 bne @cell
 ldx vn_gate_i
@next:
 dex
 bmi @done
 jmp @site
@done:
 rts
vn_write:
 sta vn_arg
 ldy #8
 jmp vn_call

vn_end:
 lda vn_step
 bne @done
 lda #7
 sta boss
 lda #1
 sta vn_step
 sta vn_shot_wait
 lda #0
 sta vn_shot_port
 sta vn_ink
 lda #VN_HP
 sta vn_core_hp
 lda #0
 jmp vn_core_picture
@done:
 rts

vn_core_picture:
 sta vn_form
 lda #0
 sta vn_piece
@cell:
 lda vn_piece
 and #1
 clc
 adc #VN_CORE_COL&63
 and #63
 sta cr_col
 lda vn_piece
 lsr a
 clc
 adc #VN_CORE_ROW
 sta cr_row
 lda #2
 sta cr_mode
 lda vn_piece
 ora vn_form
 tay
 lda vn_core_tiles,y
 jsr vn_write
 inc vn_piece
 lda vn_piece
 cmp #4
 bne @cell
 rts

vn_hit:
 lda vn_step
 cmp #1
 bne @miss
 ldx slot
 lda shot_y,x
 sec
 sbc #VN_HIT_Y
 cmp #VN_BOX
 bcs @miss
 lda shot_x,x
 sec
 sbc #VN_HIT_X
 cmp #VN_BOX
 bcs @miss
 dec vn_core_hp
 bmi @destroy
 inc fx_request+SND_04
 sec
 rts
@destroy:
 inc vn_step
 lda #4
 jsr vn_core_picture
 lda #VN_SHAKE
 sta vn_clock
 lda #0
 ldx #11
@clear:
 sta enemy,x
 dex
 bpl @clear
 jsr bolts_clear
 lda #50
 sta vn_piece
@points:
 jsr score_ten
 dec vn_piece
 bne @points
 lda #VN_HIT_X+8
 sta fx_x
 lda #VN_HIT_Y+8
 sta fx_y
 lda #2
 jsr blast_spawn
 sec
 rts
@miss:
 clc
 rts

vn_battle:
 cmp #2
 beq @shake
 cmp #3
 beq @collapse
 cmp #4
 bne @fight
 jmp @escape
@fight:
 lda vn_core_hp
 cmp #VN_RED
 bcs @shots
 lda ticks
 and #4
 cmp vn_ink
 beq @shots
 sta vn_ink
 jsr vn_core_picture
@shots:
 dec vn_shot_wait
 beq @fire
 rts
@fire:
 ldx #VN_NORMAL_FIRE
 lda vn_core_hp
 cmp #VN_RED
 bcs @reload
 ldx #VN_RED_FIRE
@reload:
 stx vn_shot_wait
 inc vn_shot_port
 lda vn_shot_port
 lsr a
 and #1
 tay
 lda vn_shot_y,y
 sta fire_y
 lda #$a4
 sta fire_x
 ldy #12
 jmp vn_call
@shake:
 dec vn_clock
 beq @dissolve
 lda vn_clock
 lsr a
 and #1
 sta play_scroll_y
 rts
@dissolve:
 lda #0
 sta play_scroll_y
 sta vn_sweep
 sta vn_delay_hi
 inc vn_step
 rts
@collapse:
 ; Retire four world cells per tick through the same PPU queue as the shutters.
 ldx #3
 stx vn_piece
@erase:
 lda vn_sweep
 and #31
 clc
 adc cam
 and #63
 sta cr_col
 lda vn_sweep
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 ora vn_delay_hi
 sta cr_row
 lda #0
 sta cr_mode
 jsr vn_write
 inc vn_sweep
 bne @cell_done
 lda vn_delay_hi
 clc
 adc #8
 sta vn_delay_hi
@cell_done:
 lda cr_row
 cmp #21
 bne @more
 lda vn_sweep
 and #31
 beq @launch
@more:
 dec vn_piece
 bpl @erase
 rts
@launch:
 lda #0
 sta vn_fraction
 sta vn_speed
 inc vn_step
@escape:
 ; p01:$7666 increments the 8.8 horizontal speed by $0040 each tick.
 lda vn_fraction
 clc
 adc #$40
 sta vn_fraction
 bcc @speed
 inc vn_speed
@speed:
 lda shipx
 clc
 adc vn_speed
 bcs @exit
 sta shipx
 cmp #240
 bcc @done
@exit:
 lda death
 bne @done
 lda #1
 sta advance
@done:
 rts
