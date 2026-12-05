; Both interrupts are disabled while the V5 sample bank is at $8000.
; $A000 keeps the video kernel. $C000 reads any frame, slab or glyph map.
late_movie:
 lda #$82
 sta $e000
 bit $2002
 lda #$20
 sta $2006
 lda #0
 sta $2006
 lda lat_film_directory+1
 sta lat_ptr
 lda lat_film_directory+2
 sta lat_ptr+1
 lda lat_film_directory
 bmi @slabs
 sta $9000
 jsr late_movie_packet
 jmp late_movie_ink
@slabs:
 and #$3f
 sta $9000
 ldy #3
 lda (lat_ptr),y
 sta lat_sign                 ; source caption index or $FF
 dey
 lda (lat_ptr),y
 sta lat_other+1
 dey
 lda (lat_ptr),y
 sta lat_other
 dey
 lda (lat_ptr),y
 sta lat_gx                   ; slab directory bank
 lda #0
 sta lat_gx+1                 ; byte offset into eight far pointers
@slab:
 lda lat_gx
 sta $9000
 ldy lat_gx+1
 lda (lat_other),y
 pha
 iny
 lda (lat_other),y
 sta lat_ptr
 iny
 lda (lat_other),y
 sta lat_ptr+1
 iny
 sty lat_gx+1
 pla
 sta $9000
 jsr late_movie_packet
 lda lat_gx+1
 cmp #24
 bne @slab
 lda lat_gx
 sta $9000
 clc
 lda lat_other
 adc #24
 sta lat_ptr
 lda lat_other+1
 adc #0
 sta lat_ptr+1
 jsr late_movie_ink
 lda lat_sign
 cmp #255
 bne @subtitle
 rts
@subtitle:
 ; RC-764 dialogue occupies rows 18-20. Only that raster band switches
 ; to the original font. The lower edge of the cockpit stays visible.
 ldx #0
 stx lat_ptr+1
 asl a
 rol lat_ptr+1
 clc
 adc lat_sign
 bcc @base
 inc lat_ptr+1
@base:
 clc
 adc #<GOFER_CAP_DIR
 sta lat_ptr
 lda lat_ptr+1
 adc #>GOFER_CAP_DIR
 sta lat_ptr+1
 lda #GOFER_CAP_BANK
 sta $9000
 ldy #0
 lda (lat_ptr),y
 pha
 iny
 lda (lat_ptr),y
 tax
 iny
 lda (lat_ptr),y
 sta lat_ptr+1
 stx lat_ptr
 pla
 sta $9000
 ldx #0
@font:
 jsr lat_film_get
 sta lat_film_pages+24,x
 inx
 cpx #4
 bne @font
 lda #$22
 sta $2006
 lda #$80
 sta $2006
 jsr lat_film_get
 ldx #96
@lower:
 sta $2007
 dex
 bne @lower
 lda #$23
 sta $2006
 lda #$e8
 sta $2006
 ldx #8
 lda #255
@attributes:
 sta $2007
 dex
 bne @attributes
 jsr lat_film_get
 sta lat_scratch
@line:
 jsr lat_film_get
 sta $2006
 jsr lat_film_get
 sta $2006
 jsr lat_film_get
 tax
@letter:
 jsr lat_film_get
 sta $2007
 dex
 bne @letter
 dec lat_scratch
 bne @line
 lda #$3f
 sta $2006
 lda #$0d
 sta $2006
 lda #$30
 sta $2007                    ; one-bit glyphs use colour 1
 rts

late_movie_packet:
 jsr lat_film_get
 beq @done
 bmi @literal
 tax
 jsr lat_film_get
@repeat:
 sta $2007
 dex
 bne @repeat
 jmp late_movie_packet
@literal:
 sec
 sbc #127
 tax
@bytes:
 jsr lat_film_get
 sta $2007
 dex
 bne @bytes
 jmp late_movie_packet
@done:
 rts
late_movie_ink:
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 ldx #16
@ink:
 jsr lat_film_get
 sta $2007
 dex
 bne @ink
 rts
