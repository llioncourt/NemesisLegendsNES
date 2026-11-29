; Nemesis 2, outbound planet seven. Bank 38 owns the MSX encounter schedule.
p7_cursor=$6730
p7_lock_dead=$6731
p7_state=$6732
p7_order=$6733
p7_gap=$6734
p7_left=$6735
p7_hold=$6736
p7_index=$6737
p7_px=$6738
p7_py=$6739
p7_kind=$673a
p7_save=$673b
p7_boss_y=$673c
p7_boss_hp=$673d
p7_boss_timer=$673e
p7_shot_timer=$673f
p7_beam=$6740
p7_beam_hold=$6741
p7_dirty=$6742
p7_boss_frame=$6743
p7_row=$6744
p7_col=$6745
p7_old_top=$6746
p7_next_top=$6747
p7_last_frame=$6748
p7_cell=$6749
p7_step_left=$674a
p7_step_dir=$674b
p7_lx=$674c
p7_ly=$674d
p7_pose_index=$674e
p7_burst=$674f
p7_ret=$6068
p7_ptr=$8a
p7_dispatch:
 lda p7_methods_lo,y
 sta p4_target
 lda p7_methods_hi,y
 sta p4_target+1
 jmp (p4_target)
p7_methods_lo:
 db <p7_tick,<p7_reset,<p7_hit,<p7_column,<p7_flush,<p7_actor,<p7_draw,<p7_mask,<p7_edge,<p7_end,<p7_gun,<p7_wall
p7_methods_hi:
 db >p7_tick,>p7_reset,>p7_hit,>p7_column,>p7_flush,>p7_actor,>p7_draw,>p7_mask,>p7_edge,>p7_end,>p7_gun,>p7_wall
p7_call:
 pha
 lda p7_calls_lo,y
 sta p4_target
 lda p7_calls_hi,y
 sta p4_target+1
 lda p7_banks,y
 tay
 pla
 jmp p7_far
p7_calls_lo:
 db <cr_reset,<cr_edge,<n2_edge,<n2_opening,<n2_generator,<n2_alloc,<n2_actor,<n2_draw,<n2_copy_mask,<n2_move,<p2_vector,<cr_column,<cr_flush,<cr_gun,<cr_point,<cr_write,<release_fighter,<p4_publish_rows,<award_enemy,<field_wall
p7_calls_hi:
 db >cr_reset,>cr_edge,>n2_edge,>n2_opening,>n2_generator,>n2_alloc,>n2_actor,>n2_draw,>n2_copy_mask,>n2_move,>p2_vector,>cr_column,>cr_flush,>cr_gun,>cr_point,>cr_write,>release_fighter,>p4_publish_rows,>award_enemy,>field_wall
p7_banks:
 db P6_BANK,P6_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,P6_BANK,P6_BANK,P6_BANK,P6_BANK,P6_BANK,COMBAT_BANK,2,COMBAT_BANK,38
p7_reset:
 ldy #0
 jsr p7_call
 lda #16
 sta p4_obj_index
 lda #0
 sta p4_phase
 sta p7_state
 sta p7_lock_dead
 sta p7_cursor
 sta p7_order
 sta p7_gap
 rts
p7_column:
 ldy #11
 jmp p7_call
p7_flush:
 lda p7_state
 cmp #2
 bcs @done
 ldy #12
 jmp p7_call
@done:
 rts
p7_gun:
 ldy #13
 jmp p7_call
p7_drop_slot:
 ldy #16
 jmp p7_call
p7_allocate:
 ldy #5
 jmp p7_call
p7_edge:
 ; Native mounts and authored events use independent source cursors.
 ldy #1
 jsr p7_call
 lda distance_hi
 bne @events
 lda distance
 cmp #P7_OPEN_END
 bcs @events
 ldy #2
 jsr p7_call
@events:
 ldy p7_cursor
 cpy #P7_EVENTS
 bcs @gate
 lda distance
 sec
 sbc p7_ev_x,y
 sta p7_save
 lda distance_hi
 sbc p7_ev_hi,y
 bcc @gate
 ora p7_save
 bne @skip
 jsr p7_spawn_authored
@skip:
 inc p7_cursor
 jmp @events
@gate:
 lda distance_hi
 cmp #>P7_STOP
 bne @done
 lda distance
 cmp #<P7_STOP
 bne @done
 lda p7_lock_dead
 bne @done
 lda #7
 sta boss
@done:
 rts

p7_spawn_authored:
 lda p7_ev_y,y
 clc
 adc #40
 sta s2_y
 lda #248
 sta s2_x
 lda p7_ev_type,y
 cmp #47
 bne @charger
 lda p7_ev_side,y
 beq @allocate
 lda #8
 ldx p7_ev_side,y
 cpx #1
 beq @sx
 lda #136
 bne @sx
@charger:
 cmp #48
 bne @allocate
 lda p7_ev_side,y
 bne @allocate
 lda #16
@sx:
 sta s2_x
@allocate:
 ldy p7_cursor
 lda p7_ev_type,y
 jsr p7_allocate
 bcs @init
 ; An authored background object has its own MSX pool. Ambient ships can
 ; occupy all unified NES slots, so reclaim one before admitting the object.
 ldx #11
@victim:
 lda enemy,x
 cmp #54
 bcs @reclaim
 cmp #47
 bcc @reclaim
 dex
 bpl @victim
 ldy p7_cursor
 lda p7_ev_type,y
 cmp #51
 bne @full
 ldx #11
@reclaim:
 jsr p7_drop_slot
 ldy p7_cursor
 lda p7_ev_type,y
 jsr p7_allocate
 bcs @init
@full:
 rts
@init:
 ldy p7_cursor
 lda p7_ev_side,y
 sta enemy_origin,x
 lda p7_ev_drop,y
 sta enemy_drop,x
 lda p7_ev_x,y
 sta n2_dir,x
 lda p7_ev_hi,y
 sta n2_frame,x
 lda #1
 sta n2_clock,x
 sta n2_timer,x
 lda enemy,x
 sec
 sbc #47
 tay
 lda p7_initial_poses,y
 sta s2_pose,x
 lda p7_hitpoints,y
 sta n2_timer,x
 cpy #1
 bne @check_block
 lda #40
 sta n2_clock,x
 lda enemy_origin,x
 beq @done
 lda #P7_ART_CHARGE_L
 sta s2_pose,x
 rts
@check_block:
 cpy #2
 bne @site
 lda #8
 ldy enemy_y,x
 cpy #144
 bcc @dir
 lda #248
@dir:
 sta enemy_vy,x
 rts
@site:
 cpy #3
 bcc @done
 cpy #6
 bcs @done
 lda p7_center_dy-3,y
 clc
 adc enemy_y,x
 sta enemy_y,x
 sta n2_home,x
 lda #1
 sta enemy_vy,x
 cpy #5
 bne @done
 lda #48
 sta n2_clock,x
 lda enemy_origin,x
 beq @done
 lda #P7_ART_HATCH_C
 sta s2_pose,x
@done:
 rts
p7_initial_poses:
 db P7_ART_SEEK,P7_ART_CHARGE_R,P7_ART_BLOCK,P7_ART_PORT_A,P7_ART_LOCK,P7_ART_HATCH,P7_ART_CACHE
p7_hitpoints:
 db 1,3,255,40,48,8,1
p7_center_dy:
 db 12,8,4

p7_tick:
 lda p7_state
 beq @field
 jmp p7_battle_tick
@field:
 lda n2_grace
 beq @start
 dec n2_grace
 rts
@start:
 inc n2_age
 ldy #3
 jsr p7_call
 lda distance_hi
 asl a
 asl a
 asl a
 sta p7_save
 lda distance
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 ora p7_save
 tay
 lda p7_sectors,y
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 jsr p7_generator
 pla
 and #15
 ldy n2_rank
 cpy #10
 bcc @lock
 jsr p7_generator
@lock:
 lda boss
 beq @done
 lda #2
 ldy #4
 jmp p7_call
@done:
 rts
p7_generator:
 cmp #4
 beq @column
 ldy #4
 jmp p7_call
@column:
 lda p7_gap
 beq @batch
 dec p7_gap
 rts
@batch:
 lda s2_random
 lsr a
 bcc @seed
 eor #$b8
@seed:
 sta s2_random
 and #31
 clc
 adc #64
 sta p7_gap
 inc p7_order
 lda #6
 sta p7_left
 lda #56
 sta s2_y
@ship:
 lda p7_order
 and #7
 beq @left
 lda #248
 bne @x
@left:
 lda #8
@x:
 sta s2_x
 lda #31
 jsr p7_allocate
 bcc @done
 lda p7_order
 and #3
 bne @ordinary
 lda #1
 sta enemy_drop,x
@ordinary:
 lda #P7_ART_ORBIT_B4
 sta s2_pose,x
 ldy #10
 jsr p7_call
 lda s2_y
 clc
 adc #24
 sta s2_y
 dec p7_left
 bne @ship
@done:
 rts

p7_actor:
 stx n2_slot
 lda enemy,x
 cmp #31
 bne @authored
 inc actor_anim,x
 lda actor_anim,x
 lsr a
 lsr a
 cmp #6
 bcc @orbit
 lda #0
 sta actor_anim,x
@orbit:
 tay
 lda p7_orbit_pose,y
 sta s2_pose,x
 jmp p7_move
@authored:
 cmp #47
 bcs @go
 ldy #6
 jmp p7_call
@go:
 cmp #48
 bcc @step
 cmp #53
 bcs @step
 jsr p7_touch
 ldx n2_slot
@step:
 lda enemy,x
 inc actor_anim,x
 sec
 sbc #47
 asl a
 tay
 lda p7_steps,y
 sta p7_ptr
 lda p7_steps+1,y
 sta p7_ptr+1
 jmp (p7_ptr)
p7_steps:
 dw p7_seek_step,p7_charge_step,p7_block_step,p7_emitter_step,p7_lock_step,p7_hatch_step,p7_cache_step,p7_round_step,p7_child_step
p7_move:
 ldy #9
 jmp p7_call
p7_seek_step:
 dec n2_clock,x
 bne p7_move
 lda s2_random
 eor actor_anim,x
 and #3
 clc
 adc #8
 sta n2_clock,x
 lda enemy_phase,x
 eor #1
 sta enemy_phase,x
 lda #0
 sta enemy_vx,x
 sta enemy_vy,x
 sta s2_vxfrac,x
 sta s2_vyfrac,x
 lda enemy_phase,x
 beq @vertical
 lda #$80
 sta s2_vxfrac,x
 lda shipx
 cmp enemy_x,x
 lda #1
 bcs @x
 lda #$fe
@x:
 sta enemy_vx,x
 jmp p7_move
@vertical:
 lda #$80
 sta s2_vyfrac,x
 lda shipy
 cmp enemy_y,x
 lda #1
 bcs @y
 lda #$fe
@y:
 sta enemy_vy,x
 jmp p7_move
p7_charge_step:
 lda enemy_phase,x
 bne @flight
 dec n2_clock,x
 bne @done
 inc enemy_phase,x
 lda #8
 sta n2_clock,x
 lda #3
 ldy enemy_origin,x
 beq @direction
 lda #253
@direction:
 sta enemy_vx,x
@flight:
 dec n2_clock,x
 bne @move
 lda #$60
 sta n2_clock,x
 jsr p7_fire
 ldx n2_slot
@move:
 jmp p7_move
@done:
 rts

; Anchor the objects to their cartridge column, including fractional scroll.
p7_anchor:
 lda n2_dir,x
 sec
 sbc cam
 sta p7_save
 lda n2_frame,x
 sbc cam_hi
 bmi @gone
 lda p7_save
 cmp #32
 bcs @right
 asl a
 asl a
 asl a
 ldy enemy,x
 cpy #53
 beq @narrow
 clc
 adc #8
 bcs @right
@narrow:
 clc
 adc #8
 bcs @right
 sec
 sbc fine
 sta enemy_x,x
 sec
 rts
@right:
 lda #252
 sta enemy_x,x
 sec
 rts
@gone:
 jsr p7_drop_slot
 clc
 rts
p7_block_step:
 jsr p7_anchor
 bcc @done
 lda enemy_x,x
 cmp #224
 bcs @done
 dec n2_clock,x
 bne @done
 lda #16
 ldy enemy_origin,x
 beq @gap
 lda #8
@gap:
 sta n2_clock,x
 lda enemy_vy,x
 clc
 adc enemy_y,x
 sta p7_py
 lda enemy_vy,x
 bmi @above
 lda p7_py
 clc
 adc #7
 jmp @probe
@above:
 lda p7_py
 sec
 sbc #8
@probe:
 sta target_y
 lda enemy_x,x
 ; field_wall pages in the collision bank. Return through resident code.
 ldy #19
 jsr p7_call
 ldx n2_slot
 bcs @turn
 lda p7_py
 cmp #40
 bcc @turn
 cmp #201
 bcs @turn
 sta enemy_y,x
 rts
@turn:
 lda #0
 sec
 sbc enemy_vy,x
 sta enemy_vy,x
@done:
 rts
p7_emitter_step:
 jsr p7_anchor
 bcc @done
 lda actor_anim,x
 and #3
 bne @between
 jsr p7_bob
 jmp @shoot
@between:
 cmp #2
 bne @shoot
 lda #P7_ART_PORT_B
 sta s2_pose,x
@shoot:
 lda enemy_x,x
 cmp #56
 bcc @done
 dec n2_clock,x
 bne @done
 lda #4
 sta n2_clock,x
 inc n2_local,x
 lda n2_local,x
 and #15
 bne @fire
 lda #52
 sta n2_clock,x
@fire:
 lda enemy_x,x
 sec
 sbc #20
 bcc @done
 sta s2_x
 lda enemy_y,x
 sta s2_y
 lda #54
 jsr p7_allocate
 bcc @done
 lda #P7_ART_PORT_SHOT
 sta s2_pose,x
 lda #252
 sta enemy_vx,x
@done:
 rts
p7_bob:
 lda enemy_vy,x
 bmi @up
 lda #P7_ART_PORT_C
 sta s2_pose,x
 lda enemy_y,x
 clc
 adc #8
 sta enemy_y,x
 cmp #140
 bcc @done
 lda #255
 sta enemy_vy,x
 rts
@up:
 lda #P7_ART_PORT_A
 sta s2_pose,x
 lda enemy_y,x
 sec
 sbc #8
 sta enemy_y,x
 cmp n2_home,x
 bne @done
 lda #1
 sta enemy_vy,x
@done:
 rts
p7_lock_step:
 jsr p7_anchor
 bcc @done
 lda enemy_y,x
 clc
 adc enemy_vy,x
 sta enemy_y,x
 cmp #96
 beq @turn
 cmp #144
 bne @shoot
@turn:
 lda #0
 sec
 sbc enemy_vy,x
 sta enemy_vy,x
@shoot:
 dec n2_clock,x
 bne @done
 lda #18
 ldy n2_rank
 cpy #6
 bcc @gap
 lda #12
@gap:
 sta n2_clock,x
 lda enemy_x,x
 sec
 sbc #24
 bcc @done
 sta fire_x
 lda enemy_y,x
 sec
 sbc #16
 sta fire_y
 jmp fire_aimed
@done:
 rts
p7_fire:
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 jmp fire_aimed
p7_hatch_step:
 jsr p7_anchor
 bcc @done
 dec n2_clock,x
 bne @done
 lda #6
 sta n2_clock,x
 lda n2_local,x
 bne @spit
 lda #6
 sta n2_local,x
 rts
@spit:
 dec n2_local,x
 bne @create
 lda #96
 sta n2_clock,x
@create:
 lda enemy_x,x
 sta s2_x
 lda enemy_origin,x
 beq @floor
 lda #24
 bne @mouth
@floor:
 lda #232
@mouth:
 clc
 adc enemy_y,x
 sta s2_y
 lda enemy_origin,x
 pha
 lda #55
 jsr p7_allocate
 pla
 bcc @done
 sta enemy_origin,x
 lda #P7_ART_HATCH_SHIP0
 sta s2_pose,x
 lda #253
 sta enemy_vx,x
 lda #2
 ldy enemy_origin,x
 bne @vy
 lda #254
@vy:
 sta enemy_vy,x
 lda #16
 sta n2_clock,x
@done:
 rts
p7_child_step:
 lda ticks
 and #3
 clc
 adc #P7_ART_HATCH_SHIP0
 sta s2_pose,x
 dec n2_clock,x
 bne @move
 lda #90
 sta n2_clock,x
 ldy #10
 jsr p7_call
 jsr p7_fire
 ldx n2_slot
@move:
p7_round_step:
 jmp p7_move
p7_cache_step:
 jsr p7_anchor
 bcc @done
 lda shipx
 sec
 sbc enemy_x,x
 clc
 adc #10
 cmp #21
 bcs @done
 lda shipy
 sec
 sbc enemy_y,x
 clc
 adc #10
 cmp #21
 bcs @done
 lda enemy_phase,x
 bne @collect
 inc enemy_phase,x
 lda #P7_ART_REWARD
 sta s2_pose,x
 rts
@collect:
 lda #0
 sta enemy,x
 inc power_meter
 lda power_meter
 cmp #7
 bcc @score
 lda #1
 sta power_meter
@score:
 ldy #5
@points:
 jsr score_ten
 dey
 bne @points
 inc fx_request+SND_0D
@done:
 rts

p7_draw:
 lda enemy,x
 cmp #31
 beq @ours
 cmp #47
 bcs @auth
 ldy #7
 jmp p7_call
@auth:
 cmp #53
 bne @blink
 lda enemy_phase,x
 beq @done
 bne @ours
@blink:
 cmp #48
 bne @ours
 lda enemy_phase,x
 bne @ours
 lda n2_clock,x
 and #2
 beq @done
@ours:
 lda oam_full
 bne @done
 ldy s2_pose,x
 lda p7_shape_lo,y
 sta shape_ptr
 lda p7_shape_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
p7_mask:
 lda enemy,x
 cmp #31
 beq @normal
 cmp #47
 bcs @custom
 ldy #8
 jmp p7_call
@custom:
 ; Multi-hit targets and pickups are resolved by p7_hit using the full image.
 cmp #48
 bcc @normal
 cmp #54
 bcs @normal
 lda #0
 ldy #31
@empty:
 sta n2_mask_copy,y
 dey
 bpl @empty
 jmp @return
@normal:
 ldy s2_pose,x
 lda p7_masks_lo,y
 sta p7_ptr
 lda p7_masks_hi,y
 sta p7_ptr+1
 ldy #31
@copy:
 lda (p7_ptr),y
 sta n2_mask_copy,y
 dey
 bpl @copy
@return:
 lda #<n2_mask_copy
 sta ink_ptr
 lda #>n2_mask_copy
 sta ink_ptr+1
 rts

; Test one point against a full pose, including 32x40 installations.
p7_touch:
 lda grace
 ora death
 bne @done
 lda shipx
 sta p7_px
 lda shipy
 sta p7_py
 jsr p7_actor_pixel
 bcc @done
 jsr harm
@done:
 rts
p7_actor_pixel:
 ldy s2_pose,x
 sty p7_pose_index
 lda p7_width,y
 lsr a
 sta p7_lx
 lda p7_px
 sec
 sbc enemy_x,x
 bcs @dx
 eor #255
 clc
 adc #1
 cmp p7_lx
 beq @left
 bcc @left
 clc
 rts
@left:
 sta p7_save
 lda p7_lx
 sec
 sbc p7_save
 jmp @xp
@dx:
 cmp p7_lx
 bcs @miss
 adc p7_lx
@xp:
 sta p7_lx
 lda p7_height,y
 lsr a
 sta p7_ly
 lda p7_py
 sec
 sbc enemy_y,x
 bcs @dy
 eor #255
 clc
 adc #1
 cmp p7_ly
 beq @top
 bcs @miss
@top:
 sta p7_save
 lda p7_ly
 sec
 sbc p7_save
 jmp @yp
@dy:
 cmp p7_ly
 bcs @miss
 adc p7_ly
@yp:
 sta p7_ly
 lda p7_masks_lo,y
 sta p7_ptr
 lda p7_masks_hi,y
 sta p7_ptr+1
 lda p7_lx
 lsr a
 lsr a
 lsr a
 beq @bit
 tay
@stride:
 ldx p7_pose_index
 lda p7_ly
 clc
 adc p7_height,x
 sta p7_ly
 dey
 bne @stride
@bit:
 lda p7_lx
 and #7
 tax
 ldy p7_ly
 lda (p7_ptr),y
 and bit_masks,x
 beq @miss
 sec
 rts
@miss:
 clc
 rts

p7_hit:
 ldx slot
 lda shot_x,x
 sta p7_px
 lda shot_y,x
 sta p7_py
 lda p7_state
 cmp #2
 bcc @field
 jmp p7_battle_hit
@field:
 ldx #11
@actor:
 lda enemy,x
 cmp #48
 bcc @next
 cmp #54
 bcs @next
 stx p7_index
 cmp #53
 bne @sample
 lda enemy_phase,x
 bne @next
 ; The MSX concealed item has a hit area while its drawing is disabled.
 lda p7_px
 sec
 sbc enemy_x,x
 clc
 adc #8
 cmp #16
 bcs @next
 lda p7_py
 sec
 sbc enemy_y,x
 clc
 adc #8
 cmp #16
 bcs @next
 inc enemy_phase,x
 lda #P7_ART_REWARD
 sta s2_pose,x
 sec
 rts
@sample:
 jsr p7_actor_pixel
 ldx p7_index
 bcc @next
 lda enemy,x
 cmp #49
 beq @armor
 dec n2_timer,x
 bne @armor
 cmp #51
 bne @kill
 inc p7_lock_dead
 lda #0
 sta boss
@kill:
 lda enemy,x
 ldy #1
 cmp #50
 bcc @points
 ldy #10
 cmp #51
 bne @points
 ldy #50
@points:
 sty p7_save
 ldy #18
 jsr p7_call
 ldy p7_save
@award:
 jsr score_ten
 dey
 bne @award
 sec
 rts
@armor:
 inc fx_request+SND_04
 sec
 rts
@next:
 dex
 bmi @terrain
 jmp @actor
@terrain:
 lda p7_py
 sec
 sbc #32
 bcc @miss
 lsr a
 lsr a
 lsr a
 cmp #22
 bcs @miss
 sta cr_row
 lda p7_px
 clc
 adc fine
 ror a
 lsr a
 lsr a
 clc
 adc cam
 and #63
 sta cr_col
 ldy #14
 jsr p7_call
 ldy cr_col
 lda (cr_tileptr),y
 cmp #P7_MATERIALS
 bcs @miss
 tay
 lda cr_row
 and #3
 tax
 lda p7_material_row_lo,x
 sta p7_ptr
 lda p7_material_row_hi,x
 sta p7_ptr+1
 lda (p7_ptr),y
 cmp #255
 beq @miss
 ldx #0
 cmp #128
 bcc @damage
 ldx #3
@damage:
 stx cr_mode
 and #127
 ldy #15
 jsr p7_call
 inc fx_request+SND_08
 sec
 rts
@miss:
 clc
 rts

p7_end:
 lda #7
 sta boss
 lda #1
 sta p7_state
 rts
p7_battle_tick:
 cmp #1
 bne @active
 ; Await mobile enemies at the end of the authored starfield.
 ldx #11
@wait:
 lda enemy,x
 beq @next
 cmp #7
 beq @clear
 cmp #49
 bcc @still
@clear:
 jsr p7_drop_slot
@next:
 dex
 bpl @wait
 jmp p7_boss_begin
@still:
 rts
@active:
 cmp #4
 bne @live
 jmp p7_destruction
@live:
 ; Publish pending strips before advancing the source movement timer.
 jsr p7_publish
 lda p7_state
 cmp #2
 bne @fight
 dec p7_boss_timer
 bne @done
 lda #8
 sta p7_boss_timer
 dec p7_boss_y
 lda p7_boss_y
 cmp #3
 bne @redraw
 inc p7_state
 lda #1
 sta p7_boss_timer
 sta p7_shot_timer
@redraw:
 inc p7_dirty
 rts
@fight:
 jsr p7_laser_step
 dec p7_boss_timer
 bne @done
 lda p7_step_left
 bne @walk
 ; The flight controller chooses a direction in signed world Y, then
 ; advances an eight-pixel step on the movement clock.
 lda #2
 sta p7_step_left
 lda p7_boss_y
 bmi @down
 cmp #12
 bcs @up
 asl a
 asl a
 asl a
 clc
 adc #64
 cmp shipy
 bcc @down
@up:
 lda #255
 bne @direction
@down:
 lda #1
@direction:
 sta p7_step_dir
@walk:
 lda p7_boss_y
 clc
 adc p7_step_dir
 sta p7_boss_y
 inc p7_dirty
 lda #8
 dec p7_step_left
 bne @delay
 lda #16
@delay:
 sta p7_boss_timer
@done:
 rts

p7_boss_begin:
 lda #2
 sta p7_state
 lda #3
 sta p4_phase
 lda #6
 sta p7_boss_frame
 lda #0
 sta p7_beam
 sta p7_beam_hold
 sta p7_step_left
 sta fine
 sta p4_scanrow
 sta p4_needed
 sta p7_last_frame
 lda #255
 sta p7_old_top
 lda p7_descriptor+3
 lsr a
 lsr a
 lsr a
 sta p7_boss_y
 lda #55
 sta p7_boss_hp
 lda #1
 sta p7_boss_timer
 sta p7_dirty
 lda cam
 clc
 adc field_bias
 and #63
 sta p4_arena_base
 ldx #2
@chr:
 lda p7_boss_pages,x
 sta p4_pattern_regs,x
 dex
 bpl @chr
 ldx #11
@palette:
 lda p7_boss_palette,x
 sta scene_palette,x
 sta upload_palette,x
 dex
 bpl @palette
 ldx #31
@other:
 lda scene_palette,x
 sta upload_palette,x
 dex
 cpx #11
 bne @other
 lda #1
 sta palette_pending
 ldx #0
 lda #0
@empty:
 sta p4_goal,x
 sta p4_goal+256,x
 sta p4_goal+448,x
 sta p4_screen,x
 sta p4_screen+256,x
 sta p4_screen+448,x
 inx
 bne @empty
 ldx #21
@rows:
 lda #32
 sta p4_leftrow,x
 lda #0
 sta p4_rightrow,x
 dex
 bpl @rows
 ldx #31
@star:
 ldy p7_star_row,x
 cpy #22
 bcs @next
 lda p7_goal_lo,y
 sta p7_ptr
 lda p7_goal_hi,y
 sta p7_ptr+1
 lda p7_star_tile,x
 pha
 txa
 tay
 pla
 sta (p7_ptr),y
 lda p7_ptr
 clc
 adc #<(p4_screen-p4_goal)
 sta p7_ptr
 lda p7_ptr+1
 adc #>(p4_screen-p4_goal)
 sta p7_ptr+1
 lda p7_star_tile,x
 sta (p7_ptr),y
@next:
 dex
 bpl @star
 rts

p7_laser_step:
 dec p7_shot_timer
 bne @extend
 lda #40
 sta p7_shot_timer
 lda #1
 sta p7_beam
 inc fx_request+SND_08
 inc p7_dirty
 rts
@extend:
 lda p7_beam
 beq @done
 cmp #15
 bcs @hold
 inc p7_beam
 inc p7_dirty
 lda #16
 sta p7_beam_hold
 rts
@hold:
 dec p7_beam_hold
 bne @done
 lda #0
 sta p7_beam
 inc p7_dirty
@done:
 rts
p7_publish:
 lda arena_dirty
 bne @done
 lda p7_dirty
 beq @emit
 lda #0
 sta p7_dirty
 jsr p7_compose
@emit:
 ldy #17
 jmp p7_call
@done:
 rts

; The body is 16 characters wide. Only its shield's six name entries change
; with damage. Each affected row is compared and sent through the bounded NMI
; list shared with the native factory bosses. The HUD never enters that list.
p7_compose:
 lda #0
 sta p7_row
 sta p7_hold
 lda p7_boss_y
 cmp p7_old_top
 bne @rows
 lda p7_boss_frame
 cmp p7_last_frame
 bne @rows
 lda p7_state
 cmp #3
 bne @rows
 inc p7_hold
@rows:
 lda p7_row
 sec
 sbc p7_boss_y
 sta p7_next_top
 ldx p7_hold
 beq @full
 sec
 sbc #6
 cmp #4
 bcc @paint
 jmp @next
@full:
 cmp #16
 bcc @paint
 lda p7_row
 sec
 sbc p7_old_top
 cmp #16
 bcc @paint
 jmp @next
@paint:
 ldx p7_row
 lda p7_goal_lo,x
 sta p7_ptr
 lda p7_goal_hi,x
 sta p7_ptr+1
 lda #32
 sta p4_rightrow,x
 lda #0
 sta p4_leftrow,x
 ldy #31
@clear:
 sta (p7_ptr),y
 dey
 bpl @clear
 lda p7_state
 cmp #4
 bne @visible
 lda p7_burst
 cmp #32
 bcc @empty_row
@visible:
 lda p7_next_top
 cmp #16
 bcc @body_row
@empty_row:
 jmp @sky
@body_row:
 asl a
 asl a
 asl a
 asl a
 tax
 ldy #15
@hull:
 lda p7_hull,x
 sta (p7_ptr),y
 inx
 iny
 cpy #31
 bne @hull
 lda p7_next_top
 sec
 sbc #7
 cmp #2
 bcs @beam
 sta p7_save
 lda p7_boss_frame
 asl a
 clc
 adc p7_boss_frame
 asl a
 ldy p7_save
 beq @offset
 clc
 adc #3
@offset:
 tax
 ldy #18
@patch:
 lda p7_barriers,x
 sta (p7_ptr),y
 inx
 iny
 cpy #21
 bne @patch
 lda p7_state
 cmp #4
 bne @beam
 ldx #0
 lda p7_save
 beq @broken
 ldx #3
@broken:
 lda p7_broken_core,x
 sta (p7_ptr),y
 inx
 iny
 cpy #24
 bne @broken
@beam:
 lda p7_next_top
 sec
 sbc #6
 cmp #4
 bcs @sky
 tax
 lda #15
 sec
 sbc p7_beam
 tay
 cpy #15
 bcs @sky
 tya
 clc
 adc p7_ray_offsets,x
 tax
@beam_cell:
 lda p7_beam_tiles,x
 sta (p7_ptr),y
 inx
 iny
 cpy #15
 bcc @beam_cell
@sky:
 ldx p7_row
 ldy p7_sky_offsets,x
@star:
 lda p7_sky_lanes,y
 cmp #255
 beq @next
 tax
 iny
 lda p7_sky_lanes,y
 sta p7_cell
 iny
 sty p7_save
 txa
 tay
 lda (p7_ptr),y
 bne @continuation
 lda p7_cell
 sta (p7_ptr),y
@continuation:
 ldy p7_save
 jmp @star
@next:
 inc p7_row
 lda p7_row
 cmp #22
 bcs @complete
 jmp @rows
@complete:
 lda p7_boss_frame
 sta p7_last_frame
 lda p7_boss_y
 sta p7_old_top
 rts

; Shared ship probes supply A=X and target_y. Query the visible shadow plane
; so partially published rows never acquire their collision a frame early.
p7_wall:
 lda p7_px
 ldy target_y
 sty p7_py
p7_boss_pixel:
 lda p7_py
 sec
 sbc #32
 cmp #176
 bcc @inside
 clc
 rts
@inside:
 lsr a
 lsr a
 lsr a
 tay
 lda p7_screen_lo,y
 sta p7_ptr
 lda p7_screen_hi,y
 sta p7_ptr+1
 lda p7_px
 lsr a
 lsr a
 lsr a
 tay
 lda (p7_ptr),y
 beq @miss
 ldy #0
 sty p7_ptr+1
 asl a
 rol p7_ptr+1
 asl a
 rol p7_ptr+1
 asl a
 rol p7_ptr+1
 clc
 adc #<p7_hull_bits
 sta p7_ptr
 lda p7_ptr+1
 adc #>p7_hull_bits
 sta p7_ptr+1
 lda p7_py
 and #7
 tay
 lda (p7_ptr),y
 sta p7_save
 lda p7_px
 and #7
 tay
 lda p7_msb,y
 and p7_save
 beq @miss
 ; The terminal stars are background decoration and never solid.
 lda p7_px
 lsr a
 lsr a
 lsr a
 tay
 lda p7_star_row,y
 cmp #22
 bcs @hit
 sta p7_save
 lda p7_py
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 cmp p7_save
 bne @hit
 ; An opaque hull tile can cover a star. Compare the actual visible glyph.
 ; Reload the row pointer using the star's row, then use its column.
 ldx p7_save
 lda p7_screen_lo,x
 sta p7_ptr
 lda p7_screen_hi,x
 sta p7_ptr+1
 lda (p7_ptr),y
 cmp p7_star_tile,y
 beq @miss
@hit:
 sec
 rts
@miss:
 clc
 rts
p7_ray_offsets:
 db 0,15,30,45
p7_msb:
 db 128,64,32,16,8,4,2,1
p7_battle_hit:
 lda p7_state
 cmp #4
 bcs @miss
 cmp #3
 bne @surface
 lda p7_px
 sec
 sbc #144
 cmp #16
 bcs @surface
 lda p7_boss_y
 asl a
 asl a
 asl a
 clc
 adc #88
 sta p7_save
 lda p7_py
 sec
 sbc p7_save
 cmp #16
 bcs @surface
 dec p7_boss_hp
 bmi @destroy
 lda p7_boss_hp
 lsr a
 lsr a
 lsr a
 cmp p7_boss_frame
 beq @armor
 sta p7_boss_frame
 inc p7_dirty
 jmp @armor
@surface:
 jsr p7_boss_pixel
 bcc @miss
@armor:
 inc fx_request+SND_04
 sec
 rts
@destroy:
 lda #4
 sta p7_state
 lda #0
 sta p7_beam
 sta p7_boss_frame
 lda #1
 sta p7_dirty
 lda #90
 sta p7_burst
 lda #180
 sta fx_x
 lda p7_py
 sta fx_y
 lda #2
 jsr blast_spawn
 sec
 rts
@miss:
 clc
 rts
p7_destruction:
 jsr p7_publish
 dec p7_burst
 beq @signal
 lda p7_burst
 cmp #31
 bne @sparks
 inc p7_dirty
@sparks:
 and #7
 bne @done
 lda p7_burst
 lsr a
 and #7
 tay
 lda p7_blast_x,y
 sta fx_x
 lda p7_boss_y
 asl a
 asl a
 asl a
 clc
 adc p7_blast_y,y
 sta fx_y
 lda #1
 jsr blast_spawn
@done:
 rts
@signal:
 lda #1
 sta advance
 rts
p7_blast_x:
 db 150,186,208,175,144,204,165,222
p7_blast_y:
 db 76,102,68,90,118,80,58,110
