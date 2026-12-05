 ldy #0
 lda (shape_ptr),y
 sta piece_count
 iny
@piece:
 sty part_index
 lda (shape_ptr),y
 bmi @up
 clc
 adc obj_y
 bcs @skip
 bcc @y
@up:
 clc
 adc obj_y
 bcc @skip
@y:
 beq @skip
 cmp #240
 bcs @skip
 ldx ending_mode
 cpx #2
 bcs @visible
 cmp #209                  ; an 8x16 piece at y=208 ends just above row 28
 bcs @skip
@visible:
 sec
 sbc #1
 sta piece_y
 iny
 iny
 iny
 lda (shape_ptr),y
 bmi @left
 clc
 adc obj_x
 bcs @skip
 bcc @x
@left:
 clc
 adc obj_x
 bcc @skip
@x:
 sta piece_x
 ldx oam_pos
 lda piece_y
 sta $0200,x
 ldy part_index
 iny
 lda (shape_ptr),y
 sta $0201,x
 iny
 lda (shape_ptr),y
 sta $0202,x
 lda piece_x
 sta $0203,x
 txa
 clc
 adc #4
 sta oam_pos
 bne @skip
 inc oam_full
 rts
@skip:
 lda part_index
 clc
 adc #4
 tay
 dec piece_count
 bne @piece
@done:
 rts
