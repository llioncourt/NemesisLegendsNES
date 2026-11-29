; p11:BB1E..BBF7. Three opening steps, six alternating poses, the
; two extension drawings, the discharge, then three closing steps.
p4_tower_forms:
 db 1,2,3,4,3,4,3,4,3,4,5,6,3,3,2,1,0
p4_tower_delays:
 db 1,1,1,1,1,1,1,1,1,1,1,1,6,1,1,1,32
p4_raylength=$6280
p4_raylight=$62a0
p4_raydirty=$62c0
p4_ray_cursor=$62d8
p4_ray_row=$62da
p4_ray_count=$62dd

p4_beam_tick:
 ldx #P4_COUNT-1
@each:
 lda p4_raylength,x
 beq @next
 lda p4_raylight,x
 beq @retract
 dec p4_raylight,x
 lda p4_raylength,x
 clc
 adc #4
 cmp p4_beam_max,x
 bcc @length
 lda p4_beam_max,x
 bcs @length
@retract:
 lda p4_raylength,x
 sec
 sbc #4
 bcs @length
 lda #0
@length:
 cmp p4_raylength,x
 beq @contact
 sta p4_raylength,x
 inc p4_raydirty,x
@contact:
 lda p4_raylength,x
 beq @next
 jsr p4_project
 bcc @next
 lda shipx
 sec
 sbc p4_left
 sec
 sbc #14
 cmp #12
 bcs @next
 lda shipy
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 ldy p4_side,x
 beq @up
 sec
 sbc p4_beam_row,x
 jmp @probe
@up:
 sta p4_ray_row
 lda p4_beam_row,x
 sec
 sbc p4_ray_row
@probe:
 cmp p4_raylength,x
 bcs @next
 stx p4_id
 jsr harm
 ldx p4_id
@next:
 dex
 bpl @each
 rts

p4_beam_column:
 ldx #P4_COUNT-1
@each:
 lda p4_raylength,x
 beq @next
 lda p4_xlo,x
 clc
 adc #2
 cmp world
 bne @next
 lda p4_xhi,x
 cmp world_hi
 bne @next
 lda p4_rayart_lo,x
 sta p4_cells
 lda p4_rayart_hi,x
 sta p4_cells+1
 lda p4_beam_row,x
 sta p4_ray_row
 lda p4_side,x
 asl a
 sec
 sbc #1
 sta p4_part
 ldy #0
@row:
 sty p4_walk
 lda (p4_cells),y
 ldy p4_ray_row
 sta column,y
 lda p4_ray_row
 clc
 adc p4_part
 sta p4_ray_row
 ldy p4_walk
 iny
 tya
 cmp p4_raylength,x
 bcc @row
@next:
 dex
 bpl @each
 rts

p4_beam_redraw:
 ldx p4_ray_cursor
 lda #P4_COUNT
 sta p4_ray_count
@next:
 inx
 cpx #P4_COUNT
 bcc @check
 ldx #0
@check:
 lda p4_raydirty,x
 beq @again
 lda #0
 sta p4_raydirty,x
 jsr p4_project
 bcc @again
 stx p4_ray_cursor
 lda p4_xlo,x
 clc
 adc #2
 sta world
 lda p4_xhi,x
 adc #0
 sta world_hi
 lda #1
 sta column_flag
 ldy #9
 jsr p4_call
 sec
 rts
@again:
 dec p4_ray_count
 bne @next
 clc
 rts
