; Local SRAM overlays the arena display list, which is inactive on this field.
s8_cursor=$7200
s8_rock_cursor=$7201
s8_rock_left=$7202
s8_rock_origin=$7203
s8_walk_interval=$7204
s8_hatch_hp=$7205
s8_wait=$7207
s8_remaining=$7209
s8_dented=$720b
s8_next=$720d
s8_head=$720e
s8_tail=$720f
s8_guard_lost=$7210
s8_block_slot=$7211
s8_index=$7217
s8_tmp=$7218
s8_left=$7219
s8_left_hi=$721a
s8_damage=$721b
s8_row=$721c
s8_col=$721d
s8_extent=$721e
s8_redraw_x=$721f
s8_group=$7220
s8_random=$7221
s8_entry_delay=$7222
s8_rect_x0=$7223
s8_rect_x1=$7224
s8_rect_y0=$7225
s8_rect_y1=$7226
s8_winner=$7227
s8_best=$7228
s8_line=$7229
s8_bottom=$722a
s8_sample=$722b
s8_valid=$7300
s8_queue=$7240

s8_reset:
 lda #0
 ldx #$21
@state:
 sta s8_cursor,x
 dex
 bpl @state
 ldx #0
@dirty:
 sta s8_valid,x
 inx
 bne @dirty
 lda #S8_STARTUP
 sta s8_entry_delay
 lda #$ad
 sta s8_random
 lda #$ff
 sta fort_shutter
 rts

s8_tick:
 lda boss
 cmp #4
 beq @done
 jsr eighth_rank
 ldy s5_rank
 lda s8_bursts,y
 sta s5_burst_size
 lda s8_walk_gap,y
 sta s8_walk_interval
 ; The type-4 fortress descriptor disables both p03 sector and rock producers.
 lda distance_hi
 beq @field
 lda distance
 cmp fort_start
 bcs @mounts
@field:
 lda s8_entry_delay
 beq @produce
 dec s8_entry_delay
 jmp @mounts
@produce:
 jsr eighth_groups
 jsr s8_rocks
@mounts:
 jsr s8_installations
 jsr s8_hatches
 jmp s8_sync_blocks
@done:
 rts

s8_installations:
 ldx s8_cursor
 cpx #S8_EVENTS
 bcs @done
 lda distance_hi
 cmp s8_page,x
 bcc @done
 bne @reached
 lda distance
 cmp s8_col,x
 bcc @done
@reached:
 lda s8_col,x
 sec
 sbc cam
 sta s8_tmp
 lda s8_page,x
 sbc cam_hi
 bne @next
 lda s8_tmp
 cmp #32
 bcs @next
 asl a
 asl a
 asl a
 sta s2_x
 lda s8_top,x
 sta s2_y
 lda s8_install,x
 bne @hatch
 lda s8_flags,x
 jsr eighth_mount
 jmp @next
@hatch:
 tax
 dex
 lda #S7_HATCH_HP
 sta s8_hatch_hp,x
 lda #S7_CHILDREN
 sta s8_remaining,x
 lda #S7_FIRST_WAIT
 ldy s2_x
 cpy #248
 beq @timer
 lda #S7_RESUME_WAIT
@timer:
 sta s8_wait,x
 txa
 clc
 adc #9
 jsr s8_mark
@next:
 inc s8_cursor
 jmp s8_installations
@done:
 rts

s8_rocks:
 ldy s8_rock_left
 beq @seek
 lda s8_rock_y,y
 sta s2_y
 lda s8_rock_origin
 sta s2_x
 dec s8_rock_left
 jmp eighth_stone
@seek:
 ldx s8_rock_cursor
 cpx #S8_STONES
 bcs @done
 lda s8_rock_page,x
 cmp distance_hi
 bcc @past
 bne @done
 lda s8_rock_col,x
 cmp distance
 bcc @past
 bne @done
 lda s8_rock_x,x
 sta s8_rock_origin
 lda #S8_ROCK_COUNT
 sta s8_rock_left
 inc s8_rock_cursor
 rts
@past:
 inc s8_rock_cursor
 jmp @seek
@done:
 rts

; Native unsigned column, measured in the second 256-column page. Return
; its signed pixel position relative to the origin of the current frame.
s8_project:
 sec
 sbc cam
 sta s8_left
 lda #1
 sbc cam_hi
 sta s8_left_hi
 ldx #3
@shift:
 asl s8_left
 rol s8_left_hi
 dex
 bne @shift
 lda s8_left
 sec
 sbc fine
 sta s8_left
 lda s8_left_hi
 sbc #0
 sta s8_left_hi
 rts

s8_hatches:
 lda #1
 sta s8_index
@loop:
 ldy s8_index
 lda s8_hatch_hp,y
 beq @next
 lda s8_hatch_col,y
 jsr s8_project
 ldy s8_index
 lda s8_left_hi
 beq @produce
 bpl @next
 lda s8_left
 cmp #249
 bcs @next
 lda #0
 sta s8_hatch_hp,y
 tya
 clc
 adc #9
 jsr s8_mark
 jmp @next
@produce:
 lda s8_remaining,y
 beq @next
 ldx s8_index
 dec s8_wait,x
 bne @next
 lda #S7_CHILD_GAP
 sta s8_wait,x
 dec s8_remaining,x
 lda s8_left
 sta s2_x
 lda s8_hatch_y,x
 clc
 adc #32
 sta s2_y
 lda #20
 jsr eighth_alloc
 bcc @next
 lda s2_x
 sta s5_native_x,x
 clc
 adc #8
 bcc @center
 lda #255
@center:
 sta enemy_x,x
 lda #4
 sta enemy_vy,x
 lda s8_children
 sta s2_pose,x
@next:
 dec s8_index
 bpl @loop
 rts

s8_actor:
 lda enemy,x
 cmp #22
 bne @child
 ; BG actor stays fixed to its map cells while the camera moves or stops.
 stx s5_slot
 ldy enemy_phase,x
 lda fort_wall_x,y
 jsr s8_project
 ldx s5_slot
 lda s8_left_hi
 bne @left_edge
 lda s8_left
 clc
 adc #8
 bcc @center_x
 lda #255                   ; raw X=$f8 enters the right edge during the next scroll
@center_x:
 sta enemy_x,x
 rts
@left_edge:
 lda s8_left
 cmp #241
 bcc @gone
 clc
 adc #8
 bcs @center_x
 lda #0
 beq @center_x
@gone:
 lda #0
 sta enemy,x
@done:
 rts
@child:
 stx s5_slot
 lda s5_native_x,x
 sta enemy_x,x
 lda ticks
 and #3
 bne @path
 inc actor_anim,x
 lda actor_anim,x
 and #7
 tay
 lda s8_children,y
 sta s2_pose,x
@path:
 lda enemy_phase,x
 bne @motion
 lda boss
 bne @level
 dec enemy_x,x
@level:
 lda shipy
 cmp enemy_y,x
 bcs @motion
 inc enemy_phase,x
 lda #0
 sta enemy_vy,x
 lda #$fc
 sta enemy_vx,x
 lda enemy_x,x
 clc
 adc #8
 sta fire_x
 lda enemy_y,x
 sta fire_y
 jsr fire_aimed
 ldx s5_slot
@motion:
 jsr eighth_move
 ldx s5_slot
 lda enemy_x,x
 sta s5_native_x,x
 clc
 adc #8
 bcc @place
 lda #255
@place:
 sta enemy_x,x
 rts

s8_aim:
 lda s5_rank
 sec
 sbc #7
 tay
 lda s8_speed_lo_l,y
 sta arena_src
 lda s8_speed_lo_h,y
 sta arena_src+1
 lda s8_speed_hi_l,y
 sta arena_art
 lda s8_speed_hi_h,y
 sta arena_art+1
 lda shipy
 cmp enemy_y,x
 bcs @dy
 lda enemy_y,x
 sec
 sbc shipy
 jmp @height
@dy:
 sbc enemy_y,x
@height:
 and #$f0
 sta s8_tmp
 lda shipx
 cmp enemy_x,x
 bcs @dx
 lda enemy_x,x
 sec
 sbc shipx
 jmp @angle
@dx:
 sbc enemy_x,x
@angle:
 lsr a
 lsr a
 lsr a
 lsr a
 ora s8_tmp
 tay
 lda aim_angle,y
 tay
 lda (arena_src),y
 sta s2_vyfrac,x
 lda (arena_art),y
 sta enemy_vy,x
 tya
 eor #63
 tay
 lda (arena_src),y
 sta s2_vxfrac,x
 lda (arena_art),y
 sta enemy_vx,x
 lda shipx
 cmp enemy_x,x
 bcs @vertical
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
@vertical:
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

s8_draw:
 lda oam_full
 bne @done
 jsr eighth_pose
 lda s8_shapes_lo,y
 sta shape_ptr
 lda s8_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
