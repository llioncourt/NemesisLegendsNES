; The picture writer runs with interrupts disabled. During star motion, the
; movie NMI and raster IRQ stay mapped at $A000 while $C000 holds RC-764 data.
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
 lda gofer_on
 beq @done
 lda gofer_cut_id
 bne @done
 ldx #4
 ldy #4
 lda gofer_fly_active
 cmp #2
 bcc @restore
 ldy #9
@restore:
 lda #$3f
 sta $2006
 lda gofer_star_ink_slots,x
 sta $2006
 lda gofer_star_inks,y
 sta $2007
 dey
 dex
 bpl @restore
@done:
 rts
gofer_star_ink_slots:
 db $11,$15,$19,$1d,$13
gofer_star_inks:
 db GOFER_PILOT_INK_0,GOFER_PILOT_INK_1,GOFER_PILOT_INK_2,GOFER_PILOT_INK_3,GOFER_PILOT_INK_4
 db GOFER_TUNNEL_INK_0,GOFER_TUNNEL_INK_1,GOFER_TUNNEL_INK_2,GOFER_TUNNEL_INK_3,GOFER_TUNNEL_INK_4

; RC-764 p28:BC08 and BC12. Slots 0..23 carry visible stars. Slots 24..48
; stay hidden at Y=$FF. Their other three bytes hold the two fractions, the
; speed-table index and the counters, preserving flight RAM on Theater exit.
; Attribute bit 5 puts the stars behind the planet.
gofer_star_ram=$0261
gofer_star_seed=$02c1
gofer_star_delay=$02c2
gofer_star_size=$02c3
gofer_stars_tick:
 ldx #0
@move:
 lda $0200,x
 cmp #255
 beq @next
 ldy gofer_star_ram+2,x
 lda gofer_fly_active
 cmp #3
 beq @in
 clc
 lda gofer_star_ram,x
 adc gofer_star_dx,y
 sta gofer_star_ram,x
 lda $0203,x
 adc gofer_star_dxhi,y
 sta $0203,x
 sec
 sbc #8
 cmp #240
 bcs @remove
 clc
 lda gofer_star_ram+1,x
 adc gofer_star_dy,y
 sta gofer_star_ram+1,x
 lda $0200,x
 adc gofer_star_dyhi,y
 sta $0200,x
 sec
 sbc #16
 cmp #192
 bcc @size
 bcs @remove
@in:
 sec
 lda gofer_star_ram,x
 sbc gofer_star_dx,y
 sta gofer_star_ram,x
 lda $0203,x
 sbc gofer_star_dxhi,y
 sta $0203,x
 sec
 sbc #120
 cmp #16
 bcc @remove
 sec
 lda gofer_star_ram+1,x
 sbc gofer_star_dy,y
 sta gofer_star_ram+1,x
 lda $0200,x
 sbc gofer_star_dyhi,y
 sta $0200,x
 sec
 sbc #104
 cmp #16
 bcc @remove
@size:
 jsr gofer_star_shape
 jmp @next
@remove:
 lda #255
 sta $0200,x
@next:
 inx
 inx
 inx
 inx
 cpx #96
 bcs @emit
 jmp @move
@emit:
 dec gofer_star_delay
 bne @done
 ldx #0
@slot:
 lda $0200,x
 cmp #255
 beq @found
 inx
 inx
 inx
 inx
 cpx #96
 bcc @slot
 inc gofer_star_delay
 bne @done
@found:
 lda #3
 sta gofer_star_delay
 lda gofer_star_seed
 clc
 adc #1
 and #15
 sta gofer_star_seed
 tay
 sta gofer_star_ram+2,x
 lda #0
 sta gofer_star_ram,x
 sta gofer_star_ram+1,x
 lda gofer_fly_active
 cmp #3
 beq @edge
 lda #GOFER_STAR_X
 sta $0203,x
 lda #GOFER_STAR_Y+16
 bne @place
@edge:
 lda gofer_star_sx,y
 sta $0203,x
 lda gofer_star_sy,y
 clc
 adc #16
@place:
 sta $0200,x
 jsr gofer_star_shape
@done:
 lda #1
 sta gofer_oam_ready
 rts

gofer_star_shape:
 ldy #2
 lda $0200,x
 sec
 sbc #56                       ; original Y bounds shifted by the 16-line border
 cmp #112
 bcs @paint
 lda $0203,x
 sec
 sbc #48
 cmp #160
 bcs @paint
 dey
 lda $0200,x
 sec
 sbc #88
 cmp #48
 bcs @paint
 lda $0203,x
 sec
 sbc #80
 cmp #96
 bcs @paint
 dey
@paint:
 sty gofer_star_size
 ldy gofer_star_ram+2,x
 lda gofer_star_color,y
 cmp #4
 bcc @ink
 lda gofer_star_size
 clc
 adc #3
 sta gofer_star_size
 lda #0
@ink:
 ora #$20
 sta $0202,x
 ldy gofer_star_size
 lda gofer_star_tiles,y
 sta $0201,x
 rts
