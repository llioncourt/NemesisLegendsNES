; Additional generators in the planet's 16-byte sector schedule.
p2_rng:
 lda s2_random
 lsr a
 bcc @store
 eor #$b8
@store:
 sta s2_random
 rts

p2_generator:
 cmp #10
 beq @drift
 cmp #4
 beq @column
 rts
@drift:
 dec p2_idle10
 bmi @continue_19
 jmp @done
@continue_19:
 lda n2_rank
 lsr a
 eor #255
 clc
 adc #21
 sta p2_idle10
 jsr p2_rng
 and #7
 tay
 lda p2_drift_y,y
 clc
 adc #40
 sta s2_y
 lda #248
 sta s2_x
 lda #32
 jsr n2_alloc
 bcc @done
 lda #32
 sta n2_clock,x
 ldy p2_drop10
 lda p2_carry,y
 sta enemy_drop,x
 iny
 tya
 and #15
 sta p2_drop10
 lda p2_drift_frames
 sta s2_pose,x
 rts
@column:
 dec p2_idle4
 bpl @done
 jsr p2_rng
 and #31
 clc
 adc #64
 sta p2_idle4
 inc p2_order4
 lda #6
 sta p2_left4
 lda #56
 sta s2_y
@ship:
 lda #248
 sta s2_x
 lda #31
 jsr n2_alloc
 bcc @done
 lda p2_order4
 and #3
 bne @ordinary
 inc enemy_drop,x
@ordinary:
 lda p2_orbit_frames
 sta s2_pose,x
 jsr p2_vector
 lda s2_y
 clc
 adc #24
 sta s2_y
 dec p2_left4
 bne @ship
@done:
 rts

; Original p02:945B quadrant lookup and speed indexed by rank / 4.
p2_vector:
 lda #0
 sta n2_side
 sta n2_facing
 lda shipx
 sec
 sbc enemy_x,x
 bcs @x
 eor #255
 adc #1
 inc n2_facing
@x:
 lsr a
 lsr a
 lsr a
 lsr a
 sta n2_low
 lda enemy,x
 cmp #33
 beq @aim_spit
 lda shipy
 jmp @dy
@aim_spit:
 lda p2_goal_y
@dy:
 sec
 sbc enemy_y,x
 bcs @y
 eor #255
 adc #1
 inc n2_side
@y:
 and #$f0
 ora n2_low
 tay
 lda n2_aim_angle,y
 tay
 lda n2_rank
 lsr a
 lsr a
 sta p2_speed_index
 lda enemy,x
 cmp #33
 bne @speed
 lda #4
 sta p2_speed_index
@speed:
 jsr p2_component
 lda n2_side
 beq @vertical
 jsr p2_negative
@vertical:
 lda n2_low
 sta s2_vyfrac,x
 lda n2_high
 sta enemy_vy,x
 tya
 eor #63
 tay
 jsr p2_component
 lda n2_facing
 beq @horizontal
 jsr p2_negative
@horizontal:
 lda n2_low
 sta s2_vxfrac,x
 lda n2_high
 sta enemy_vx,x
 rts
p2_negative:
 lda #0
 sec
 sbc n2_low
 sta n2_low
 lda #0
 sbc n2_high
 sta n2_high
 rts
p2_component:
 sty p2_angle
 ldy p2_speed_index
 lda p2_speed_lo_ptr,y
 sta shape_ptr
 lda p2_speed_lo_page,y
 sta shape_ptr+1
 ldy p2_angle
 lda (shape_ptr),y
 sta n2_low
 ldy p2_speed_index
 lda p2_speed_hi_ptr,y
 sta shape_ptr
 lda p2_speed_hi_page,y
 sta shape_ptr+1
 ldy p2_angle
 lda (shape_ptr),y
 sta n2_high
 rts
p2_speed_lo_ptr:
 db <p2_speedlo0,<p2_speedlo1,<p2_speedlo2,<p2_speedlo3,<p2_speedlo4
p2_speed_lo_page:
 db >p2_speedlo0,>p2_speedlo1,>p2_speedlo2,>p2_speedlo3,>p2_speedlo4
p2_speed_hi_ptr:
 db <p2_speedhi0,<p2_speedhi1,<p2_speedhi2,<p2_speedhi3,<p2_speedhi4
p2_speed_hi_page:
 db >p2_speedhi0,>p2_speedhi1,>p2_speedhi2,>p2_speedhi3,>p2_speedhi4

p2_orbit:
 lda n2_age
 and #3
 bne @move
 inc n2_local,x
 lda n2_local,x
 cmp #6
 bcc @frame
 lda #0
 sta n2_local,x
@frame:
 tay
 lda p2_orbit_frames,y
 sta s2_pose,x
@move:
 jmp n2_move
p2_drift:
 lda #4
 sec
 sbc actor_anim,x
 lsr a
 lsr a
 and #3
 tay
 lda p2_drift_frames,y
 sta s2_pose,x
 dec enemy_x,x
 beq @gone
 dec n2_clock,x
 bne @move
 lda enemy_phase,x
 eor #1
 sta enemy_phase,x
 beq @rest
 jsr p2_rng
 and #15
 ldy n2_rank
 cpy #6
 bcc @direction
 ora #16
@direction:
 tay
 lda p2_drift_xlo,y
 sta s2_vxfrac,x
 lda p2_drift_xhi,y
 sta enemy_vx,x
 lda p2_drift_ylo,y
 sta s2_vyfrac,x
 lda p2_drift_yhi,y
 sta enemy_vy,x
 lda #16
 sta n2_clock,x
 bne @move
@rest:
 lda #0
 sta enemy_vx,x
 sta enemy_vy,x
 sta s2_vxfrac,x
 sta s2_vyfrac,x
 lda #8
 sta n2_clock,x
@move:
 jmp n2_move
@gone:
 jmp planet_release
p2_pickup_draw:
 ldy #P2_PICKUP
 lda drop_kind,x
 cmp #3
 beq @shape
 iny
@shape:
 lda p2_shapes_lo,y
 sta shape_ptr
 lda p2_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr

p2_spit:
 lda #33
 jsr n2_alloc
 bcc @done
 lda #P2_SPIT_POSE
 sta s2_pose,x
 lda #12
 sta n2_clock,x
 jsr p2_vector
@done:
 rts
p2_spit_step:
 jsr n2_move
 bcc @done
 lda n2_clock,x
 beq @probe
 dec n2_clock,x
 rts
@probe:
 lda enemy_y,x
 sta target_y
 lda enemy_x,x
 jsr planet_probe
 bcc @done
 jmp planet_release
@done:
 rts

p2_pose:
 ldy s2_pose,x
 lda enemy,x
 cmp #26
 bne @done
 tya
 sec
 sbc #12
 tay
@done:
 rts
