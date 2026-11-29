; The arena nametable and scroll are fixed. Repaint only the union of the
; hull's previous and next tile rectangles. The producer runs outside NMI.
; A display list contains only LDA #value / STA $2006 or $2007, then RTS.
arena_commands=$7200
arena_scene=$7800
arena_list=$d7
arena_src=$d9
arena_bgrow=$db
arena_art=$dd
arena_attr=$df
arena_x=$7100
arena_y=$7101
arena_old_x=$7102
arena_old_y=$7103
arena_left=$7104
arena_right=$7105
arena_top=$7106
arena_bottom=$7107
arena_height=$7108
arena_col=$7109
arena_row=$710a
arena_offset=$710b
arena_ax=$710c
arena_ay=$710d
arena_selected=$710e
arena_probe_x=$710f

arena_memory:
 lda room
 cmp #SECOND_ROOM
 bcc @map
 lda #6
 ldy room
 cpy #P2_ROOM
 bcc @map
 lda #7
 cpy #P3_ROOM
 bcc @map
 lda #8
@map:
 tax
 ldy #0
@obj_colors:
 lda arena_obj_inks,y
 sta scene_palette+24,y
 iny
 cpy #8
 bne @obj_colors
 lda arena_ink_lo,x
 sta arena_attr
 lda arena_ink_hi,x
 sta arena_attr+1
 ldy #0
@palette:
 lda (arena_attr),y
 sta scene_palette,y
 iny
 cpy #4
 bne @palette
 lda arena_map_lo,x
 sta arena_src
 lda arena_map_hi,x
 sta arena_src+1
 lda #<arena_scene
 sta arena_bgrow
 lda #>arena_scene
 sta arena_bgrow+1
 ldy #0
@run:
 lda (arena_src),y
 beq @end_map
 tax
 iny
 lda (arena_src),y
 ldy #0
@fill:
 sta (arena_bgrow),y
 iny
 dex
 bne @fill
 tya
 clc
 adc arena_bgrow
 sta arena_bgrow
 bcc @next
 inc arena_bgrow+1
@next:
 lda arena_src
 clc
 adc #2
 sta arena_src
 bcc @same
 inc arena_src+1
@same:
 ldy #0
 beq @run
@end_map:
 lda room
 cmp #P2_ROOM
 bcc @position
 ldx #0
@shadow:
 lda arena_scene+$80,x
 sta $6540,x
 lda arena_scene+$180,x
 sta $6640,x
 cpx #192
 bcs @skip
 lda arena_scene+$280,x
 sta $6740,x
@skip:
 inx
 bne @shadow
@position:
 lda boss_x
 lsr a
 lsr a
 lsr a
 sta arena_old_x
 lda boss_y
 lsr a
 lsr a
 lsr a
 sta arena_old_y
 jmp arena_moved

arena_prepare:
 lda #0
 sta arena_request
 lda #<arena_commands
 sta arena_list
 lda #>arena_commands
 sta arena_list+1
 ldx #0
 lda boss
 cmp #5
 bne @style
 inx
 lda room
 cmp #P2_ROOM
 bcc @style
 inx
@style:
 stx arena_selected
 lda arena_heights,x
 sta arena_height
 lda boss_x
 lsr a
 lsr a
 lsr a
 sta arena_x
 cmp arena_old_x
 bcc @left
 lda arena_old_x
@left:
 sta arena_left
 lda arena_x
 cmp arena_old_x
 bcs @right
 lda arena_old_x
@right:
 clc
 adc #12
 cmp #32
 bcc @end_x
 lda #32
@end_x:
 sta arena_right
 lda boss_y
 lsr a
 lsr a
 lsr a
 sta arena_y
 cmp arena_old_y
 bcc @top
 lda arena_old_y
@top:
 sta arena_top
 sta arena_row
 lda arena_y
 cmp arena_old_y
 bcs @bottom
 lda arena_old_y
@bottom:
 clc
 adc arena_height
 cmp #26
 bcc @end_y
 lda #26
@end_y:
 sta arena_bottom
 ldx arena_selected
 cpx #2
 bne @row
 sta p2_bottom
 lda p2_again
 sta p2_full_scan
 lda #0
 sta p2_again
 sta p2_write_count
 lda arena_left
 sta p2_left_bound
 lda arena_right
 sta p2_right_bound
 lda arena_top
 sta p2_top_bound
 lda #26
 sta arena_bottom
 lda #4
 sta arena_row
@row:
 ldx arena_row
 cpx arena_bottom
 bcc @inside
 jmp @attributes
@inside:
 lda arena_selected
 cmp #2
 bne @ordinary_row
 jsr p2_row_span
 bcs @defer_address
 jmp @next_row
@ordinary_row:
 lda arena_vhi,x
 jsr arena_address
 ldx arena_row
 lda arena_rowlo,x
 ora arena_left
 jsr arena_address
@defer_address:
 lda #0
 sta p2_run
 ldx arena_row
 lda arena_rowlo,x
 sta arena_bgrow
 lda arena_memhi,x
 sta arena_bgrow+1
 lda arena_bgrow
 sec
 sbc #$40
 sta p2_shadow
 lda arena_bgrow+1
 sbc #$13
 sta p2_shadow+1
 txa
 sec
 sbc arena_y
 cmp arena_height
 bcs @no_hull
 tay
 lda big_hull_gone
 bne @no_hull
 ldx arena_selected
 lda arena_row12,y
 clc
 adc arena_tiles_lo,x
 sta arena_art
 lda arena_tiles_hi,x
 adc #0
 sta arena_art+1
 jmp @first
@no_hull:
 lda #0
 sta arena_art+1
@first:
 lda arena_left
 sta arena_col
@tile:
 lda arena_art+1
 beq @background
 lda arena_col
 sec
 sbc arena_x
 cmp #12
 bcs @background
 tay
 lda (arena_art),y
 bne @output
@background:
 ldy arena_col
 lda (arena_bgrow),y
@output:
 ldx arena_selected
 cpx #2
 bne @regular_value
 jsr p2_delta_tile
 jmp @sent
@regular_value:
 jsr arena_value
@sent:
 inc arena_col
 lda arena_col
 cmp arena_right
 bcc @tile
@next_row:
 inc arena_row
 jmp @row

@attributes:
 ldx arena_selected
 cpx #2
 bne @choose_attrs
 lda arena_x
 cmp arena_old_x
 bne @restore
 lda arena_y
 cmp arena_old_y
 bne @restore
 jmp @finish
@restore:
 lda p2_left_bound
 sta arena_left
 lda p2_right_bound
 sta arena_right
 lda p2_top_bound
 sta arena_top
 lda p2_bottom
 sta arena_bottom
@choose_attrs:
 lda arena_x
 and #3
 sta arena_offset
 lda arena_y
 and #3
 asl a
 asl a
 ora arena_offset
 ldx arena_selected
 cpx #2
 bne @offset16
 tay
 lda p2_attr_lo,y
 sta arena_attr
 lda p2_attr_hi,y
 sta arena_attr+1
 jmp @attr_ready
@offset16:
 asl a
 asl a
 asl a
 asl a
 clc
 adc arena_attrs_lo,x
 sta arena_attr
 lda arena_attrs_hi,x
 adc #0
 sta arena_attr+1
@attr_ready:
 lda arena_x
 lsr a
 lsr a
 sta arena_ax
 lda arena_y
 lsr a
 lsr a
 sta arena_ay
 lda arena_left
 lsr a
 lsr a
 sta arena_left
 lda arena_right
 clc
 adc #3
 lsr a
 lsr a
 sta arena_right
 lda arena_top
 lsr a
 lsr a
 sta arena_row
 lda arena_bottom
 clc
 adc #3
 lsr a
 lsr a
 sta arena_bottom
@attr_row:
 lda arena_row
 cmp arena_bottom
 bcs @finish
 lda #$23
 jsr arena_address
 lda arena_row
 asl a
 asl a
 asl a
 ora arena_left
 ora #$c0
 jsr arena_address
 lda arena_left
 sta arena_col
@attr_cell:
 lda big_hull_gone
 bne @empty
 lda arena_col
 sec
 sbc arena_ax
 cmp #4
 bcs @empty
 sta arena_offset
 lda arena_row
 sec
 sbc arena_ay
 ldy arena_selected
 cmp arena_attr_rows,y
 bcs @empty
 asl a
 asl a
 ora arena_offset
 tay
 lda (arena_attr),y
 jmp @hud
@empty:
 lda #0
@hud:
 ldx arena_row
 cpx #6
 bne @attr_value
 and #15
 ora #$f0
@attr_value:
 jsr arena_value
 inc arena_col
 lda arena_col
 cmp arena_right
 bcc @attr_cell
 inc arena_row
 jmp @attr_row
@finish:
 ldy #0
 lda #$60
 sta (arena_list),y
 lda arena_x
 sta arena_old_x
 lda arena_y
 sta arena_old_y
 lda #1
 sta arena_dirty
 rts

arena_address:
 ldx #6
 bne arena_emit
arena_value:
 ldx #7
arena_emit:
 ldy #1
 sta (arena_list),y
 dey
 lda #$a9
 sta (arena_list),y
 ldy #2
 lda #$8d
 sta (arena_list),y
 iny
 txa
 sta (arena_list),y
 iny
 lda #$20
 sta (arena_list),y
 lda arena_list
 clc
 adc #5
 sta arena_list
 bcc @done
 inc arena_list+1
@done:
 rts

p2_shadow=$82
p2_run=$7136
p2_value=$7137
p2_delta_tile:
 ldy arena_col
 ldx p2_line,y
 beq @compare
 txa
@compare:
 cmp (p2_shadow),y
 bne @paint
 lda #0
 sta p2_run
 rts
@paint:
 ldx p2_write_count
 cpx #143
 bcc @budget
 lda #1
 sta p2_again
 lda #0
 sta p2_run
 rts
@budget:
 inc p2_write_count
 sta (p2_shadow),y
 sta p2_value
 lda p2_run
 bne @value
 inc p2_write_count
 inc p2_write_count
 ldx arena_row
 lda arena_vhi,x
 jsr arena_address
 ldx arena_row
 lda arena_rowlo,x
 ora arena_col
 jsr arena_address
 inc p2_run
@value:
 lda p2_value
 jmp arena_value

p2_row_span:
 ; Only recompose a moving hull's rectangle and the old/new span of a laser.
 ldx arena_row
 lda p2_old_left,x
 sta arena_left
 lda p2_old_right,x
 sta arena_right
 lda #32
 sta p2_old_left,x
 lda #0
 sta p2_old_right,x
 ldy #31
@clear:
 sta p2_line,y
 dey
 bpl @clear
 ldy #11
@ray:
 lda p2_length,y
 beq @next
 lda p2_ray_y,y
 lsr a
 lsr a
 lsr a
 cmp arena_row
 bne @next
 lda p2_head,y
 cmp p2_old_left,x
 bcs @tail
 sta p2_old_left,x
@tail:
 clc
 adc p2_length,y
 cmp p2_old_right,x
 bcc @raster
 sta p2_old_right,x
@raster:
 sta p2_ray_stop
 lda p2_ray_y,y
 lsr a
 and #3
 clc
 adc #156
 ldx p2_head,y
@fill:
 sta p2_line,x
 inx
 cpx p2_ray_stop
 bcc @fill
 ldx arena_row
@next:
 dey
 bpl @ray
 lda p2_old_left,x
 cmp arena_left
 bcs @right
 sta arena_left
@right:
 lda p2_old_right,x
 cmp arena_right
 bcc @movement
 sta arena_right
@movement:
 lda arena_x
 cmp arena_old_x
 bne @changed
 lda arena_y
 cmp arena_old_y
 beq @range
@changed:
 cpx p2_top_bound
 bcc @range
 cpx p2_bottom
 bcs @range
 lda p2_left_bound
 cmp arena_left
 bcs @edge
 sta arena_left
@edge:
 lda p2_right_bound
 cmp arena_right
 bcc @range
 sta arena_right
@range:
 lda p2_full_scan
 beq @normal_span
 lda #0
 sta arena_left
 lda #32
 sta arena_right
@normal_span:
 lda arena_left
 cmp arena_right
 bcc @yes
 clc
 rts
@yes:
 sec
 rts
arena_attr_rows:
 db 4,4,5
arena_heights:
 db 8,10,16
arena_tiles_lo:
 db <arena_big_tiles,<arena_core_tiles,<arena_flower_tiles
arena_tiles_hi:
 db >arena_big_tiles,>arena_core_tiles,>arena_flower_tiles
arena_attrs_lo:
 db <arena_big_attrs,<arena_core_attrs
arena_attrs_hi:
 db >arena_big_attrs,>arena_core_attrs
arena_ink_lo:
 db <arena_ink_0,<arena_ink_1,<arena_ink_2,<arena_ink_3,<arena_ink_4,<arena_ink_5,<arena_ink_12,<arena_ink_14,<arena_ink_16
arena_ink_hi:
 db >arena_ink_0,>arena_ink_1,>arena_ink_2,>arena_ink_3,>arena_ink_4,>arena_ink_5,>arena_ink_12,>arena_ink_14,>arena_ink_16
arena_map_lo:
 db <arena_field_0,<arena_field_1,<arena_field_2,<arena_field_3,<arena_field_4,<arena_field_5,<arena_field_12,<arena_field_14,<arena_field_16
arena_map_hi:
 db >arena_field_0,>arena_field_1,>arena_field_2,>arena_field_3,>arena_field_4,>arena_field_5,>arena_field_12,>arena_field_14,>arena_field_16
arena_row12:
 db 0,12,24,36,48,60,72,84,96,108,120,132,144,156,168,180
arena_rowlo:
 db 0,32,64,96,128,160,192,224,0,32,64,96,128,160,192,224,0,32,64,96,128,160,192,224,0,32
arena_memhi:
 db 120,120,120,120,120,120,120,120,121,121,121,121,121,121,121,121,122,122,122,122,122,122,122,122,123,123
arena_vhi:
 db 32,32,32,32,32,32,32,32,33,33,33,33,33,33,33,33,34,34,34,34,34,34,34,34,35,35
