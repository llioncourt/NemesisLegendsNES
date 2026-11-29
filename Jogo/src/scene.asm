make_pause_oam:
 lda video_frame
 sta pause_epoch
 ldx power_meter
 lda room
 cmp #P6_ROOM
 beq @crystal
 cmp #P5_ROOM
 bne @layout
 lda p4_phase
 cmp #3
 bcs @layout
@crystal:
 ldx #0
@layout:
 ldy pause_layout,x
 lda pause_pages,y
 sta pause_chr
 tya
 asl a
 asl a
 clc
 adc pause_layout,x
 tax
 ldy #0
@letters:
 lda #115
 sta pause_oam,y
 lda pause_tiles,x
 sta pause_oam+1,y
 lda #0
 sta pause_oam+2,y
 tya
 asl a
 clc
 adc #108
 sta pause_oam+3,y
 inx
 iny
 iny
 iny
 iny
 cpy #20
 bne @letters
 ldx #0
@scene:
 lda $0200,x
 sta pause_oam+20,x
 inx
 cpx #236
 bne @scene
 lda ending_mode
 cmp #2
 bcs @show
 lda #1
 sta hud_pending
@show:
 lda #>pause_oam
 sta object_page
 rts
