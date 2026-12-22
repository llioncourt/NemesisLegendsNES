; Shot speeds that follow E111 (s5_rank). p01:$6731 scales one of the 64
; sine samples at $6853 by the speed into an 8.8 component, sine*speed*8/256.
s6_velocity_tag=$573          ; rank + 1 of the table below
s6_velocity_lo=$6d80          ; the two field velocity tables follow the beam state
s6_velocity_hi=$6dc0

; p01:$661C: aimed hostile shots fly at min($50 + 2*E111, $60). Rebuilt only
; when the rank changes; fields 1-4 and 6-8 read it through bolt_component.
n1_velocity:
 lda s5_rank
 tay
 iny
 cpy s6_velocity_tag
 beq @done
 sty s6_velocity_tag
 asl a
 adc #N1_BOLT_BASE
 cmp #N1_BOLT_CAP
 bcc @speed
 lda #N1_BOLT_CAP
@speed:
 sta n1_mul
 ldx #63
@entry:
 txa
 tay
 jsr n1_scale
 sta s6_velocity_lo,x
 lda n1_hi
 sta s6_velocity_hi,x
 dex
 bpl @entry
@done:
 rts

; Y = sine index, n1_mul = speed. A = low byte, n1_hi = high byte. Keeps X.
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

; Negates A:n1_hi when Y is not zero.
n1_sign:
 cpy #0
 beq @done
 eor #$ff
 clc
 adc #1
 sta n1_lo
 lda n1_hi
 eor #$ff
 adc #0
 sta n1_hi
 lda n1_lo
@done:
 rts

; p01:$6C57: the moai rings (MSX type $0E) fly at $60 + 2*E111, with no cap.
; X = the bolt that fire_typed has just aimed.
n1_ring_speed:
 lda s5_rank
 asl a
 adc #N1_RING_BASE
 sta n1_mul
 ldy bolt_angle
 jsr n1_scale
 ldy bolt_sign_y
 jsr n1_sign
 sta bolt_dy,x
 lda n1_hi
 sta bolt_dy_hi,x
 lda #63
 sec
 sbc bolt_angle
 tay
 jsr n1_scale
 ldy bolt_sign_x
 jsr n1_sign
 sta bolt_dx,x
 lda n1_hi
 sta bolt_dx_hi,x
 rts

; p03:$AD1E: a grown stone aims at $40 + E111. Y = sine index.
n1_stone_speed:
 lda s5_rank
 clc
 adc #N1_STONE_BASE
 sta n1_mul
 jmp n1_scale

; p03:$AAF0: a planted walker shoots every $3C - 2*E111 frames. X = slot.
n1_walker_clock:
 lda s5_rank
 asl a
 eor #$ff
 sec
 adc #N1_WALKER_FIRE
 sta n1_fire,x
 rts
