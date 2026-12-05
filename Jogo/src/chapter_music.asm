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
 bne @select
 jmp @tick
@select:
 lda #1
 sta fm_active
 lda room
 cmp #28
 bcc @reset_chip
 lda ending_mode
 bne @reset_chip
 ; The playfield IRQ controls one-screen mirroring here. Key off each FM
 ; voice without changing the live CIRAM selection between raster splits.
 ldx #4
@key_off:
 txa
 ora #$20
 sta fm_dest
 lda #0
 jsr fm_write
 dex
 bpl @key_off
 jmp @pick_song
@reset_chip:
 lda #$c0                 ; reset FM with both horizontal scroll pages distinct
 sta $e000
 and #$bf
 sta $e000
@pick_song:
 lda fm_requested
 sta fm_song
 tay
 lda brief_patch_ptr
 pha
 lda brief_patch_ptr+1
 pha
 lda fm_dir_lo,y
 sta brief_ptr
 lda fm_dir_hi,y
 sta brief_ptr+1
 lda #<fm_bank
 sta brief_patch_ptr
 lda #>fm_bank
 sta brief_patch_ptr+1
 lda fm_dir_bank,y
 ldx #END_CODE_BANK
 ldy #23
 jsr fixed_far_copy
 pla
 sta brief_patch_ptr+1
 pla
 sta brief_patch_ptr
 ldx #7
 lda #0
@lanes:
 sta fm_ticks,x
 dex
 bpl @lanes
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
 cpy #LAT_MUSIC_FIRST
 bcs @legacy
 jsr kgc_attack
 jmp @next
@legacy:
 cpx #3
 bcs @expansion
 jsr chapter_note
 jmp @next
@expansion:
 jsr fm_set_pitch
@next:
 inx
 cpx #8
 bne @lane
 rts

chapter_note:
 include "apu_note.asm"

fm_return_lo=$6e90
fm_return_hi=$6e98
fm_saved_return=$6ea0

; A zero duration is a jump/end (high byte $C0..$DF/$00), a phrase
; call ($40..$5F), or the end of a literal-only phrase ($01).
fm_control:
 cmp #1
 beq @return
 cmp #$40
 bcc @jump
 cmp #$60
 bcs @jump
 ora #$80
 pha
 lda fm_lowpos,x
 clc
 adc #3
 sta fm_return_lo,x
 lda fm_highpos,x
 adc #0
 sta fm_return_hi,x
 pla
@jump:
 sta fm_highpos,x
 lda fm_pitch
 sta fm_lowpos,x
 rts
@return:
 lda fm_return_lo,x
 sta fm_lowpos,x
 lda fm_return_hi,x
 sta fm_highpos,x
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
