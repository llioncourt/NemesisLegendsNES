; The same currently selected MSX packet controls both the displayed tiles
; and the collision bits. Two structures can share a column at different rows.
s8_panel:
 cmp #2
 bcs @shutter
 tax
 lda fort_health,x
 beq @none
 lda fort_angles,x
 rts
@shutter:
 bne @other
 lda fort_shutter
 cmp #6
 bcs @none
 clc
 adc #14
 rts
@other:
 cmp #9
 bcs @hatch
 tax
 lda fort_wall-3,x
 beq @none
 txa
 clc
 adc #17
 rts
@hatch:
 tax
 lda s8_hatch_hp-9,x
 beq @none
 txa
 asl a
 clc
 adc #8
 clc
 adc s8_dented-9,x
 rts
@none:
 lda #255
 rts

s8_column:
 lda world_hi
 cmp #1
 bne @done
 ldy world
 cpy #S8_SCENE_END
 bcs @done
 lda s8_scene_lane0,y
 bmi @done
 jsr s8_draw_panel
 ldy world
 lda s8_scene_lane1,y
 bpl s8_draw_panel
@done:
 rts
s8_draw_panel:
 jsr s8_panel
 bmi @done
 tax
 lda world
 sec
 sbc fort_left,x
 cmp fort_width,x
 bcs @done
 tay
 lda #0
@offset:
 cpy #0
 beq @address
 clc
 adc fort_height,x
 dey
 bne @offset
@address:
 clc
 adc fort_lo,x
 sta fort_ptr
 lda fort_hi,x
 adc #0
 sta fort_ptr+1
 lda fort_height,x
 sta fort_amount
 ldy #0
 lda fort_row,x
 tax
@cell:
 lda (fort_ptr),y
 sta column,x
 iny
 inx
 cpy fort_amount
 bne @cell
@done:
 rts

s8_wall:
 stx s8_row
 lda world_hi
 cmp #1
 bne @under
 ldy world
 cpy #S8_SCENE_END
 bcs @under
 lda s8_scene_lane0,y
 bmi @under
 jsr s8_panel_bit
 bcs @selected
 ldy world
 lda s8_scene_lane1,y
 bmi @under
 jsr s8_panel_bit
 bcs @selected
@under:
 lda mo_original
@selected:
 ldx s8_row
 cmp #1
 rts
s8_panel_bit:
 jsr s8_panel
 bmi @miss
 tax
 lda world
 sec
 sbc fort_left,x
 cmp fort_width,x
 bcs @miss
 tay
 lda s8_row
 sec
 sbc fort_row,x
 cmp fort_height,x
 bcs @miss
 sta s8_col
 lda fort_solid_lo,x
 sta fort_ptr
 lda fort_solid_hi,x
 sta fort_ptr+1
 lda (fort_ptr),y
 ldx s8_col
 and bit_masks,x
 sec
 rts
@miss:
 clc
 rts

; Each changed column occupies at most one entry. The union of all panel
; footprints is smaller than this 64-entry ring even if the PPU is busy.
s8_mark:
 tax
 lda s8_scene_width,x
 sta s8_extent
 lda s8_scene_first,x
 sta s8_redraw_x
@column:
 ldy s8_redraw_x
 lda s8_valid,y
 bne @next
 lda #1
 sta s8_valid,y
 tya
 ldx s8_head
 sta s8_queue,x
 inx
 txa
 and #63
 sta s8_head
@next:
 inc s8_redraw_x
 dec s8_extent
 bne @column
 rts
s8_dirty_column:
 ldx s8_tail
 cpx s8_head
 beq @empty
 ldy s8_queue,x
 lda #0
 sta s8_valid,y
 inx
 txa
 and #63
 sta s8_tail
 ; Do not alias an offscreen world column onto a different visible nametable.
 tya
 sec
 sbc cam
 sta s8_tmp
 lda #1
 sbc cam_hi
 bne s8_dirty_column
 lda s8_tmp
 cmp #33                    ; include the preloaded column at the right edge
 bcs s8_dirty_column
 sty world
 lda #1
 sta world_hi
 sec
 rts
@empty:
 clc
 rts

s8_hit:
 lda #255
 sta s8_winner
 sta s8_best
 lda #1
 sta s8_index
@hatches:
 ldy s8_index
 lda s8_hatch_hp,y
 beq @next_hatch
 lda s8_hatch_col,y
 jsr s8_project
 lda s8_left_hi
 bne @next_hatch
 lda s8_left
 cmp #S8_HATCH_X_LIMIT
 bcs @next_hatch
 sta s8_rect_x0
 clc
 adc #31
 bcc @hatch_right
 lda #255
@hatch_right:
 sta s8_rect_x1
 ldy s8_index
 lda s8_hatch_y,y
 sec
 sbc #2
 sta s8_rect_y0
 clc
 adc #33
 sta s8_rect_y1
 jsr s8_intersect
@next_hatch:
 dec s8_index
 bpl @hatches
 lda fort_health
 ora fort_health+1
 beq @resolve
 lda fort_start
 jsr s8_project
 lda s8_left_hi
 bne @resolve
 lda s8_left
 beq @resolve
 sta fort_screen_x
 lda #3
 sta s8_index
@guards:
 lda s8_index
 sec
 sbc #2
 tax
 lda fort_health,x
 beq @next_guard
 jsr s8_muzzle
 bcc @next_guard
 lda fire_x
 sta s8_rect_x0
 clc
 adc #7
 bcc @guard_right
 lda #255
@guard_right:
 sta s8_rect_x1
 lda fire_y
 clc
 adc #6
 sta s8_rect_y0
 clc
 adc #7
 sta s8_rect_y1
 jsr s8_intersect
@next_guard:
 dec s8_index
 lda s8_index
 cmp #2
 bcs @guards
@resolve:
 ldx slot
 lda s8_winner
 bmi @miss
 cmp #2
 bcc @hatch
 sec
 sbc #2
 tax
 stx fort_index
 jsr s8_hurt_gun
 jmp @sample
@hatch:
 sta s8_index
 jsr s8_hurt_hatch
@sample:
 lda s8_best
 sta beam_sample
 ldx slot
 sec
 rts
@miss:
 clc
 rts

; Check only the intersecting rows of the shot. A long beam costs the same
; as a short beam and always clips at the first vulnerable pixel.
s8_intersect:
 lda win_hi
 cmp s8_rect_x0
 bcc @done
 lda s8_rect_x1
 cmp win_lo
 bcc @done
 lda win_hi+1
 cmp s8_rect_y0
 bcc @done
 cmp s8_rect_y1
 bcc @bottom
 lda s8_rect_y1
@bottom:
 sta s8_bottom
 lda s8_rect_y1
 cmp win_lo+1
 bcc @done
 lda win_lo+1
 cmp s8_rect_y0
 bcs @top
 lda s8_rect_y0
@top:
 sta s8_line
@row:
 ldx profile
 bmi @beam
 lda s8_line
 sec
 sbc win_lo+1
 tay
 lda sc5_row_right,y
 cmp s8_rect_x0
 bcc @next
 lda sc5_row_left,y
 jmp @clip
@beam:
 lda win_lo
@clip:
 cmp s8_rect_x0
 bcs @right
 lda s8_rect_x0
@right:
 sta s8_sample
 lda s8_rect_x1
 cmp s8_sample
 bcc @next
 lda s8_best
 cmp s8_sample
 bcc @next
 lda s8_sample
 sta s8_best
 lda s8_index
 sta s8_winner
@next:
 lda s8_line
 cmp s8_bottom
 beq @done
 inc s8_line
 jmp @row
@done:
 rts

s8_hurt_hatch:
 ldx slot
 lda #S7_SHOT_POWER
 ldy shot_kind,x
 cpy #3
 bne @amount
 lda #S7_LASER_POWER
@amount:
 sta s8_damage
 ldx s8_index
 lda s8_hatch_hp,x
 sec
 sbc s8_damage
 beq @dead
 bcc @dead
 sta s8_hatch_hp,x
 inc fx_request+SND_04
 lda s8_dented,x
 bne @hit
 inc s8_dented,x
 jmp @mark
@dead:
 lda #0
 sta s8_hatch_hp,x
 lda s8_hatch_y,x
 clc
 adc #16
 sta fx_y
 lda s8_hatch_col,x
 jsr s8_project
 lda s8_left
 clc
 adc #16
 bcc @visible
 lda #255
@visible:
 sta fx_x
 lda #3
 jsr blast_spawn
 inc fx_request+SND_08
 ldy #10
@score:
 jsr score_ten
 dey
 bne @score
 ldx s8_index
@mark:
 txa
 clc
 adc #9
 jsr s8_mark
@hit:
 ldx slot
 sec
 rts

s8_sync_blocks:
 ldy #5
@next:
 lda fort_wall,y
 beq @skip
 ldx s8_block_slot,y
 lda enemy,x
 cmp #22
 bne @removed
 tya
 cmp enemy_phase,x
 beq @skip
@removed:
 sty s8_next
 lda #0
 sta fort_wall,y
 tya
 clc
 adc #3
 jsr s8_mark
 ldy s8_next
@skip:
 dey
 bpl @next
 rts

s8_damage_block:
 ldy enemy_phase,x
 lda profile
 bmi s8_finish_block
 lda fort_wall,y
 sec
 sbc #1
 sta fort_wall,y
 beq s8_finish_block
 inc fx_request+SND_04
 rts
s8_finish_block:
 stx s5_slot
 lda #0
 sta fort_wall,y
 sta enemy,x
 lda enemy_x,x
 sta fx_x
 lda enemy_y,x
 sta fx_y
 tya
 clc
 adc #3
 jsr s8_mark
 inc fx_request+SND_03
 lda #1
 jsr blast_spawn
 ; Once the last scripted piece has arrived, its destruction can finish the
 ; battery. Keep the full Gradius burst visible before releasing the warp.
 lda distance_hi
 cmp #1
 bne @points
 lda distance
 cmp fort_wall_x+5
 bcc @points
 ldx #5
@pieces:
 lda fort_wall,x
 bne @points
 dex
 bpl @pieces
 lda #2
 jsr blast_spawn
@points:
 jsr score_ten
 ldx s5_slot
 rts
