; p03:$AD1E: a grown stone aims at $40 + E111. p01:$6731 scales one of the
; 64 sine samples at $6853 by the speed into an 8.8 component, sine*speed*8/256.
; Y = sine index. A = low byte, n1_hi = high byte. Keeps X.
n1_stone_speed:
 lda s5_rank
 clc
 adc #N1_STONE_BASE
 sta n1_mul
n1_scale:
 lda n1_sine,y
 sta n1_lo
 lda #0
 ldy #8
 lsr n1_lo
@bit:
 bcc @skip
 clc
 adc n1_mul
@skip:
 ror a
 ror n1_lo
 dey
 bne @bit
 ldy #5
@shift:
 lsr a
 ror n1_lo
 dey
 bne @shift
 sta n1_hi
 lda n1_lo
 rts
