; $6Exx is volatile cartridge RAM. Timers use one tick per audio refresh.
campaign_song=$6ef4
campaign_goal=$6ef5
fade_tick=$6ef6
fade_level=$6ef7
kgc_patch=$6ef8
kgc_noise=$6ef9
kgc_gain=$6eb0
kgc_saved_gain=$6eb8
kgc_last_noise=$6ec0

campaign_step:
 sta fm_requested
 lda music_override
 cmp #$ff
 beq @field
 sta campaign_goal
 jmp @switch
@field:
 lda campaign_song
 cmp #$ff
 beq @first
 lda fade_tick
 bne @pending
 lda death
 ora secret_run
 bne @play
 lda fm_requested
 cmp campaign_song
 beq @play
 sta campaign_goal
 ldx fm_active
 beq @switch
 lda fm_highpos
 beq @switch
 lda #FADE_PERIOD
 sta fade_tick
@pending:
 lda fm_highpos
 beq @switch
 dec fade_tick
 bne @play
 inc fade_level
 lda fade_level
 cmp #FADE_STEPS
 bcs @switch
 lda #FADE_PERIOD
 sta fade_tick
 jsr kgc_restore_levels
 jmp @play
@first:
 lda fm_requested
 sta campaign_goal
@switch:
 lda campaign_goal
 sta campaign_song
 lda #0
 sta fade_level
 sta fade_tick
@play:
 ldx campaign_song
 lda campaign_fm,x
 cmp #$ff
 beq @silent
 jmp fm_score_step
@silent:
 jsr field_mute_music
 lda #0
 sta fm_active
 rts

; KGC lanes carry their own patch and attenuation. The noise macro shares
; the first PSG lane with pitched drum strikes, as in the disk arrangement.
kgc_attack:
 lda kgc_patch
 sta kgc_gain,x
 lda kgc_noise
 cpx #0
 bne @sound
 sta kgc_last_noise
@sound:
 jsr kgc_level
 lda fm_pitch
 cpx #3
 bcs @expansion
 sta audio_notes,x
 cmp #$ff
 beq @sustain
 tay
 cpx #0
 bne @second
 lda pulse_lo,y
 jsr music_write_2
 lda pulse_hi,y
 jsr music_write_3
 rts
@second:
 cpx #1
 bne @triangle
 lda pulse_lo,y
 jsr music_write_6
 lda pulse_hi,y
 jsr music_write_7
 rts
@triangle:
 lda triangle_lo,y
 jsr music_write_a
 lda triangle_hi,y
 jsr music_write_b
@sustain:
 rts
@expansion:
 jmp fm_set_pitch

kgc_level:
 lda kgc_gain,x
 and #15
 clc
 adc fade_level
 cmp #16
 bcc @gain
 lda #15
@gain:
 tay
 cpx #3
 bcc @apu
 sta fm_value
 lda kgc_gain,x
 and #$f0
 ora fm_value
 pha
 txa
 clc
 adc #$30-3
 sta fm_dest
 pla
 jmp fm_write
@apu:
 eor #15
 sta fm_value
 cpx #0
 bne @other
 lda kgc_last_noise
 bpl @noise_off
 and #15
 jsr music_write_e
 lda #8
 jsr music_write_f
 lda fm_value
@noise_off:
 ora #$30
 jsr music_write_c
 lda fm_value
 ldy fm_pitch
 cpy #$ff
 bne @p0
 lda #0
@p0:
 ora #$b0
 jsr music_write_0
 rts
@other:
 ldy fm_pitch
 cpy #$ff
 bne @p1
 lda #0
@p1:
 cpx #1
 bne @tri
 ora #$70
 jsr music_write_4
 rts
@tri:
 cmp #1
 lda #$80
 bcc @linear
 lda #$ff
@linear:
 jsr music_write_8
 rts

kgc_restore_levels:
 lda fm_song
 cmp #KGC_FIRST
 bcc @done
 ldx #7
@voice:
 lda audio_notes,x
 sta fm_pitch
 jsr kgc_level
 dex
 bpl @voice
@done:
 rts
