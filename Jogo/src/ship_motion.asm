flow_move_ship:
 lda held
 and #15
 sta temp
 lda speed
 asl a
 asl a
 asl a
 asl a
 ora temp
 tax
 clc
 lda shipx_frac
 adc dx_fraction,x
 sta shipx_frac
 lda shipx
 adc dx_integer,x
 cmp #8
 bcs @right
 lda #8
@right:
 cmp #217
 bcc @x
 lda #216
@x:
 sta shipx
 clc
 lda shipy_frac
 adc dy_fraction,x
 sta shipy_frac
 lda shipy
 adc dy_integer,x
 ldy room
 cmp min_ship_y,y
 bcs @bottom
 lda min_ship_y,y
@bottom:
 cmp #206
 bcc @y
 lda #205
@y:
 sta shipy
 rts

