; Fifth field of Nemesis. All counters run on the existing MSX world clock.
s5_mode=$6540
s5_ob_cursor=$6541
s5_seen=$6542
s5_time=$6543
s5_gap=$6545
s5_entry=$6546
s5_slot=$6547
s5_variant=$6548
s5_dx=$6549
s5_dy=$654a
s5_sx=$654b
s5_sy=$654c
s5_word=$654d
s5_x0=$654f
s5_bonus_rank=$6550
s5_rank=$6551
s5_curve_gap=$6552
s5_burst_size=$6553
s5_shoot_gap=$6554
s5_hold_gap=$6555
s5_gun_rest=$6556
s5_mount_cursor=$6557
s5_mount_seek=$6558
s5_native_x=$6634
s5_lane=$6560
s5_radius_i=$6570
s5_period=$6580
s5_center=$6590
s5_cycle=$65a0
s5_fire_clock=$65b0

s5_reset:
 lda #0
 ldx #15
@clock:
 sta s5_mode,x
 dex
 bpl @clock
 sta s5_mount_cursor
 sta s5_mount_seek
 ldx #sc5_state_end-sc5_cursor-1
@scenery:
 sta sc5_cursor,x
 dex
 bpl @scenery
 ldx #32
@lookup:
 sta sc5_slot_for_id,x
 sta sc5_gun_for_id,x
 dex
 bpl @lookup
 rts

s5_tick:
 ; E111 is capped at fifteen. An equipped Forge setup can also enter midstage.
 ; n1_base is the stage less one, less one per bonus field visited.
 lda shield
 cmp #1
 lda options
 adc missile_level
 cmp s5_bonus_rank
 bcs @gear
 lda s5_bonus_rank
@gear:
 clc
 adc n1_base
 cmp #16
 bcc @rank
 lda #15
@rank:
 tay
 sty s5_rank
 lda s5_squad_delay,y
 sta s5_curve_gap
 lda s5_tracker_count,y
 sta s5_burst_size
 lda s5_shot_delay,y
 sta s5_shoot_gap
 lda s5_rest_delay,y
 sta s5_gun_rest
 jsr fifth_common
 jsr fifth_scene_step
 jsr s5_turrets
 lda s5_mode
 bne @trial
 ldx s5_ob_cursor
@obstacles:
 cpx #S5_OBSTACLES
 bcs @stop
 lda distance_hi
 cmp s5_ob_hi,x
 bcc @stop
 bne @skip
 lda distance
 cmp s5_ob_lo,x
 bcc @stop
 bne @skip
 jsr s5_disc_spawn
@skip:
 inc s5_ob_cursor
 ldx s5_ob_cursor
 bne @obstacles
@stop:
 lda s5_seen
 bne @idle
 lda distance_hi
 cmp #>S5_STOP
 bne @idle
 lda distance
 cmp #<S5_STOP
 beq @hold
@idle:
 rts
@hold:
 inc s5_seen
 inc s5_mode
 inc s2_storm
 lda #S5_OBJECTS+4
 sta flow_obj_page
 ldx #31
@palette:
 lda scene_palette,x
 sta upload_palette,x
 dex
 bpl @palette
 lda #1
 sta palette_pending
 ldy s5_rank
 lda s5_orbit_time_l,y
 sta s5_time
 lda s5_orbit_time_h,y
 sta s5_time+1
 lda s5_orbit_delay,y
 sta s5_hold_gap
 sta s5_gap
 rts
@trial:
 lda s5_time
 bne @low
 dec s5_time+1
@low:
 dec s5_time
 lda s5_time
 ora s5_time+1
 bne @emit
 lda s5_mode
 cmp #1
 bne @resume
 inc s5_mode
 lda #0
 sta s5_entry
 ldy s5_rank
 lda s5_split_time_l,y
 sta s5_time
 lda s5_split_time_h,y
 sta s5_time+1
 lda s5_split_delay,y
 sta s5_hold_gap
 sta s5_gap
 rts
@resume:
 lda #0
 sta s5_mode
 sta s2_storm
@done:
 rts
@emit:
 dec s5_gap
 bne @done
 lda s5_mode
 cmp #2
 beq @split
 lda s5_hold_gap
 sta s5_gap
 jmp s5_orbit_spawn
@split:
 lda s5_hold_gap
 sta s5_gap
 jmp s5_split_spawn


; The standard p02:$90D1 producer is independent from both of the fifth
; field's special writers. At a checkpoint it repopulates the visible window.
s5_turrets:
 ldx s5_mount_cursor
 cpx #S5_MOUNTS
 bcs @done
 lda s5_mount_seek
 bne @normal
 inc s5_mount_seek
@seek:
 lda s5_mount_hi,x
 cmp distance_hi
 bcc @past
 bne @done
 lda s5_mount_lo,x
 cmp distance
 bcs @normal
@past:
 lda s5_mount_lo,x
 sec
 sbc cam
 sta s5_dx
 lda s5_mount_hi,x
 sbc cam_hi
 bne @skip
 lda s5_dx
 cmp #32
 bcs @skip
 asl a
 asl a
 asl a
 jsr s5_mount_init
@skip:
 inc s5_mount_cursor
 ldx s5_mount_cursor
 cpx #S5_MOUNTS
 bcc @seek
 rts
@normal:
 lda distance_hi
 cmp s5_mount_hi,x
 bne @done
 lda distance
 cmp s5_mount_lo,x
 bne @done
 lda #248
 jsr s5_mount_init
 inc s5_mount_cursor
@done:
 rts

s5_mount_init:
 sta s2_x
 stx s5_variant
 lda s5_mount_y,x
 sta s2_y
 lda #17
 jsr fifth_alloc
 bcs @claimed
 rts
@claimed:
 ldy s5_variant
 lda s5_mount_side,y
 sta s5_lane,x
 clc
 adc #51
 sta s2_pose,x
 lda s5_mount_drop,y
 sta enemy_drop,x
s5_mount_clock_init:
 ; The first reload is halved; the rolling 4-entry firing cycle starts at 1.
 lda #0
 sta s5_cycle,x
 jsr s5_mount_reload
 lsr a
 sta actor_timer,x
@done:
 rts

s5_mount_step:
 lda s2_storm
 bne @aim
 lda enemy_x,x
 beq @gone
 dec enemy_x,x
@aim:
 jsr s5_target
 ldy s5_dy
 lda aim_angle,y
 ldy s5_sx
 beq @right
 eor #$ff
 clc
 adc #129
@right:
 ldy s5_sy
 beq @angle
 jsr s5_neg
@angle:
 sta s5_variant
 cmp #128
 bcc @folded
 jsr s5_neg
@folded:
 ; Five original FC drawings in a half turn, centred at 0/32/64/96/128.
 clc
 adc #16
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 clc
 adc #49
 adc s5_lane,x
 sta s2_pose,x
 lda s5_variant
 ldy s5_lane,x
 bne @ceiling
 sec
 sbc #16
 jmp @arc
@ceiling:
 sec
 sbc #144
@arc:
 cmp #96
 bcc @done
 dec actor_timer,x
 bne @done
 lda s2_shot_latch
 beq @fire
 inc actor_timer,x
 rts
@fire:
 lda enemy_x,x
 clc
 adc #8
 sta fire_x
 lda enemy_y,x
 sta fire_y
 lda #2
 jsr fire_typed
 ldx s5_slot
 bcc @reload
 inc s2_shot_latch
@reload:
 jsr s5_mount_reload
 sta actor_timer,x
@done:
 rts
@gone:
 jmp s5_remove

s5_mount_reload:
 lda s5_cycle,x
 and #3
 sta s5_dx
 inc s5_cycle,x
 lda s5_rank
 asl a
 asl a
 ora s5_dx
 tay
 lda s5_mount_clock,y
 ldy shield
 beq @stage
 sec
 sbc #4
@stage:
 ; The original subtracts completed-stage counter >> 2 (five here).
 sec
 sbc #1
 cmp #12
 bcs @done
 lda #12
@done:
 rts

s5_disc_spawn:
 lda s5_ob_type,x
 sta s5_variant
 lsr a
 bcc @top
 lsr a
 lsr a
 tay
 lda s5_ob_y,y
 bne @at
@top:
 lda #8
@at:
 clc
 adc #40
 sta s2_y
 lda #248
 sta s2_x
 lda #12
 jsr fifth_alloc
 bcc @done
 lda #$ff
 sta enemy_vx,x
 lda s5_variant
 lsr a
 lsr a
 lsr a
 tay
 lda s5_ob_y,y
 clc
 adc #40
 sta s5_lane,x
 lda s5_variant
 and #7
 tay
 lda s5_disc_vyl,y
 sta s2_vyfrac,x
 lda s5_disc_vyh,y
 sta enemy_vy,x
 lda #12
 sta s2_pose,x
@done:
 rts

s5_orbit_spawn:
 lda s5_entry
 inc s5_entry
 and #7
 tay
 bne @listed
 lda shipy
 cmp #48
 bcc @upper
 cmp #184
 bcc @listed
 ldy #9
 lda #142
 bne @custom
@upper:
 ldy #8
 lda #12
@custom:
 sta s2_y
 lda shipx
 sec
 sbc #8
 sta s2_x
 jmp @start
@listed:
 lda s5_orbit_entry_x,y
 sta s2_x
 lda s5_orbit_entry_y,y
 sta s2_y
@start:
 sty s5_variant
 lda s2_y
 clc
 adc #40
 sta s2_y
 lda #14
 jsr fifth_alloc
 bcc @done
 ldy s5_variant
 tya
 sta s5_lane,x
 lda s5_orbit_cx,y
 cpy #8
 bcc @centre
 lda s2_x
 sec
 sbc #4
@centre:
 sta s5_center,x
 lda s5_orbit_period,y
 sta s5_period,x
 lda #0
 sta s5_radius_i,x
 sta s5_cycle,x
 lda #50
 sta actor_timer,x
 lda #17
 sta s2_pose,x
 jsr s5_random
 and #7
 clc
 adc s5_shoot_gap
 sta s5_fire_clock,x
@done:
 rts

s5_split_spawn:
 inc s5_entry
 lda s5_entry
 and #3
 tay
 sty s5_variant
 lda s5_split_entry_x,y
 sta s2_x
 lda s5_split_entry_y,y
 cpy #0
 bne @y
 lda shipy
 cmp #120
 lda #24
 bcs @y
 lda #120
@y:
 clc
 adc #40
 sta s2_y
 ldx #9
@slots:
 lda enemy,x
 ora enemy+1,x
 ora enemy+2,x
 beq @claim
 dex
 bpl @slots
 rts
@claim:
 stx s5_slot
 ldy #0
@each:
 lda #15
 sta enemy,x
 tya
 sta s5_lane,x
 clc
 adc #29
 sta s2_pose,x
 lda #0
 sta enemy_squad,x
 sta enemy_drop,x
 sta enemy_phase,x
 sta s2_xfrac,x
 sta s2_yfrac,x
 sta s2_vxfrac,x
 sta s2_vyfrac,x
 sta enemy_vx,x
 sta enemy_vy,x
 inx
 iny
 cpy #3
 bcc @each
 ldx s5_slot
 lda s2_x
 sta s5_native_x,x
 sta enemy_x,x
 lda s2_y
 sta enemy_y,x
 ldy s5_variant
 lda s5_split_vxl,y
 sta s2_vxfrac,x
 lda s5_split_vxh,y
 sta enemy_vx,x
 lda #90
 sta actor_timer,x
 lda #1
 sta s5_period,x
 lda #0
 sta s5_cycle,x
 jmp s5_triangle

s5_actor_step:
 stx s5_slot
 lda s5_native_x,x
 sta enemy_x,x
 jsr s5_enemy
 ldx s5_slot
 lda enemy_x,x
 sta s5_native_x,x
 clc
 adc #8
 bcc @visible
 lda #255
@visible:
 sta enemy_x,x
 rts

s5_enemy:
 stx s5_slot
 lda enemy,x
 cmp #12
 bne @bud
 lda ticks
 and #3
 bne @disc_move
 inc actor_anim,x
 lda actor_anim,x
 and #7
 tay
 lda s5_disc_cycle,y
 sta s2_pose,x
@disc_move:
 lda enemy_vy,x
 bmi @up
 lda enemy_y,x
 cmp s5_lane,x
 bcs @reflect
 jmp s5_move
@up:
 lda enemy_y,x
 cmp #48
 bcs @move
@reflect:
 lda #0
 sec
 sbc s2_vyfrac,x
 sta s2_vyfrac,x
 lda #0
 sbc enemy_vy,x
 sta enemy_vy,x
@move:
 jmp s5_move
@bud:
 cmp #13
 bne @spiral
 lda enemy_y,x
 ldy enemy_vy,x
 bmi @bud_wall
 clc
 adc #8
@bud_wall:
 jsr s5_hits_map
 bcs s5_remove
 jmp s5_move
@spiral:
 cmp #14
 bne @three
 jmp s5_orbit
@three:
 cmp #15
 bne @shard
 jmp s5_cluster
@shard:
 cmp #17
 bne @fragment
 jmp s5_mount_step
@fragment:
 jmp s5_shard

s5_hits_map:
 sec
 sbc #8
 sta target_y
 lda enemy_x,x
 jsr fifth_probe
 bcs @done
 lda enemy_x,x
 clc
 adc #8
 bcc @second
 clc
 rts
@second:
 jmp fifth_probe
@done:
 rts

s5_move:
 jsr s5_integrate
s5_check_bounds:
 lda enemy_x,x
 cmp #249
 bcs s5_remove
 lda enemy_y,x
 sec
 sbc #40
 cmp #176
 bcs s5_remove
 rts
s5_wall_blast:
 lda enemy_x,x
 clc
 adc #8
 bcc @visible
 lda #255
@visible:
 sta fx_x
 lda enemy_y,x
 sta fx_y
 inc fx_request+SND_08
 lda #1
 jsr blast_spawn
s5_remove:
 lda #0
 sta enemy,x
 rts
s5_integrate:
 lda s2_xfrac,x
 clc
 adc s2_vxfrac,x
 sta s2_xfrac,x
 lda enemy_x,x
 adc enemy_vx,x
 sta enemy_x,x
 lda s2_yfrac,x
 clc
 adc s2_vyfrac,x
 sta s2_yfrac,x
 lda enemy_y,x
 adc enemy_vy,x
 sta enemy_y,x
 rts

s5_orbit:
 lda enemy_y,x
 jsr s5_hits_map
 bcc @clear
 jmp s5_wall_blast
@clear:
 lda ticks
 ldy enemy_phase,x
 beq @fast
 and #3
 jmp @animate
@fast:
 and #1
@animate:
 bne @ink
 inc s5_cycle,x
@ink:
 lda s5_cycle,x
 and #3
 clc
 adc #17
 ldy enemy_phase,x
 bne @bright
 ldy actor_timer,x
 cpy #31
 bcs @pose
 adc #4
 cpy #11
 bcs @pose
@bright:
 clc
 adc #4
 ldy enemy_phase,x
 beq @pose
 clc
 adc #4
@pose:
 sta s2_pose,x
 lda enemy_phase,x
 bne @spin
 dec actor_timer,x
 bne @done
 inc enemy_phase,x
 lda #60
 sta actor_timer,x
@done:
 rts
@spin:
 cmp #2
 bne @turn
 jmp s5_move
@turn:
 jsr s5_try_shot
 dec s5_period,x
 bne @position
 inc enemy_phase,x
 ldy s5_lane,x
 lda s5_orbit_vyl,y
 sta s2_vyfrac,x
 lda s5_orbit_vyh,y
 sta enemy_vy,x
 lda s5_orbit_vxl,y
 sta s2_vxfrac,x
 lda s5_orbit_vxh,y
 sta enemy_vx,x
 jmp s5_move
@position:
 ldy s5_lane,x
 lda enemy_y,x
 sec
 sbc #40
 sec
 sbc s5_orbit_cy,y
 jsr s5_asr3
 ldy s5_lane,x
 pha
 lda s5_orbit_dir,y
 bne @right
 pla
 jsr s5_neg
 jmp @new_x
@right:
 pla
@new_x:
 clc
 adc enemy_x,x
 sta s5_x0
 lda enemy_x,x
 sec
 sbc s5_center,x
 jsr s5_asr3
 ldy s5_lane,x
 pha
 lda s5_orbit_dir,y
 beq @clockwise
 pla
 jsr s5_neg
 jmp @new_y
@clockwise:
 pla
@new_y:
 clc
 adc enemy_y,x
 sec
 sbc #40
 pha
 ldy s5_radius_i,x
 lda s5_radius_lo,y
 sta shape_ptr
 lda s5_radius_hi,y
 sta shape_ptr+1
 pla
 tay
 lda (shape_ptr),y
 clc
 adc #40
 sta enemy_y,x
 ldy s5_x0
 lda (shape_ptr),y
 sta enemy_x,x
 dec actor_timer,x
 beq @decay
 jmp s5_check_bounds
@decay:
 lda #60
 sta actor_timer,x
 inc s5_radius_i,x
 jmp s5_check_bounds

s5_neg:
 eor #$ff
 clc
 adc #1
 rts
s5_asr3:
 cmp #$80
 ror a
 cmp #$80
 ror a
 cmp #$80
 ror a
 rts
s5_try_shot:
 lda options
 beq @equipment
 ldy options
 lda #31
 cpy #1
 bne @period
 lda #63
@period:
 and ticks
 bne @done
 jsr s5_random
 and #16
 beq @done
 jmp @latch
@equipment:
 lda shield
 ora laser_level
 beq @done
 dec s5_fire_clock,x
 bne @done
@latch:
 lda s2_shot_latch
 beq @fire
 lda #1
 sta s5_fire_clock,x
 rts
@fire:
 lda enemy_x,x
 clc
 adc #8
 sta fire_x
 lda enemy_y,x
 sta fire_y
 lda #2
 jsr fire_typed
 ldx s5_slot
 bcc @done
 inc s2_shot_latch
@done:
 rts
s5_random:
 lda s2_random
 lsr a
 bcc @save
 eor #$b8
@save:
 sta s2_random
 rts

s5_cluster:
 lda s5_lane,x
 beq @leader
 rts
@leader:
 dec actor_timer,x
 bne @whole
 ldy #0
@separate:
 lda #16
 sta enemy,x
 lda #47
 sta s2_pose,x
 lda #3
 sta s5_period,x
 lda s5_shard_vyl,y
 sta s2_vyfrac,x
 lda s5_shard_vyh,y
 sta enemy_vy,x
 lda s5_shard_vxl,y
 sta s2_vxfrac,x
 lda s5_shard_vxh,y
 sta enemy_vx,x
 inx
 iny
 cpy #3
 bcc @separate
 ldx s5_slot
 rts
@whole:
 dec s5_period,x
 bne @motion
 jsr s5_random
 and #1
 beq @short
 lda #15
 bne @rate
@short:
 lda #5
@rate:
 sta s5_period,x
 lda s5_cycle,x
 eor #1
 sta s5_cycle,x
@motion:
 lda shipy
 cmp enemy_y,x
 bcc @rise
 lda #32
 ldy #0
 beq @v
@rise:
 lda #$e0
 ldy #$ff
@v:
 sta s2_vyfrac,x
 tya
 sta enemy_vy,x
 jsr s5_integrate
 lda enemy_y,x
 cmp #56
 bcs @bottom
 lda #56
@bottom:
 cmp #153
 bcc @height
 lda #152
@height:
 sta enemy_y,x
 lda enemy_x,x
 sec
 sbc #16
 cmp #208
 bcc @form
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
@form:
 lda #29
 ldy actor_timer,x
 cpy #30
 bcs @frame
 tya
 and #4
 beq @light
 lda #41
 bne @frame
@light:
 lda #35
@frame:
 ldy s5_cycle,x
 beq @tiles
 clc
 adc #3
@tiles:
 sta s2_pose,x
 clc
 adc #1
 sta s2_pose+1,x
 adc #1
 sta s2_pose+2,x
s5_triangle:
 lda enemy_x,x
 sec
 sbc #8
 sta s5_native_x+1,x
 clc
 adc #8
 sta enemy_x+1,x
 adc #8
 sta s5_native_x+2,x
 adc #8
 sta enemy_x+2,x
 lda enemy_y,x
 clc
 adc #16
 sta enemy_y+1,x
 sta enemy_y+2,x
 rts

s5_shard:
 lda enemy_y,x
 ldy enemy_vy,x
 bmi @wall
 clc
 adc #16
@wall:
 jsr s5_hits_map
 bcc @live
 jmp s5_wall_blast
@live:
 dec s5_period,x
 bne @steer
 jsr s5_random
 and #1
 beq @quick
 lda #10
 bne @clock
@quick:
 lda #3
@clock:
 sta s5_period,x
 lda #95
 sec
 sbc s2_pose,x
 sta s2_pose,x
@steer:
 lda s5_mode
 cmp #2
 beq @home
 lda #0
 sta s2_vyfrac,x
 lda enemy_y,x
 cmp #128
 lda #2
 bcs @out
 lda #$fe
@out:
 sta enemy_vy,x
 jmp s5_move
@home:
 jsr s5_target
 ldy s5_dx
 lda s5_steer_lo,y
 sta s5_word
 lda s5_steer_hi,y
 sta s5_word+1
 lda s5_sx
 beq @ax
 jsr s5_neg_word
@ax:
 lda s2_vxfrac,x
 clc
 adc s5_word
 sta s2_vxfrac,x
 lda enemy_vx,x
 adc s5_word+1
 sta enemy_vx,x
 ldy s5_dy
 lda s5_steer_lo,y
 sta s5_word
 lda s5_steer_hi,y
 sta s5_word+1
 lda s5_sy
 beq @ay
 jsr s5_neg_word
@ay:
 lda s2_vyfrac,x
 clc
 adc s5_word
 sta s2_vyfrac,x
 lda enemy_vy,x
 adc s5_word+1
 sta enemy_vy,x
 jmp s5_move

; s5_dx and s5_dy receive the two transposed nibble-pair indices.
s5_target:
 lda #0
 sta s5_sx
 sta s5_sy
 lda shipx
 sec
 sbc #8
 sec
 sbc enemy_x,x
 bcs @absx
 inc s5_sx
 jsr s5_neg
@absx:
 and #$f0
 sta s5_dx
 lda shipy
 sec
 sbc enemy_y,x
 bcs @absy
 inc s5_sy
 jsr s5_neg
@absy:
 and #$f0
 sta s5_dy
 lsr a
 lsr a
 lsr a
 lsr a
 ora s5_dx
 pha
 lda s5_dx
 lsr a
 lsr a
 lsr a
 lsr a
 ora s5_dy
 sta s5_dy
 pla
 sta s5_dx
 rts
s5_neg_word:
 lda #0
 sec
 sbc s5_word
 sta s5_word
 lda #0
 sbc s5_word+1
 sta s5_word+1
 rts
s5_bud_shot:
 lda #13
 jsr fifth_alloc
 bcc @done
 lda #16
 sta s2_pose,x
 jsr s5_target
 ldy s5_dy
 lda aim_angle,y
 sta s5_variant
 tay
 lda aim_lo,y
 sta s5_word
 lda aim_hi,y
 sta s5_word+1
 lda s5_sy
 beq @y
 jsr s5_neg_word
@y:
 lda s5_word
 sta s2_vyfrac,x
 lda s5_word+1
 sta enemy_vy,x
 lda #63
 sec
 sbc s5_variant
 tay
 lda aim_lo,y
 sta s5_word
 lda aim_hi,y
 sta s5_word+1
 lda s5_sx
 beq @x
 jsr s5_neg_word
@x:
 lda s5_word
 sta s2_vxfrac,x
 lda s5_word+1
 sta enemy_vx,x
@done:
 rts

s5_draw_actor:
 ldy s2_pose,x
 lda enemy,x
 cmp #10
 bne @draw
 tya
 clc
 adc #4
 tay
@draw:
 lda oam_full
 bne @done
 lda s5_shapes_lo,y
 sta shape_ptr
 lda s5_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
