; Independent channel pointers and loop points from the source score.
music_step:
 lda ending_mode
 cmp #8
 bcs @story
 lda room
 cmp #SECOND_ROOM
 bcc @normal
 lda #END_CODE_BANK
 sta $9000
 jmp sequel_music
@story:
 cmp #9
 bne @intro
 ldx #END_CODE_BANK
 stx $9000
 jmp cin_audio_tick
@intro:
 lda brief_scene
 cmp #12
 beq @normal
 cmp #11
 bne @story_theme
 rts                     ; the launch follows the end of MSX request $3E
@story_theme:
 lda #0
 ldx #END_CODE_BANK
 stx $9000
 jmp fm_score_step
@normal:
 ldx room
 ldy cue_offset,x
@cue:
 lda distance_hi
 cmp cue_hi,y
 bcc @found
 bne @next
 lda distance
 cmp cue_lo,y
 bcc @found
@next:
 iny
 bne @cue
@found:
 lda #END_CODE_BANK
 sta $9000
 lda cue_track,y
 jmp campaign_step
music_selected:
 cmp track_id
 beq @play
 sta track_id
 tax
 lda track_bank,x
 sta music_bank
 sta $9000
 lda track_lo,x
 sta music_ptr
 lda track_hi,x
 sta music_ptr+1
 ldx #0
 ldy #0
@voice:
 lda (music_ptr),y
 sta sound_pos,x
 iny
 lda (music_ptr),y
 sta sound_pos_hi,x
 iny
 lda #0
 sta sound_left,x
 inx
 cpx #3
 bne @voice
@play:
 lda music_bank
 sta $9000
 ldx #0
@channel:
 lda sound_pos_hi,x
 beq @skip
 lda sound_left,x
 beq @read
 dec sound_left,x
 bne @skip
@read:
 lda sound_pos,x
 sta music_ptr
 lda sound_pos_hi,x
 sta music_ptr+1
 ldy #0
 lda (music_ptr),y
 bne @event
 iny
 lda (music_ptr),y
 pha
 iny
 lda (music_ptr),y
 sta sound_pos_hi,x
 sta music_ptr+1
 pla
 sta sound_pos,x
 sta music_ptr
 lda music_ptr+1
 bne @read
 lda #$ff
 jsr play_note
 jmp @skip
@event:
 sta sound_left,x
 iny
 lda (music_ptr),y
 jsr play_note
 clc
 lda sound_pos,x
 adc #2
 sta sound_pos,x
 bcc @skip
 inc sound_pos_hi,x
@skip:
 inx
 cpx #3
 bne @channel
 rts

play_note:
 sta audio_notes,x
 cmp #$ff
 beq @rest
 tay
 cpx #2
 beq @triangle
 cpx #1
 beq @pulse2
 lda #$b9
 sec
 sbc fade_level
 jsr music_write_0
 lda pulse_lo,y
 jsr music_write_2
 lda pulse_hi,y
 jsr music_write_3
 rts
@pulse2:
 lda #$76
 sec
 sbc fade_level
 jsr music_write_4
 lda pulse_lo,y
 jsr music_write_6
 lda pulse_hi,y
 jsr music_write_7
 rts
@triangle:
 lda #$ff
 jsr music_write_8
 lda triangle_lo,y
 jsr music_write_a
 lda triangle_hi,y
 jsr music_write_b
 rts
@rest:
 cpx #2
 beq @tri_off
 lda #$30
 cpx #1
 beq @p2_off
 jsr music_write_0
 rts
@p2_off:
 jsr music_write_4
 rts
@tri_off:
 lda #$80
 jsr music_write_8
 rts
