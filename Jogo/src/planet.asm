; The outbound planet owns this scratch area only while SECOND_ROOM is loaded.
n2_cursor=$6500
n2_cold=$6501
n2_grace=$6502
n2_rank=$6503
n2_open_left=$6504
n2_open_gap=$6505
n2_open_alt=$6506
n2_open_y=$6507
n2_event=$6508
n2_slot=$6509
n2_seek_order=$650c
n2_carry_order=$650d
n2_port_order=$650e
n2_left=$6510
n2_wait=$6514
n2_age=$6520
n2_which=$6521
n2_scrx=$6522
n2_delta=$6523
n2_side=$6525
n2_fan_i=$6527
n2_facing=$6528
n2_ft=$6529
n2_dirty_cursor=$652a
n2_hit_best=$652c
n2_winner=$652d
n2_low=$652e
n2_high=$652f
n2_rankfrac=$6530
n2_hp=$6540
n2_dir=$6550
n2_frame=$6570
n2_timer=$6590
n2_time2=$65b0
n2_cadence=$65d0
n2_pending=$65f0
n2_local=$6610
n2_home=$6620
n2_clock=$6630
n2_link=$6640
n2_dirty_dx=$6650
n2_mask_copy=$6660
np_cached=$66a0
n2_tail_parent=$66e0
n2_next_serial=$66f0
n2_parent_tag=$6700
n2_follower_tag=$6710
n2_follow_x=$6720
n2_follow_y=$6780
bridge_age=$60c
bridge_dirty=$60d

n2_reset:
 lda #0
 ldx #0
@clear:
 sta $6500,x
 sta $6600,x
 sta $6700,x
 inx
 bne @clear
 ldx player
 lda p7_ret,x
 beq @field_rank
 lda home_rank,x
 sta n2_rank
 lda home_fraction,x
 sta n2_rankfrac
@field_rank:
 lda #N2_GATE_WAIT
 sta n2_grace
 lda #1
 sta n2_cold
 lda room
 cmp #P2_ROOM
 bne @planet_one
 jmp p2_reset_bridge
@planet_one:
 ldx #3
@hatch:
 lda #6
 sta n2_hp,x
 lda #52
 sta n2_timer,x
 lda #5
 sta n2_time2,x
 lda #255
 sta n2_tail_parent,x
 dex
 bpl @hatch
 ldx #7
@rotor:
 lda n2_rotor_dir,x
 sta n2_dir+4,x
 lda #5
 sta n2_timer+4,x
 dex
 bpl @rotor
 rts

n2_tick:
 lda boss
 beq @field
 rts
@field:
 inc n2_age
 lda n2_cold
 beq @rank
 dec n2_cold
 lda room
 cmp #P2_ROOM
 beq @rank
 jsr n2_events
@rank:
 lda room
 cmp #P2_ROOM
 bne @first_features
 jsr p2_field_step
 jmp @grace
@first_features:
 jsr n2_features
@grace:
 lda n2_grace
 beq @groups
 dec n2_grace
 rts
@groups:
 jsr n2_opening
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 tay
 lda room
 cmp #P2_ROOM
 bne @first_sector
 lda p2_sectors,y
 jmp @sector
@first_sector:
 lda n2_sectors,y
@sector:
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 jsr n2_generator
 pla
 ldx n2_rank
 cpx #10
 bcc @done
 and #15
 jmp n2_generator
@done:
 rts

n2_edge:
 lda room
 cmp #P6_ROOM
 bcs @first_formation
 cmp #P2_ROOM
 beq @first_formation
 jsr n2_events
@first_formation:
 lda n2_grace
 ora n2_open_left
 ora distance_hi
 bne @done
 lda room
 cmp #P2_ROOM
 bne @first_limit
 lda distance
 cmp #P2_OPEN_END
 jmp @limit
@first_limit:
 cmp #P6_ROOM
 bcc @original_opening
 lda distance
 cmp #96
 jmp @limit
@original_opening:
 lda distance
 cmp #N2_OPEN_END
@limit:
 bcs @done
 and #7
 bne @done
 ldx #11
 ldy #0
@used:
 lda enemy,x
 beq @next
 iny
@next:
 dex
 bpl @used
 cpy #7
 bcs @done
 jsr planet_group
 bcc @done
 inc n2_open_alt
 lda n2_open_alt
 and #1
 tay
 lda n2_pair_y,y
 sta n2_open_y
 lda #6
 sta n2_open_left
 lda #1
 sta n2_open_gap
@done:
 rts
n2_pair_y:
 db 28+40,140+40

n2_events:
 ldy n2_cursor
@event:
 cpy #N2_EVENTS
 bcc @continue_196
 jmp @done
@continue_196:
 lda distance
 sec
 sbc n2_col_lo,y
 sta n2_delta
 lda distance_hi
 sbc n2_col_hi,y
 bcs @continue_203
 jmp @done
@continue_203:
 beq @continue_204
 jmp @advance
@continue_204:
 lda n2_delta
 cmp #32
 bcc @continue_207
 jmp @advance
@continue_207:
 asl a
 asl a
 asl a
 eor #255
 sec
 sbc #7
 sta s2_x
 lda n2_y,y
 sta s2_y
 sty n2_event
 lda n2_kind,y
 jsr n2_alloc
 ldy n2_event
 bcc @advance
 lda n2_drop,y
 sta enemy_drop,x
 lda n2_property,y
 sta enemy_origin,x
 lda enemy,x
 cmp #7
 beq @gun
 cmp #25
 bne @walker
 lda n2_feature_gate,y
 sta n2_link,x
 inc n2_port_order
 lda n2_port_order
 and #7
 tay
 lda n2_port_delay,y
 sta n2_clock,x
 lda #18
 sta s2_pose,x
 jmp @placed
@walker:
 lda #$fe
 sta enemy_vx,x
 lda #$80
 sta s2_vxfrac,x
 lda #8
 sta n2_clock,x
 jsr n2_duck_pose
 jmp @placed
@gun:
 lda enemy_origin,x
 and #32
 beq @ground
 lda #5
@ground:
 sta enemy_origin,x
 clc
 adc #2
 sta enemy_phase,x
 lda #1
 sta enemy_vx,x
 tya
 and #3
 clc
 adc #MOUNT_DELAY/2
 sta enemy_vy,x
@placed:
 ldy n2_event
@advance:
 iny
 sty n2_cursor
 jmp @event
@done:
 rts

n2_alloc:
 jsr planet_alloc
 bcc @done
 lda #0
 sta enemy_origin,x
 sta n2_local,x
 sta n2_clock,x
 ldy room
 cpy #P2_ROOM
 beq @independent
 sta n2_follower_tag,x
 lda #255
 sta n2_link,x
 lda enemy_y,x
 sta n2_home,x
 inc n2_next_serial
 bne @stamp
 inc n2_next_serial
@stamp:
 lda n2_next_serial
 sta n2_parent_tag,x
 sec
@done:
 rts
@independent:
 lda enemy_y,x
 sta n2_home,x
 sec
 rts

n2_opening:
 lda n2_open_left
 beq @done
 dec n2_open_gap
 bne @done
 lda #20
 sta s2_x
 lda n2_open_y
 sta s2_y
 lda #23
 jsr n2_alloc
 bcs @go
 inc n2_open_gap
 rts
@go:
 lda spawn_squad
 sta enemy_squad,x
 lda #4
 sta enemy_vx,x
 sta n2_open_gap
 dec n2_open_left
@done:
 rts

n2_generator:
 cmp #4
 bcc @shared_generator
 jmp p2_generator
@shared_generator:
 cmp #1
 bcs @continue_325
 jmp @done
@continue_325:
 cmp #4
 bcc @continue_327
 jmp @done
@continue_327:
 tax
 lda n2_left,x
 bne @waiting
 ldy n2_rank
 lda n2_count,y
 cpx #2
 bne @batch
 lda #8
@batch:
 sta n2_left,x
 lda #1
 cpx #2
 beq @time
 tya
 asl a
 eor #255
 clc
 adc #113
@time:
 sta n2_wait,x
 rts
@waiting:
 dec n2_wait,x
 beq @continue_352
 jmp @done
@continue_352:
 dec n2_left,x
 cpx #2
 beq @ground
 cpx #3
 beq @seeker
 lda #8
 sta n2_wait,x
 lda n2_left,x
 and #3
 tay
 lda n2_track_y,y
 ldy #248
 ldx #26
 bne @spawn
@ground:
 lda n2_rank
 asl a
 asl a
 eor #255
 clc
 adc #113
 sta n2_wait,x
 ldy n2_left,x
 lda room
 cmp #27
 bne @standard_y
 lda n2_home_walk_y,y
 jmp @walk_x
@standard_y:
 lda n2_walk_y,y
@walk_x:
 ldy #8
 ldx #27
 bne @spawn
@seeker:
 lda #1
 sta n2_wait,x
 inc n2_seek_order
 lda n2_seek_order
 and #7
 tay
 lda n2_seek_y,y
 ldy #248
 ldx #28
@spawn:
 clc
 adc #40
 sta s2_y
 sty s2_x
 txa
 jsr n2_alloc
 bcc @done
 lda enemy,x
 cmp #27
 beq @ducker
 lda #8
 sta n2_clock,x
 lda #15
 ldy enemy,x
 cpy #26
 beq @pose
 lda #20
@pose:
 sta s2_pose,x
 rts
@ducker:
 lda #2
 sta enemy_vx,x
 lda enemy_y,x
 cmp #120
 lda #0
 bcs @floor
 lda #1
@floor:
 sta enemy_origin,x
 lda #48
 sta n2_clock,x
 ldy n2_carry_order
 lda n2_carry,y
 sta enemy_drop,x
 iny
 tya
 and #15
 sta n2_carry_order
 jsr n2_duck_pose
@done:
 rts

n2_actor:
 lda room
 cmp #P2_ROOM
 bne @go
 lda p2_effect
 cmp #5
 bne @go
 lda ticks
 and #1
 beq @go
 rts
@go:
 stx n2_slot
 inc actor_anim,x
 lda enemy,x
 sec
 sbc #23
 asl a
 tay
 lda n2_routine,y
 sta shape_ptr
 lda n2_routine+1,y
 sta shape_ptr+1
 jmp (shape_ptr)
n2_routine:
 dw n2_fighter,n2_walker,n2_port,n2_tracker,n2_walker,n2_seeker,n2_child,n2_bullet,p2_orbit,p2_drift,p2_spit_step

n2_fighter:
 ; The sixth planet runs this trigger in its own bank before calling us.
 ldy room
 cpy #P3_ROOM
 bcs @animate
 ldy player
 lda p7_ret,y
 beq @animate
 lda n2_local,x
 bne @count
 inc n2_local,x
 jsr p2_rng
 and #7
 ldy n2_rank
 clc
 adc home_open_delay,y
 sta n2_clock,x
 jmp @animate
@count:
 dec n2_clock,x
 bne @animate
 jsr n2_aim
@animate:
 lda actor_anim,x
 lsr a
 lsr a
 lsr a
 and #3
 tay
 lda n2_fly_frame,y
 sta s2_pose,x
 lda n2_home,x
 cmp #120
 lda #0
 rol a
 sta n2_side
 lda enemy_phase,x
 cmp #4
 bcs n2_fly_move
 asl a
 ora n2_side
 tay
 lda enemy_x,x
 sec
 sbc #8
 cmp n2_fly_turn,y
 php
 lda enemy_phase,x
 cmp #1
 beq @below
 cmp #2
 beq @below
 plp
 bcc n2_fly_move
 bcs @turn
@below:
 plp
 bcs n2_fly_move
@turn:
 inc enemy_phase,x
 ldy enemy_phase,x
 lda n2_fly_vx,y
 sta enemy_vx,x
 lda n2_fly_vy,y
 ldy n2_side
 beq @vertical
 eor #255
 clc
 adc #1
@vertical:
 sta enemy_vy,x
 bne n2_fly_move
 lda enemy_y,x
 and #$f8
 sta enemy_y,x
n2_fly_move:
 jmp n2_move
n2_fly_turn:
 db 176,178,140,144,84,88,116,120
n2_fly_vx:
 db 4,$fc,$fc,4,4
n2_fly_vy:
 db 0,4,0,4,0
n2_fly_frame:
 db 0,1,2,1

n2_tracker:
 lda #$80
 sta s2_vxfrac,x
 lda #$fe
 sta enemy_vx,x
 lda shipy
 sec
 sbc enemy_y,x
 clc
 adc #3
 cmp #7
 bcs @slope
 lda #0
 sta enemy_vy,x
 sta s2_vyfrac,x
 lda shipx
 cmp enemy_x,x
 bcs @level
 lda #$fc
 sta enemy_vx,x
@level:
 lda #17
 bne @pose
@slope:
 lda shipy
 cmp enemy_y,x
 bcc @up
 lda #1
 sta enemy_vy,x
 lda #$20
 sta s2_vyfrac,x
 lda #15
 bne @pose
@up:
 lda #$fe
 sta enemy_vy,x
 lda #$e0
 sta s2_vyfrac,x
 lda #16
@pose:
 sta s2_pose,x
 jmp n2_move

n2_seeker:
 lda #$fd
 sta enemy_vx,x
 lda actor_anim,x
 lsr a
 lsr a
 lsr a
 cmp #7
 bcc @frame
 lda #0
 sta actor_anim,x
@frame:
 tay
 lda n2_seek_anim,y
 sta s2_pose,x
 lda shipy
 cmp enemy_y,x
 bcc @up
 lda s2_vyfrac,x
 clc
 adc #$16
 sta s2_vyfrac,x
 bcc @fire
 inc enemy_vy,x
 jmp @fire
@up:
 lda s2_vyfrac,x
 sec
 sbc #$16
 sta s2_vyfrac,x
 bcs @fire
 dec enemy_vy,x
@fire:
 lda shipx
 cmp enemy_x,x
 bcc @move
 lda n2_clock,x
 beq @move
 dec n2_clock,x
 bne @move
 jsr n2_aim
@move:
 jmp n2_move

n2_aim:
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 jsr fire_aimed
 ldx n2_slot
 rts

n2_duck_pose:
 lda actor_anim,x
 lsr a
 lsr a
 and #3
 tay
 lda n2_stride,y
 ldy enemy_vx,x
 bmi @direction
 clc
 adc #3
@direction:
 ldy enemy_origin,x
 beq @floor
 clc
 adc #6
@floor:
 sta s2_pose,x
 rts
n2_stride:
 db 3,4,5,4

n2_walker:
 lda enemy,x
 cmp #27
 bne @walking
 lda n2_local,x
 beq @walking
 dec n2_local,x
 bne @aiming
 lda shipx
 cmp enemy_x,x
 lda #2
 bcs @resume
 lda #$fe
@resume:
 sta enemy_vx,x
@walking:
 dec n2_clock,x
 bne @ground
 jsr n2_aim
 lda #52
 sec
 sbc n2_rank
 sta n2_clock,x
 lda enemy,x
 cmp #27
 bne @ground
 lda #16
 sta n2_local,x
@aiming:
 jsr n2_duck_pose
 rts
@ground:
 jsr n2_duck_pose
 ; Sample the leading foot against the exact wall used by shots and the pilot.
 lda enemy_origin,x
 beq @below
 lda #$f7
 bne @foot
@below:
 lda #9
@foot:
 clc
 adc enemy_y,x
 sta target_y
 lda enemy_x,x
 jsr planet_probe
 bcs @touching
 lda enemy_origin,x
 beq @fall
 dec enemy_y,x
 bne @touching
@fall:
 inc enemy_y,x
@touching:
 lda enemy_vx,x
 bmi @left
 lda #7
 bne @front
@left:
 lda #$f9
@front:
 clc
 adc enemy_x,x
 sta n2_scrx
 lda enemy_y,x
 sta target_y
 lda n2_scrx
 jsr planet_probe
 bcc @move
 lda enemy_origin,x
 beq @climb
 inc enemy_y,x
 jmp @test
@climb:
 dec enemy_y,x
@test:
 lda enemy_y,x
 sta target_y
 lda n2_scrx
 jsr planet_probe
 bcc @move
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
@move:
 jmp n2_move

n2_port:
 lda enemy_phase,x
 bne @continue_725
 jmp @waiting
@continue_725:
 cmp #4
 bcc @continue_727
 jmp @close
@continue_727:
 cmp #1
 bne @flight
 inc enemy_phase,x
 lda #10
 sta n2_local,x
 lda n2_home,x
 cmp #128
 lda #3
 bcc @down
 lda #$fd
@down:
 sta enemy_vy,x
@flight:
 lda actor_anim,x
 lsr a
 and #1
 clc
 adc #18
 sta s2_pose,x
 lda n2_local,x
 beq @travel
 dec n2_local,x
 lda n2_local,x
 cmp #4
 beq @hold
 cmp #1
 bcc @fan
 bcs @travel
@hold:
 lda enemy_vy,x
 sta s2_accel,x
 lda #0
 sta enemy_vy,x
 beq @travel
@fan:
 jsr n2_fan
 lda s2_accel,x
 sta enemy_vy,x
@travel:
 dec enemy_x,x
 bne @vertical_travel
 jmp planet_release
@vertical_travel:
 lda enemy_y,x
 clc
 adc enemy_vy,x
 sta enemy_y,x
 lda enemy_phase,x
 cmp #3
 beq @returning
 lda enemy_y,x
 clc
 adc #72                 ; raw Y + $70, as at p11:BA03
 cmp #128
 bcs @exit
 inc enemy_phase,x
 lda #0
 sec
 sbc enemy_vy,x
 sta enemy_vy,x
@exit:
 rts
@returning:
 lda enemy_y,x
 cmp n2_home,x
 beq @arrived
 lda n2_home,x
 cmp #128
 bcs @bottom
 lda enemy_y,x
 cmp n2_home,x
 bcs @exit
 bcc @arrived
@bottom:
 lda enemy_y,x
 cmp n2_home,x
 bcc @exit
@arrived:
 lda n2_home,x
 sta enemy_y,x
 inc enemy_phase,x
 lda #8
 sta n2_local,x
@close:
 dec n2_local,x
 bne @slide
 lda #0
 sta enemy_phase,x
@waiting:
 lda enemy_x,x
 cmp n2_clock,x
 bcs @slide
 inc enemy_phase,x
@slide:
 dec enemy_x,x
 bne @exit
 jmp planet_release

n2_fan:
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 lda #5
 sta n2_fan_i
@shot:
 jsr bolt_slot
 bcc @done
 ldy n2_fan_i
 lda n2_fan_dx,y
 sta bolt_dx,x
 lda n2_fan_dxh,y
 sta bolt_dx_hi,x
 lda n2_fan_dy,y
 sta bolt_dy,x
 lda n2_fan_dyh,y
 sta bolt_dy_hi,x
 dec n2_fan_i
 bpl @shot
@done:
 ldx n2_slot
 rts

n2_move:
 lda s2_xfrac,x
 clc
 adc s2_vxfrac,x
 sta s2_xfrac,x
 lda enemy_x,x
 adc enemy_vx,x
 sta enemy_x,x
 lda enemy_vx,x
 bmi @left
 bcs @gone
 bcc @y
@left:
 bcc @gone
@y:
 lda s2_yfrac,x
 clc
 adc s2_vyfrac,x
 sta s2_yfrac,x
 lda enemy_y,x
 adc enemy_vy,x
 sta enemy_y,x
 cmp #32
 bcc @gone
 cmp #208
 bcs @gone
 sec
 rts
@gone:
 jsr planet_release
 clc
 rts

n2_bullet:
 jsr n2_move
 bcc @done
 lda enemy_y,x
 sta target_y
 lda enemy_x,x
 jsr planet_probe
 bcc @done
 jmp planet_release
@done:
 rts

n2_child:
 lda actor_anim,x
 lsr a
 lsr a
 lsr a
 and #1
 clc
 adc #24
 sta s2_pose,x
 ldy n2_link,x
 cpy #12
 bcs @leader
 lda enemy,y
 cmp #29
 bne @separate
 lda n2_parent_tag,y
 cmp n2_follower_tag,x
 bne @separate
 ; Use the leader's four-tick-old position. Every slot has its own history.
 tya
 asl a
 asl a
 asl a
 sta n2_delta
 lda n2_age
 sec
 sbc #4
 and #7
 ora n2_delta
 tay
 lda n2_follow_x,y
 sta enemy_x,x
 lda n2_follow_y,y
 sta enemy_y,x
 jmp @record
@separate:
 lda #255
 sta n2_link,x
@leader:
 lda enemy_phase,x
 bne @zig
 lda enemy_vy,x
 bmi @ascending
 lda enemy_y,x
 cmp shipy
 bcc @travel
 bcs @turn
@ascending:
 lda shipy
 cmp enemy_y,x
 bcc @travel
@turn:
 inc enemy_phase,x
 lda shipx
 cmp enemy_x,x
 lda #3
 bcs @toward
 lda #$fd
@toward:
 sta enemy_vx,x
 lda n2_rank
 lsr a
 tay
 lda n2_zig_hi,y
 sta enemy_vy,x
 lda n2_zig_lo,y
 sta s2_vyfrac,x
 lda #0
 sta n2_local,x
@zig:
 lda n2_local,x
 beq @rise
 lda s2_vyfrac,x
 clc
 adc #128
 sta s2_vyfrac,x
 bcc @travel
 inc enemy_vy,x
 lda enemy_vy,x
 cmp #3
 bne @travel
 lda #0
 beq @swing
@rise:
 lda s2_vyfrac,x
 sec
 sbc #128
 sta s2_vyfrac,x
 bcs @travel
 dec enemy_vy,x
 lda enemy_vy,x
 cmp #$fd
 bne @travel
 lda #1
@swing:
 sta n2_local,x
@travel:
 jsr n2_move
 bcc @done
@record:
 txa
 asl a
 asl a
 asl a
 sta n2_delta
 lda n2_age
 and #7
 ora n2_delta
 tay
 lda enemy_x,x
 sta n2_follow_x,y
 lda enemy_y,x
 sta n2_follow_y,y
@done:
 rts

n2_draw:
 lda oam_full
 bne @done
 lda enemy,x
 cmp #25
 bne @shape
 lda enemy_phase,x
 beq @done
 cmp #4
 bcs @done
@shape:
 lda room
 cmp #P2_ROOM
 bne @first
 jsr p2_pose
 lda p2_shapes_lo,y
 sta shape_ptr
 lda p2_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@first:
 ldy s2_pose,x
 lda n2_shapes_lo,y
 sta shape_ptr
 lda n2_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
n2_copy_mask:
 lda room
 cmp #P2_ROOM
 bne @first
 jsr p2_pose
 lda p2_masks_lo,y
 sta ink_ptr
 lda p2_masks_hi,y
 jmp @high
@first:
 ldy s2_pose,x
 lda n2_masks_lo,y
 sta ink_ptr
 lda n2_masks_hi,y
@high:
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
