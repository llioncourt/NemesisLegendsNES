 sta audio_notes,x
 cmp #$ff
 beq @rest
 tay
 cpx #2
 beq @triangle
 cpx #1
 beq @pulse2
 lda #$b9
 sec
 sbc fade_level
 jsr music_write_0
 lda pulse_lo,y
 jsr music_write_2
 lda pulse_hi,y
 jsr music_write_3
 rts
@pulse2:
 lda #$76
 sec
 sbc fade_level
 jsr music_write_4
 lda pulse_lo,y
 jsr music_write_6
 lda pulse_hi,y
 jsr music_write_7
 rts
@triangle:
 lda #$ff
 jsr music_write_8
 lda triangle_lo,y
 jsr music_write_a
 lda triangle_hi,y
 jsr music_write_b
 rts
@rest:
 cpx #2
 beq @tri_off
 lda #$30
 cpx #1
 beq @p2_off
 jsr music_write_0
 rts
@p2_off:
 jsr music_write_4
 rts
@tri_off:
 lda #$80
 jsr music_write_8
 rts
