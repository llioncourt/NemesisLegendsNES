; Runs from the resident bank during title, flight and scene bank changes.
ending_nmi:
 lda ending_mode
 cmp #8
 bcc @first_game
 jmp brief_nmi
@first_game:
 bit $2002
 lda ready
 bne @tick
 jmp @scroll
@tick:
 lda #0
 sta $2003
 lda object_page
 sta $4014
 lda ending_patch
 bne @paint
 jmp @scroll
@paint:
 ldx #0
 stx ending_patch
 cmp #4
 beq @text
 cmp #2
 beq @meter
 cmp #3
 beq @erase_meter
 jsr paint_planet
 jmp @scroll
@text:
 ldx ending_char
 dex
 lda ending_text_hi,x
 sta $2006
 lda ending_text_lo,x
 sta $2006
 lda ending_text_tile,x
 sta $2007
 jmp @scroll
@erase_meter:
 lda #$3f
 sta $2006
 lda #1
 sta $2006
 lda #$30
 sta $2007
 sta $2007
 sta $2007
 lda #$23
 sta $2006
 lda #$64
 sta $2006
 ldx #24
 lda #0
@erase:
 sta $2007
 dex
 bne @erase
 jmp @scroll
@meter:
 lda #$23
 sta $2006
 lda #$64
 sta $2006
 ldx #0
@stripe:
 txa
 lsr a
 lsr a
 cmp ending_phase
 bne @off
 txa
 clc
 adc #24
 tay
 jmp @ink
@off:
 txa
 tay
@ink:
 lda ending_meter,y
 sta $2007
 inx
 cpx #24
 bne @stripe
@scroll:
 lda #END_BG+3
 jsr pause_bg_page
 sta $b010
 bit $2002
 lda #$a0
 sta $2000
 lda #0
 sta $2005
 sta $2005
 sta ready
 lda #$1e
 sta $2001
 rts

paint_planet:
 lda ending_mode
 cmp #4
 bcc @active
 lda #4
 bne @picture
@active:
 lda ending_phase
 cmp #4
 bcc @picture
 lda #4
@picture:
 asl a
 asl a
 asl a
 asl a
 tax
 lda #$0e
 sta temp_nmi
 ldy #4
@row:
 lda #$21
 sta $2006
 lda temp_nmi
 sta $2006
 lda ending_mode
 cmp #4
 bcs @blank
 lda ending_planet,x
 sta $2007
 lda ending_planet+1,x
 sta $2007
 lda ending_planet+2,x
 sta $2007
 lda ending_planet+3,x
 sta $2007
 jmp @advance
@blank:
 lda #0
 sta $2007
 sta $2007
 sta $2007
 sta $2007
@advance:
 txa
 clc
 adc #4
 tax
 lda temp_nmi
 clc
 adc #32
 sta temp_nmi
 dey
 bne @row
 lda ending_mode
 cmp #4
 bcs @done
 lda ending_phase
 asl a
 tax
 lda #$23
 sta $2006
 lda #$d3
 sta $2006
 lda ending_attributes,x
 sta $2007
 lda ending_attributes+1,x
 sta $2007
@done:
 rts
temp_nmi=$86
