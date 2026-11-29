; Original USA meter and score layout, PRG $88B6/$88F6/$892C/$89E3.
build_meter:
 lda #0
 sta hud_dirty
 ldx #5
@slot:
 lda #0
 cpx #1
 bne @double
 lda missile_level
 cmp #2
 bcs @owned
@double:
 cpx #2
 bne @laser
 lda weapon
 cmp #3
 beq @owned
@laser:
 cpx #3
 bne @option
 lda laser_level
 cmp #2
 bcs @owned
@option:
 cpx #4
 bne @shield
 lda options
 cmp #2
 bcs @owned
@shield:
 cpx #5
 bne @label
 lda shield
 bne @owned
@label:
 txa
 asl a
 asl a
 clc
 adc #1
 bne @choice
@owned:
 lda #63                 ; four blank framed tiles from packet $19
@choice:
 sta hud_tmp
 txa
 clc
 adc #1
 cmp power_meter
 bne @placed
 lda hud_tmp
 cmp #63
 bcc @bright
 lda #67
 bne @keep
@bright:
 clc
 adc #24
@keep:
 sta hud_tmp
@placed:
 txa
 asl a
 asl a
 tay
 lda hud_tmp
 sta hud_row,y
 clc
 adc #1
 sta hud_row+1,y
 adc #1
 sta hud_row+2,y
 adc #1
 sta hud_row+3,y
 dex
 bpl @slot
 ldx #27
 lda #0
@clear:
 sta hud_stats,x
 dex
 bpl @clear
 lda #59
 sta hud_stats
 ldx player
 lda life,x
 ldy #49
@tens:
 cmp #10
 bcc @units
 sec
 sbc #10
 iny
 bne @tens
@units:
 clc
 adc #49
 sta hud_stats+2
 cpy #49
 beq @pilot
 sty hud_stats+1
@pilot:
 txa
 clc
 adc #50
 sta hud_stats+6
 lda #60
 sta hud_stats+7
 lda #61
 sta hud_stats+18
 lda #62
 sta hud_stats+19
 ldx #2
@compare:
 lda score_bcd,x
 cmp high_bcd,x
 bcc @numbers
 bne @new_high
 dex
 bpl @compare
 bmi @numbers
@new_high:
 ldx #2
@save:
 lda score_bcd,x
 sta high_bcd,x
 dex
 bpl @save
@numbers:
 lda #49
 sta hud_stats+9
 sta hud_stats+21
 ldx #2
 ldy #0
@score:
 lda score_bcd,x
 jsr hud_bcd
 sta hud_stats+11,y
 lda hud_tmp
 sta hud_stats+10,y
 lda high_bcd,x
 jsr hud_bcd
 sta hud_stats+23,y
 lda hud_tmp
 sta hud_stats+22,y
 iny
 iny
 dex
 bpl @score
 ; Translate logical Gradius glyphs once while forming the two HUD rows.
 ldx #23
@meter_ids:
 ldy hud_row,x
 lda hud_glyph_ids,y
 sta hud_row,x
 dex
 bpl @meter_ids
 ldx #27
@stats_ids:
 ldy hud_stats,x
 lda hud_glyph_ids,y
 sta hud_stats,x
 dex
 bpl @stats_ids
 lda #1
 sta hud_pending
 rts
hud_bcd:
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 clc
 adc #49
 sta hud_tmp
 pla
 and #15
 clc
 adc #49
 rts
