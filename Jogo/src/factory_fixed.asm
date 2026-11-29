option_trail_fixed:
 ; MSX p02:$9C57. The queue advances once per directional simulation
 ; step. The satellite's visual pulse has a separate clock.
 lda options
 beq @done
 lda held
 and #15
 beq @done
 cmp #3
 beq @done
 cmp #12
 beq @done
 cmp #15
 beq @done
 ldx trail_index
 ldy trail_x,x
 lda shipx
 sta trail_x,x
 sty option_x
 ldy trail_y,x
 lda shipy
 sta trail_y,x
 sty option_y
 lda options
 cmp #2
 bcc @advance
 ldy trail_x+8,x
 lda option_x
 sta trail_x+8,x
 sty option_x+1
 ldy trail_y+8,x
 lda option_y
 sta trail_y+8,x
 sty option_y+1
@advance:
 inx
 txa
 and #7
 sta trail_index
@done:
 rts

option_trail_end:
