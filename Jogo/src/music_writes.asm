; The music clock always runs. A borrowed APU lane receives SFX until release.
music_write_0:
 sta music_shadow+$0
 pha
 lda fx_owner+0
 beq @free
 pla
 rts
@free:
 pla
 sta $4000
 rts
music_write_2:
 sta music_shadow+$2
 pha
 lda fx_owner+0
 beq @free
 pla
 rts
@free:
 pla
 sta $4002
 rts
music_write_3:
 sta music_shadow+$3
 pha
 lda fx_owner+0
 beq @free
 pla
 rts
@free:
 pla
 sta $4003
 rts
music_write_4:
 sta music_shadow+$4
 pha
 lda fx_owner+1
 beq @free
 pla
 rts
@free:
 pla
 sta $4004
 rts
music_write_6:
 sta music_shadow+$6
 pha
 lda fx_owner+1
 beq @free
 pla
 rts
@free:
 pla
 sta $4006
 rts
music_write_7:
 sta music_shadow+$7
 pha
 lda fx_owner+1
 beq @free
 pla
 rts
@free:
 pla
 sta $4007
 rts
music_write_8:
 sta music_shadow+$8
 pha
 lda fx_owner+2
 beq @free
 pla
 rts
@free:
 pla
 sta $4008
 rts
music_write_a:
 sta music_shadow+$a
 pha
 lda fx_owner+2
 beq @free
 pla
 rts
@free:
 pla
 sta $400a
 rts
music_write_b:
 sta music_shadow+$b
 pha
 lda fx_owner+2
 beq @free
 pla
 rts
@free:
 pla
 sta $400b
 rts
music_write_c:
 sta music_shadow+$c
 pha
 lda fx_owner+3
 beq @free
 pla
 rts
@free:
 pla
 sta $400c
 rts
music_write_e:
 sta music_shadow+$e
 pha
 lda fx_owner+3
 beq @free
 pla
 rts
@free:
 pla
 sta $400e
 rts
music_write_f:
 sta music_shadow+$f
 pha
 lda fx_owner+3
 beq @free
 pla
 rts
@free:
 pla
 sta $400f
 rts
