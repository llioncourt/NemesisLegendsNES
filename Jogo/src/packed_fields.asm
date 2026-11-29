; Native map lookup. The short copies run in fixed PRG while $C000 selects
; the original dictionary page. Only unmodified cartridge bytes populate the cache.
packed_valid=$6ae0
packed_tags=$6ae1
packed_high=$6ae9
packed_bank=$6af1
packed_slot=$6af2
packed_index=$6af3
packed_bits=$6af4
packed_stripe=$6af5
packed_header=$6a90
packed_packet=$6aa0
packed_cache=$6b00

packed_column:
 lda world
 and #7
 tax
 stx packed_slot
 lda bit_masks,x
 and packed_valid
 beq @load
 lda packed_tags,x
 cmp world
 bne @load
 lda packed_high,x
 cmp world_hi
 bne @load
 jsr packed_point
 clc
 rts
@load:
 lda world
 sta packed_tags,x
 lda world_hi
 sta packed_high,x
 lda packed_valid
 ora bit_masks,x
 sta packed_valid
 ldx room
 lda room_sequence_lo,x
 sta seq_ptr
 lda room_sequence_hi,x
 sta seq_ptr+1
 lda world
 asl a
 lda world_hi
 rol a
 sta packed_index
 asl a
 clc
 adc packed_index
 clc
 adc seq_ptr
 sta seq_ptr
 bcc @directory
 inc seq_ptr+1
@directory:
 lda #<packed_header
 sta record_ptr
 lda #>packed_header
 sta record_ptr+1
 lda sequence_bank
 and #127
 ldy #2
 jsr packed_pull
 lda packed_header
 sta packed_bank
 lda world
 asl a
 clc
 adc packed_header+1
 sta seq_ptr
 lda packed_header+2
 adc #0
 sta seq_ptr+1
 ldy #1
 lda packed_bank
 jsr packed_pull
 lda packed_header
 sta seq_ptr
 lda packed_header+1
 sta seq_ptr+1
 lda #<packed_packet
 sta record_ptr
 ldy #37
 lda packed_bank
 jsr packed_pull
 lda packed_packet
 sta seq_ptr
 lda packed_packet+1
 sta seq_ptr+1
 ldx packed_slot
 jsr packed_point
 ldy #31
 lda packed_bank
 jsr packed_pull
 lda #0
 sta packed_stripe
 ldx #6
 ldy #0
@group:
 sty packed_index
 ldy packed_stripe
 lda packed_packet+2,y
 sta packed_bits
 ldy packed_index
@bit:
 lsr packed_bits
 bcc @unchanged
 lda packed_packet,x
 sta (record_ptr),y
 inx
@unchanged:
 iny
 tya
 and #7
 bne @bit
 inc packed_stripe
 cpy #32
 bcc @group
 clc
 rts
packed_point:
 txa
 asl a
 asl a
 asl a
 asl a
 asl a
 sta record_ptr
 lda #>packed_cache
 sta record_ptr+1
 rts
