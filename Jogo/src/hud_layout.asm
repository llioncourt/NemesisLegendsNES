; Gradius II (Famicom) panel: row 28 holds the lives and the meter, row 29 the
; score line. Tile numbers are those of the resident Gradius II bank $1A
; ($C0-$C9 digits, $E4 lives icon, hud_slot_tiles for the meter cells).
; As in Gradius II, the selected slot alternates between its label and the
; lit box every eight video frames.
hud_phase=$6eec
build_meter:
 lda power_meter
 beq @phase                  ; nothing selected: the panel does not blink
 lda video_frame
 and #8
@phase:
 cmp hud_phase
 beq @steady
 sta hud_phase
 lda hud_dirty
 beq @meter                  ; a blink step redraws only the meter cells
 bne @build
@steady:
 lda hud_dirty
 bne @build
 rts
@build:
 lda #$e4                    ; lives icon, then two digits as in Gradius II
 sta hud_row
 lda #0
 sta hud_row+3
 ldx player
 lda life,x
 ldy #$c0
@tens:
 cmp #10
 bcc @units
 sbc #10
 iny
 bne @tens
@units:
 ora #$c0
 sta hud_row+2
 sty hud_row+1
 ldx #27
@line:
 lda hud_line,x
 sta hud_stats,x
 dex
 bpl @line
 lda player
 clc
 adc #$c1
 sta hud_stats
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
 ldx #2
 ldy #0
@score:
 lda score_bcd,x
 jsr hud_bcd
 sta hud_stats+5,y
 lda hud_tmp
 sta hud_stats+4,y
 lda high_bcd,x
 jsr hud_bcd
 sta hud_stats+23,y
 lda hud_tmp
 sta hud_stats+22,y
 iny
 iny
 dex
 bpl @score
@meter:
 lda #0
 sta hud_dirty
 ldx #5
@slot:
 txa                         ; the slot's own label
 cpx #1
 bne @double
 ldy missile_level
 cpy #2
 bcs @owned
@double:
 cpx #2
 bne @laser
 ldy weapon
 cpy #3
 beq @owned
@laser:
 cpx #3
 bne @option
 ldy laser_level
 cpy #2
 bcs @owned
@option:
 cpx #4
 bne @shield
 ldy options
 cpy #2
 bcs @owned
@shield:
 cpx #5
 bne @choice
 ldy shield
 beq @choice
@owned:
 lda #6                      ; empty frame
@choice:
 sta hud_tmp
 inx
 cpx power_meter
 bne @placed
 lda hud_phase
 beq @placed
 lda #7                      ; lit box
 sta hud_tmp
@placed:
 dex
 txa
 asl a
 asl a
 tay
 lda hud_tmp
 asl a
 asl a
 tax
 lda hud_slot_tiles,x
 sta hud_row+4,y
 lda hud_slot_tiles+1,x
 sta hud_row+5,y
 lda hud_slot_tiles+2,x
 sta hud_row+6,y
 lda hud_slot_tiles+3,x
 sta hud_row+7,y
 tya
 lsr a
 lsr a
 tax
 dex
 bpl @slot
 lda #1
 sta hud_pending
 rts
hud_bcd:
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 ora #$c0
 sta hud_tmp
 pla
 and #15
 ora #$c0
 rts
