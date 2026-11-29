; Source lanes 0–2 drive the NES APU. Source lanes 3–7 use five VRC7 voices.
; Each lane preserves its own sequence, release times and loop pointer.
fm_active=$740
fm_song=$741
fm_bank=$742
fm_lowpos=$74a
fm_highpos=$752
fm_ticks=$75a
fm_requested=$762
fm_event=$763
fm_pitch=$764
fm_saved_lane=$765
fm_dest=$766
fm_value=$767

fm_score_step:
 sta fm_requested
 lda fm_active
 beq @select
 lda fm_requested
 cmp fm_song
 beq @tick
@select:
 lda #1
 sta fm_active
 lda #$c0                 ; reset FM with both horizontal scroll pages distinct
 sta $e000
 and #$bf
 sta $e000
 lda fm_requested
 sta fm_song
 asl a
 asl a
 asl a
 tay
 ldx #0
@lanes:
 lda fm_song
 cmp #32
 bcc @first_directory
 lda fm_banks+256,y
 sta fm_bank,x
 lda fm_ptr_lo+256,y
 sta fm_lowpos,x
 lda fm_ptr_hi+256,y
 jmp @lane_pointer
@first_directory:
 lda fm_banks,y
 sta fm_bank,x
 lda fm_ptr_lo,y
 sta fm_lowpos,x
 lda fm_ptr_hi,y
@lane_pointer:
 sta fm_highpos,x
 lda #0
 sta fm_ticks,x
 iny
 inx
 cpx #8
 bne @lanes
 lda #0
 sta kgc_last_noise
 lda #$30
 jsr music_write_c
 lda #15
 sta $4015
 ldx #0
@instrument:
 txa
 ora #$30
 sta fm_dest
 lda fm_presets,x
 jsr fm_write
 inx
 cpx #5
 bne @instrument
@tick:
 ldx #0
@lane:
 lda fm_highpos,x
 beq @next
 lda fm_ticks,x
 beq @fetch
 dec fm_ticks,x
 bne @next
@fetch:
 jsr fm_read_event
 lda fm_event
 bne @attack
 lda fm_highpos,x
 bne @fetch
 lda #15
 sta kgc_patch
 lda #0
 sta kgc_noise
 lda #$ff
 sta fm_pitch
 bne @tone
@attack:
 sta fm_ticks,x
 lda fm_pitch
@tone:
 ldy fm_song
 cpy #KGC_FIRST
 bcc @legacy
 jsr kgc_attack
 jmp @next
@legacy:
 cpx #3
 bcs @expansion
 jsr play_note
 jmp @next
@expansion:
 jsr fm_set_pitch
@next:
 inx
 cpx #8
 bne @lane
 rts

fm_set_pitch:
 sta audio_notes,x
 sta fm_pitch
 stx fm_saved_lane
 txa
 sec
 sbc #3
 tax
 ora #$20
 sta fm_dest
 lda #0
 jsr fm_write
 ldy fm_pitch
 cpy #$ff
 beq @restore
 txa
 ora #$10
 sta fm_dest
 lda fm_low,y
 jsr fm_write
 txa
 ora #$20
 sta fm_dest
 lda fm_high,y
 jsr fm_write
@restore:
 ldx fm_saved_lane
 rts

; Three NOPs after address select; nine iterations after data (>42 cycles).
fm_write:
 sta fm_value
 lda fm_dest
 sta $9010
 nop
 nop
 nop
 lda fm_value
 sta $9030
 tya
 pha
 ldy #9
@wait:
 dey
 bne @wait
 pla
 tay
 rts
fm_presets:
 db $12,$83,$44,$24,$67

cin_audio_tick:
 lda cin_track
 cmp #$ff
 beq @done
 jsr fm_score_step
 ldy cin_radio
 beq @done
 lda cin_radio_lane0-1,y
 cmp #$fe
 beq @fm
 ldx #0
 jsr play_note
@fm:
 ldy cin_radio
 lda cin_radio_lane3-1,y
 cmp #$fe
 beq @step
 ldx #3
 jsr fm_set_pitch
@step:
 inc cin_radio
 lda cin_radio
 cmp #CIN_RADIO_LENGTH+1
 bcc @done
 lda #0
 sta cin_radio
@done:
 rts
