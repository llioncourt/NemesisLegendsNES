; Two decompressed eight-column groups. The same volatile 1 KiB is borrowed
; by the Forge menu, which clears packed_valid before returning to flight.
packed_run=$6a00
packed_valid=$6ae0
packed_tag=$6ae1
packed_high=$6ae3
packed_mode=$6ae5
packed_slot=$6ae7
packed_page=$6ae8
packed_count=$6ae9
packed_input=$6aea
packed_src=$6aeb
packed_group=$6aec
packed_ghi=$6aed
packed_header=$6a90
packed_cache=$6b00

packed_column:
 lda packed_valid
 bne @lookup
 ldx #packed_decoder_end-packed_decoder-1
@install:
 lda packed_decoder,x
 sta packed_run,x
 dex
 bpl @install
 lda #255
 sta packed_high
 sta packed_high+1
 lda #1
 sta packed_valid
@lookup:
 lda world_hi
 sta packed_ghi
 lda world
 lsr packed_ghi
 ror a
 lsr packed_ghi
 ror a
 lsr packed_ghi
 ror a
 sta packed_group
 and #1
 tax
 stx packed_slot
 lda packed_group
 cmp packed_tag,x
 bne @fill
 lda packed_ghi
 cmp packed_high,x
 beq @select
@fill:
 lda packed_group
 sta packed_tag,x
 asl a
 sta seq_ptr
 lda packed_ghi
 sta packed_high,x
 rol a
 sta seq_ptr+1
 lda seq_ptr
 clc
 adc packed_group
 sta seq_ptr
 lda seq_ptr+1
 adc packed_ghi
 sta seq_ptr+1
 ldx room
 lda seq_ptr
 clc
 adc room_sequence_lo,x
 sta seq_ptr
 lda seq_ptr+1
 adc room_sequence_hi,x
 sta seq_ptr+1
 lda #<packed_header
 sta record_ptr
 lda #>packed_header
 sta record_ptr+1
 lda sequence_bank
 and #127
 ldy #2
 jsr packed_pull
 lda packed_header+1
 sta seq_ptr
 lda packed_header+2
 sta seq_ptr+1
 ldx packed_slot
 txa
 clc
 adc #$68
 sta packed_run+packed_literal-packed_decoder+2
 sta packed_run+packed_prior-packed_decoder+2
 sta packed_run+packed_match-packed_decoder+2
 sta packed_run+packed_raw-packed_decoder+2
 jsr packed_run
@select:
 ldx packed_slot
 txa
 clc
 adc #$68
 sta seq_ptr+1
 lda world
 and #7
 sta packed_group
 asl a
 asl a
 asl a
 asl a
 asl a
 sta record_ptr
 lda packed_mode,x
 cmp #2
 beq @transpose
 lda seq_ptr+1
 sta record_ptr+1
 clc
 rts
@transpose:
 lda #0
 sta seq_ptr
 lda #>packed_cache
 sta record_ptr+1
 ldx record_ptr
 ldy packed_group
@row:
 lda (seq_ptr),y
 sta packed_cache,x
 inx
 tya
 clc
 adc #8
 tay
 bcc @row
 clc
 rts

; Position-independent native code while the mapper exposes the selected
; compressed stream at $C000. The four absolute operands select the cache.
packed_decoder:
 lda packed_header
 sta $9000
 ldy #0
 lda (seq_ptr),y
 sta packed_mode,x
 inc seq_ptr
 bne packed_lz_source
 inc seq_ptr+1
packed_lz_source:
 ldx #0
 cmp #0
 bne packed_lz_command
packed_lz_raw_loop:
 lda (seq_ptr),y
packed_raw:
 sta $6800,x
 iny
 inx
 bne packed_lz_raw_loop
 beq packed_lz_done
packed_lz_command:
 lda (seq_ptr),y
 iny
 cmp #128
 bcs packed_lz_backref
 sta packed_count
packed_lz_literal_loop:
 lda (seq_ptr),y
packed_literal:
 sta $6800,x
 iny
 inx
 dec packed_count
 bpl packed_lz_literal_loop
 cpx #0
 bne packed_lz_command
 beq packed_lz_done
packed_lz_backref:
 sec
 sbc #125
 sta packed_count
 txa
 sec
 sbc (seq_ptr),y
 sec
 sbc #1
 sta packed_src
 iny
 sty packed_input
 ldy packed_src
packed_lz_match_loop:
packed_prior:
 lda $6800,y
packed_match:
 sta $6800,x
 iny
 inx
 dec packed_count
 bne packed_lz_match_loop
 ldy packed_input
 cpx #0
 bne packed_lz_command
packed_lz_done:
 lda #P2_BOSS_BANK
 sta $9000
 rts
packed_decoder_end:
