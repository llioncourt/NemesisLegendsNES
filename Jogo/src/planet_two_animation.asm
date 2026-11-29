; Animated stones share their base rock collision bits. Each native tick changes
; one type in all three screen bands. Assemble its visible writes before NMI.
p2_anim_pending=$7138
p2_anim_clock=$7b40
p2_anim_state=$7b41
p2_anim_cursor=$7b45
p2_anim_class=$7b49
p2_anim_min=$7b4a
p2_anim_max=$7b4b
p2_anim_i=$7b4c
p2_anim_n=$7b4d
p2_anim_x=$7b4e
p2_anim_y=$7b4f
p2_anim_phys=$7b50
p2_anim_bits=$7b51
p2_anim_band=$7b52
p2_colptr=$82
p2_rowptr=$84
p2_outptr=$88

p2_anim_reset:
 lda #0
 sta p2_anim_clock
 sta p2_anim_pending
 ldx #3
@states:
 lda #0
 sta p2_anim_cursor,x
 lda p2_initial,x
 sta p2_anim_state,x
 dex
 bpl @states
 lda #<arena_commands
 sta p2_outptr
 lda #>arena_commands
 sta p2_outptr+1
 ldx #P2_ANIM_MAX
@template:
 ldy #14
@instruction:
 lda p2_write_cell,y
 sta (p2_outptr),y
 dey
 bpl @instruction
 jsr p2_next_instruction
 dex
 bne @template
 rts
p2_write_cell:
 db $a9,0,$8d,6,$20,$a9,0,$8d,6,$20,$a9,0,$8d,7,$20
p2_initial:
 db 0,5,10,15
p2_next_instruction:
 lda p2_outptr
 clc
 adc #15
 sta p2_outptr
 bcc @done
 inc p2_outptr+1
@done:
 rts

p2_anim_column:
 lda world
 sec
 sbc #<P2_ANIM_FIRST
 sta p2_anim_x
 lda world_hi
 sbc #>P2_ANIM_FIRST
 bne @done
 lda p2_anim_x
 cmp #P2_ANIM_LAST-P2_ANIM_FIRST+1
 bcs @done
 ldx #21
@row:
 txa
 lsr a
 lsr a
 lsr a
 sta p2_anim_band
 asl a
 asl a
 tay
 lda column,x
 cmp p2_anim_source,y
 beq @first
 cmp p2_anim_source+1,y
 beq @second
 cmp p2_anim_source+2,y
 beq @third
 cmp p2_anim_source+3,y
 bne @next
 ldy #3
 bne @resolve
@third:
 ldy #2
 bne @resolve
@second:
 ldy #1
 bne @resolve
@first:
 ldy #0
@resolve:
 lda p2_anim_state,y
 asl a
 adc p2_anim_state,y
 adc p2_anim_band
 tay
 lda p2_anim_tile,y
 sta column,x
@next:
 dex
 bpl @row
@done:
 rts

p2_anim_prepare:
 lda p2_anim_clock
 clc
 adc #1
 and #15
 sta p2_anim_clock
 lsr a
 lsr a
 tax
 stx p2_anim_class
 lda p2_anim_clock
 sta p2_anim_state,x
 ; Relative columns fit in a byte over the entire destructible region.
 lda cam
 sec
 sbc #<P2_ANIM_FIRST
 sta p2_anim_min
 lda cam_hi
 sbc #>P2_ANIM_FIRST
 beq @window
 bpl @none
 lda p2_anim_min
 clc
 adc #32
 bcc @none
 sta p2_anim_max
 lda #0
 sta p2_anim_min
 jmp @seek
@window:
 lda p2_anim_min
 cmp #P2_ANIM_LAST-P2_ANIM_FIRST+1
 bcs @none
 clc
 adc #32
 bcc @bound
 lda #255
@bound:
 sta p2_anim_max
@seek:
 lda p2_acol_lo,x
 sta p2_colptr
 lda p2_acol_hi,x
 sta p2_colptr+1
 lda p2_arow_lo,x
 sta p2_rowptr
 lda p2_arow_hi,x
 sta p2_rowptr+1
 lda p2_anim_count,x
 sta p2_anim_n
 ldy p2_anim_cursor,x
@behind:
 cpy p2_anim_n
 bcs @none
 lda (p2_colptr),y
 cmp p2_anim_min
 bcs @start
 iny
 bne @behind
@none:
 rts
@start:
 tya
 sta p2_anim_cursor,x
 lda #<arena_commands
 sta p2_outptr
 lda #>arena_commands
 sta p2_outptr+1
@each:
 cpy p2_anim_n
 bcc @in_table
 jmp @publish
@in_table:
 lda p2_anim_max
 cmp (p2_colptr),y
 bcs @visible
 jmp @publish
@visible:
 sty p2_anim_i
 lda (p2_colptr),y
 clc
 adc #<P2_ANIM_FIRST
 sta p2_anim_x
 and #63
 tax
 lda p2_anim_x
 clc
 adc field_bias
 and #63
 sta p2_anim_phys
 lda (p2_rowptr),y
 sta p2_anim_y
 and #7
 tay
 lda bit_masks,y
 sta p2_anim_bits
 lda p2_anim_y
 lsr a
 lsr a
 lsr a
 tay
 lda p2_mask_base,y
 sta p2_anim_band
 txa
 ora p2_anim_band
 tax
 lda rock_bits,x
 and p2_anim_bits
 bne @next
 ; Physical nametable; the field begins on NES row four.
 lda p2_anim_y
 clc
 adc #4
 lsr a
 lsr a
 lsr a
 ora #$20
 ldx p2_anim_phys
 cpx #32
 bcc @upper
 ora #4
@upper:
 ldy #1
 sta (p2_outptr),y
 dey
 lda #$a9
 sta (p2_outptr),y
 lda p2_anim_y
 clc
 adc #4
 asl a
 asl a
 asl a
 asl a
 asl a
 sta p2_anim_band
 txa
 and #31
 ora p2_anim_band
 ldy #6
 sta (p2_outptr),y
 lda p2_anim_y
 lsr a
 lsr a
 lsr a
 sta p2_anim_band
 lda p2_anim_clock
 asl a
 adc p2_anim_clock
 adc p2_anim_band
 tay
 lda p2_anim_tile,y
 ldy #11
 sta (p2_outptr),y
 jsr p2_next_instruction
@next:
 ldy p2_anim_i
 iny
 jmp @each
@publish:
 ldy #0
 lda #$60
 sta (p2_outptr),y
 lda #1
 sta p2_anim_pending
 rts
p2_mask_base:
 db 0,64,128
