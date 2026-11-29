s6_prepare_sky:
 ; The last field camera actually presented can be between simulation samples.
 lda visible_scroll
 and #7
 sta s6_sky_fine
 cmp #4
 lda visible_scroll
 php
 lsr a
 lsr a
 lsr a
 plp
 adc #0
 and #31
 sta s6_sky_start
 lda #0
 ldx #0
@clear:
 sta arena_scene,x
 sta arena_scene+$100,x
 sta arena_scene+$200,x
 inx
 bne @clear
 ldx #63
@tail:
 sta arena_scene+$300,x
 dex
 bpl @tail
 ldx #0
@copy:
 lda s6_sky_program,x
 sta forge_nt_copy,x
 lda s6_sky_program+256,x
 sta forge_nt_copy+256,x
 lda s6_sky_program+512,x
 sta forge_nt_copy+512,x
 inx
 bne @copy
 ldx #S6_LIST_TAIL-1
@list_tail:
 lda s6_sky_program+768,x
 sta forge_nt_copy+768,x
 dex
 bpl @list_tail
 lda s6_sky_fine
 clc
 adc #S6_SKY_TILE
 sta forge_nt_copy+S6_INKS+1
 adc #8
 sta forge_nt_copy+S6_INKS+3
 lda #<(forge_nt_copy+S6_INKS+4)
 sta arena_list
 lda #>(forge_nt_copy+S6_INKS+4)
 sta arena_list+1
 lda #0
 sta s6_column
@cell:
 lda s6_column
 clc
 adc s6_sky_start
 and #31
 tax
 lda s6_sky_hi,x
 ora #$78
 sta arena_art+1
 lda s6_sky_hi,x
 ora #$20
 ldy #1
 sta (arena_list),y
 lda s6_sky_lo,x
 ora s6_column
 sta arena_art
 ldy #6
 sta (arena_list),y
 txa
 and #1
 beq @a
 lda #$8c
 ldx forge_nt_copy+S6_INKS+3
 bne @write
@a:
 lda #$8e
 ldx forge_nt_copy+S6_INKS+1
@write:
 ldy #10
 sta (arena_list),y
 txa
 ldy #0
 sta (arena_art),y
 lda arena_list
 clc
 adc #13
 sta arena_list
 bcc @next
 inc arena_list+1
@next:
 inc s6_column
 lda s6_column
 cmp #32
 bcc @cell
 rts

s6_arm_shot:
 jsr s6_rng
 and #7
 clc
 adc s5_shoot_gap
 sta actor_timer,x
 rts
