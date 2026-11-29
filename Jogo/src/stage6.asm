; The stage-six producers use the first cartridge's 12 normal actor slots,
; four squad records and two separate mobile-battery slots.
s6_slot=$65c0
s6_x=$65c1
s6_y=$65c2
s6_index=$65c3
s6_body_angle=$65c4
s6_sign=$65c5
s6_delta=$65c6
s6_pose=$65c8                 ; four independently aimed limbs
s6_state=$65cc
s6_turn=$65d0
s6_project_x=$65d4
s6_project_y=$65d8
s6_node_valid=$65dc           ; 24 projection flags for edges and HUD clipping
s6_base_y=$65f4
s6_sprite=$65f5
s6_column=$65f6
s6_sky_start=$65f7
s6_sky_fine=$65f8
s6_arm_fire=$65fa             ; per-limb muzzle is inside the playfield
s6_root_age=$65fe
s6_root_mode=$660a
s6_velocity_tag=$573          ; reset along with the mobile cores
s6_velocity_lo=$6d80          ; the two field velocity tables follow the beam state
s6_velocity_hi=$6dc0

s6_rank_init:
 lda #0
 sta s2_shot_latch
 sta s3_emitted
 lda shield
 cmp #1
 lda options
 adc missile_level
 cmp s5_bonus_rank
 bcs @gear
 lda s5_bonus_rank
@gear:
 clc
 adc room
 cmp #16
 bcc @rank
 lda #15
@rank:
 tay
 sta s5_rank
 jsr s6_velocity_init
 ldy s5_rank
 lda s6_shoot_gap,y
 sta s5_shoot_gap
 lda s6_curve_gap,y
 sta s5_curve_gap
 rts

s6_tick:
 jsr s6_rank_init
 lda arm_sequence_on
 bne @done
 jsr s6_groups
 lda s3_emitted
 beq @sectors
 jsr s6_occupied
 clc
 adc s3_members
 cmp #S3_MAX_GROUP+1
 bcs @done
@sectors:
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 and #15
 tay
 lda s6_sectors,y
 and #1
 beq @done
 jmp sixth_curves
@done:
 rts

s6_velocity_init:
 tya
 clc
 adc #1
 cmp s6_velocity_tag
 beq @done
 sta s6_velocity_tag
 ldx s6_rank_speed,y
 ldy #0
@copy:
 lda s6_speed_low,x
 sta s6_velocity_lo,y
 lda s6_speed_high,x
 sta s6_velocity_hi,y
 inx
 iny
 cpy #64
 bcc @copy
@done:
 rts

s6_occupied:
 ldx #11
 ldy #0
@count:
 lda enemy,x
 beq @next
 iny
@next:
 dex
 bpl @count
 tya
 rts

s6_groups:
 lda s3_members
 bne @member
 lda fine
 ora distance_hi
 bne @done
 lda distance
 cmp #S3_LIMIT
 bcs @done
 and #S3_GRID_MASK
 bne @done
 jsr sixth_squad
 bcc @done
 lda group_id
 lsr a
 and #1
 tay
 lda group_id
 and #1
 bne @chain
 iny
 iny
 lda #S6_ARC_KIND
 bne @set
@chain:
 lda #S6_WAVE_KIND
@set:
 sta s3_kind
 lda s6_y,y
 sta s3_height
 lda #S3_MEMBERS
 sta s3_members
 lda #1
 sta s3_gate
 sta s3_wait
 rts
@member:
 lda s3_gate
 beq @ready
 jsr s6_occupied
 cmp #S3_SPACE
 bcs @done
 dec s3_gate
 rts
@ready:
 dec s3_wait
 bne @done
 lda s3_height
 sta s2_y
 lda #S3_ENTRY_X
 sta s2_x
 lda s3_kind
 cmp #S6_WAVE_KIND
 bne @claim
 lda #18                      ; native $0C, separate from stage five's obstacle
@claim:
 jsr sixth_alloc
 bcs @spawn
 lda #1
 sta s3_wait
 sta s3_gate
@done:
 rts
@spawn:
 inc s3_emitted
 lda spawn_squad
 sta enemy_squad,x
 lda enemy,x
 cmp #18
 bne @arc
 lda #S6_CHAIN_GAP
 sta s3_wait
 dec s3_members
 lda #S3_ENTRY_X
 sta s5_native_x,x
 clc
 adc #8
 sta enemy_x,x
 lda #256-S6_SPEED
 sta enemy_vx,x
 lda #9
 sta s2_pose,x
 lda #S6_NES_FRAME_RELOAD
 sta s2_vxfrac,x
 lda #1
 sta s2_accel,x
 lda s3_height
 cmp #128
 bcc @arm
 lda #$ff
 sta s2_accel,x
 bne @arm
@arc:
 lda #S3_MEMBER_GAP
 sta s3_wait
 lda s3_members
 and #1
 bne @gap
 lda #S3_PAIR_GAP
 sta s3_wait
@gap:
 dec s3_members
 lda #4
 sta s2_pose,x
 lda #S3_ARC_VX
 sta enemy_vx,x
 lda s3_members
 and #1
 sta s2_accel,x
 lda #4
 ldy s2_accel,x
 beq @speed
 lda #$fc
@speed:
 sta enemy_vy,x
@arm:
 jmp s6_arm_shot

; MSX $AE07/$AE1B. The ship turns twice, pauses at both ends and
; finally flies off the left edge. Positions for the tests are MSX origins.
s6_fighter:
 stx s6_slot
 jsr sixth_shoot
 ldx s6_slot
 dec s2_vxfrac,x
 bpl @trajectory
 lda #S6_NES_FRAME_RELOAD
 sta s2_vxfrac,x
 inc actor_anim,x
 lda actor_anim,x
 and #S6_ANIM_COUNT-1
 clc
 adc #9
 sta s2_pose,x
@trajectory:
 ldy enemy_phase,x
 lda s5_native_x,x
 cpy #0
 bne @second
 cmp #S6_X1
 bcc @turn_one
 jmp @move
@turn_one:
 jsr s6_toward_middle
 jmp @next
@second:
 cpy #1
 bne @third
 cmp #S6_X2
 bcs @move
 lda #S6_WAIT1
 sta s2_xfrac,x
 lda #0
 sta enemy_vx,x
 jmp @next
@third:
 cpy #2
 bne @fourth
 dec s2_xfrac,x
 bne @move
 lda #S6_SPEED
 sta enemy_vx,x
 jmp @next
@fourth:
 cpy #3
 bne @fifth
 cmp #S6_X3
 bcc @move
 jmp @flat
@fifth:
 cpy #4
 bne @sixth
 cmp #S6_X4
 bcc @move
 jsr s6_toward_middle
 lda #0
 sec
 sbc enemy_vy,x
 sta enemy_vy,x
 jmp @next
@sixth:
 cpy #5
 bne @seventh
 cmp #S6_X5
 bcc @move
 lda #S6_WAIT2
 sta s2_xfrac,x
 lda #0
 sta enemy_vx,x
 jmp @next
@seventh:
 cpy #6
 bne @eighth
 dec s2_xfrac,x
 bne @move
 lda #256-S6_SPEED
 sta enemy_vx,x
 jmp @next
@eighth:
 cpy #7
 bne @move
 cmp #S6_X6
 bcs @move
@flat:
 lda #0
 sta enemy_vy,x
@next:
 inc enemy_phase,x
@move:
 lda enemy_vx,x
 clc
 adc s5_native_x,x
 ldy enemy_vx,x
 bpl @store
 bcc @off
@store:
 sta s5_native_x,x
 clc
 adc #8
 sta enemy_x,x
 lda enemy_vy,x
 clc
 adc enemy_y,x
 sta enemy_y,x
 rts
@off:
 jmp third_release
s6_toward_middle:
 lda #S6_SPEED
 ldy s2_accel,x
 bpl @store
 lda #256-S6_SPEED
@store:
 sta enemy_vy,x
 rts

s6_draw_actor:
 lda oam_full
 bne @done
 jsr sixth_pose
 lda s6_shapes_lo,y
 sta shape_ptr
 lda s6_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts

s6_batteries:
 lda boss
 bne @idle
 lda arm_sequence_on
 bne @running
 lda distance_hi
 bne @pool
 lda distance
 cmp #<S6_BEGIN
 bcc @idle
@pool:
 jsr s6_occupied
 bne @idle
 lda arm_first_wait
 sta arm_timer
 lda #1
 sta arm_sequence_on
 lda #$a7
 sta s2_random
 lda distance_hi
 bne @checkpoint
 lda distance
 cmp #<S6_RESTART
 bcc @idle
@checkpoint:
 lda #S6_SEED
 sta arm_step
@idle:
 rts
@running:
 lda distance_hi
 cmp #>S6_STOP
 bcc @clock
 bne @drain
 lda distance
 cmp #<S6_STOP
 bcc @clock
@drain:
 lda #2
 sta arm_sequence_on
 jmp @cores
@clock:
 dec arm_timer
 bne @cores
 lda arm_interval
 sta arm_timer
 jsr s6_spawn
@cores:
 ldx #0
@each:
 stx arm_body
 lda arm_live,x
 beq @next
 jsr s6_core
@next:
 ldx arm_body
 inx
 cpx #2
 bcc @each
 lda arm_sequence_on
 cmp #2
 bne @idle
 lda arm_live
 ora arm_live+1
 bne @idle
 jmp start_big_core

s6_spawn:
 lda arm_step
 inc arm_step
 and #15
 tay
 lda arm_masks,y
 sta temp
 ldx #0
 lda arm_live
 beq @free
 inx
 lda arm_live+1
 bne @done
@free:
 lda #1
 sta arm_live,x
 lda #0
 sta s6_root_age,x
 sta s6_root_mode,x
 lda arm_initial_x
 sta arm_cx,x
 lda arm_initial_y
 clc
 adc #32
 sta arm_cy,x
 lda arm_seed
 sta arm_hp,x
 lda arm_root_wait
 sta arm_walk,x
 txa
 asl a
 tay
 ldx #0
@limb:
 lda temp
 and #1
 sta arm_limb,y
 lsr temp
 lda arm_vulnerable_hp
 sta arm_integrity,y
 lda s6_first_reload,x
 sta arm_reload,y
 lda s6_seed_pose,x
 sta s6_pose,y
 lda s6_turn_init,x
 sta s6_state,y
 lda s6_first_turn,x
 sta s6_turn,y
 iny
 inx
 cpx #2
 bcc @limb
@done:
 rts

s6_core:
 dec s6_root_age,x
 dec arm_walk,x
 bne @aim
 lda arm_root_wait
 sta arm_walk,x
 lda arm_cx,x
 sec
 sbc #S6_DRIFT
 cmp #S6_LEAVE
 bcs @walk
 lda #0
 sta arm_live,x
 rts
@walk:
 sta arm_cx,x
 txa
 asl a
 tay
 lda arm_cy,x
 clc
 adc #S6_FOLLOW
 cmp shipy
 bcs @up
 lda #S6_LOW+32
 ldx arm_limb+1,y
 beq @limit_down
 lda #S6_LOW_ARM+32
@limit_down:
 sta s6_base_y
 ldx arm_body
 lda arm_cy,x
 clc
 adc #8
 cmp s6_base_y
 bcs @aim
 bcc @set_y
@up:
 lda #S6_HIGH_ARM+32
 ldx arm_limb,y
 bne @limit_up
 ; At $8195, B retains the native root slot's remaining iteration count.
 ldx arm_body
 lda s6_open_top,x
@limit_up:
 sta s6_base_y
 ldx arm_body
 lda arm_cy,x
 sec
 sbc #8
 cmp s6_base_y
 bcc @aim
@set_y:
 sta arm_cy,x
@aim:
 jsr s6_direction
 ldx arm_body
 txa
 asl a
 sta arm_work
 jsr s6_limb
 jsr sixth_contact
 inc arm_work
 jsr s6_limb
 jmp sixth_contact
s6_open_top:
 db 38,35

; $66D5 signs the ROM's first-quadrant aim, then $8238 selects a 32-way sector.
s6_direction:
 lda #0
 sta s6_sign
 ldx arm_body
 lda shipy
 sec
 sbc arm_cy,x
 bcs @abs_y
 eor #255
 clc
 adc #1
 inc s6_sign
@abs_y:
 and #$f0
 sta s6_delta
 lda shipx
 sec
 sbc arm_cx,x
 bcs @abs_x
 eor #255
 clc
 adc #1
 inc s6_sign
 pha
 lda s6_sign
 ora #$80
 sta s6_sign
 pla
@abs_x:
 lsr a
 lsr a
 lsr a
 lsr a
 ora s6_delta
 tay
 lda s6_sign
 and #1
 beq @positive
 lda #0
 sec
 sbc aim_angle,y
 jmp @angle
@positive:
 lda aim_angle,y
@angle:
 pha
 lda s6_sign
 and #$80
 sta s6_sign
 pla
 clc
 adc s6_sign
 lsr a
 lsr a
 lsr a
 sta s6_body_angle
 rts

s6_rng:
 lda s2_random
 lsr a
 bcc @store
 eor #$b8
@store:
 sta s2_random
 rts

s6_limb:
 ldy arm_work
 lda arm_limb,y
 bne @active
 rts
@active:
 lda s6_turn,y
 sec
 sbc #1
 sta s6_turn,y
 beq @select
 jmp @draw
@select:
 jsr s6_rng
 and #3
 clc
 adc #S6_POSE_WAIT
 sta s6_turn,y
 tya
 and #1
 asl a
 asl a
 asl a
 asl a
 asl a
 ora s6_body_angle
 tax
 jsr s6_rng
 and #3
 tay
 lda s6_jitter,y
 clc
 adc s6_aim,x
 sta s6_delta
 ldy arm_work
 tya
 and #1
 tax
 ldy arm_body
 lda s6_root_age,y
 and #64
 beq @left_half
 cpx #1
 beq @boundary
 bne @fallback
@left_half:
 cpx #0
 beq @boundary
@fallback:
 lda s6_fallback,x
 sta s6_delta
 jmp @turn
@boundary:
 ldy arm_body
 lda arm_cx,y
 cmp #64
 bcs @turn
 lda s6_delta
 sec
 sbc #10
 cmp #20
 bcc @turn
 lda s6_fallback,x
 sta s6_delta
@turn:
 ldy arm_work
 lda s6_state,y
 cmp s6_delta
 beq @draw
 bcc @plus
 sbc #1
 jmp @pose
@plus:
 adc #1
@pose:
 sta s6_state,y
 tax
 lda s6_phase_pose,x
 sta s6_pose,y
@draw:
 jsr s6_geometry
 ldy arm_work
 lda arm_reload,y
 sec
 sbc #1
 sta arm_reload,y
 bne @done
 lda #S6_LAUNCH
 sec
 sbc s5_rank
 lsr a
 sta arm_reload,y
 lda s6_arm_fire,y
 beq @done
 lda s6_project_x,y
 sta fire_x
 lda s6_project_y,y
 sta fire_y
 jsr fire_aimed
@done:
 rts
s6_jitter:
 db 255,0,1,0

; Preserve the source positions as signed offsets, clipping on the near and
; far edges before their low byte can wrap back into the playfield.
s6_project:
 bmi @minus
 clc
 adc s6_delta
 bcs @outside
 clc
 rts
@minus:
 clc
 adc s6_delta
 bcc @outside
 clc
 rts
@outside:
 sec
 rts

s6_geometry:
 ldx arm_body
 lda arm_cx,x
 sta s6_x
 lda arm_cy,x
 sta s6_y
 lda s6_root_mode,x
 beq @anchor
 ; Bank 10: damaged root records have pivot 0 and height 16 instead of 8/32.
 lda s6_x
 sec
 sbc #8
 sta s6_x
 lda arm_work
 and #1
 beq @anchor
 lda s6_y
 sec
 sbc #16
 sta s6_y
@anchor:
 ldy arm_work
 tya
 and #1
 beq @index
 lda #40
@index:
 clc
 adc s6_pose,y
 sta s6_index
 tax
 lda s6_node_lo,x
 clc
 adc #<s6_nodes_x
 sta arena_src
 lda s6_node_hi,x
 adc #>s6_nodes_x
 sta arena_src+1
 lda s6_node_lo,x
 clc
 adc #<s6_nodes_y
 sta arena_art
 lda s6_node_hi,x
 adc #>s6_nodes_y
 sta arena_art+1
 ldx limb_start,y
 lda #0
 sta s6_sprite
@node:
 ldy s6_sprite
 lda #0
 sta s6_node_valid,x
 lda s6_x
 sta s6_delta
 ldy s6_sprite
 lda (arena_src),y
 jsr s6_project
 bcs @clip
 sta node_x,x
 lda s6_y
 sta s6_delta
 ldy s6_sprite
 lda (arena_art),y
 jsr s6_project
 bcs @clip
 cmp #32
 bcc @clip
 cmp #208
 bcs @clip
 sta node_y,x
 inc s6_node_valid,x
 jmp @next
@clip:
 lda #0
 sta node_x,x
 sta node_y,x
@next:
 inx
 inc s6_sprite
 lda s6_sprite
 cmp #6
 bcc @node
 dex
 ldy s6_index
 lda s6_head,y
 sta node_angle,x
 ldx arm_work
 lda #0
 sta s6_arm_fire,x
 lda s6_x
 sta s6_delta
 ldy s6_index
 lda s6_muzzle_x,y
 jsr s6_project
 bcs @done
 sta s6_project_x,x
 lda s6_y
 sta s6_delta
 ldy s6_index
 lda s6_muzzle_y,y
 jsr s6_project
 bcs @done
 cmp #32
 bcc @done
 cmp #208
 bcs @done
 sta s6_project_y,x
 inc s6_arm_fire,x
@done:
 rts
