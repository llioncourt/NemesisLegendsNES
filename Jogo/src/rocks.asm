; MSX Nemesis stage 2. Column byte 31 selects the three native $44 masks.
; The mutable bits follow the two physical nametables for this flight.
rock_bits=$6300
rock_lo=$6100
rock_hi=$6200
rock_head=$7140
rock_tail=$7141
rock_cell=$7142
rock_bit=$7143
rock_row=$7144
rock_col=$7145

rock_reset:
 lda #0
 sta rock_head
 sta rock_tail
 ldx #0
@clear:
 sta rock_bits,x
 inx
 cpx #192
 bne @clear
 rts

rock_new_column:
 ldy room
 cpy #P2_ROOM
 bne @prior
 lda world
 and #63
 tay
 lda world_hi
 lsr a
 lda world
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 clc
 adc #1
 cmp p2_ringtag,y
 beq @finish
 sta p2_ringtag,y
 jmp @reset
@prior:
 cpy #6
 beq @reset
 cpy #1
 bne @finish
@reset:
 ldy world
 tya
 and #63
 tay
 lda #0
 sta rock_bits,y
 sta rock_bits+64,y
 sta rock_bits+128,y
@finish:
 rts

; X = tile row; world and record_ptr come from field_wall.
rock_solid:
 stx rock_row
 lda temp
 sta rock_bit
 txa
 and #$18
 asl a
 asl a
 asl a
 sta rock_cell
 lda world
 and #63
 ora rock_cell
 tay
 sty rock_cell
 lda rock_bits,y
 and rock_bit
 bne @empty
 sec
 rts
@empty:
 clc
 rts

; Return carry if the shared laser path can continue through this cell.
rock_break:
 ldy room
 cpy #P2_ROOM
 bne @first
 lda #PLANET_SCENE
 sta $9000
 jsr p2_break_mask
 jmp @test
@first:
 cpy #6
 bne @other
 lda #SEVENTH_BANK
 sta $9000
 ldy s7_frag_index
 ldx rock_row
 jsr s7_break_mask
 jmp @test
@other:
 ldy #31
 lda (record_ptr),y
 tay
 ldx rock_row
 cpx #8
 bcs @mid
 lda rock_native_0,y
 jmp @test
@mid:
 cpx #16
 bcs @high
 lda rock_native_1,y
 jmp @test
@high:
 lda rock_native_2,y
@test:
 and rock_bit
 beq @solid
 ldx rock_head
 inx
 cpx rock_tail
 beq @solid
 ldy rock_cell
 lda rock_bits,y
 ora rock_bit
 sta rock_bits,y
 lda world
 clc
 adc field_bias
 and #63
 sta rock_col
 and #32
 lsr a
 lsr a
 lsr a
 ora #$20
 sta rock_hi,x
 lda rock_row
 clc
 adc #4
 lsr a
 lsr a
 lsr a
 ora rock_hi,x
 sta rock_hi,x
 lda rock_row
 clc
 adc #4
 asl a
 asl a
 asl a
 asl a
 asl a
 sta rock_lo,x
 lda rock_col
 and #31
 ora rock_lo,x
 sta rock_lo,x
 ldy room
 cpy #P2_ROOM
 beq @queue_empty
 lda #0
 sta sc5_queue_value,x
@queue_empty:
 stx rock_head
 ldy room
 cpy #6
 bne @stone
 inc fx_request+SND_04
 sec
 rts
@stone:
 inc fx_request+SND_05
 sec
 rts
@solid:
 clc
 rts

rock_paint:
 lda rock_tail
 cmp rock_head
 beq @done
 lda #$a0
 sta $2000
 ldx #0
@next:
 ldy rock_tail
 iny
 lda rock_hi,y
 sta $2006
 lda rock_lo,y
 sta $2006
 lda room
 cmp #P2_ROOM
 bne @queued
 lda #0
 beq @paint
@queued:
 lda sc5_queue_value,y
@paint:
 sta $2007
 sty rock_tail
 cpy rock_head
 beq @done
 inx
 cpx #8
 bcc @next
@done:
 rts
