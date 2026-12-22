; Second field of the first MSX cartridge. Each producer runs on world ticks.
n1_delay=$7d4f              ; E129 of fields 1 and 2
s2_storm=$7d40
s2_rained=$7d41
s2_time=$7d42
s2_wait=$7d44
s2_rows=$7d45
s2_curve_wait=$7d46
s2_shot_latch=$7d47
s2_burst=$7d48
s2_gap=$7d49
s2_random=$7d4a
s2_x=$7d4b
s2_y=$7d4c
s2_tag=$7d4d
s2_other=$7d4e
s2_accel=$7d60
s2_pose=$7d70
s2_xfrac=$7d80
s2_yfrac=$7d90
s2_vxfrac=$7da0
s2_vyfrac=$7db0

s2_reset:
 lda #0
 ldx #14
@clear:
 sta s2_storm,x
 dex
 bpl @clear
 lda #$a7
 sta s2_random
 ; p00:$41EA: every field (re)start sets E129 = $40 before tandas and sectors.
 lda #N1_STARTUP
 sta n1_delay
 ; Fields 1-4 keep the first-campaign difficulty; 5-8 recompute it every update.
 lda #S2_DIFFICULTY
 sta s5_rank
 jmp third_reset

s2_rng:
 lda s2_random
 lsr a
 bcc @save
 eor #$b8
@save:
 sta s2_random
 rts

; A=kind. Inputs in s2_x/y, output in X, C=1 when a slot was claimed.
s2_alloc:
 ldx #11
@slot:
 ldy enemy,x
 beq @claim
 dex
 bpl @slot
 clc
 rts
@claim:
 sta enemy,x
 ; MSX X is the sprite's left edge and NES metasprites are centred: the two
 ; sector fliers enter at raw X=$f0 and the Ducker at zero, 8 to the right.
 cmp #3
 bcc @position
 cmp #6
 bcs @position
 lda s2_x
 clc
 adc #8
 jmp @center
@position:
 lda s2_x
@center:
 sta enemy_x,x
 lda s2_y
 sta enemy_y,x
 lda #0
 sta enemy_squad,x
 sta enemy_drop,x
 sta enemy_phase,x
 sta actor_anim,x
 sta s2_pose,x
 sta s2_accel,x
 sta s2_xfrac,x
 sta s2_yfrac,x
 sta s2_vxfrac,x
 sta s2_vyfrac,x
 sta enemy_vx,x
 sta enemy_vy,x
 sec
 rts

s2_stone:
 lda #8
 jsr s2_alloc
 bcc @done
 lda #8
 sta s2_pose,x
 inc enemy_phase,x
 lda #S2_GROW
 sta actor_timer,x
@done:
 rts

s2_tick:
 lda #0
 sta s2_shot_latch
 lda s2_storm
 beq @route
 jmp s2_rain
@route:
 lda fine
 bne @members
 lda s2_rained
 bne @walls
 lda distance_hi
 cmp #>S2_START
 bne @walls
 lda distance
 cmp #<S2_START
 bne @walls
 lda #1
 sta s2_storm
 sta s2_rained
 lda #<S2_DURATION
 sta s2_time
 lda #>S2_DURATION
 sta s2_time+1
 lda #S2_INTERVAL-S2_DIFFICULTY
 sta s2_wait
 rts
@walls:
 ldy #S2_WALLS-1
@compare:
 lda distance_hi
 cmp s2_wall_hi,y
 bne @next
 lda distance
 cmp s2_wall_lo,y
 beq @wall
@next:
 dey
 bpl @compare
 bmi @members
@wall:
 lda #S2_ROWS
 sta s2_rows
@members:
 lda s2_rows
 beq @sector
 lda #S2_ROWS
 sec
 sbc s2_rows
 tay
 lda s2_wall_y,y
 sta s2_y
 lda #S2_STONE_X
 sta s2_x
 jsr s2_stone
 dec s2_rows
@sector:
 ; The sector fliers of this field run in the shared s4_sector_tick.
 rts

s2_curves:
 lda s2_curve_wait
 beq @spawn
 dec s2_curve_wait
 beq @spawn
 rts
@spawn:
 ldx #11
 ldy #0
@capacity:
 lda enemy,x
 bne @occupied
 iny
 cpy #2
 beq @room
@occupied:
 dex
 bpl @capacity
 rts
@room:
 lda room
 cmp #7
 beq @fifth
 cmp #6
 beq @fifth
 cmp #5
 beq @fifth
 cmp #4
 beq @fifth
 lda #S2_SQUAD_TIME-2*S2_DIFFICULTY
 bne @interval
@fifth:
 lda s5_curve_gap
@interval:
 sta s2_curve_wait
 lda carrier_cursor
 and #15
 tay
 inc carrier_cursor
 lda carrier_schedule,y
 sta s2_other
 cmp #2
 bne @tag
 jsr s2_rng
 and #1
 clc
 adc #1
 sta s2_other
 eor #3
@tag:
 sta s2_tag
 lda #240
 sta s2_x
 ldy #0
 jsr s2_curve_member
 lda s2_other
 sta s2_tag
 ldy #1
s2_curve_member:
 lda s2_curve_y,y
 sta s2_y
 lda #3
 jsr s2_alloc
 bcc @done
 lda s2_tag
 sta enemy_drop,x
 lda #$fe
 sta enemy_vx,x
 lda #4
 sta enemy_vy,x
 jmp s2_shot_delay
@done:
 rts

s2_trackers:
 lda s2_burst
 bne @member
 lda room
 cmp #7
 beq @fifth
 cmp #6
 beq @fifth
 cmp #4
 beq @fifth
 lda #S2_BURST_SIZE
 sta s2_burst
 lda #S2_SQUAD_TIME-2*S2_DIFFICULTY
 bne @init
@fifth:
 lda s5_burst_size
 sta s2_burst
 lda s5_curve_gap
@init:
 sta s2_gap
 rts
@member:
 dec s2_gap
 bne @done
 lda #S2_BURST_TIME
 sta s2_gap
 dec s2_burst
 lda s2_burst
 and #3
 tay
 lda s2_tracker_y,y
 sta s2_y
 lda #240
 sta s2_x
 lda #4
 jsr s2_alloc
 bcc @done
 lda #7
 sta s2_pose,x
 jmp s2_shot_delay
@done:
 rts

s2_shot_delay:
 lda room
 cmp #7
 beq @ranked
 cmp #6
 beq @ranked
 cmp #5
 beq @ranked
 cmp #4
 bne @usual
@ranked:
 jsr s2_rng
 and #7
 clc
 adc s5_shoot_gap
 sta actor_timer,x
 rts
@usual:
 jsr s2_rng
 and #7
 clc
 adc #S2_SHOT_DELAY
 sta actor_timer,x
 rts

s2_rain:
 lda s2_time
 bne @low
 dec s2_time+1
@low:
 dec s2_time
 lda s2_time
 ora s2_time+1
 bne @fall
 sta s2_storm
 rts
@fall:
 dec s2_wait
 bne @done
 lda #S2_INTERVAL-S2_DIFFICULTY
 sta s2_wait
 jsr s2_rng
 and #15
 tay
 lda s2_rain_x,y
 sta s2_x
 lda s2_rain_y,y
 sta s2_y
 jmp s2_stone
@done:
 rts

s2_or_ground:
 lda enemy,x
 ldy room
 cpy #7
 bne @prior
 cmp #22
 beq @eighth
 cmp #20
 bne @prior
@eighth:
 jmp eighth_enemy
@prior:
 cmp #19
 bcc @sixth
 jmp seventh_enemy
@sixth:
 cmp #18
 bne @ordinary
 jmp sixth_enemy
@ordinary:
 cmp #12
 bcc @old
 jmp fifth_enemy
@old:
 cmp #9
 bcc @common
 jmp third_enemy
@common:
 cmp #8
 bne @ships
 jmp s2_grow
@ships:
 cmp #4
 beq s2_tracker
 cmp #3
 beq s2_curve
 jmp ground_step

s2_curve:
 jsr s2_shoot
 inc actor_anim,x
 lda actor_anim,x
 lsr a
 lsr a
 lsr a
 and #7
 tay
 lda s2_curve_cycle,y
 sta s2_pose,x
 lda s2_accel,x
 bne @upward_speed
 lda s2_vyfrac,x
 sec
 sbc #$80
 sta s2_vyfrac,x
 lda enemy_vy,x
 sbc #0
 sta enemy_vy,x
 cmp #$fc
 bne @motion
 lda s2_vyfrac,x
 bne @motion
 lda #1
 sta s2_accel,x
 bne @motion
@upward_speed:
 lda s2_vyfrac,x
 clc
 adc #$80
 sta s2_vyfrac,x
 lda enemy_vy,x
 adc #0
 sta enemy_vy,x
 cmp #4
 bne @motion
 lda #0
 sta s2_accel,x
@motion:
 jmp s2_move

s2_tracker:
 jsr s2_shoot
 lda #$fe
 sta enemy_vx,x
 lda #$80
 sta s2_vxfrac,x
 lda shipy
 sec
 sbc enemy_y,x
 bcs @below
 cmp #$fd
 bcs @aligned
 lda #$fe
 ldy #6
 bne @vertical
@below:
 cmp #4
 bcc @aligned
 lda #1
 ldy #5
@vertical:
 sta enemy_vy,x
 lda #$80
 sta s2_vyfrac,x
 tya
 sta s2_pose,x
 jmp s2_move
@aligned:
 lda #7
 sta s2_pose,x
 lda #0
 sta s2_vyfrac,x
 sta enemy_vy,x
 lda shipx
 cmp enemy_x,x
 bcs @move
 lda #$fd
 sta enemy_vx,x
 lda #0
 sta s2_vxfrac,x
@move:
 jmp s2_move

s2_grow:
 lda enemy_phase,x
 beq @active
 dec enemy_phase,x
 rts
@active:
 lda s2_pose,x
 cmp #11
 beq s2_move
 lda s2_storm
 bne @clock
 lda fine
 bne @clock
 lda enemy_x,x
 sec
 sbc #8
 bcc s2_remove
 sta enemy_x,x
@clock:
 dec actor_timer,x
 bne @done
 inc s2_pose,x
 lda s2_pose,x
 cmp #11
 beq @aim
 lda #S2_GROW
 sta actor_timer,x
@done:
 rts
@aim:
 lda room
 cmp #7
 bne @usual_aim
 jmp eighth_aim
@usual_aim:
 jmp s2_aim

; Carry on the position addition distinguishes crossing an edge from a
; valid wrapped fixed-point fraction. X stays the caller's actor slot.
s2_move:
 lda s2_xfrac,x
 clc
 adc s2_vxfrac,x
 sta s2_xfrac,x
 lda enemy_x,x
 adc enemy_vx,x
 sta enemy_x,x
 lda enemy_vx,x
 bmi @left
 bcs s2_remove
 bcc @vertical
@left:
 bcc s2_remove
@vertical:
 lda s2_yfrac,x
 clc
 adc s2_vyfrac,x
 sta s2_yfrac,x
 lda enemy_y,x
 adc enemy_vy,x
 sta enemy_y,x
 cmp #25
 bcc s2_remove
 cmp #226
 bcs s2_remove
 rts
s2_remove:
 lda #0
 sta enemy_drop,x
 sta enemy_squad,x
 sta enemy,x
 rts

; The MSX initializes the counter at $6B21. At $9235 it decrements to
; zero; a successful shot leaves the byte at zero until the next DEC.
s2_shoot:
 dec actor_timer,x
 bne @done
 lda s2_shot_latch
 beq @try
 inc actor_timer,x
 rts
@try:
 stx ground_slot
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 lda #2
 jsr fire_typed
 ldx ground_slot
 bcc @done
 inc s2_shot_latch
@done:
 rts

; MSX p01:$6677, p03:$AD1E. Sample the target once when growth completes.
s2_aim:
 lda shipy
 cmp enemy_y,x
 bcs @positive_y
 lda enemy_y,x
 sec
 sbc shipy
 jmp @angle_y
@positive_y:
 sbc enemy_y,x
@angle_y:
 and #$f0
 sta s2_tag
 lda shipx
 cmp enemy_x,x
 bcs @positive_x
 lda enemy_x,x
 sec
 sbc shipx
 jmp @angle_x
@positive_x:
 sbc enemy_x,x
@angle_x:
 lsr a
 lsr a
 lsr a
 lsr a
 ora s2_tag
 tay
 lda aim_angle,y
 tay
 lda s2_speed_lo,y
 sta s2_vyfrac,x
 lda s2_speed_hi,y
 sta enemy_vy,x
 tya
 eor #63
 tay
 lda s2_speed_lo,y
 sta s2_vxfrac,x
 lda s2_speed_hi,y
 sta enemy_vx,x
 lda shipx
 cmp enemy_x,x
 bcs @y
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
@y:
 lda shipy
 cmp enemy_y,x
 bcs @done
 lda #0
 sec
 sbc s2_vyfrac,x
 sta s2_vyfrac,x
 lda #0
 sbc enemy_vy,x
 sta enemy_vy,x
@done:
 rts
