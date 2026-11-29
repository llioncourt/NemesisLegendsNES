; Stage 4. Columns are in the MSX incoming coordinate system. Only this room
; owns the following work area. The two boss planes never overlap the menu snapshot.
p4_pending=$62f0
p4_family=$7139
p4_obj_index=$62f1
p4_phase=$62e0
p4_time=$62e1
p4_rock_gap=$62e3
p4_rock_order=$62e4
p4_id=$62e5
p4_left=$62e6
p4_top=$62e7
p4_dx=$62e8
p4_arg=$62ea
p4_counter=$62eb
p4_walk=$62ec
p4_part=$62ed
p4_maskbit=$62ee
p4_drone_counter=$62de
p4_tail_x=$6720
p4_tail_y=$6750
p4_tail_pose=$6780
p4_timer=$6120
p4_state=$6140
p4_health=$6160
p4_dirty=$6180
p4_leftshots=$61a0
p4_target=$8e
p4_cells=$8a

 include "factory_lights.asm"
 include "factory_beam.asm"
p4_dispatch:
 sta p4_arg
 lda room
 cmp #P6_ROOM
 bcc @earlier
 jmp cr_bridge
@earlier:
 cmp #P5_ROOM
 bne @factory
 lda p5_method_lo,y
 sta p4_target
 lda p5_method_hi,y
 sta p4_target+1
 lda p5_method_bank,y
 tay
 lda p4_arg
 jmp p4_out
@factory:
 lda p4_api_lo,y
 sta p4_target
 lda p4_api_hi,y
 sta p4_target+1
 lda p4_arg
 jmp (p4_target)
p4_api_lo:
 db <p4_tick,<p4_reset,<p4_hit,<p4_column,<p4_flush,<p4_actor,<p4_draw,<p4_mask
p4_api_hi:
 db >p4_tick,>p4_reset,>p4_hit,>p4_column,>p4_flush,>p4_actor,>p4_draw,>p4_mask

p5_method_lo:
 db <p5_tick,<p5_reset,<p5_hit,<p5_column,<p5_flush,<p5_actor,<p5_draw,<p5_mask,<p5_stop
p5_method_hi:
 db >p5_tick,>p5_reset,>p5_hit,>p5_column,>p5_flush,>p5_actor,>p5_draw,>p5_mask,>p5_stop
p5_method_bank:
 db SEVENTH_BANK,SEVENTH_BANK,SEVENTH_BANK,SIXTH_BANK,SIXTH_BANK,SEVENTH_BANK,SEVENTH_BANK,SEVENTH_BANK,SEVENTH_BANK

; The shared formation/motion routines retain their original bank-relative tables.
p4_call:
 pha
 lda p4_call_lo,y
 sta p4_target
 lda p4_call_hi,y
 sta p4_target+1
 lda p4_call_bank,y
 tay
 pla
 jmp p4_out
p4_call_lo:
 db <n2_alloc,<n2_actor,<n2_generator,<p3_opening,<p2_rng,<n2_move,<planet_release,<test_wall,<p4_bdispatch,<prepare_column
p4_call_hi:
 db >n2_alloc,>n2_actor,>n2_generator,>p3_opening,>p2_rng,>n2_move,>planet_release,>test_wall,>p4_bdispatch,>prepare_column
p4_call_bank:
 db PLANET_BANK,PLANET_BANK,PLANET_BANK,P3_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,1,2,1

p4_reset:
 lda #P4_RANK
 ldy flow_state
 cpy #2
 bne @reset_rank
 ldy n2_rank
 cpy #16
 bcs @reset_rank
 cpy #P4_RANK
 bcc @reset_rank
 tya
@reset_rank:
 pha
 lda #0
 ldx #0
@clear:
 sta $6500,x
 sta $6600,x
 sta $6700,x
 sta $6100,x
 sta $6200,x
 inx
 bne @clear
 pla
 sta n2_rank
 ldx player
 lda p7_ret,x
 beq @objects
 lda home_rank,x
 sta n2_rank
 lda home_fraction,x
 sta n2_rankfrac
@objects:
 jsr p4_field_objects
 lda #N2_GATE_WAIT
 sta n2_grace
 ldx #P4_COUNT-1
@features:
 lda #48
 sta p4_timer,x
 lda p4_width,x
 clc
 adc #2
 sta p4_health,x
 dex
 bpl @features
 rts

p4_field_objects:
 lda distance_hi
 bne @late
 lda distance
 cmp #120
 bcc @early
@late:
 lda #4
 sta p4_obj_index
@early:
 rts

p4_tick:
 jsr p4_field_objects
 lda p4_pending
 beq @running
 ldy #0
 jmp p4_bgate
@running:
 lda p4_phase
 cmp #3
 bcc @field
 ldy #1
 jmp p4_bgate
@field:
 inc n2_age
 lda n2_age
 and #15
 bne @structures
 jsr p4_light_tick
@structures:
 jsr p4_structures
 jsr p4_beam_tick
 lda p4_phase
 cmp #1
 bne @field_wave
 lda p4_time
 bne @decrement
 dec p4_time+1
@decrement:
 dec p4_time
 lda p4_time
 ora p4_time+1
 bne @field_wave
 inc p4_phase
 lda #0
 sta boss
@field_wave:
 lda n2_grace
 beq @open
 dec n2_grace
 rts
@open:
 ldy #3
 jsr p4_call
 lda distance_hi
 cmp #2
 bcs @done
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 tay
 lda p4_sectors,y
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 jsr p4_generator
 pla
 ldx n2_rank
 cpx #10
 bcc @done
 and #15
 jmp p4_generator
@done:
 rts
p4_generator:
 cmp #9
 beq @rocks
 ldy #2
 jmp p4_call
@rocks:
 dec p4_rock_gap
 bmi @emit
 rts
@emit:
 inc p4_rock_order
 lda p4_rock_order
 and #7
 tay
 lda p4_rock_clock,y
 cmp #24
 bcc @wait
 sec
 sbc n2_rank
@wait:
 sta p4_rock_gap
 ldy #4
 jsr p4_call
 and #127
 clc
 adc #56
 sta s2_y
 lda #248
 sta s2_x
 lda #38
 ldy #0
 jsr p4_call
 bcc @done
 ldy #4
 jsr p4_call
 and #7
 tay
 lda n2_rank
 asl a
 clc
 adc p4_rock_speed,y
 ; The MSX speed table is multiplied by the unit-direction amplitude.
 asl a
 sta n2_clock,x
 lda #0
 rol a
 sta enemy_vx,x
 lda #0
 sec
 sbc n2_clock,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
 ldy #4
 jsr p4_call
 and #3
 bne @straight
 ldy #4
 jsr p4_call
 and #63
 clc
 adc shipy
 sec
 sbc #32
 cmp enemy_y,x
 lda #$80
 sta s2_vyfrac,x
 lda #0
 bcs @dy
 lda #255
@dy:
 sta enemy_vy,x
@straight:
 lda #0
 sta n2_local,x
@done:
 rts

p4_actor:
 stx n2_slot
 lda enemy,x
 cmp #38
 bcs @native
 ldy #1
 jmp p4_call
@native:
 inc actor_anim,x
 cmp #39
 beq @child
 cmp #40
 beq @drone
 ldy #5
 jsr p4_call
 bcc @done
 lda enemy_y,x
 sta target_y
 lda enemy_x,x
 ldy #7
 jsr p4_call
 ldx n2_slot
 bcc @done
 ldy #6
 jmp p4_call
@child:
 lda enemy_phase,x
 bne @chase
 dec n2_clock,x
 bne @move
 inc enemy_phase,x
 lda #$80
 sta s2_vxfrac,x
 lda #2
 ldy enemy_x,x
 cpy shipx
 bcc @right
 lda #$fd
@right:
 sta enemy_vx,x
@chase:
 lda actor_anim,x
 and #3
 bne @move
 lda shipy
 cmp enemy_y,x
 lda #0
 rol a
 asl a
 sec
 sbc #1
 sta enemy_vy,x
@move:
 ldy #5
 jmp p4_call
@drone:
 jmp p4_drone_tick
@done:
 rts

p4_drone_tick:
 lda n2_link,x
 cmp #255
 bne @moving
 inc n2_clock,x
 lda n2_clock,x
 cmp #8
 bcc @done
 inc p4_drone_counter
 lda p4_drone_counter
 and #3
 beq @random
 ldy #0
 lda shipy
 sec
 sbc enemy_y,x
 bcc @threshold
 ldy #5
@threshold:
 cmp p4_drone_threshold,y
 bcc @found
 cpy #4
 beq @found
 cpy #9
 beq @found
 iny
 jmp @threshold
@found:
 tya
 jmp @route
@random:
 ldy #4
 jsr p4_call
 and #7
@route:
 asl a
 asl a
 asl a
 sta n2_link,x
 txa
 asl a
 asl a
 tay
 lda #255
 sta p4_tail_y+1,y
 sta p4_tail_y+2,y
 sta p4_tail_y+3,y
 lda enemy_y,x
 sta p4_tail_y,y
 lda enemy_x,x
 sec
 sbc #16
 sta enemy_x,x
 sta p4_tail_x,y
 sty p4_walk
 ldy n2_link,x
 jsr p4_drone_pattern
 ldy p4_walk
 sta p4_tail_pose,y
 inc n2_local,x
 rts
@done:
 rts
@moving:
 lda actor_anim,x
 and #1
 bne @done
 txa
 asl a
 asl a
 sta p4_walk
 ora #3
 tay
 ldx #3
@shift:
 lda p4_tail_x-1,y
 sta p4_tail_x,y
 lda p4_tail_y-1,y
 sta p4_tail_y,y
 lda p4_tail_pose-1,y
 sta p4_tail_pose,y
 dey
 dex
 bne @shift
 ldy p4_walk
 ldx n2_slot
 lda p4_tail_y,y
 cmp #255
 beq @hidden
 lda p4_tail_x,y
 sec
 sbc #16
 bcc @hidden
 sta p4_tail_x,y
 ldy n2_local,x
 tya
 clc
 adc n2_link,x
 cmp #82
 bcs @hidden
 tay
 jsr p4_drone_pattern
 sta p4_part
 ldy p4_walk
 lda p4_tail_pose,y
 tay
 lda p4_drone_top,y
 ldy p4_walk
 clc
 adc p4_tail_y,y
 ldy p4_part
 sec
 sbc p4_drone_bottom,y
 cmp #32
 bcc @hidden
 cmp #208
 bcs @hidden
 ldy p4_walk
 sta p4_tail_y,y
 lda p4_part
 sta p4_tail_pose,y
 inc n2_local,x
 jmp @anchor
@hidden:
 ldy p4_walk
 lda #255
 sta p4_tail_y,y
@anchor:
 lda p4_walk
 ora #3
 tay
@oldest:
 lda p4_tail_y,y
 cmp #255
 bne @set
 cpy p4_walk
 beq @release
 dey
 jmp @oldest
@set:
 sta enemy_y,x
 lda p4_tail_x,y
 sta enemy_x,x
 rts
@release:
 ldy #6
 jmp p4_call

p4_drone_pattern:
 lda p4_drone_route,y
 sec
 sbc #$d0
 lsr a
 lsr a
 rts

p4_pose:
 lda enemy,x
 cmp #34
 bne @tracker
 lda actor_anim,x
 lsr a
 and #7
 tay
 lda ticks
 and #4
 beq @normal
 lda p4_flash_poses,y
 tay
 rts
@normal:
 lda p4_open_poses,y
 tay
 rts
@tracker:
 cmp #26
 bne @seek
 lda s2_pose,x
 sec
 sbc #15
 cmp #3
 bcc @track_frame
 lda #0
@track_frame:
 tay
 lda p4_track_poses,y
 tay
 rts
@seek:
 cmp #28
 bne @orbit
 lda actor_anim,x
 lsr a
 lsr a
 cmp #7
 bcc @seek_frame
 sbc #7
@seek_frame:
 tay
 lda p4_seek_poses,y
 tay
 rts
@orbit:
 cmp #31
 bne @child
 ldy n2_local,x
 lda p4_orbit_poses,y
 tay
 rts
@child:
 cmp #39
 bne @drone
 lda actor_anim,x
 lsr a
 lsr a
@mod3:
 cmp #3
 bcc @child_frame
 sbc #3
 bcs @mod3
@child_frame:
 tay
 lda p4_child_poses,y
 tay
 rts
@drone:
 cmp #40
 bne @rock
 lda n2_local,x
 bne @moving
 lda n2_clock,x
 clc
 adc #1
 lsr a
 jmp @drone_frame
@moving:
 txa
 asl a
 asl a
 ora #3
 tay
@oldest:
 lda p4_tail_y,y
 cmp #255
 bne @part
 dey
 jmp @oldest
@part:
 lda p4_tail_pose,y
@drone_frame:
 tay
 lda p4_drone_poses,y
 tay
 rts
@rock:
 lda actor_anim,x
 lsr a
 lsr a
 lsr a
@rock_mod:
 cmp #3
 bcc @rock_frame
 sbc #3
 bcs @rock_mod
@rock_frame:
 tay
 lda actor_anim,x
 and #1
 beq @rock_color
 lda p4_flare_poses,y
 tay
 rts
@rock_color:
 lda p4_rock_poses,y
 tay
 rts
p4_draw:
 lda oam_full
 bne @done
 lda enemy,x
 cmp #40
 bne @single
 lda actor_anim,x
 clc
 adc #2
 and #15
 tay
 lda p4_drone_palette,y
 sta p4_maskbit
 lda n2_local,x
 bne @travel
 jsr p4_pose
 jmp p4_draw_link
@travel:
 txa
 asl a
 asl a
 sta p4_walk
 ora #3
 sta p4_counter
@link:
 ldy p4_counter
 lda p4_tail_y,y
 cmp #255
 beq @next
 sta obj_y
 lda p4_tail_x,y
 sta obj_x
 lda p4_tail_pose,y
 tay
 lda p4_drone_poses,y
 tay
 jsr p4_draw_link
 lda oam_full
 bne @done
@next:
 lda p4_counter
 cmp p4_walk
 beq @done
 dec p4_counter
 jmp @link
@single:
 jsr p4_pose
 jsr p4_shape_ptr
 jmp draw_shape_ptr
@done:
 rts
p4_draw_link:
 jsr p4_shape_ptr
 lda oam_pos
 pha
 jsr draw_shape_ptr
 pla
 tax
@color:
 cpx oam_pos
 beq @done
 lda $0202,x
 and #$fc
 ora p4_maskbit
 sta $0202,x
 inx
 inx
 inx
 inx
 jmp @color
@done:
 rts
p4_shape_ptr:
 lda p4_shapes_lo,y
 sta shape_ptr
 lda p4_shapes_hi,y
 sta shape_ptr+1
 rts
p4_mask:
 jsr p4_pose
 lda p4_masks_lo,y
 sta ink_ptr
 lda p4_masks_hi,y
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

; Translate a native structure frame to the column graphics and solidity.
p4_lookup:
 lda p4_state,x
 clc
 adc p4_forms,x
 tay
 lda p4_frame_lo,y
 sta p4_cells
 lda p4_frame_hi,y
 sta p4_cells+1
 lda p4_height,x
 clc
 adc #1
 ldy p4_dx
 beq @zero
 sta p4_walk
 lda #0
@offset:
 clc
 adc p4_walk
 dey
 bne @offset
@zero:
 ldy p4_dx
 bne @ready
 lda #0
@ready:
 tay
 rts
p4_column:
 jsr p4_column_lights
 ldx #P4_COUNT-1
@object:
 lda world
 sec
 sbc p4_xlo,x
 sta p4_dx
 lda world_hi
 sbc p4_xhi,x
 bne @next
 lda p4_dx
 cmp p4_width,x
 bcs @next
 jsr p4_lookup
 lda p4_row,x
 sta p4_top
 lda p4_height,x
 sta p4_counter
@tile:
 lda (p4_cells),y
 sty p4_part
 ldy p4_top
 sta column,y
 ldy p4_part
 iny
 inc p4_top
 dec p4_counter
 bne @tile
 lda (p4_cells),y
 sta p4_maskbit
 lda p4_row,x
 sta p4_top
 lda p4_height,x
 sta p4_counter
@bits:
 lda p4_top
 and #7
 tay
 lda bit_masks,y
 sta p4_part
 lda p4_top
 lsr a
 lsr a
 lsr a
 tay
 lsr p4_maskbit
 bcc @air
 lda p4_part
 ora column+22,y
 jmp @write
@air:
 lda p4_part
 eor #255
 and column+22,y
@write:
 sta column+22,y
 inc p4_top
 dec p4_counter
 bne @bits
@next:
 dex
 bmi @near_object_597
 jmp @object
@near_object_597:
 jsr p4_beam_column
 lda world
 and #63
 tax
 lda column+22
 sta p3_visible_mask,x
 lda column+23
 sta p3_visible_mask+64,x
 lda column+24
 sta p3_visible_mask+128,x
 rts

p4_project:
 lda p4_xlo,x
 sec
 sbc cam
 sta p4_dx
 lda p4_xhi,x
 sbc cam_hi
 bne @off
 lda p4_dx
 cmp #32
 bcs @off
 asl a
 asl a
 asl a
 sec
 sbc fine
 bcc @off
 sta p4_left
 lda p4_row,x
 asl a
 asl a
 asl a
 clc
 adc #32
 sta p4_top
 sec
 rts
@off:
 clc
 rts
p4_structures:
 ldx #P4_COUNT-1
@loop:
 stx p4_id
 lda p4_health,x
 bne @near_next_644
 jmp @next
@near_next_644:
 jsr p4_project
 bcs @near_next_646
 jmp @next
@near_next_646:
 dec p4_timer,x
 beq @near_next_648
 jmp @next
@near_next_648:
 lda p4_kind,x
 cmp #14
 bne @tower
 lda p4_state,x
 cmp #2
 bcs @child
 inc p4_state,x
 jsr p4_mark
 lda #3
 sta p4_timer,x
 lda #5
 sta p4_leftshots,x
 bne @next
@child:
 jsr p4_spawn_child
 ldx p4_id
 dec p4_leftshots,x
 bne @again
 lda #5
 sta p4_leftshots,x
 lda #64
 bne @delay
@again:
 lda #8
@delay:
 sta p4_timer,x
 bne @next
@tower:
 ldy p4_leftshots,x
 bne @sequence
 lda shipx
 sec
 sbc p4_left
 clc
 adc #32
 cmp #64
 bcc @sequence
 lda #1
 sta p4_timer,x
 bne @next
@sequence:
 lda p4_tower_forms,y
 sta p4_state,x
 lda p4_tower_delays,y
 sta p4_timer,x
 jsr p4_mark
 cpy #12
 bne @advance
 lda p4_beam_max,x
 beq @advance
 lda #1
 sta p4_raylength,x
 sta p4_raydirty,x
 lda #10
 sta p4_raylight,x
 inc fx_request+SND_0B
@advance:
 iny
 cpy #17
 bcc @remember
 ldy #0
@remember:
 tya
 sta p4_leftshots,x
@next:
 ldx p4_id
 dex
 bmi @done
 jmp @loop
@done:
 rts
p4_mark:
 lda p4_width,x
 sta p4_dirty,x
 rts
p4_spawn_child:
 lda p4_left
 sec
 sbc #4
 sta s2_x
 lda p4_top
 sec
 sbc #12
 sta s2_y
 lda #39
 ldy #0
 jsr p4_call
 bcc @done
 ldy p4_id
 lda p4_leftshots,y
 asl a
 asl a
 clc
 adc #8
 sta n2_clock,x
 lda #$fd
 sta enemy_vy,x
@done:
 rts
p4_hit:
 lda p4_phase
 cmp #3
 bcc @field
 ldy #3
 jmp p4_bgate
@field:
 ldx #P4_COUNT-1
@search:
 stx p4_id
 lda p4_health,x
 beq @next
 lda p4_state,x
 beq @next
 jsr p4_project
 bcc @next
 lda p4_width,x
 asl a
 asl a
 asl a
 sta p4_part
 ldy slot
 lda shot_x,y
 sec
 sbc p4_left
 cmp p4_part
 bcs @next
 lda p4_height,x
 asl a
 asl a
 asl a
 sta p4_part
 lda shot_y,y
 sec
 sbc p4_top
 cmp p4_part
 bcs @next
 dec p4_health,x
 bne @impact
 lda p4_kind,x
 cmp #14
 lda #3
 bcc @destroyed
 ldy p4_kind,x
 cpy #16
 bne @destroyed
 lda #7
@destroyed:
 sta p4_state,x
 jsr p4_mark
 lda p4_left
 clc
 adc #8
 sta fx_x
 lda p4_top
 clc
 adc #8
 sta fx_y
 lda #1
 jsr blast_spawn
 jsr score_ten
@impact:
 inc fx_request+SND_08
 sec
 rts
@next:
 ldx p4_id
 dex
 bpl @search
 clc
 rts
p4_flush:
 lda flow_state
 ora ending_mode
 bne @done
 lda p4_phase
 cmp #3
 bcc @field
 ldy #4
 jmp p4_bgate
@field:
 jsr p4_light_flush
 lda column_flag
 bne @done
 jsr p4_beam_redraw
 bcs @done
 ldx #P4_COUNT-1
@dirty:
 lda p4_dirty,x
 beq @next
 dec p4_dirty,x
 clc
 lda p4_dirty,x
 adc p4_xlo,x
 sta world
 lda p4_xhi,x
 adc #0
 sta world_hi
 lda world
 sec
 sbc cam
 sta p4_dx
 lda world_hi
 sbc cam_hi
 bne @next
 lda p4_dx
 cmp #32
 bcs @next
 lda #1
 sta column_flag
 jmp prepare_column
@next:
 dex
 bpl @dirty
@done:
 rts

set_options_banked:
 cmp options
 bcc @finish
 beq @finish
@add:
 pha
 ldx options
 lda #0
 sta old_live+10,x
 lda shipx
 ldy shipy
 cpx #0
 beq @seed
 lda option_x
 ldy option_y
@seed:
 sta option_x,x
 tya
 sta option_y,x
 txa
 asl a
 asl a
 asl a
 tay
 lda option_x,x
 sta trail_x,y
 lda option_y,x
 sta trail_y,y
 ldx #7
@fill:
 lda trail_x,y
 sta trail_x+1,y
 lda trail_y,y
 sta trail_y+1,y
 iny
 dex
 bne @fill
 inc options
 pla
 cmp options
 bne @add
@finish:
 sta options
 rts

set_options_end:
