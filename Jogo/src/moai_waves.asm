; Stage 3 producers from Nemesis p03:$A348/$A4BA/$A5D7 and p02:$83D1.
s3_members=$7dc0
s3_wait=$7dc1
s3_kind=$7dc2
s3_height=$7dc3
s3_gate=$7dc4
s3_flock=$7dc5
s3_spacing=$7dc6
s3_emitted=$7dc7
s3_seen=$7dc8
s3_time=$7dc9
s3_period=$7dcb
s3_previous=$7dcc
s3_band_count=$7dcd
s3_i=$7dd1
s3_n=$7dd2
s3_count=$7dd3
s3_tmp=$7dd4
s3_dx=$7dd5
s3_dy=$7dd6
s3_probe_x=$7dd7
s3_probe_y=$7dd8
s3_life=$7e00
s3_body_x=$7e08
s3_body_y=$7e10
s3_lane=$7e18
s3_state=$7e20
s3_active=$7e28
s3_gun_clock=$7e30
s3_gun_state=$7e38

s3_reset:
 lda #0
 ldx #7
@fourth:
 sta s4_mode,x
 dex
 bpl @fourth
 ldx #24
@clear:
 sta s3_members,x
 dex
 bpl @clear
 ldx #7
@ships:
 sta s3_life,x
 dex
 bpl @ships
 rts

s3_tick:
 lda #0
 sta s2_shot_latch
 sta s3_emitted
 lda s2_storm
 beq @field
 jmp s3_rush
@field:
 lda fine
 bne @regular
 lda distance_hi
 cmp #>S3_RUSH_START
 bne @regular
 lda distance
 cmp #<S3_RUSH_START
 bne @regular
 lda s3_seen
 bne @regular
 inc s3_seen
 inc s2_storm
 lda n1_rush_time               ; p02:$83DA, both latched at the start
 sta s3_time
 lda n1_rush_time+1
 sta s3_time+1
 lda n1_rush_gap
 sta s3_period
 sta n1_reload
 rts
@regular:
 jsr field_open_groups
 jmp s3_sector

field_open_groups:
 lda fine
 ora distance_hi
 bne @emit
 lda s3_members
 bne @emit
 lda distance
 ldx room
 cpx #7
 bne @limit
 cmp #S8_OPEN_END
 bcs @emit
@limit:
 cmp #S3_LIMIT
 bcs @emit
 and #S3_GRID_MASK
 bne @emit
 jsr third_squad
 bcc @emit
 ; p03:$A5AF: fields 1, 2, 7 and 8 open with type 2 only ($22); 3, 4 and 5 mix 2 and $0A.
 lda room
 cmp #2
 bcc @levels
 cmp #6
 bcc @mixed
@levels:
 lda group_id
 and #1
 tay
 lda s7_open_y,y
 ldy #0
 beq @type
@mixed:
 lda group_id
 lsr a
 and #1
 tay
 lda group_id
 and #1
 beq @arc
 lda s3_basic_y,y
 ldy #0
 beq @type
@arc:
 lda s3_arc_y,y
 ldy #1
@type:
 sta s3_height
 lda s3_group_types,y
 sta s3_kind
 lda #S3_MEMBERS
 sta s3_members
 lda #1
 sta s3_wait
 sta s3_gate
 rts
@emit:
 jmp s3_member
s3_sector:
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
 lda s3_sector_mask,y
 beq @done
 lda s3_emitted
 beq @flock
 jsr s3_occupancy
 clc
 adc s3_members
 cmp #S3_MAX_GROUP+1
 bcs @done
@flock:
 lda s3_flock
 bne @member
 lda s3_spacing
 beq @prime
 dec s3_spacing
 bne @done
@prime:
 lda #S3_FLOCK_COUNT
 sta s3_flock
 inc s3_spacing
 rts
@member:
 dec s3_spacing
 bne @done
 lda #S3_FLOCK_GAP
 sta s3_spacing
 dec s3_flock
 bne @height
 lda #S3_FLOCK_REST
 sta s3_spacing
@height:
 ldy #0
 lda s3_flock
 cmp #S3_FLOCK_HALF
 bcc @place
 iny
@place:
 lda s3_flock_y,y
 sta s2_y
 lda #S3_FLOCK_X
 sta s2_x
 lda #9
 jsr third_alloc
 bcc @done
 lda #8
 sta s2_pose,x
 lda #S3_FLOCK_VX
 sta enemy_vx,x
 jmp s3_arm
@done:
 rts

s3_occupancy:
 ldx #11
 ldy #0
@slot:
 lda enemy,x
 beq @next
 iny
@next:
 dex
 bpl @slot
 tya
 rts

s3_member:
 lda s3_members
 beq @idle
 lda s3_gate
 beq @ready
 jsr s3_occupancy
 cmp #S3_SPACE
 bcs @idle
 dec s3_gate
@idle:
 rts
@ready:
 dec s3_wait
 bne @idle
 lda s3_height
 sta s2_y
 lda #S3_ENTRY_X
 sta s2_x
 lda s3_kind
 jsr third_alloc
 bcs @spawn
 lda #1
 sta s3_wait
 sta s3_gate
 rts
@spawn:
 inc s3_emitted
 lda spawn_squad
 sta enemy_squad,x
 lda #S3_MEMBER_GAP
 sta s3_wait
 lda s3_kind
 cmp #2
 bne @arc
 dec s3_members
 lda #$fc
 sta enemy_vx,x
 ; Every type 2 keeps the native upper-left X for p03:$A8B2 and draws 8 to the right.
 lda s2_x
 sta s5_native_x,x
 clc
 adc #8
 sta enemy_x,x
 jsr s3_random
 and #7
 clc
 adc s5_shoot_gap
 sta actor_timer,x
 rts
@arc:
 lda s3_members
 and #1
 bne @motion
 lda #S3_PAIR_GAP
 sta s3_wait
@motion:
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
 beq @y
 lda #$fc
@y:
 sta enemy_vy,x
 jmp s3_arm

s3_random:
 lda s2_random
 lsr a
 bcc @save
 eor #$b8
@save:
 sta s2_random
 rts
s3_arm:
 jsr s3_random
 and #7
 clc
 adc s5_shoot_gap
 sta actor_timer,x
 rts

s3_enemy_step:
 lda enemy,x
 cmp #11
 bne @enemy
 jmp s3_move
@enemy:
 jsr third_shoot
 lda ticks
 and #3
 bne @steer
 inc actor_anim,x
 lda actor_anim,x
 cmp #6
 bcc @index
 lda #0
 sta actor_anim,x
@index:
 ldy actor_anim,x
 lda enemy,x
 cmp #10
 bne @pose
 tya
 clc
 adc #6
 tay
@pose:
 lda s3_cycles,y
 sta s2_pose,x
@steer:
 lda enemy,x
 cmp #10
 beq @arc
 lda enemy_x,x
 cmp #S3_TRACK_X
 bcs s3_move
 lda shipy
 sec
 sbc enemy_y,x
 php
 clc
 adc #S3_TRACK_RANGE
 cmp #2*S3_TRACK_RANGE+1
 bcs @aim
 plp
 lda #0
 beq @track
@aim:
 plp
 lda #1
 bcs @track
 lda #$ff
@track:
 sta enemy_vy,x
 jmp s3_move
@arc:
 lda enemy_x,x
 cmp #S3_TURN_X
 bcs @accel
 lda #256-S3_ARC_VX
 sta enemy_vx,x
@accel:
 lda s2_accel,x
 beq @neg
 lda s2_vyfrac,x
 clc
 adc #$80
 sta s2_vyfrac,x
 lda enemy_vy,x
 adc #0
 sta enemy_vy,x
 cmp #4
 bne s3_move
 lda #0
 sta s2_accel,x
 beq s3_move
@neg:
 lda s2_vyfrac,x
 sec
 sbc #$80
 sta s2_vyfrac,x
 lda enemy_vy,x
 sbc #0
 sta enemy_vy,x
 cmp #$fc
 bne s3_move
 lda s2_vyfrac,x
 bne s3_move
 inc s2_accel,x
s3_move:
 lda enemy_x,x
 clc
 adc enemy_vx,x
 sta enemy_x,x
 lda enemy_vx,x
 bmi @left
 bcs @leave
 bcc @y
@left:
 bcc @leave
@y:
 lda s2_yfrac,x
 clc
 adc s2_vyfrac,x
 sta s2_yfrac,x
 lda enemy_y,x
 adc enemy_vy,x
 sta enemy_y,x
 cmp #25
 bcc @leave
 cmp #226
 bcs @leave
 rts
@leave:
 jmp third_release

s3_rush:
 lda s3_time
 ora s3_time+1
 beq @drain
 lda s3_time
 bne @low
 dec s3_time+1
@low:
 dec s3_time
 lda s3_time
 ora s3_time+1
 beq @drain
 dec s3_period
 bne @step
 lda n1_reload
 sta s3_period
 jsr s3_spawn_body
 jmp @step
@drain:
 ldx #S3_RUSH_SLOTS-1
@ships:
 lda s3_life,x
 bne @step
 dex
 bpl @ships
 ldx #11
@blasts:
 lda blast_age,x
 bne @step
 dex
 bpl @blasts
 lda #0
 sta s2_storm
 rts
@step:
 ldx #S3_RUSH_SLOTS-1
@each:
 lda s3_life,x
 beq @next
 stx s3_i
 jsr s3_body_step
 ldx s3_i
 lda s3_life,x
 beq @next
 jsr s3_cockpit
 ldx s3_i
@next:
 dex
 bpl @each
 rts

s3_spawn_body:
 ldx #0
@slot:
 lda s3_life,x
 beq @lane
 inx
 cpx #S3_RUSH_SLOTS
 bcc @slot
 rts
@lane:
 jsr s3_random
 and #3
 tay
 lda #4
 sta s3_n
@candidate:
 cpy s3_previous
 beq @another
 lda s3_band_count,y
 cmp #S3_RUSH_CAP
 bcc @install
@another:
 iny
 tya
 and #3
 tay
 dec s3_n
 bne @candidate
 rts
@install:
 lda s3_band_count,y
 clc
 adc #1
 sta s3_band_count,y
 sty s3_previous
 tya
 sta s3_lane,x
 lda s3_rush_y,y
 sta s3_body_y,x
 lda #S3_RUSH_X
 sta s3_body_x,x
 lda #S3_RUSH_HP
 sta s3_life,x
 lda #S3_RUSH_ACTIVE
 sta s3_active,x
 lda #S3_RUSH_FIRST_SHOT
 sta s3_gun_clock,x
 lda #0
 sta s3_gun_state,x
 sta s3_state,x
 rts

s3_body_step:
 lda s3_state,x
 beq @entrance
 cmp #1
 beq @attack
 lda s3_body_x,x
 bne @coast
 jmp s3_release
@coast:
 dec s3_body_x,x
 rts
@entrance:
 dec s3_body_x,x
 lda s3_body_x,x
 cmp #S3_RUSH_APPROACH
 bcc @arrived
 rts
@arrived:
 inc s3_state,x
 rts
@attack:
 dec s3_active,x
 bne @tracking
 inc s3_state,x
 lda #0
 sta s3_gun_state,x
 rts
@tracking:
 jsr s3_gun
 ldx s3_i
 lda s3_active,x
 and #7
 bne @horizontal
 ldy s3_lane,x
 lda shipy
 sec
 sbc s3_body_y,x
 php
 clc
 adc #8
 cmp #17
 bcs @vertical
 plp
 jmp @horizontal
@vertical:
 plp
 bcc @up
 lda s3_body_y,x
 clc
 adc #2
 cmp s3_rush_floor,y
 bcc @store_y
 lda s3_rush_floor,y
 bcs @store_y
@up:
 lda s3_body_y,x
 sec
 sbc #2
 cmp s3_rush_ceiling,y
 bcs @store_y
 lda s3_rush_ceiling,y
@store_y:
 sta s3_body_y,x
@horizontal:
 lda s3_active,x
 and #3
 cmp #1
 bne @done
 lda s3_body_x,x
 sec
 sbc n1_rush_range              ; p02:$858A
 bcs @compare
 eor #$ff
 clc
 adc #1
@compare:
 sta s3_tmp
 lda shipx
 sec
 sbc s3_tmp
 php
 clc
 adc #8
 cmp #17
 bcs @adjust
 plp
 rts
@adjust:
 plp
 bcc @left
 lda s3_body_x,x
 clc
 adc #2
 cmp #240
 bcc @store_x
 lda #240
 bcs @store_x
@left:
 lda s3_body_x,x
 sec
 sbc #2
 bcc s3_release
@store_x:
 sta s3_body_x,x
@done:
 rts
s3_release:
 ldy s3_lane,x
 lda s3_band_count,y
 sec
 sbc #1
 sta s3_band_count,y
 lda #0
 sta s3_life,x
 rts

s3_gun:
 dec s3_gun_clock,x
 bne @done
 lda s3_gun_state,x
 beq @warn
 cmp #1
 bne @reload
 inc s3_gun_state,x
 lda #S3_RUSH_WARN
 sta s3_gun_clock,x
 jmp s3_volley
@warn:
 jsr s3_occupancy
 ldx s3_i
 cmp #10
 bcs @reload
 inc s3_gun_state,x
 lda #S3_RUSH_WARN
 sta s3_gun_clock,x
 rts
@reload:
 lda #0
 sta s3_gun_state,x
 lda n1_rush_shot               ; p02:$868C
 sta s3_gun_clock,x
@done:
 rts

s3_volley:
 lda s3_body_y,x
 clc
 adc #16
 sta s2_y
 lda s3_body_x,x
 sec
 sbc #8
 bcc @done
 clc
 adc #8
 sta s2_x
 lda #S3_BULLETS
 sta s3_n
@shot:
 lda #11
 jsr third_alloc
 bcc @done
 lda #S3_SHOT_VX
 sta enemy_vx,x
 ldy s3_n
 lda s3_volley_vy-1,y
 sta enemy_vy,x
 lda #9
 sta s2_pose,x
 dec s3_n
 bne @shot
@done:
 rts

s3_draw_shape:
 lda oam_full
 bne @done
 lda s3_shapes_lo,y
 sta shape_ptr
 lda s3_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts

s3_draw_fleet:
 lda video_frame
 and #7
 sta s3_i
 lda #S3_RUSH_SLOTS
 sta s3_count
@each:
 ldx s3_i
 lda s3_life,x
 beq @next
 lda s3_body_x,x
 sta obj_x
 lda s3_body_y,x
 sta obj_y
 ldy #10
 lda s3_gun_state,x
 beq @draw
 iny
@draw:
 jsr s3_draw_shape
@next:
 inc s3_i
 lda s3_i
 and #7
 sta s3_i
 dec s3_count
 bne @each
 rts

; Both mobile-ship poses use a 32x32 silhouette in cartridge space.
s3_ink:
 lda s3_probe_x
 sec
 sbc s3_body_x,x
 bcc @clear
 cmp #32
 bcs @clear
 sta s3_dx
 lda s3_probe_y
 sec
 sbc s3_body_y,x
 bcc @clear
 cmp #32
 bcs @clear
 asl a
 asl a
 sta s3_dy
 lda s3_dx
 lsr a
 lsr a
 lsr a
 ora s3_dy
 tay
 lda s3_gun_state,x
 beq @closed
 lda s3_fleet_mask_1,y
 jmp @bit
@closed:
 lda s3_fleet_mask_0,y
@bit:
 ldy s3_dx
 pha
 tya
 and #7
 tay
 pla
 and s3_bits,y
 beq @clear
 sec
 rts
@clear:
 clc
 rts
s3_bits:
 db 1,2,4,8,16,32,64,128

s3_cockpit:
 lda shipy
 sta s3_probe_y
 lda shipx
 sta s3_probe_x
 jsr s3_ink
 bcc @done
 jmp harm
@done:
 rts

s3_fleet_hit:
 ldx slot
 lda shot_x,x
 sta s3_probe_x
 lda shot_y,x
 sta s3_probe_y
 ldx #S3_RUSH_SLOTS-1
@each:
 lda s3_life,x
 beq @next
 jsr s3_ink
 bcs @hit
@next:
 dex
 bpl @each
 clc
 rts
@hit:
 ldy slot
 lda shot_kind,y
 cmp #3
 beq @laser
 lda #4
 bne @damage
@laser:
 lda #1
@damage:
 sta s3_tmp
 lda s3_life,x
 sec
 sbc s3_tmp
 beq @kill
 bcc @kill
 sta s3_life,x
 inc fx_request+SND_04
 sec
 rts
@kill:
 lda s3_body_x,x
 clc
 adc #16
 bcc @x
 lda #254
@x:
 sta fx_x
 lda s3_body_y,x
 clc
 adc #16
 sta fx_y
 jsr s3_release
 lda #3
 jsr blast_spawn
 inc fx_request+SND_08
 jsr score_ten
 jsr score_ten
 jsr score_ten
 sec
 rts
