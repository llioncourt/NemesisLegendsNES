; Dedicated native bank for rooms 23..26. The shared engine still owns OAM,
; squad rewards, the two pilots, weapons and cartridge audio.
cr_ptr=$8a
cr_tileptr=$8c
cr_row=$62a0
cr_col=$62a1
cr_val=$62a2
cr_bit=$62a3
cr_ix=$62a4
cr_step=$62a5
cr_qr=$62a6
cr_qw=$62a7
cr_limit=$62a8
cr_index=$62a9
cr_wait=$62aa
cr_state=$62ab
cr_wait8=$62ac
cr_wait11=$62ad
cr_seed=$62ae
cr_mountptr=$62af
cr_prizeptr=$62b1
cr_work=$62b3
cr_gc=$62b4
cr_gr=$62b5
cr_masklo=$62b6
cr_maskhi=$62b7
cr_sel=$62b8
cr_src=$62b9
cr_fire=$62ba
cr_gate_t=$62c0
cr_gate_n=$62c3
cr_return=$62c6
cr_mount_order=$62c7
cr_hp=$62c8
cr_anim=$62ca
cr_clock=$62cc
cr_fired_tick=$628c
cr_shot_speed=$62ce
cr_product=$62cf
cr_port_t=$62d0
cr_port_on=$62d8
cr_lo=$6200
cr_hi=$6240
home_rank=$606a
home_fraction=$606c
home_arrival=$606e
home_entry_x=$6070
home_entry_y=$6072
cr_mut=$6100
cr_buffer=$7500
cr_qcol=$7b00
cr_qrow=$7c00
cr_method_lo:
 db <cr_tick,<cr_reset,<cr_hit,<cr_column,<cr_flush,<cr_actor,<cr_draw,<cr_mask,<cr_edge,<cr_end,<cr_gun
cr_method_hi:
 db >cr_tick,>cr_reset,>cr_hit,>cr_column,>cr_flush,>cr_actor,>cr_draw,>cr_mask,>cr_edge,>cr_end,>cr_gun
cr_dispatch:
 lda cr_method_lo,y
 sta p4_target
 lda cr_method_hi,y
 sta p4_target+1
 jmp (p4_target)
cr_calls_lo:
 db <n2_alloc,<n2_move,<n2_opening,<n2_generator,<n2_edge,<n2_actor,<n2_draw,<n2_copy_mask,<n2_aim
cr_calls_hi:
 db >n2_alloc,>n2_move,>n2_opening,>n2_generator,>n2_edge,>n2_actor,>n2_draw,>n2_copy_mask,>n2_aim
cr_planet:
 pha
 lda cr_calls_lo,y
 sta p4_target
 lda cr_calls_hi,y
 sta p4_target+1
 pla
 ldy #PLANET_BANK
 jmp cr_far
cr_alloc:
 ldy #0
 jmp cr_planet
cr_move:
 ldy #1
 jmp cr_planet
cr_random:
 lda cr_seed
 asl a
 bcc @save
 eor #$1d
@save:
 sta cr_seed
 rts
cr_zlo:
 db <cr_mount6,<cr_mount10,<cr_mount11,<cr_mount7
cr_zhi:
 db >cr_mount6,>cr_mount10,>cr_mount11,>cr_mount7
cr_reset:
 lda #0
 ldx #0
@pages:
 sta $6500,x
 sta $6600,x
 sta $6700,x
 sta $6100,x
 sta $6300,x
 sta $6200,x
 inx
 bne @pages
 lda #255
 ldx #63
@tags:
 sta cr_hi,x
 dex
 bpl @tags
 ldx #31
 lda #0
@pr_clear:
 sta cr_pr_type,x
 dex
 bpl @pr_clear
 ldx #5
@init_ink:
 lda cr_anim_base,x
 sta cr_ink,x
 dex
 bpl @init_ink
 lda #91
 sta cr_seed
 lda #3
 sta n2_rank
 ldx player
 lda p7_ret,x
 beq @ordinary
 ldy room
 cpy #P6_ROOM
 bne @side_rank
 sta cr_return
@side_rank:
 lda home_rank,x
 sta n2_rank
 lda home_fraction,x
 sta n2_rankfrac
@ordinary:
 ldy room
 cpy #27
 bcs @homeworld
 lda #12
 sta p4_obj_index
 lda room
 sec
 sbc #P6_ROOM
 tax
 lda cr_zlo,x
 sta cr_mountptr
 lda cr_zhi,x
 sta cr_mountptr+1
 lda #N2_GATE_WAIT
 sta n2_grace
 cpx #1
 bcc @done
 lda #0
 sta p4_obj_index
 lda #<cr_prize10
 ldy #>cr_prize10
 cpx #1
 beq @prizes
 lda #<cr_prize11
 ldy #>cr_prize11
@prizes:
 sta cr_prizeptr
 sty cr_prizeptr+1
@homeworld:
@done:
 rts
cr_edge:
 lda cr_mountptr
 sta cr_ptr
 lda cr_mountptr+1
 sta cr_ptr+1
@look:
 ldy #1
 lda (cr_ptr),y
 cmp distance_hi
 bcc @past
 bne @end
 dey
 lda (cr_ptr),y
 cmp distance
 bcc @past
 bne @end
 ldy #2
 lda (cr_ptr),y
 sta cr_work
 and #31
 asl a
 asl a
 asl a
 adc #40
 sta s2_y
 lda #248
 sta s2_x
 lda #7
 jsr cr_alloc
 bcc @past
 lda cr_work
 and #$20
 beq @floor
 lda #5
@floor:
 sta enemy_origin,x
 clc
 adc #2
 sta enemy_phase,x
 lda cr_work
 and #$40
 beq @quiet
 lda cr_work
 asl a
 lda #1
 adc #0
 sta enemy_drop,x
@quiet:
 lda #1
 sta enemy_vx,x
 lda #MOUNT_DELAY/2
 ldy cr_return
 beq @first_wait
 ; $65BC returns from $6667 with A=stage (6), before halving A.
 ; E358 is the one-based index, including previously passed mounts.
 lda #1
 sta n2_timer,x
 lda cr_mount_order
 clc
 adc #1
 and #3
 adc #3
@first_wait:
 sta enemy_vy,x
@past:
 inc cr_mount_order
 lda cr_ptr
 clc
 adc #3
 sta cr_ptr
 bcc @look
 inc cr_ptr+1
 jmp @look
@end:
 lda cr_ptr
 sta cr_mountptr
 lda cr_ptr+1
 sta cr_mountptr+1
 lda room
 cmp #P6_ROOM
 beq @opening
 cmp #P6_ROOM+3
 beq @done
 jmp cr_prizes
@opening:
 ldy #4
 jmp cr_planet
@done:
 rts
cr_tick:
 lda room
 cmp #P6_ROOM
 beq @active
 cmp #P6_ROOM+3
 beq @done
 jmp cr_collect
@active:
 lda #0
 sta cr_fired_tick
 jsr cr_animation
 lda cr_state
 beq @field
 jmp cr_battle
@field:
 jsr cr_growth_tick
 jsr cr_hatches
 lda n2_grace
 beq @waves
 dec n2_grace
 rts
@waves:
 inc n2_age
 ldy #2
 jsr cr_planet
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 tay
 lda cr_sectors,y
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 jsr cr_generator
 pla
 ldx n2_rank
 cpx #10
 bcc @done
 and #15
 jmp cr_generator
@done:
 rts
cr_generator:
 cmp #3
 bne @eight
 ldy #3
 jmp cr_planet
@eight:
 cmp #8
 bne @eleven
 lda cr_wait8
 beq @pair
 dec cr_wait8
 rts
@pair:
 lda #CR_PAIR_WAIT
 sta cr_wait8
 lda #2
 sta cr_fire
@member:
 lda #248
 sta s2_x
 lda #CR_PAIR_LOW
 ldy cr_fire
 cpy #2
 beq @spawn
 lda #CR_PAIR_HIGH
@spawn:
 sta s2_y
 lda #43
 jsr cr_alloc
 bcc @next
 lda #252
 ldy n2_rank
 cpy #6
 bcc @initial
 lda #250
@initial:
 sta enemy_vx,x
 lda #24
 cpy #6
 bcc @acc
 lda #40
@acc:
 sta s2_accel,x
@next:
 dec cr_fire
 bne @member
 rts
@eleven:
 cmp #11
 bne @done
 lda cr_wait11
 beq @splitter
 dec cr_wait11
 rts
@splitter:
 lda #CR_SPLIT_WAIT
 ldy n2_rank
 cpy #CR_SPLIT_RANK
 bcc @schedule
 lda #CR_SPLIT_FAST
@schedule:
 sta cr_wait11
 jsr cr_random
 and #7
 tay
@altitude:
 lda cr_split_y,y
 clc
 adc #40
 sta s2_y
 sec
 sbc shipy
 adc #23
 cmp #48
 bcs @launch
 iny
 tya
 and #7
 tay
 jmp @altitude
@launch:
 jsr cr_random
 and #1
 sta cr_work
 lda #248
 ldy cr_work
 beq @origin
 lda #12
@origin:
 sta s2_x
 lda #44
 jsr cr_alloc
 bcc @done
 lda #3
 sta n2_timer,x
 lda #6
 ldy cr_work
 beq @heading
 lda #14
@heading:
 sta n2_dir,x
 clc
 adc #2
 and #15
 jsr cr_heading
 lda #16
 sta n2_time2,x
 lda #34
 sta actor_timer,x
 lda #3
 sta s2_pose,x
@done:
 rts
cr_hatches:
 ldx #7
@port:
 stx cr_index
 lda distance_hi
 cmp #1
 beq @near_next_380
 jmp @next
@near_next_380:
 lda distance
 sec
 sbc cr_port_col,x
 bcc @next
 cmp #32
 bcs @next
 sta cr_work
 lda cr_port_on,x
 bne @armed
 inc cr_port_on,x
 jsr cr_random
 and #15
 clc
 adc #32
 sta cr_port_t,x
@armed:
 dec cr_port_t,x
 bne @next
 lda n2_rank
 lsr a
 and #7
 sta cr_sel
 jsr cr_random
 and #7
 clc
 adc #52
 sec
 sbc cr_sel
 sta cr_port_t,x
 lda cr_work
 asl a
 asl a
 asl a
 sta cr_work
 lda #8
 sec
 sbc cr_work
 sec
 sbc fine
 sta s2_x
 lda cr_port_y,x
 ldy cr_port_side,x
 beq @lower
 clc
 adc #16
@lower:
 sta s2_y
 lda #45
 jsr cr_alloc
 bcc @next
 ldy cr_index
 lda cr_port_side,y
 sta enemy_origin,x
 lda #13
 ldy enemy_origin,x
 bne @pose
 lda #16
@pose:
 sta s2_pose,x
 lda #24
 sta actor_timer,x
@next:
 ldx cr_index
 dex
 bmi @near_port_445
 jmp @port
@near_port_445:
 rts
cr_actor:
 lda enemy,x
 cmp #23
 bne @dispatch
 ldy cr_return
 beq @shared
 jsr cr_open_shot
@shared:
 ldy #5
 jmp cr_planet
@dispatch:
 cmp #28
 bne @other
 ldy cr_return
 beq @shared
 jmp cr_seeker
@other:
 cmp #43
 bcs @native
 ldy #5
 jmp cr_planet
@native:
 stx n2_slot
 inc actor_anim,x
 cmp #43
 bne @split
 jmp cr_brake
@split:
 cmp #44
 bne @port
 jmp cr_split
@port:
 cmp #45
 bne @bullet
 jmp cr_port
@bullet:
 jmp cr_move
cr_brake:
 lda actor_anim,x
 and #3
 bne @phase
 inc s2_pose,x
 lda s2_pose,x
 cmp #3
 bcc @phase
 lda #0
 sta s2_pose,x
@phase:
 lda enemy_phase,x
 beq @slow
 cmp #1
 beq @hold
 cmp #2
 bne @outgoing
 jmp @depart
@outgoing:
 dec actor_timer,x
 bne @motion
 lda #16
 ldy n2_rank
 cpy #6
 bcc @repeat
 lda #8
@repeat:
 sta actor_timer,x
 jsr cr_fire_from_actor
 jmp cr_move
@slow:
 jsr cr_brake_accel
 bmi @motion
 lda #32
 sta actor_timer,x
 inc enemy_phase,x
@motion:
 jmp cr_move
@hold:
 jsr cr_brake_accel
 dec actor_timer,x
 bne @motion
 inc enemy_phase,x
 lda #4
 sta actor_timer,x
 lda #0
 sta cr_fire
 sta enemy_vx,x
 sta s2_vxfrac,x
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
@volley:
 jsr bolt_slot
 bcc @more
 inc cr_fired_tick
 lda #0
 sta bolt_dx,x
 sta bolt_dy,x
 ldy cr_fire
 lda cr_fan,y
 sta bolt_dy_hi,x
 lda cr_fan+1,y
 sta bolt_dx_hi,x
@more:
 inc cr_fire
 inc cr_fire
 lda cr_fire
 cmp #6
 bcc @volley
 ldx n2_slot
 rts
@depart:
 dec actor_timer,x
 bne @motion
 inc enemy_phase,x
 lda #8
 sta actor_timer,x
 lda #252
 ldy n2_rank
 cpy #6
 bcc @speed
 lda #250
@speed:
 sta enemy_vx,x
 jmp cr_move
cr_brake_accel:
 lda s2_vxfrac,x
 clc
 adc s2_accel,x
 sta s2_vxfrac,x
 lda enemy_vx,x
 adc #0
 sta enemy_vx,x
 rts
cr_split:
 lda enemy_phase,x
 beq @near_chase_532
 jmp @chase
@near_chase_532:
 lda actor_timer,x
 cmp #20
 lda #3
 bcs @pose
 lda actor_timer,x
 cmp #15
 lda #4
 bcs @pose
 lda actor_timer,x
 cmp #4
 lda #5
 bcs @pose
 lda #6
@pose:
 sta s2_pose,x
 dec n2_time2,x
 bne @lifetime
 jsr cr_random
 and #3
 clc
 adc n2_dir,x
 and #15
 jsr cr_heading
 lda #16
 sta n2_time2,x
@lifetime:
 dec actor_timer,x
 beq @near_bounce_539
 jmp @bounce
@near_bounce_539:
 inc enemy_phase,x
 lda #2
 sta cr_fire
@child:
 ldx n2_slot
 lda enemy_x,x
 sta s2_x
 lda enemy_y,x
 sta s2_y
 lda #44
 jsr cr_alloc
 bcc @missed
 inc enemy_phase,x
 lda #3
 sta n2_timer,x
 lda #7
 sta s2_pose,x
 lda #24
 sta actor_timer,x
 ldy n2_slot
 lda n2_frame,y
 clc
 ldy cr_fire
 cpy #2
 clc
 beq @plus
 adc #12
@plus:
 adc #2
 and #15
 jsr cr_heading
@missed:
 dec cr_fire
 bne @child
 ldx n2_slot
 lda #16
 sta actor_timer,x
 lda #7
 sta s2_pose,x
@chase:
 lda actor_anim,x
 and #3
 bne @steer
 inc s2_pose,x
 lda s2_pose,x
 cmp #13
 bcc @steer
 lda #7
 sta s2_pose,x
@steer:
 dec actor_timer,x
 bne @bounce
 lda #8
 ldy enemy_phase,x
 cpy #1
 beq @reaim
 lda #40
@reaim:
 sta actor_timer,x
 lda enemy_phase,x
 eor #3
 sta enemy_phase,x
 cmp #1
 bne @bounce
 lda shipy
 cmp enemy_y,x
 lda #2
 bcs @chase_y
 lda #254
@chase_y:
 sta enemy_vy,x
 lda shipx
 cmp enemy_x,x
 lda #2
 bcs @chase_x
 lda #254
@chase_x:
 sta enemy_vx,x
@bounce:
 lda enemy_y,x
 cmp #48
 bcc @down
 cmp #192
 bcc @move
 lda #254
 bne @reflect
@down:
 lda #2
@reflect:
 sta enemy_vy,x
@move:
 jmp cr_move
cr_heading:
 sta n2_frame,x
 ldy n2_rank
 cpy #6
 bcc @base
 ora #16
@base:
 tay
 lda cr_dir_xlo,y
 sta s2_vxfrac,x
 lda cr_dir_xhi,y
 sta enemy_vx,x
 lda cr_dir_ylo,y
 sta s2_vyfrac,x
 lda cr_dir_yhi,y
 sta enemy_vy,x
 rts
cr_port:
 lda enemy_phase,x
 bne @flight
 lda boss
 bne @timer
 dec enemy_x,x
 beq @gone
@timer:
 dec actor_timer,x
 lda actor_timer,x
 cmp #8
 beq @next
 cmp #0
 bne @done
 inc enemy_phase,x
 jsr cr_port_speed
@next:
 inc s2_pose,x
@done:
 rts
@flight:
 dec actor_timer,x
 bne @curve
 jsr cr_port_speed
@curve:
 lda #32
 ldy enemy_origin,x
 beq @accel
 lda #224
@accel:
 clc
 adc s2_vyfrac,x
 sta s2_vyfrac,x
 lda #0
 ldy enemy_origin,x
 beq @carry
 lda #255
@carry:
 adc enemy_vy,x
 sta enemy_vy,x
 jmp cr_move
@gone:
 lda #0
 sta enemy,x
 rts
cr_port_speed:
 lda #30
 sta actor_timer,x
 lda #252
 ldy enemy_origin,x
 beq @set
 lda #4
@set:
 sta enemy_vy,x
 lda #0
 sta s2_vyfrac,x
 rts
cr_draw:
 lda enemy,x
 cmp #43
 bcs @crystal
 ldy #6
 jmp cr_planet
@crystal:
 lda oam_full
 bne @done
 ldy s2_pose,x
 lda cr_shape_lo,y
 sta shape_ptr
 lda cr_shape_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
cr_mask:
 lda enemy,x
 cmp #43
 bcs @crystal
 ldy #7
 jmp cr_planet
@crystal:
 ldy s2_pose,x
 lda cr_masks_lo,y
 sta ink_ptr
 lda cr_masks_hi,y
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
cr_mode=$62bb
cr_px=$62bc
cr_py=$62bd
cr_emit_i=$62be
cr_cy=$62bf
; The buffer is 22 rows of 64 bytes. Only the active room owns this SRAM.
cr_point:
 lda cr_row
 lsr a
 lsr a
 clc
 adc #>cr_buffer
 sta cr_tileptr+1
 lda cr_row
 ror a
 ror a
 ror a
 and #$c0
 sta cr_tileptr
 ldy cr_col
 rts
cr_column:
 lda room
 cmp #P6_ROOM
 bne @begin
 lda cam_hi
 cmp #>CR_SWITCH
 bcc @begin
 bne @upper
 lda cam
 cmp #<CR_SWITCH
 bcc @begin
@upper:
 lda #CR_UPPER
 sta field_upper_page
@begin:
 lda world
 and #63
 sta cr_col
 tax
 lda cr_hi,x
 cmp world_hi
 bne @new
 lda cr_lo,x
 cmp world
 beq @restore
@new:
 lda world
 sta cr_lo,x
 lda world_hi
 sta cr_hi,x
 ldy column+31
 lda cr_mask0,y
 sta cr_mut,x
 lda cr_mask1,y
 sta cr_mut+64,x
 lda cr_mask2,y
 sta cr_mut+128,x
 lda column+22
 sta p3_visible_mask,x
 lda column+23
 sta p3_visible_mask+64,x
 lda column+24
 sta p3_visible_mask+128,x
 lda #21
 sta cr_row
@save:
 jsr cr_point
 ldx cr_row
 lda column,x
 sta (cr_tileptr),y
 dec cr_row
 bpl @save
 rts
@restore:
 lda p3_visible_mask,x
 sta column+22
 lda p3_visible_mask+64,x
 sta column+23
 lda p3_visible_mask+128,x
 sta column+24
 lda #21
 sta cr_row
@load:
 jsr cr_point
 lda (cr_tileptr),y
 ldx cr_row
 sta column,x
 dec cr_row
 bpl @load
 rts
cr_address_bit:
 lda cr_row
 and #7
 tay
 lda bit_masks,y
 sta cr_bit
 lda cr_row
 and #24
 asl a
 asl a
 asl a
 ora cr_col
 tax
 rts
cr_write:
 sta cr_val
 jsr cr_point
 lda (cr_tileptr),y
 cmp cr_val
 beq @collision
 lda cr_val
 sta (cr_tileptr),y
 ldx cr_qw
 lda cr_col
 sta cr_qcol,x
 lda cr_row
 sta cr_qrow,x
 inc cr_qw
@collision:
 lda cr_mode
 cmp #2
 beq @done
 jsr cr_address_bit
 lda cr_bit
 eor #255
 and cr_mut,x
 sta cr_mut,x
 lda cr_bit
 eor #255
 and p3_visible_mask,x
 sta p3_visible_mask,x
 lda cr_mode
 beq @done
 lda cr_bit
 ora p3_visible_mask,x
 sta p3_visible_mask,x
 lda cr_mode
 cmp #1
 bne @done
 lda cr_bit
 ora cr_mut,x
 sta cr_mut,x
@done:
 rts
cr_flush:
 lda arena_dirty
 ora column_flag
 ora flow_state
 ora ending_mode
 beq @near_done_860
 jmp @done
@near_done_860:
 lda cr_qr
 cmp cr_qw
 beq @done
 lda #0
 sta cr_emit_i
 lda #16
 sta cr_limit
@piece:
 ldx cr_qr
 lda cr_qcol,x
 sta cr_col
 sec
 sbc cam
 and #63
 cmp #32
 bcs @next
 lda cr_qrow,x
 sta cr_row
 clc
 adc #4
 sta cr_cy
 lsr a
 lsr a
 lsr a
 ora #$20
 ldx cr_col
 cpx #32
 bcc @first
 ora #4
@first:
 ldy #6
 jsr cr_ppu
 lda cr_cy
 asl a
 asl a
 asl a
 asl a
 asl a
 sta cr_cy
 lda cr_col
 and #31
 ora cr_cy
 ldy #6
 jsr cr_ppu
 jsr cr_point
 lda (cr_tileptr),y
 ldy #7
 jsr cr_ppu
 dec cr_limit
@next:
 inc cr_qr
 lda cr_limit
 beq @publish
 lda cr_qr
 cmp cr_qw
 bne @piece
@publish:
 ldx cr_emit_i
 beq @done
 lda #$60
 sta arena_commands,x
 lda #1
 sta arena_dirty
@done:
 rts
; Sixteen cells take 240 bytes of display-list code and 48 PPU writes.
cr_ppu:
 pha
 ldx cr_emit_i
 lda #$a9
 sta arena_commands,x
 pla
 sta arena_commands+1,x
 lda #$8d
 sta arena_commands+2,x
 tya
 sta arena_commands+3,x
 lda #$20
 sta arena_commands+4,x
 txa
 clc
 adc #5
 sta cr_emit_i
 rts
cr_growth_tick:
 ldx #2
@area:
 stx cr_index
 lda cr_gate_n,x
 cmp #11
 bcs @next
 lda cam_hi
 bne @next
 lda cr_growth,x
 sec
 sbc cam
 cmp #16
 bcs @next
 lda cr_gate_t,x
 bne @wait
 lda #6
 sta cr_gate_t,x
@wait:
 dec cr_gate_t,x
 bne @next
 lda cr_gate_n,x
 sta cr_gr
 sta cr_row
 jsr cr_grow_row
 ldx cr_index
 lda #20
 sec
 sbc cr_gate_n,x
 sta cr_row
 clc
 adc #1
 sta cr_gr
 jsr cr_grow_row
 ldx cr_index
 inc cr_gate_n,x
@next:
 ldx cr_index
 dex
 bpl @area
 rts
cr_grow_row:
 ldx cr_index
 lda cr_offsets,x
 clc
 adc cr_gr
 adc cr_gr
 tay
 lda cr_growth_bits,y
 sta cr_masklo
 lda cr_growth_bits+1,y
 sta cr_maskhi
 lda cr_growth,x
 and #63
 sta cr_col
 lda #16
 sta cr_gc
 lda #1
 sta cr_mode
@cell:
 asl cr_masklo
 rol cr_maskhi
 bcc @skip
 lda cr_row
 lsr a
 lsr a
 and #6
 sta cr_sel
 jsr cr_random
 and #15
 beq @first
 inc cr_sel
@first:
 ldy cr_sel
 lda cr_bricks,y
 jsr cr_write
@skip:
 inc cr_col
 lda cr_col
 and #63
 sta cr_col
 dec cr_gc
 bne @cell
 rts
cr_offsets:
 db 0,44,88
cr_hit:
 ldx slot
 lda shot_y,x
 sec
 sbc #32
 bcc @miss
 lsr a
 lsr a
 lsr a
 cmp #22
 bcs @miss
 sta cr_row
 lda shot_x,x
 clc
 adc fine
 ror a
 lsr a
 lsr a
 clc
 adc cam
 and #63
 sta cr_col
 lda room
 cmp #P6_ROOM
 beq @main
 jsr cr_secret_hit
 bcc @block
 rts
@main:
 lda cr_state
 cmp #1
 bne @block
 ldy #1
@target:
 lda cr_hp,y
 beq @other
 ldx slot
 lda shot_x,x
 sec
 sbc #184
 cmp #16
 bcs @block
 lda shot_y,x
 sec
 sbc cr_target_y,y
 cmp #16
 bcc @reactor
@other:
 dey
 bpl @target
@block:
 jsr cr_address_bit
 lda cr_mut,x
 and cr_bit
 beq @miss
 lda #0
 sta cr_mode
 jsr cr_write
 inc fx_request+SND_08
 sec
 rts
@miss:
 clc
 rts
@reactor:
 tya
 tax
 dec cr_hp,x
 bne @spark
 lda #0
 sta cr_mode
 jsr cr_paint
 ldx cr_src
 lda #192
 sta fx_x
 lda cr_target_y,x
 clc
 adc #8
 sta fx_y
 lda #2
 jsr blast_spawn
 jmp @accepted
@spark:
 lda cr_hp,x
 and #3
 bne @accepted
 jsr blast_impact
@accepted:
 sec
 rts
cr_target_y:
 db 72,144
cr_end:
 lda room
 cmp #P6_ROOM
 beq @battle
 cmp #P6_ROOM+3
 beq @hold
 lda #1
 sta advance
 rts
@hold:
 lda #6
 sta boss
 rts
@battle:
 lda #7
 sta boss
 lda #1
 sta cr_state
 ldx #1
@target:
 txa
 asl a
 asl a
 asl a
 tay
 lda cr_reactors+3,y
 sta cr_hp,x
 lda cr_reactors+4,y
 sta cr_anim,x
 lda cr_reactors+5,y
 sta cr_clock,x
 jsr cr_paint
 ldx cr_src
 dex
 bpl @target
 rts
cr_paint:
 stx cr_src
 lda cr_anim,x
 asl a
 asl a
 cpx #0
 beq @start
 ora #16
@start:
 sta cr_sel
 lda #0
 sta cr_gc
@tile:
 ldx cr_src
 lda cr_target_y,x
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 sta cr_row
 lda cr_gc
 lsr a
 clc
 adc cr_row
 sta cr_row
 lda cr_gc
 and #1
 clc
 adc #23
 adc cam
 and #63
 sta cr_col
 lda cr_hp,x
 beq @clear
 lda #2
 sta cr_mode
 ldy cr_sel
 lda cr_reactor_tiles,y
 jmp @put
@clear:
 lda #0
 sta cr_mode
@put:
 jsr cr_write
 inc cr_sel
 inc cr_gc
 lda cr_gc
 cmp #4
 bcc @tile
 rts
cr_battle:
 lda cr_state
 cmp #2
 bne @cores
 dec cr_wait
 bne @done
 inc cr_state
 lda #1
 sta advance
@done:
 rts
@cores:
 cmp #1
 bne @done
 lda cr_hp
 ora cr_hp+1
 bne @active
 lda #2
 sta cr_state
 lda #CR_COLLAPSE_WAIT
 sta cr_wait
 lda #10
 sta cr_work
@award:
 jsr score_ten
 dec cr_work
 bne @award
 rts
@active:
 ldx #1
@core:
 lda cr_hp,x
 beq @other
 dec cr_clock,x
 bne @other
 cmp #16
 lda #2
 bcc @clock
 lda #10
@clock:
 sta cr_clock,x
 lda cr_anim,x
 eor #1
 sta cr_anim,x
 jsr cr_paint
 ldx cr_src
@other:
 dex
 bpl @core
 inc n2_age
 lda n2_age
 and #1
 bne @done
 jsr cr_random
 and #31
 clc
 adc #CR_CORE_SWITCH_X
 sta cr_sel
 jsr cr_random
 and #30
 tay
 lda cr_bolts,y
 sta cr_masklo
 lda cr_bolts+1,y
 sta cr_maskhi
 lda n2_age
 and #2
 beq @direction
 lda #0
 sec
 sbc cr_masklo
 sta cr_masklo
 lda #0
 sbc cr_maskhi
 sta cr_maskhi
@direction:
 lda shipx
 cmp cr_sel
 bcs @side_nozzle
 jsr cr_random
 and #6
 tay
 lda cr_muzzles,y
 clc
 adc #40
 sta s2_y
 lda cr_muzzles+1,y
 clc
 adc #8
 sta s2_x
 lda #0
 beq @create
@side_nozzle:
 lda #CR_CORE_NOZZLE_X
 sta s2_x
 lda #CR_CORE_HIGH_Y
 ldy shipy
 cpy #CR_CORE_SWITCH_Y
 bcc @height
 lda #CR_CORE_LOW_Y
@height:
 sta s2_y
 lda #1
@create:
 sta cr_fire
 lda #46
 jsr cr_alloc
 bcs @created
 rts
@created:
 lda #19
 sta s2_pose,x
 lda cr_fire
 bne @vertical
 lda #249
 sta enemy_vx,x
 lda cr_masklo
 sta s2_vyfrac,x
 lda cr_maskhi
 sta enemy_vy,x
 rts
@vertical:
 lda cr_masklo
 sta s2_vxfrac,x
 lda cr_maskhi
 sta enemy_vx,x
 lda #251
 ldy shipy
 cpy #CR_CORE_SWITCH_Y
 bcc @v
 lda #5
@v:
 sta enemy_vy,x
 rts
cr_pr_x=$7a80
cr_pr_h=$7aa0
cr_pr_r=$7ac0
cr_pr_type=$7ae0
cr_prize_i=$629d
cr_chain=$629e
cr_prid=$629f
cr_prizes:
 lda cr_prizeptr
 sta cr_ptr
 lda cr_prizeptr+1
 sta cr_ptr+1
@read:
 ldy #0
 lda (cr_ptr),y
 cmp #255
 beq @done
 sta cr_work
 iny
 lda (cr_ptr),y
 sta cr_px
 iny
 lda (cr_ptr),y
 sta cr_py
 and #7
 cmp distance_hi
 bcc @skip
 bne @done
 lda cr_px
 cmp distance
 bcc @skip
 bne @done
 ldx cr_prize_i
 lda cr_px
 sta cr_pr_x,x
 lda distance_hi
 sta cr_pr_h,x
 lda cr_py
 lsr a
 lsr a
 lsr a
 sta cr_pr_r,x
 lda cr_work
 sta cr_pr_type,x
 inx
 txa
 and #31
 sta cr_prize_i
@skip:
 clc
 lda cr_ptr
 adc #3
 sta cr_ptr
 bcc @read
 inc cr_ptr+1
 jmp @read
@done:
 lda cr_ptr
 sta cr_prizeptr
 lda cr_ptr+1
 sta cr_prizeptr+1
 rts
; Visible treasure gets drawn after both columns have arrived. Concealed
; treasure becomes visible on a hit before either pilot can collect it.
cr_collect:
 ldx #31
@scan:
 lda cr_pr_type,x
 bne @near_next_1391
 jmp @next
@near_next_1391:
 stx cr_prid
 lda cr_pr_x,x
 sec
 sbc cam
 sta cr_px
 lda cr_pr_h,x
 sbc cam_hi
 bne @expire
 lda cr_px
 cmp #31
 bcs @next
 asl a
 asl a
 asl a
 sec
 sbc fine
 sta cr_px
 lda cr_pr_r,x
 asl a
 asl a
 asl a
 clc
 adc #32
 sta cr_py
 lda cr_pr_type,x
 cmp #11
 bcc @next
 bmi @contact
 ora #128
 sta cr_pr_type,x
 jsr cr_pr_paint
@contact:
 lda shipx
 sec
 sbc cr_px
 clc
 adc #5
 cmp #26
 bcs @next
 lda shipy
 sec
 sbc cr_py
 clc
 adc #4
 cmp #24
 bcs @next
 lda #0
 sta cr_pr_type,x
 jsr cr_pr_paint
 ldy cr_chain
 lda cr_points,y
 sta cr_work
 cpy #6
 bcs @points
 inc cr_chain
@points:
 jsr score_ten
 dec cr_work
 bne @points
 inc fx_request+SND_0D
 ldx cr_prid
 jmp @next
@expire:
 lda #0
 sta cr_pr_type,x
@next:
 dex
 bmi @near_scan_1459
 jmp @scan
@near_scan_1459:
 rts
cr_pr_paint:
 lda #0
 sta cr_gc
@cell:
 ldx cr_prid
 lda cr_gc
 lsr a
 clc
 adc cr_pr_r,x
 sta cr_row
 lda cr_gc
 and #1
 clc
 adc cr_pr_x,x
 and #63
 sta cr_col
 lda #2
 sta cr_mode
 lda cr_pr_type,x
 beq @set
 lda cr_row
 lsr a
 and #12
 clc
 adc cr_gc
 ldx room
 cpx #P6_ROOM+1
 beq @tile
 adc #12
@tile:
 tay
 lda cr_prize_tiles,y
@set:
 jsr cr_write
 inc cr_gc
 lda cr_gc
 cmp #4
 bcc @cell
 ldx cr_prid
 rts
cr_secret_hit:
 ldx #31
@scan:
 lda cr_pr_type,x
 beq @next
 cmp #11
 bcs @next
 lda cr_row
 sec
 sbc cr_pr_r,x
 cmp #2
 bcs @next
 lda cr_col
 sec
 sbc cr_pr_x,x
 and #63
 cmp #2
 bcs @next
 lda #11
 ora #128
 sta cr_pr_type,x
 stx cr_prid
 jsr cr_pr_paint
 sec
 rts
@next:
 dex
 bpl @scan
 clc
 rts

cr_gun:
 stx mount_actor
 lda boss
 bne @pose
 dec enemy_x,x
 bne @pose
 lda #0
 sta enemy,x
 rts
@pose:
 lda shipx
 sec
 sbc enemy_x,x
 bcs @right
 eor #255
 clc
 adc #1
 ldy #1
 bne @side
@right:
 ldy #0
@side:
 sty mount_side_bit
 sta mount_x_gap
 lda shipy
 sec
 sbc enemy_y,x
 bcs @below
 eor #255
 clc
 adc #1
@below:
 sta mount_y_gap
 lsr a
 cmp mount_x_gap
 bcs @vertical
 lda mount_x_gap
 lsr a
 cmp mount_y_gap
 lda #0
 bcs @angle
 lda #1
@angle:
 ldy mount_side_bit
 beq @set
 eor #255
 clc
 adc #5
 jmp @set
@vertical:
 lda #2
@set:
 clc
 adc enemy_origin,x
 sta enemy_phase,x
 lda n2_local,x
 bne @open
 jsr cr_same_side
 bcc @done
 dec enemy_vy,x
 bne @done
 lda #8
 sta n2_local,x
 rts
@open:
 dec n2_local,x
 beq @reload
 lda n2_local,x
 cmp #4
 bne @done
 jsr cr_same_side
 bcc @done
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 lda cr_return
 beq @usual_shot
 jsr cr_aimed
 jmp @fired
@usual_shot:
 jsr fire_aimed
@fired:
 ldx mount_actor
 rts
@reload:
 lda cr_return
 beq @outbound
 jmp cr_gun_reload
@outbound:
 lda n2_rank
 lsr a
 cmp #7
 bcc @rank
 lda #7
@rank:
 tay
 lda cr_gun_delay,y
 sta enemy_vy,x
@done:
 rts
cr_same_side:
 lda shipy
 cmp enemy_y,x
 ldy enemy_origin,x
 bne @result
 bcc @yes
 clc
 rts
@yes:
 sec
@result:
 rts

; p09:$B979 refreshes one character in one or two SCREEN 2 thirds per tick.
; The NES updates only the visible instances of that character.
cr_ink=$6280
cr_ink_i=$6286
cr_ink_group=$6287
cr_ink_old=$6288
cr_ink_lane=$6289
cr_ink_off=$628a
cr_ink_prev=$628b
cr_animation:
 lda cr_qw
 sec
 sbc cr_qr
 cmp #80
 bcs @done
 ldy cr_ink_i
 ldx cr_anim_ids,y
 stx cr_ink_group
 lda cr_ink,x
 sta cr_ink_old
 lda cr_anim_tiles,y
 sta cr_ink,x
 inc cr_ink_i
 lda cr_ink_i
 cmp #23
 bcc @sector
 lda #0
 sta cr_ink_i
@sector:
 lda cam_hi
 lsr a
 lda cam
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 sta cr_ink_lane
 txa
 asl a
 asl a
 asl a
 asl a
 ora cr_ink_lane
 sta cr_ink_lane
 jsr cr_anim_lane
 inc cr_ink_lane
 jsr cr_anim_lane
@done:
 rts
cr_anim_lane:
 ldy cr_ink_lane
 lda cr_anim_lanes_lo,y
 sta cr_ptr
 lda cr_anim_lanes_hi,y
 sta cr_ptr+1
 ldy #0
@scan:
 lda (cr_ptr),y
 bmi @done
 sta cr_col
 iny
 lda (cr_ptr),y
 sta cr_row
 iny
 sty cr_ink_off
 lda cr_col
 sec
 sbc cam
 and #63
 cmp #32
 bcs @next
 jsr cr_point
 lda (cr_tileptr),y
 ldx cr_ink_group
 cmp cr_ink_old
 beq @write
 cmp cr_anim_base,x
 bne @next
@write:
 lda #2
 sta cr_mode
 lda cr_ink,x
 jsr cr_write
@next:
 ldy cr_ink_off
 jmp @scan
@done:
 rts

; The distress scene, the crystal field, and the battery journal each use
; different banks. Only the following six bytes cross those boundaries.
cr_load_return:
 lda state_sram+$30,x
 cmp #2
 bcs @done
 eor state_sram+3,x
 eor #$a7
 cmp state_sram+$31,x
 bne @done
 lda state_sram+$30,x
 sta p7_ret
 beq @done
 sta home_arrival
 ; Older journals recorded the route only. Use the original continue rank
 ; for the eighth ordinary planet reached ($68AA).
 lda #4
 sta home_rank
 lda #0
 sta home_fraction
 lda state_sram+$38,x
 and #$f0
 cmp #$a0
 bne @done
 lda state_sram+$38,x
 eor state_sram+$39,x
 eor state_sram+3,x
 eor #$56
 cmp state_sram+$3a,x
 bne @done
 lda state_sram+$38,x
 and #15
 sta home_rank
 lda state_sram+$39,x
 sta home_fraction
@done:
 rts

cr_place_ship:
 ldx player
 lda p7_ret,x
 beq @done
 lda room
 cmp #SECOND_ROOM
 bcc @done
 cmp #ROOM_COUNT
 bcs @done
 tay
 lda home_continue_rank-SECOND_ROOM,y
 cmp #255
 beq @forget
 cpy #P6_ROOM
 bne @planet
 lda home_arrival,x
 beq @retry
 ; $BAD0 centers both ships and $5D80 resets their option trails.
 dec home_arrival,x
 lda #CR_HOME_X
 ldy #CR_HOME_Y
 bne @place
@planet:
 lda home_arrival,x
 cmp #2
 bne @forget
 lda #0
 sta home_arrival,x
 lda home_entry_x,x
 ldy home_entry_y,x
 jmp @place
@forget:
 lda #0
 sta home_arrival,x
@retry:
 lda #CR_RETRY_X
 ldy #CR_RETRY_Y
@place:
 sta shipx
 sty shipy
@done:
 rts

cr_return_loss:
 ldx player
 lda p7_ret,x
 beq @done
 ldy room
 cpy #SECOND_ROOM
 bcc @done
 cpy #ROOM_COUNT
 bcs @done
 lda home_continue_rank-SECOND_ROOM,y
 cmp #255
 beq @done
 sta home_rank,x
 lda n2_rankfrac
 sta home_fraction,x
 lda #0
 sta home_arrival,x
@done:
 rts

cr_gun_reload:
 inc n2_timer,x
 lda n2_timer,x
 and #3
 php
 ldy n2_rank
 lda cr_gun_delay,y
 plp
 bne @shield
 asl a
@shield:
 ldy shield
 beq @progress
 sec
 sbc #4
@progress:
 ; E206=8 after planet seven. $6667 subtracts E206 >> 2.
 sec
 sbc #2
 cmp #12
 bcs @store
 lda #12
@store:
 sta enemy_vy,x
 rts

cr_open_shot:
 lda n2_local,x
 bne @count
 inc n2_local,x
 jsr cr_random
 and #7
 ldy n2_rank
 clc
 adc cr_open_delay,y
 sta n2_clock,x
 rts
@count:
 dec n2_clock,x
 bne @done
 ; $A715 calls the random routine, but $BB44 replaces A with X+8.
 ; There is no store to IX+15: the next decrement wraps to $FF.
 jmp cr_fire_from_actor
@done:
 rts

cr_fire_from_actor:
 stx n2_slot
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 jsr cr_aimed
 ldx n2_slot
 rts

; p02:$9B59 calls two independent triggers, then steers vertically.
cr_seeker:
 lda n2_local,x
 bne @frame
 inc n2_local,x
 lda #0
 sta n2_frame,x
 jsr cr_set_cooldown
@frame:
 lda ticks
 and #3
 bne @timers
 inc n2_frame,x
 ldy n2_frame,x
 cpy #7
 bcc @draw
 ldy #0
 tya
 sta n2_frame,x
@draw:
 lda cr_seek_poses,y
 sta s2_pose,x
@timers:
 dec n2_timer,x
 bne @ahead
 lda cr_fired_tick
 beq @fire
 inc n2_timer,x
 bne @ahead
@fire:
 jsr cr_fire_from_actor
 jsr cr_set_cooldown
@ahead:
 lda shipx
 cmp enemy_x,x
 bcc @steer
 dec n2_clock,x
 bne @steer
 jsr cr_fire_from_actor
@steer:
 lda #$fd
 sta enemy_vx,x
 lda shipy
 cmp enemy_y,x
 lda s2_vyfrac,x
 bcc @up
 clc
 adc #$16
 sta s2_vyfrac,x
 bcc @move
 inc enemy_vy,x
 jmp cr_move
@up:
 sec
 sbc #$16
 sta s2_vyfrac,x
 bcs @move
 dec enemy_vy,x
@move:
 jmp cr_move
cr_set_cooldown:
 jsr cr_random
 and #7
 ldy n2_rank
 clc
 adc cr_open_delay,y
 sta n2_timer,x
 rts

; p02:$938F uses ten slots, the shooter's muzzle and the ship's top-left
; coordinate. Use the original quadrants, close-shot test and 8.8 products.
cr_aimed:
 lda n2_grace
 beq @ready
 rts
@ready:
 ldy #0
 sty bolt_sign_x
 sty bolt_sign_y
 lda shipy
 sec
 sbc #8
 sec
 sbc fire_y
 bcs @positive_y
 eor #255
 adc #1
 inc bolt_sign_y
@positive_y:
 and #$f0
 sta temp
 lda shipx
 sec
 sbc #8
 sec
 sbc fire_x
 bcs @positive_x
 eor #255
 adc #1
 inc bolt_sign_x
@positive_x:
 tay
 clc
 adc temp
 bcs @far
 cmp #$30
 bcs @far
 rts
@far:
 tya
 lsr a
 lsr a
 lsr a
 lsr a
 ora temp
 tay
 lda cr_aim_angles,y
 sta bolt_angle
 jsr bolt_slot
 bcc @done
 inc cr_fired_tick
 lda n2_rank
 asl a
 clc
 adc #CR_AIM_BASE
 cmp #CR_AIM_MAX
 bcc @speed
 lda #CR_AIM_MAX
@speed:
 sta cr_shot_speed
 ldy bolt_angle
 jsr cr_component
 sta bolt_dy,x
 tya
 sta bolt_dy_hi,x
 lda bolt_sign_y
 beq @horizontal
 lda #0
 sec
 sbc bolt_dy,x
 sta bolt_dy,x
 lda #0
 sbc bolt_dy_hi,x
 sta bolt_dy_hi,x
@horizontal:
 lda #63
 sec
 sbc bolt_angle
 tay
 jsr cr_component
 sta bolt_dx,x
 tya
 sta bolt_dx_hi,x
 lda bolt_sign_x
 beq @done
 lda #0
 sec
 sbc bolt_dx,x
 sta bolt_dx,x
 lda #0
 sbc bolt_dx_hi,x
 sta bolt_dx_hi,x
@done:
 rts

cr_component:
 lda cr_aim_sine,y
 sta cr_product
 lda #0
 ldy #8
 lsr cr_product
@multiply:
 bcc @rotate
 clc
 adc cr_shot_speed
@rotate:
 ror a
 ; The bit shifted out of the low byte selects the next partial sum.
 ror cr_product
 dey
 bne @multiply
 sta cr_work
 lda cr_product
 ldy #5
@scale:
 lsr cr_work
 ror a
 dey
 bne @scale
 ldy cr_work
 rts
