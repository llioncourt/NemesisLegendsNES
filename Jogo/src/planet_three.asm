; Static MSX class numbers are translated only at allocation. The common flight
; loop still owns squad, capsule, pixel-mask, bank and projectile bookkeeping.
p3_gap6=$7720
p3_count6=$7721
p3_schedule=$7723
p3_hatch_wait=$7724
p3_hatch_left=$7728
p3_hatch_i=$772d
p3_prize_chain=$772e
p3_aimx=$7730
p3_aimy=$7731
p3_steer=$7732
p3_signx=$7733
p3_signy=$7734
p3_angle=$7735
p3_carry_i=$7736
p3_lowptr=$84
p3_highptr=$82

p3_alloc_call:
 pha
 lda #<n2_alloc
 sta p3_target
 lda #>n2_alloc
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_track_one_call:
 pha
 lda #<n2_generator
 sta p3_target
 lda #>n2_generator
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_tracker_call:
 pha
 lda #<n2_tracker
 sta p3_target
 lda #>n2_tracker
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_port_call:
 pha
 lda #<n2_port
 sta p3_target
 lda #>n2_port
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_move_call:
 pha
 lda #<n2_move
 sta p3_target
 lda #>n2_move
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_fire_call:
 ldy room
 cpy #P5_ROOM
 bne @ordinary
 lda #<cr_fire_from_actor
 sta p3_target
 lda #>cr_fire_from_actor
 sta p3_target+1
 ldy #P6_BANK
 jmp p3_call
@ordinary:
 pha
 lda #<n2_aim
 sta p3_target
 lda #>n2_aim
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_group_call:
 pha
 lda #<planet_group
 sta p3_target
 lda #>planet_group
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_rng_call:
 pha
 lda #<p2_rng
 sta p3_target
 lda #>p2_rng
 sta p3_target+1
 pla
 ldy #PLANET_BANK
 jmp p3_call
p3_architecture_call:
 pha
 lda #<p3_features
 sta p3_target
 lda #>p3_features
 sta p3_target+1
 pla
 ldy #P3_SCENE
 jmp p3_call

p3_edge:
 lda room
 cmp #P6_ROOM
 bcc @prior
 ldy #8
 jmp cr_bridge
@prior:
 jsr sequel_column
 lda room
 cmp #P5_ROOM
 bne @old_edge
 lda distance_hi
 cmp #>P5_STOP
 bne @opening
 lda distance
 cmp #<P5_STOP
 bne @opening
 ldy #8
 jmp p4_gate
@old_edge:
 cmp #P4_ROOM
 bne @other_room
 lda distance_hi
 cmp #>P4_STOP
 bne @opening
 lda distance
 cmp #<P4_STOP
 bne @opening
 lda #1
 sta p4_phase
 lda #<P4_HOLD
 sta p4_time
 lda #>P4_HOLD
 sta p4_time+1
 lda #7
 sta boss
 rts
@other_room:
 lda room
 cmp #P3_ROOM
 bne @done
 jsr p3_events
@opening:
 lda n2_grace
 ora n2_open_left
 ora distance_hi
 bne @done
 lda distance
 ldx room
 cpx #P5_ROOM
 bne @short_open
 cmp #P5_OPEN_END
 jmp @limit
@short_open:
 cmp #P3_OPEN_END
@limit:
 bcs @done
 and #7
 bne @done
 ldx #11
 ldy #0
@slots:
 lda enemy,x
 beq @next
 iny
@next:
 dex
 bpl @slots
 cpy #7
 bcs @done
 jsr p3_group_call
 bcc @done
 inc n2_open_alt
 lda n2_open_alt
 and #1
 tay
 lda p3_pair_y,y
 sta n2_open_y
 lda #6
 sta n2_open_left
 lda #1
 sta n2_open_gap
@done:
 rts
p3_pair_y:
 db 48+40,112+40

p3_events:
 ldy p3_schedule
@event:
 cpy #P3_EVENTS
 bcc @near_p3_events_0_0
 jmp @done
@near_p3_events_0_0:
 lda distance
 sec
 sbc p3_event_lo,y
 sta n2_delta
 lda distance_hi
 sbc p3_event_hi,y
 bcc @done
 bne @advance
 lda n2_delta
 cmp #32
 bcs @advance
 asl a
 asl a
 asl a
 sta n2_delta
 lda #248
 sec
 sbc n2_delta
 sta s2_x
 lda p3_event_y,y
 sta s2_y
 lda p3_event_k,y
 cmp #2
 bne @stalk
 lda #25
 bne @spawn
@stalk:
 lda p3_event_side,y
 beq @right
 lda #8
 sta s2_x
@right:
 lda #36
@spawn:
 jsr p3_alloc_call
 bcc @reload
 ldy p3_schedule
 lda p3_event_drop,y
 sta enemy_drop,x
 lda p3_event_gate,y
 sta n2_link,x
 lda enemy,x
 cmp #25
 bne @aimed
 inc n2_port_order
 lda n2_port_order
 and #7
 tay
 lda p3_gate_wait,y
 sta n2_clock,x
 jmp @reload
@aimed:
 lda p3_stalk_poses
 sta s2_pose,x
 lda #1
 sta n2_clock,x
 lda #0
 sta n2_local,x
@reload:
 ldy p3_schedule
@advance:
 iny
 sty p3_schedule
 jmp @event
@done:
 rts

p3_tick:
 lda boss
 beq @field
 rts
@field:
 jsr p3_architecture_call
 lda room
 cmp #P3_CAVE
 beq @done
 jsr p3_hatches
 lda n2_grace
 beq @groups
 dec n2_grace
 rts
@groups:
 jsr p3_opening
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 tay
 lda p3_sectors,y
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 jsr p3_generator
 pla
 ldx n2_rank
 cpx #10
 bcc @done
 and #15
 jmp p3_generator
@done:
 rts
p3_opening:
 lda n2_open_left
 beq @done
 dec n2_open_gap
 bne @done
 lda #248
 sta s2_x
 lda n2_open_y
 sta s2_y
 lda #34
 jsr p3_alloc_call
 bcs @init
 inc n2_open_gap
 rts
@init:
 lda spawn_squad
 sta enemy_squad,x
 lda #$fd
 sta enemy_vx,x
 lda #$60
 sta s2_vxfrac,x
 lda #4
 sta enemy_vy,x
 lda #6
 sec
 sbc n2_open_left
 ldy n2_open_y
 cpy #128
 bcc @member
 clc
 adc #6
@member:
 sta n2_link,x
 lda #6
 sta n2_open_gap
 lda #16
 sta n2_clock,x
 dec n2_open_left
@done:
 rts

p3_generator:
 cmp #1
 bne @wheel
 jmp p3_track_one_call
@wheel:
 cmp #6
 bne @done
 dec p3_gap6
 bpl @done
 lda #10
 ldy n2_rank
 cpy #6
 bcc @period
 lda #6
@period:
 sta p3_gap6
 inc p3_count6
 lda p3_count6
 and #3
 bne @emit
 tya
 asl a
 eor #255
 clc
 adc #97
 sta p3_gap6
 rts
@emit:
 and #1
 tay
 lda p3_pair_y,y
 ldx room
 cpx #P5_ROOM
 bne @height
 lda p5_loop_height,y
@height:
 sta s2_y
 lda #248
 sta s2_x
 lda #35
 jsr p3_alloc_call
 bcc @done
 lda #$fc
 ldy n2_rank
 cpy #6
 bcc @vx
 lda #$fa
@vx:
 sta enemy_vx,x
 lda room
 cmp #P5_ROOM
 bne @carrier_sequence
 lda #1
 sta enemy_drop,x
 bne @fire_time
@carrier_sequence:
 ldy p3_carry_i
 lda p3_carries,y
 sta enemy_drop,x
 iny
 tya
 and #15
 sta p3_carry_i
@fire_time:
 lda n2_rank
 lsr a
 lsr a
 tay
 lda p3_firewait,y
 sta n2_clock,x
@done:
 rts

p5_loop_height:
 db 16+40,144+40

p3_hatches:
 ldx #3
@hatch:
 stx p3_hatch_i
 lda p3_kind+P3_HATCH,x
 bne @near_p3_hatches_1_0
 jmp @next
@near_p3_hatches_1_0:
 lda p3_hatch_lo,x
 sec
 sbc cam
 sta n2_low
 lda p3_hatch_hi,x
 sbc cam_hi
 beq @near_p3_hatches_2_0
 jmp @next
@near_p3_hatches_2_0:
 lda n2_low
 cmp #30
 bcc @near_p3_hatches_3_0
 jmp @next
@near_p3_hatches_3_0:
 dec p3_hatch_wait,x
 beq @near_p3_hatches_2_1
 jmp @next
@near_p3_hatches_2_1:
 lda p3_hatch_left,x
 cmp #6
 bne @emit
 ; The first six-tick delay follows the 48-tick activation.
 lda p3_hatch_armed,x
 bne @emit
 inc p3_hatch_armed,x
 lda #6
 sta p3_hatch_wait,x
 beq @near_p3_hatches_2_2
 jmp @next
@near_p3_hatches_2_2:
@emit:
 lda n2_low
 asl a
 asl a
 asl a
 sec
 sbc fine
 clc
 adc #16
 sta s2_x
 lda p3_hatch_y,x
 sta s2_y
 lda #37
 jsr p3_alloc_call
 bcc @schedule
 lda s2_x
 sta n2_link,x
 lda #16
 sta n2_clock,x
 ldy p3_hatch_i
 lda p3_hatch_vx,y
 sta enemy_vx,x
 lda p3_hatch_vy,y
 sta enemy_vy,x
 lda #128
 sta s2_vyfrac,x
 jsr p3_rng_call
 and #7
 ldy n2_rank
 clc
 adc p3_reload,y
 sta n2_cadence,x
@schedule:
 ldx p3_hatch_i
 lda #6
 sta p3_hatch_wait,x
 dec p3_hatch_left,x
 beq @near_p3_hatches_2_3
 jmp @next
@near_p3_hatches_2_3:
 lda #6
 sta p3_hatch_left,x
 lda #96
 sta p3_hatch_wait,x
 lda #0
 sta p3_hatch_armed,x
@next:
 ldx p3_hatch_i
 dex
 bmi @done
 jmp @hatch
@done:
 rts
p3_hatch_armed=$7740

p3_actor:
 jsr p4_room_test
 bne @ruins
 lda enemy,x
 cmp #34
 beq @ruins
 cmp #35
 beq @ruins
 ldy #5
 jmp p4_gate
@ruins:
 stx n2_slot
 inc actor_anim,x
 lda enemy,x
 cmp #25
 bne @track
 jmp p3_port_call
@track:
 cmp #26
 bne @opening
 jmp p3_tracker_call
@opening:
 cmp #34
 bne @loop
 jmp p3_fighter
@loop:
 cmp #35
 bne @stalk
 jmp p3_looper
@stalk:
 cmp #36
 bne @child
 jmp p3_stalker
@child:
 jmp p3_child

p3_fighter:
 lda actor_anim,x
 lsr a
 and #7
 tay
 lda ticks
 and #4
 beq @ordinary_color
 lda p3_flash_poses,y
 jmp @frame
@ordinary_color:
 lda p3_open_poses,y
@frame:
 sta s2_pose,x
 lda enemy_phase,x
 bne @turned
 lda n2_rank
 cmp #9
 bcc @spring
 dec n2_clock,x
 bne @spring
 jsr p3_fire_call
 lda #9
 sta n2_clock,x
@spring:
 lda enemy_y,x
 cmp n2_home,x
 bcc @down
 beq @down
 lda s2_vyfrac,x
 sec
 sbc #$70
 sta s2_vyfrac,x
 bcs @edge
 dec enemy_vy,x
 jmp @edge
@down:
 lda s2_vyfrac,x
 clc
 adc #$70
 sta s2_vyfrac,x
 bcc @edge
 inc enemy_vy,x
@edge:
 lda enemy_x,x
 cmp #40
 bcs @move
 inc enemy_phase,x
 lda #8
 sta n2_clock,x
 ldy n2_link,x
 lda p3_turns,y
 ldy n2_rank
 cpy #6
 bcc @set
 ora #16
@set:
 jsr p3_direction
 jmp @move
@turned:
 cmp #1
 bne @move
 dec n2_clock,x
 bne @move
 inc enemy_phase,x
 jsr p3_fire_call
@move:
 jmp p3_move_call

p3_direction:
 tay
 lda p3_dir_xlo,y
 sta s2_vxfrac,x
 lda p3_dir_xhi,y
 sta enemy_vx,x
 lda p3_dir_ylo,y
 sta s2_vyfrac,x
 lda p3_dir_yhi,y
 sta enemy_vy,x
 rts
p3_looper:
 lda actor_anim,x
 lsr a
 lsr a
 lsr a
 and #3
 tay
 lda p3_loop_poses,y
 sta s2_pose,x
 dec n2_clock,x
 bne @path
 jsr p3_fire_call
 lda n2_rank
 lsr a
 lsr a
 tay
 lda p3_firewait,y
 sta n2_clock,x
@path:
 lda enemy_phase,x
 cmp #4
 bcs @accelerate
 and #1
 bne @rotate
 lda #152
 ldy enemy_phase,x
 beq @threshold
 lda #112
@threshold:
 cmp enemy_x,x
 bcc @move
 inc enemy_phase,x
 lda #8
 sta n2_local,x
 jsr p3_direction
 lda #2
 sta s2_accel,x
 bne @move
@rotate:
 dec s2_accel,x
 bne @move
 lda #2
 sta s2_accel,x
 lda n2_home,x
 cmp #128
 bcs @minus
 inc n2_local,x
 jmp @direction
@minus:
 dec n2_local,x
@direction:
 lda n2_local,x
 and #15
 sta n2_local,x
 jsr p3_direction
 lda n2_local,x
 cmp #8
 bne @move
 inc enemy_phase,x
 jmp @move
@accelerate:
 lda s2_vxfrac,x
 sec
 sbc #$38
 sta s2_vxfrac,x
 bcs @move
 dec enemy_vx,x
@move:
 jmp p3_move_call

; The same MSX angle lookup and fractional axis magnitudes serve two speeds.
p3_aim_velocity:
 tay
 lda p3_seek_lo_lo,y
 sta p3_lowptr
 lda p3_seek_lo_hi,y
 sta p3_lowptr+1
 lda p3_seek_hi_lo,y
 sta p3_highptr
 lda p3_seek_hi_hi,y
 sta p3_highptr+1
 lda #0
 sta p3_signx
 sta p3_signy
 lda shipx
 sec
 sbc p3_aimx
 bcs @x
 eor #255
 adc #1
 inc p3_signx
@x:
 lsr a
 lsr a
 lsr a
 lsr a
 sta p3_angle
 lda shipy
 sec
 sbc enemy_y,x
 bcs @y
 eor #255
 adc #1
 inc p3_signy
@y:
 and #$f0
 ora p3_angle
 tay
 lda p3_aim_angles,y
 tay
 lda (p3_lowptr),y
 sta s2_vyfrac,x
 lda (p3_highptr),y
 sta enemy_vy,x
 lda p3_signy
 beq @horizontal
 lda #0
 sec
 sbc s2_vyfrac,x
 sta s2_vyfrac,x
 lda #0
 sbc enemy_vy,x
 sta enemy_vy,x
@horizontal:
 tya
 eor #63
 tay
 lda (p3_lowptr),y
 sta s2_vxfrac,x
 lda (p3_highptr),y
 sta enemy_vx,x
 lda p3_signx
 beq @done
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
@done:
 rts

p3_stalker:
 dec n2_clock,x
 beq @near_p3_stalker_4_0
 jmp @move
@near_p3_stalker_4_0:
 jsr p3_rng_call
 and #3
 clc
 adc #8
 sta n2_clock,x
 lda n2_local,x
 and #7
 tay
 inc n2_local,x
 lda enemy_x,x
 ldy enemy_phase,x
 beq @plus
 lda shipy
 cmp enemy_y,x
 bcs @plus
 ldy n2_local,x
 dey
 tya
 and #7
 tay
 lda enemy_x,x
 sec
 sbc p3_stalk_wait,y
 jmp @origin
@plus:
 ldy n2_local,x
 dey
 tya
 and #7
 tay
 lda enemy_x,x
 clc
 adc p3_stalk_wait,y
@origin:
 sta p3_aimx
 lda enemy_vy,x
 sta p3_aimy
 lda enemy_vx,x
 sta p3_steer
 lda #0
 jsr p3_aim_velocity
 lda enemy_phase,x
 beq @check
 lda #0
 sta enemy_phase,x
@check:
 lda enemy_vy,x
 eor p3_aimy
 bmi @horizontal
 lda enemy_vx,x
 eor p3_steer
 bpl @move
 lda #0
 sta enemy_vx,x
 sta s2_vxfrac,x
 lda #$80
 sta s2_vyfrac,x
 lda shipy
 cmp enemy_y,x
 lda #1
 bcs @vertical
 lda #$fe
@vertical:
 sta enemy_vy,x
 bne @axis
@horizontal:
 lda #0
 sta enemy_vy,x
 sta s2_vyfrac,x
 lda #$80
 sta s2_vxfrac,x
 lda shipx
 cmp enemy_x,x
 lda #1
 bcs @vx
 lda #$fe
@vx:
 sta enemy_vx,x
@axis:
 inc enemy_phase,x
@move:
 jmp p3_move_call

p3_child:
 lda actor_anim,x
 and #3
 tay
 lda p3_child_poses,y
 sta s2_pose,x
 dec n2_cadence,x
 bne @state
 jsr p3_fire_call
 jsr p3_rng_call
 and #7
 ldy n2_rank
 clc
 adc p3_reload,y
 sta n2_cadence,x
@state:
 lda enemy_phase,x
 cmp #2
 bcs @move
 dec n2_link,x
 lda enemy_x,x
 beq @move
 dec enemy_x,x
 lda n2_link,x
 sec
 sbc enemy_x,x
 jsr p3_spring
 lda s2_vxfrac,x
 clc
 adc n2_low
 sta s2_vxfrac,x
 lda enemy_vx,x
 adc n2_high
 sta enemy_vx,x
 lda enemy_phase,x
 beq @wait
 lda n2_home,x
 sec
 sbc enemy_y,x
 jsr p3_spring
 lda s2_vyfrac,x
 clc
 adc n2_low
 sta s2_vyfrac,x
 lda enemy_vy,x
 adc n2_high
 sta enemy_vy,x
@wait:
 dec n2_clock,x
 bne @move
 inc enemy_phase,x
 lda enemy_phase,x
 cmp #2
 beq @launch
 lda enemy_y,x
 sta n2_home,x
 lda #90
 sta n2_clock,x
 bne @move
@launch:
 lda enemy_x,x
 sta p3_aimx
 lda n2_rank
 clc
 adc #1
 jsr p3_aim_velocity
@move:
 jmp p3_move_call
p3_spring:
 ldy #0
 cmp #128
 bcc @sign
 dey
@sign:
 sty n2_high
 asl a
 rol n2_high
 asl a
 rol n2_high
 sta n2_low
 rts

p3_pose:
 lda enemy,x
 cmp #26
 bne @port
 ldy s2_pose,x
 lda p3_track_poses-15,y
 tay
 rts
@port:
 cmp #25
 bne @own
 lda actor_anim,x
 and #2
 tay
 lda n2_home,x
 cmp #128
 bcs @ready
 iny
@ready:
 lda p3_port_poses,y
 tay
 rts
@own:
 ldy s2_pose,x
 rts
p3_draw:
 jsr p4_room_test
 bne @ruins
 ldy #6
 jmp p4_gate
@ruins:
 lda oam_full
 bne @done
 lda enemy,x
 cmp #25
 bne @draw
 lda enemy_phase,x
 beq @done
 cmp #4
 bcs @done
@draw:
 jsr p3_pose
 lda p3_shapes_lo,y
 sta shape_ptr
 lda p3_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
p3_mask:
 jsr p4_room_test
 bne @ruins
 ldy #7
 jmp p4_gate
@ruins:
 jsr p3_pose
 lda p3_masks_lo,y
 sta ink_ptr
 lda p3_masks_hi,y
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
 include "ruin_secrets.asm"


sequel_column:
 ldx room
 lda mount_phase_offsets-SECOND_ROOM,x
 sta mount_phase_offset
 lda mount_end-SECOND_ROOM,x
 sta mount_limit
 ldy mount_cursor
@look:
 cpy mount_limit
 bcs @done
 lda distance_hi
 cmp mount_col_hi,y
 bcc @done
 bne @past
 lda distance
 cmp mount_col_lo,y
 bcc @done
 bne @past
 ldx #11
@free:
 lda enemy,x
 beq @place
 dex
 bpl @free
 jmp @past
@place:
 lda #0
 sta enemy_squad,x
 lda mount_drop,y
 sta enemy_drop,x
 lda #7
 sta enemy,x
 lda #248
 sta enemy_x,x
 lda mount_y,y
 sta enemy_y,x
 lda mount_side,y
 sta enemy_origin,x
 clc
 adc #2
 sta enemy_phase,x
 lda #1
 sta enemy_vx,x
 tya
 clc
 adc mount_phase_offset
 and #3
 clc
 adc #MOUNT_DELAY/2
 sta enemy_vy,x
@past:
 iny
 sty mount_cursor
 jmp @look
@done:
 rts

