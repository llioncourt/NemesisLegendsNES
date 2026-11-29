; Compose the fifth planet's moving structures over each original map column.
p5_site_i=$62b8
p5_xoff=$62b9
p5_width=$62ba
p5_row_i=$62bb
p5_bottom=$62bc
p5_frame_i=$62bd
p5_which_bit=$62be
p5_fore_row=$62bf
p5_fore_end=$62c0
p5_quota=$62c1
p5_walk=$62c2
p5_written=$62c3
p5_changes=$62c4
p5_base_lo=$7500
p5_base_hi=$7520
p5_base_map=$7800
p5_base_ptr=$8c

p5_column:
 lda p4_phase
 cmp #3
 bcc @begin
 rts
@begin:
 jsr p5_base_address
 lda world
 sta p5_base_lo,x
 lda world_hi
 sta p5_base_hi,x
 ldy #24
@remember:
 lda column,y
 sta (p5_base_ptr),y
 dey
 bpl @remember
p5_overlay_rows:
 ldx #P5_SITES-1
@site:
 stx p5_site_i
 lda p5_active,x
 beq @skip
 lda world
 sec
 sbc p5_wlo,x
 sta p5_xoff
 lda world_hi
 sbc p5_whi,x
 bne @skip
 lda #8
 cpx #P5_GATES
 bcc @width
 lda #7
@width:
 sta p5_width
 cmp p5_xoff
 beq @skip
 bcc @skip
 jsr p5_paint
@skip:
 ldx p5_site_i
 dex
 bpl @site
 lda p5_ray_live
 beq @collision
 ldx #11
@ray:
 lda enemy,x
 cmp #P5_RAY
 bne @next_ray
 lda world
 sec
 sbc n2_home,x
 and #63
 cmp n2_local,x
 bcs @next_ray
 ldy n2_clock,x
 lda n2_frame,x
 sta column,y
@next_ray:
 dex
 bpl @ray
@collision:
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

p5_paint:
 lda p5_y,x
 sta p5_row_i
 lda p5_form,x
 cpx #P5_GATES
 bcs @wall
 ldy p5_row_i
 cpy #8
 bcc @gate
 clc
 adc #8
@gate:
 asl a
 sta p5_frame_i
 asl a
 adc p5_frame_i
 sta p5_frame_i
 lda #6
 bne @size
@wall:
 asl a
 asl a
 sta p5_frame_i
 asl a
 adc p5_frame_i
 sta p5_frame_i
 lda #12
@size:
 clc
 adc p5_row_i
 sta p5_bottom
@row:
 ldx p5_site_i
 ldy p5_frame_i
 cpx #P5_GATES
 bcs @head
 lda p5_gates_lo,y
 sta p4_cells
 lda p5_gates_hi,y
 jmp @tiles
@head:
 lda p5_action,x
 beq @whole
 lda p5_row_i
 sec
 sbc p5_hole,x
 cmp #4
 bcs @whole
 sta p5_which_bit
 lda p5_action,x
 sec
 sbc #1
 asl a
 asl a
 ora p5_which_bit
 tay
 lda p5_row_i
 cmp #16
 bcs @lower
 lda p5_fracture1_lo,y
 sta p4_cells
 lda p5_fracture1_hi,y
 jmp @tiles
@lower:
 lda p5_fracture2_lo,y
 sta p4_cells
 lda p5_fracture2_hi,y
 jmp @tiles
@whole:
 lda p5_heads_lo,y
 sta p4_cells
 lda p5_heads_hi,y
@tiles:
 sta p4_cells+1
 ldy p5_xoff
 lda (p4_cells),y
 ldx p5_row_i
 sta column,x
 lda bit_masks,y
 ldy p5_width
 and (p4_cells),y
 sta p5_which_bit
 txa
 and #7
 tay
 txa
 lsr a
 lsr a
 lsr a
 tax
 lda bit_masks,y
 ldy p5_which_bit
 beq @air
 ora column+22,x
 jmp @store
@air:
 eor #255
 and column+22,x
@store:
 sta column+22,x
 inc p5_frame_i
 inc p5_row_i
 lda p5_row_i
 cmp p5_bottom
 bcs @done
 jmp @row
@done:
 rts

; Keep the 32 most recent unmodified terrain columns during field play.
; These four SRAM pages become the boss shadow only after the final approach.
p5_base_address:
 lda world
 and #31
 tax
 lsr a
 lsr a
 lsr a
 ora #>p5_base_map
 sta p5_base_ptr+1
 txa
 asl a
 asl a
 asl a
 asl a
 asl a
 sta p5_base_ptr
 rts

p5_recompose:
 jsr p5_base_address
 lda p5_base_lo,x
 cmp world
 bne @miss
 lda p5_base_hi,x
 cmp world_hi
 bne @miss
 lda world
 clc
 adc field_bias
 and #63
 sta write_x
 ldy #24
@base:
 lda (p5_base_ptr),y
 sta column,y
 dey
 bpl @base
 jmp p5_overlay_rows
@miss:
 jmp p5_redraw_column

; Repaint changing cells with bounded vertical writes. A ring index identifies
; the physical nametable column even while the map scrolls or the game pauses.
p5_flush:
 lda p4_phase
 cmp #3
 bcc @field
 ldy #4
 jmp p4_bgate
@field:
 lda p5_changes
 beq @idle
 lda flow_state
 ora ending_mode
 ora column_flag
 ora arena_dirty
 ora p2_anim_pending
 bne @idle
 lda #<arena_commands
 sta p3_list
 lda #>arena_commands
 sta p3_list+1
 lda #70
 sta p5_quota
 lda #64
 sta p5_walk
 lda #0
 sta p5_written
 lda #$a4
 ldx #0
 jsr p5_emit
 jmp @column
@idle:
 rts
@column:
 ldx p5_dirty_cursor
 lda p5_topdirty,x
 cmp p5_botdirty,x
 bcs @next
 sta p5_fore_row
 lda p5_botdirty,x
 sta p5_fore_end
 sec
 sbc p5_fore_row
 clc
 adc #2
 cmp p5_quota
 bcc @cost
 bne @finish
@cost:
 sta p5_which_bit
 txa
 sec
 sbc cam
 and #63
 cmp #32
 bcs @clear
 clc
 adc cam
 sta world
 lda #0
 adc cam_hi
 sta world_hi
 lda p5_quota
 sec
 sbc p5_which_bit
 sta p5_quota
 jsr p5_recompose
 jsr p5_transfer
 inc p5_written
 ldx p5_dirty_cursor
@clear:
 dec p5_changes
 lda #255
 sta p5_topdirty,x
 lda #0
 sta p5_botdirty,x
@next:
 inx
 txa
 and #63
 sta p5_dirty_cursor
 lda p5_changes
 beq @finish
 dec p5_walk
 bne @column
@finish:
 lda p5_written
 beq @idle
 lda #$a0
 ldx #0
 jsr p5_emit
 ldy #0
 lda #$60
 sta (p3_list),y
 lda #1
 sta arena_dirty
 rts

p5_transfer:
 lda p5_fore_row
 clc
 adc #4
 pha
 lsr a
 lsr a
 lsr a
 ora #$20
 ldx write_x
 cpx #32
 bcc @nt
 ora #4
@nt:
 ldx #6
 jsr p5_emit
 pla
 asl a
 asl a
 asl a
 asl a
 asl a
 sta p5_which_bit
 lda write_x
 and #31
 ora p5_which_bit
 ldx #6
 jsr p5_emit
@pixels:
 ldy p5_fore_row
 lda column,y
 ldx #7
 jsr p5_emit
 inc p5_fore_row
 lda p5_fore_row
 cmp p5_fore_end
 bcc @pixels
 rts

p5_emit:
 ldy #1
 sta (p3_list),y
 dey
 lda #$a9
 sta (p3_list),y
 iny
 iny
 lda #$8d
 sta (p3_list),y
 iny
 txa
 sta (p3_list),y
 iny
 lda #$20
 sta (p3_list),y
 lda p3_list
 clc
 adc #5
 sta p3_list
 bcc @ready
 inc p3_list+1
@ready:
 rts
