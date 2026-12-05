; A field fits in one mapper window. Six directly addressed blocks rebuild a
; column in WRAM. Cache tags include both bytes of the world position.
packed_run=$6a00
packed_header=$6b00
packed_valid=$6b18
packed_room_tag=$6b19
packed_tag=$6b20
packed_high=$6b30
packed_band=$6b40
packed_nibbles=$6b41
packed_out_row=$6b47
packed_mapped=$6b48

packed_column:
 lda packed_valid
 beq @install
 lda room
 cmp packed_room_tag
 beq @lookup
@install:
 ldx #0
@copy:
 lda packed_decoder,x
 sta packed_run,x
 inx
 cpx #packed_decoder_end-packed_decoder
 bne @copy
 ldx #15
 lda #255
@invalidate:
 sta packed_high,x
 dex
 bpl @invalidate
 ldx room
 stx packed_room_tag
 lda room_sequence_lo,x
 sta seq_ptr
 lda room_sequence_hi,x
 sta seq_ptr+1
 clc
 lda seq_ptr
 adc #24
 sta packed_run+packed_slice_lo-packed_decoder+1
 lda seq_ptr+1
 adc #0
 sta packed_run+packed_slice_hi-packed_decoder+1
 lda #<packed_header
 sta record_ptr
 lda #>packed_header
 sta record_ptr+1
 lda sequence_bank
 and #127
 sta packed_mapped
 ldy #23
 jsr packed_pull
 ldx #1
@operands:
 lda packed_header,x
 sta packed_run+packed_dirlo-packed_decoder+1,x
 lda packed_header+2,x
 sta packed_run+packed_dirhi-packed_decoder+1,x
 lda packed_header+20,x
 sta packed_run+packed_attr-packed_decoder+1,x
 dex
 bpl @operands
 lda #1
 sta packed_valid
@lookup:
 lda world
 and #15
 tax
 asl a
 asl a
 asl a
 asl a
 asl a
 sta record_ptr
 lda #$68
 adc #0
 sta record_ptr+1
 lda world
 cmp packed_tag,x
 bne @fill
 lda world_hi
 cmp packed_high,x
 bne @fill
 clc
 rts
@fill:
 lda world
 sta packed_tag,x
 lda world_hi
 sta packed_high,x
 lda world
 and #3
 asl a
 asl a
 tax
 lda packed_header+4,x
 sta packed_run+packed_vlo-packed_decoder+1
 lda packed_header+5,x
 sta packed_run+packed_vlo-packed_decoder+2
 lda packed_header+6,x
 sta packed_run+packed_vhi-packed_decoder+1
 lda packed_header+7,x
 sta packed_run+packed_vhi-packed_decoder+2
 lda packed_header+22
 sta seq_ptr
 lda packed_header+23
 beq @overlay
 clc
 adc world_hi
@overlay:
 sta seq_ptr+1
 lda packed_mapped
 jmp packed_run

packed_decoder:
 sta $9000
 lda #0
 ldx seq_ptr+1
 beq @extra
 ldy world
 lda (seq_ptr),y
@extra:
 ldy #31
 sta (record_ptr),y
 lda world_hi
 lsr a
 lda world
 ror a
 sta packed_out_row
 lda world_hi
 lsr a
 lsr a
 ror packed_out_row
 ldy packed_out_row
packed_dirlo:
 lda $ffff,y
 sta packed_run+packed_strip-packed_decoder+1
packed_dirhi:
 lda $ffff,y
 sta packed_run+packed_strip-packed_decoder+2
 ldy #0
 sty packed_band
 sty packed_out_row
packed_each_band:
 ldy packed_band
packed_strip:
 lda $ffff,y
 tax
 tya
 clc
 adc #25
 tay
packed_attr:
 lda $ffff,x
 sta (record_ptr),y
packed_vlo:
 lda $ffff,x
 sta seq_ptr
 lda packed_run+packed_vhi-packed_decoder+2
 beq packed_slice_id
packed_vhi:
 lda $ffff,x
 sta seq_ptr+1
 jmp packed_run+packed_slice_ready-packed_decoder
packed_slice_id:
 ; Up to 256 five-byte slices use byte IDs. Two larger fields keep words.
 sta seq_ptr+1
 lda seq_ptr
 asl a
 rol seq_ptr+1
 asl a
 rol seq_ptr+1
 clc
 adc seq_ptr
 bcc packed_slice_base
 inc seq_ptr+1
packed_slice_base:
 clc
packed_slice_lo:
 adc #$ff
 sta seq_ptr
 lda seq_ptr+1
packed_slice_hi:
 adc #$ff
 sta seq_ptr+1
packed_slice_ready:
 ldy #4
 lda (seq_ptr),y
 ldx packed_band
 sta packed_nibbles,x
 ; The input slice always has four names, including the two implicit rows
 ; of the final block. The collision bytes overwrite those two output cells.
 ldx #0
packed_tiles:
 txa
 tay
 lda (seq_ptr),y
 ldy packed_out_row
 sta (record_ptr),y
 inc packed_out_row
 inx
 cpx #4
 bne packed_tiles
 inc packed_band
 lda packed_band
 cmp #6
 bcc packed_each_band
 ldx #0
 ldy #22
packed_walls:
 lda packed_nibbles+1,x
 asl a
 asl a
 asl a
 asl a
 ora packed_nibbles,x
 sta (record_ptr),y
 iny
 inx
 inx
 cpx #6
 bne packed_walls
 lda #P2_BOSS_BANK
 sta $9000
 clc
 rts
packed_decoder_end:
