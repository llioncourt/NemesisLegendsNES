; Cartridge RAM shared only with the inactive stage-five installation pool.
s7_cursor=$65c0
s7_hatch_hp=$65c1
s7_hatch_clock=$65c2
s7_children_left=$65c3
s7_hatch_lo=$65c4
s7_hatch_hi=$65c5
s7_hatch_top=$65c6
s7_dented=$65c7
s7_left=$65c8
s7_left_hi=$65c9
s7_row=$65ca
s7_col_in=$65cb
s7_frag_index=$65cc
s7_piece=$65cd
s7_pieces_left=$65ce
s7_tmp=$65cf
s7_hatch_row=$65d0
s7_mount_bits=$65d1
s7_chase_hp=$6600
s7_life=$6610
s7_cycle_clock=$6620

s7_tick:
 jsr seventh_rank
 ldy s5_rank
 lda s7_bursts,y
 sta s5_burst_size
 jsr seventh_groups
 ; All quadrant flyers from the last enabled sector have crossed the screen
 ; before the cartridge starts the fortress field at column 128.
 lda flow_obj_page
 cmp #S7_OBJECTS+4
 beq @actors
 lda distance_hi
 bne @swap
 lda distance
 cmp #128
 bcc @actors
@swap:
 lda #S7_OBJECTS+4
 sta flow_obj_page
 ldx #31
@ink:
 lda scene_palette,x
 sta upload_palette,x
 dex
 bpl @ink
 lda #1
 sta palette_pending
@actors:
 jsr s7_script
 jmp s7_hatch_step

; The table contains all three independent native streams. Consume all
; records for a column even if a producer finds its own allocation pool full.
s7_script:
 ldx s7_cursor
 cpx #S7_EVENTS
 bcs @done
 lda distance_hi
 cmp s7_page,x
 bcc @done
 bne @potential
 lda distance
 cmp s7_col,x
 bcc @done
@potential:
 lda s7_col,x
 sec
 sbc cam
 sta s7_tmp
 lda s7_page,x
 sbc cam_hi
 bne @next
 lda s7_tmp
 cmp #32
 bcs @next
 asl a
 asl a
 asl a
 sta s2_x
 lda s7_y,x
 sta s2_y
 lda s7_kind,x
 beq @chaser
 cmp #1
 beq @mount
 jsr s7_hatch_install
 jmp @next
@mount:
 jsr s7_mount
 jmp @next
@chaser:
 lda s2_x
 cmp #128                    ; p03:$AF19 also applies on checkpoint re-entry
 bcc @next
 jsr s7_chaser
@next:
 inc s7_cursor
 jmp s7_script
@done:
 rts

s7_claim:
 jsr seventh_alloc
 bcc @done
 lda s2_x
 sta s5_native_x,x
 clc
 adc #8
 bcc @store
 lda #255
@store:
 sta enemy_x,x
 sec
@done:
 rts

s7_mount:
 ldy s7_cursor
 lda s7_flags,y
s7_mount_flags:
 sta s7_mount_bits
 lda #17
 jsr s7_claim
 bcc @done
 lda s7_mount_bits
 and #32
 beq @side
 lda #5
@side:
 sta s5_lane,x
 clc
 adc #51
 sta s2_pose,x
 lda s7_mount_bits
 and #64
 beq @drop
 lda s7_mount_bits
 asl a
 lda #1
 adc #0
@drop:
 sta enemy_drop,x
 jmp seventh_reload
@done:
 rts

; Native type 2 steers before integrating. Its Y and X comparisons use the
; upper-left origin, whereas the NES OAM compositor uses a centered anchor.
s7_turner:
 stx s5_slot
 lda s5_rank
 cmp #S7_SHOOT_RANK
 bcc @state
 jsr seventh_fighter_fire
@state:
 lda s5_native_x,x
 sta enemy_x,x
 ldy enemy_phase,x
 beq @first
 dey
 beq @return
 dey
 beq @second
 dey
 bne @move
 lda shipy
 sec
 sbc enemy_y,x
 clc
 adc #4
 cmp #9
 bcs @move
 inc enemy_phase,x
 lda #0
 sta enemy_vy,x
 jsr s7_align_y
 jmp @move
@first:
 lda #S7_TURN1
 bne @approach
@second:
 lda #S7_TURN2
@approach:
 ldy enemy_y,x
 cpy #S7_TURN_Y+40
 bcc @threshold
 sec
 sbc #2
@threshold:
 cmp enemy_x,x
 beq @move
 bcc @move
 inc enemy_phase,x
 lda #4
 sta enemy_vx,x
 cpy #S7_TURN_Y+40
 bcc @set_y
 lda #$fc
@set_y:
 sta enemy_vy,x
 jmp @move
@return:
 lda enemy_x,x
 cmp #S7_TURN_BACK
 bcc @move
 inc enemy_phase,x
 lda #$fc
 sta enemy_vx,x
 lda #0
 sta enemy_vy,x
 jsr s7_align_y
@move:
 lda enemy_x,x
 clc
 adc enemy_vx,x
 cmp #249
 bcc @x
 jmp third_release
@x:
 sta s5_native_x,x
 clc
 adc #8
 bcc @center
 lda #255
@center:
 sta enemy_x,x
 lda enemy_y,x
 clc
 adc enemy_vy,x
 sta enemy_y,x
 sec
 sbc #40
 cmp #176
 bcc @in_view
 jmp third_release
@in_view:
 rts
s7_align_y:
 lda enemy_y,x
 and #$f8
 sta enemy_y,x
 rts

s7_chaser:
 lda #19
 jsr s7_claim
 bcc @done
 ldy s7_cursor
 lda s7_flags,y
 sta enemy_drop,x
 lda #S7_CHASE_HP
 sta s7_chase_hp,x
 lda #S7_CHASE_LIFE
 sta s7_life,x
 lda #S7_CHASE_TIME
 sta actor_timer,x
 lda #1
 sta s7_cycle_clock,x
 lda #18
 sta s2_pose,x
@done:
 rts

s7_actor:
 stx s5_slot
 lda s5_native_x,x
 sta enemy_x,x
 lda enemy,x
 cmp #19
 beq @chaser
 cmp #20
 beq @child
 jsr s7_projectile
 jmp @finish
@child:
 jsr s7_child
 jmp @finish
@chaser:
 jsr s7_pursuit
@finish:
 ldx s5_slot
 lda enemy,x
 beq @done
 jsr seventh_move
 ldx s5_slot
 lda enemy_x,x
 sta s5_native_x,x
 clc
 adc #8
 bcc @centre
 lda #255
@centre:
 sta enemy_x,x
@done:
 rts

s7_pursuit:
 lda enemy_phase,x
 cmp #2
 bcs @done
 dec s7_life,x
 beq @depart
 dec s7_cycle_clock,x
 bne @motion
 lda s2_random
 lsr a
 bcc @random
 eor #$b8
@random:
 sta s2_random
 and #1
 tay
 lda s7_waits,y
 sta s7_cycle_clock,x
 inc actor_anim,x
 ldy actor_anim,x
 cpy #6
 bcc @pattern
 ldy #0
 tya
 sta actor_anim,x
@pattern:
 lda s7_cycle,y
 sta s2_pose,x
@motion:
 dec actor_timer,x
 bne @done
 lda #S7_CHASE_TIME
 sta actor_timer,x
 lda enemy_phase,x
 eor #1
 sta enemy_phase,x
 beq @stop
 jmp s7_aim
@depart:
 lda #2
 sta enemy_phase,x
 lda #S7_STILL
 sta s2_pose,x
 jsr s7_stop
 dec enemy_vx,x
 rts
@stop:
 jmp s7_stop
@done:
 rts
s7_stop:
 lda #0
 sta enemy_vx,x
 sta enemy_vy,x
 sta s2_vxfrac,x
 sta s2_vyfrac,x
 rts

; The signed 8.8 components derive from the ROM's coarse aim table, the
; rank byte at $B000 and the $6853 sine lookup. Fractions persist at rest.
s7_aim:
 lda shipy
 sec
 sbc enemy_y,x
 bcs @dy
 eor #255
 adc #1
@dy:
 and #$f0
 sta s7_tmp
 lda shipx
 sec
 sbc #8
 cmp enemy_x,x
 bcs @dx
 eor #255
 sec
 adc enemy_x,x
 jmp @index
@dx:
 sbc enemy_x,x
@index:
 lsr a
 lsr a
 lsr a
 lsr a
 ora s7_tmp
 tay
 lda aim_angle,y
 sta s7_tmp
 lda s5_rank
 sec
 sbc #6
 tay
 lda s7_speed_ptr_l,y
 sta arena_src
 lda s7_speed_ptr_h,y
 sta arena_src+1
 lda s7_high_ptr_l,y
 sta arena_art
 lda s7_high_ptr_h,y
 sta arena_art+1
 ldy s7_tmp
 lda (arena_src),y
 sta s2_vyfrac,x
 lda (arena_art),y
 sta enemy_vy,x
 lda shipy
 cmp enemy_y,x
 bcs @horizontal
 lda #0
 sec
 sbc s2_vyfrac,x
 sta s2_vyfrac,x
 lda #0
 sbc enemy_vy,x
 sta enemy_vy,x
@horizontal:
 lda #63
 sec
 sbc s7_tmp
 tay
 lda (arena_src),y
 sta s2_vxfrac,x
 lda (arena_art),y
 sta enemy_vx,x
 lda shipx
 sec
 sbc #8
 cmp enemy_x,x
 bcs @done
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
@done:
 rts

s7_hatch_install:
 lda s7_flags,x
 and #31
 sta s7_hatch_row
 lda s7_col,x
 sta s7_hatch_lo
 lda s7_page,x
 sta s7_hatch_hi
 lda s2_y
 sec
 sbc #8
 sta s7_hatch_top
 lda #0
 sta s7_dented
 lda #S7_HATCH_HP
 sta s7_hatch_hp
 lda #S7_CHILDREN
 sta s7_children_left
 lda #S7_FIRST_WAIT
 ldy s2_x
 cpy #248
 beq @clock
 lda #S7_RESUME_WAIT
@clock:
 sta s7_hatch_clock
 rts

; Signed left screen coordinate. Work in 16 bits so the last 31 pixels
; can scroll through the left edge without reappearing on the right.
s7_project_hatch:
 lda s7_hatch_lo
 sec
 sbc cam
 sta s7_left
 lda s7_hatch_hi
 sbc cam_hi
 sta s7_left_hi
 ldx #3
@scale:
 asl s7_left
 rol s7_left_hi
 dex
 bne @scale
 lda s7_left
 sec
 sbc fine
 sta s7_left
 lda s7_left_hi
 sbc #0
 sta s7_left_hi
 rts

s7_hatch_step:
 lda s7_hatch_hp
 beq @done
 jsr s7_project_hatch
 lda s7_left_hi
 beq @produce
 bpl @done
 lda s7_left
 cmp #225
 bcs @done
 lda #0
 sta s7_hatch_hp
 rts
@produce:
 lda s7_children_left
 beq @done
 dec s7_hatch_clock
 bne @done
 lda #S7_CHILD_GAP
 sta s7_hatch_clock
 dec s7_children_left
 lda s7_left
 sta s2_x
 lda s7_hatch_top
 sta s2_y
 lda #20
 jsr s7_claim
 bcc @done
 lda #$fc
 sta enemy_vy,x
 lda s7_children
 sta s2_pose,x
@done:
 rts

s7_child:
 lda ticks
 and #3
 bne @path
 inc actor_anim,x
 lda actor_anim,x
 and #7
 tay
 lda s7_children,y
 sta s2_pose,x
@path:
 lda enemy_phase,x
 bne @done
 dec enemy_x,x
 lda shipy
 cmp enemy_y,x
 bcc @done
 inc enemy_phase,x
 lda #0
 sta enemy_vy,x
 lda #$fc
 sta enemy_vx,x
 ; E066 tracks completed stages. A hatchling turning on this field can fire.
 lda enemy_x,x
 clc
 adc #8
 sta fire_x
 lda enemy_y,x
 sta fire_y
 jsr fire_aimed
 ldx s5_slot
@done:
 rts

s7_projectile:
 lda enemy_y,x
 sec
 sbc #8
 ldy enemy_vy,x
 bmi @row
 clc
 adc #16
@row:
 sta target_y
 lda enemy_x,x
 jsr seventh_bolt_probe
 bcs @impact
 lda enemy_x,x
 clc
 adc #8
 bcs @done
 jsr seventh_bolt_probe
 bcc @done
@impact:
 lda enemy_x,x
 clc
 adc #8
 sta fx_x
 lda enemy_y,x
 sta fx_y
 lda #0
 sta enemy,x
 jsr blast_spawn
@done:
 rts

s7_draw:
 lda oam_full
 bne @done
 jsr seventh_pose
 lda s7_shapes_lo,y
 sta shape_ptr
 lda s7_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts

s7_draw_hatch:
 lda oam_full
 bne @done
 jsr s7_project_hatch
 ldy s7_dented
 lda s7_shapes_lo+S7_HATCH,y
 sta shape_ptr
 lda s7_shapes_hi+S7_HATCH,y
 sta shape_ptr+1
 ldy #0
 lda (shape_ptr),y
 sta s7_pieces_left
 iny
@piece:
 sty s7_piece
 iny
 iny
 iny
 lda (shape_ptr),y
 clc
 adc #16
 clc
 adc s7_left
 sta s7_tmp
 lda s7_left_hi
 adc #0
 bne @skip
 ldx oam_pos
 ldy s7_piece
 lda (shape_ptr),y
 clc
 adc #15
 clc
 adc s7_hatch_top
 sta $0200,x
 iny
 lda (shape_ptr),y
 sta $0201,x
 iny
 lda (shape_ptr),y
 sta $0202,x
 lda s7_tmp
 sta $0203,x
 txa
 clc
 adc #4
 sta oam_pos
 bne @skip
 inc oam_full
 rts
@skip:
 lda s7_piece
 clc
 adc #4
 tay
 dec s7_pieces_left
 bne @piece
@done:
 rts

; Compose the active hatch's original character-collision matrix over the
; static map. Terrain holes broken by weapons live in the existing two NT ring.
s7_wall:
 stx s7_row
 lda s7_hatch_hp
 beq @under
 lda world
 sec
 sbc s7_hatch_lo
 sta s7_col_in
 lda world_hi
 sbc s7_hatch_hi
 bne @under
 ldy s7_col_in
 cpy #4
 bcs @under
 txa
 sec
 sbc s7_hatch_row
 cmp #4
 bcs @under
 ldx s7_dented
 beq @frame
 clc
 adc #4
@frame:
 tax
 lda s7_hatch_wall,x
 and bit_masks,y
 beq @empty
 lda #0
 sta rock_bit
 sec
 rts
@under:
 ldx s7_row
 lda mo_original
 beq @empty
 jmp rock_solid
@empty:
 clc
 rts

s7_break_mask:
 cpx #8
 bcs @middle
 lda s7_frag_0,y
 rts
@middle:
 cpx #16
 bcs @last
 lda s7_frag_1,y
 rts
@last:
 lda s7_frag_2,y
 rts

s7_hatch_hit:
 ldx slot
 lda shot_y,x
 sec
 sbc s7_hatch_top
 clc
 adc #2
 cmp #34
 bcs @miss
 jsr s7_project_hatch
 lda s7_left_hi
 bmi @x_test
 lda s7_left
 cmp #232
 bcs @miss
@x_test:
 ldx slot
 lda shot_x,x
 sec
 sbc s7_left
 sta s7_tmp
 lda #0
 sbc s7_left_hi
 bne @miss
 lda s7_tmp
 cmp #32
 bcs @miss
 lda #1
 sta s7_dented
 ldy #S7_SHOT_POWER
 lda shot_kind,x
 cmp #3
 bne @hit
 ldy #S7_LASER_POWER
@hit:
 sty s7_tmp
 lda s7_hatch_hp
 sec
 sbc s7_tmp
 bcc @dead
 beq @dead
 sta s7_hatch_hp
 inc fx_request+SND_04
 sec
 rts
@dead:
 lda #0
 sta s7_hatch_hp
 lda s7_left
 clc
 adc #16
 sta fx_x
 lda s7_hatch_top
 clc
 adc #16
 sta fx_y
 lda #3
 jsr blast_spawn
 inc fx_request+SND_08
 ldy #10
@points:
 jsr score_ten
 dey
 bne @points
 ldx slot
 sec
 rts
@miss:
 ldx slot
 clc
 rts

s7_cannon_shot:
 lda ticks
 and #2
 lsr a
 tay
 lda gun_shot_y,y
 sta s2_y
 lda gun_shot_x
 sta s2_x
 lda #21
 jsr s7_claim
 bcc @done
 lda #S7_CANNON_BOLT
 sta s2_pose,x
 lda gun_rng
 lsr a
 bcc @seed
 eor #$b8
@seed:
 sta gun_rng
 and #15
 sta s7_tmp
 lda ticks
 asl a
 asl a
 asl a
 and #16
 ora s7_tmp
 tay
 lda gun_vel_lo,y
 sta s2_vyfrac,x
 lda gun_vel_hi,y
 sta enemy_vy,x
 lda #$f9
 sta enemy_vx,x
@done:
 rts
