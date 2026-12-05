; Native RC-764 conductor. Each voice advances on its own PSG/SCC tick
; and has two 128-event histories, one for duration and one for pitch.
gs_blob=$7596
gs_bank=$7630
gs_pc_lo=$7640
gs_pc_hi=$7650
gs_run=$7660
gs_distance=$7670
gs_flags=$7680
gs_left=$7690
gs_left_hi=$7698
gs_tick=$76a0
gs_cursor=$76a8
gs_last=$76b0
gs_delta=$76b8
gs_active=$76c0
gs_deck=$76c8
gs_song=$76f8
gs_lane=$76f9
gs_count=$76fa
gs_head=$76fb
gs_request=$76fc
gs_hold=$76fd
gs_pitch=$76fe
gs_events=$7700

gofer_conductor:
 lda paused
 ora music_off
 beq @stage
 rts
@stage:
 ldx lat_stage
 cpx #4
 bne @course
 lda lat_boss_id
 cmp #11
 beq @first
 cmp #1
 beq @middle
 cmp #3
 beq @middle
 lda #10
 bne gofer_score_tick
@first:
 lda #11
 bne gofer_score_tick
@middle:
 lda #9
 bne gofer_score_tick
@course:
 ldy gofer_tune_offset-1,x
@choose:
 lda lat_scroll+1
 cmp gofer_tune_hi,y
 bcc @selected
 bne @advance
 lda lat_scroll
 cmp gofer_tune_lo,y
 bcc @selected
 beq @boundary
@advance:
 iny
 bne @choose
@boundary:
 ; p00:578B holds the current request on the boundary, then releases it.
 lda gs_song
 cmp #255
 bne gofer_score_tick
@selected:
 lda gofer_tune_request,y

gofer_score_tick:
 cmp #$53
 bne @score
 cmp gs_song
 beq @wave
 jsr gofer_quiet
 lda #$53
 sta gs_song
 lda #0
 sta gofer_voice_frame
@wave:
 lda #17
 jmp gofer_auxiliary
@score:
 cmp gs_song
 beq @play
 sta gs_request
 ldx #GOFER_SONG_COUNT-1
@lookup:
 cmp gofer_song_id,x
 beq @reset
 dex
 bpl @lookup
 rts
@reset:
 stx gs_count
 jsr gofer_quiet
 lda gs_request
 sta gs_song
 lda #1
 sta fm_active
 lda #0
 sta fade_level
 lda #15
 sta $4015
 jsr gofer_wr_presets
 ldx gs_count
 lda gofer_song_lo,x
 sta brief_ptr
 lda gofer_song_hi,x
 sta brief_ptr+1
 lda #<gs_deck
 sta brief_patch_ptr
 lda #>gs_deck
 sta brief_patch_ptr+1
 lda gofer_song_bank,x
 ldy #47
 ldx #GOFER_BANK
 jsr fixed_far_copy
 ldx #0
@voice:
 stx gs_lane
 lda #0
 sta gs_tick,x
 jsr gs_section
 ldx gs_lane
 inx
 cpx #8
 bcc @voice
@play:
 ldx #0
@lane:
 stx gs_lane
 lda gs_active,x
 beq @next
 lda gs_tick,x
 beq @event
 dec gs_tick,x
 bne @next
@event:
 lda gs_left,x
 ora gs_left_hi,x
 bne @read
 lda #3
 jsr gs_section
 ldx gs_lane
 lda gs_active,x
 bne @read
 lda #255
 jsr gofer_wr_note
 jmp @next
@read:
 lda #0
 sta lat_other
 txa
 clc
 adc #>gs_events
 sta lat_other+1
 jsr gs_value
 ldx gs_lane
 sta gs_tick,x
 lda #128
 sta lat_other
 txa
 ora #8
 tax
 jsr gs_value
 ldx gs_lane
 cmp #255
 beq @tone
 ldy gs_delta,x
 beq @remember
 clc
 adc gs_last,x
 and #127
@remember:
 sta gs_last,x
@tone:
 jsr gofer_wr_note
 ldx gs_lane
 lda gs_cursor,x
 clc
 adc #1
 and #127
 sta gs_cursor,x
 lda gs_left,x
 bne @dec
 dec gs_left_hi,x
@dec:
 dec gs_left,x
@next:
 ldx gs_lane
 inx
 cpx #8
 bcs @done
 jmp @lane
@done:
 rts

; A=0 for the initial section, 3 for the loop. Both establish a new
; history and delta origin exactly as they were encoded from the cartridge.
gs_section:
 sta gs_head
 txa
 asl a
 clc
 adc gs_lane
 asl a
 clc
 adc gs_head
 tay
 lda gs_deck+2,y
 bne @open
 sta gs_active,x
 rts
@open:
 lda gs_deck+1,y
 sta brief_ptr
 lda gs_deck+2,y
 sta brief_ptr+1
 lda #<gs_blob
 sta brief_patch_ptr
 lda #>gs_blob
 sta brief_patch_ptr+1
 lda gs_deck,y
 ldx #GOFER_BANK
 ldy #8
 jsr fixed_far_copy
 ldx gs_lane
 lda gs_blob
 sta gs_left,x
 lda gs_blob+1
 sta gs_left_hi,x
 lda gs_blob+2
 sta gs_delta,x
 lda gs_blob+3
 sta gs_bank,x
 lda gs_blob+4
 sta gs_pc_lo,x
 lda gs_blob+5
 sta gs_pc_hi,x
 lda gs_blob+6
 sta gs_bank+8,x
 lda gs_blob+7
 sta gs_pc_lo+8,x
 lda gs_blob+8
 sta gs_pc_hi+8,x
 lda #1
 sta gs_active,x
 lda #0
 sta gs_cursor,x
 sta gs_last,x
 sta gs_flags,x
 sta gs_flags+8,x
 sta gs_run,x
 sta gs_run+8,x
 rts

gs_value:
 lda gs_run,x
 bne @copy
 lsr gs_flags,x
 bne @flag
 jsr gofer_wr_score_byte
 sec
 ror a
 sta gs_flags,x
@flag:
 bcc @literal
 jsr gofer_wr_score_byte
 sta gs_distance,x
 jsr gofer_wr_score_byte
 sta gs_run,x
@copy:
 ldy gs_lane
 lda gs_cursor,y
 sec
 sbc gs_distance,x
 and #127
 tay
 lda (lat_other),y
 dec gs_run,x
 jmp @write
@literal:
 jsr gofer_wr_score_byte
@write:
 ldy gs_lane
 pha
 lda gs_cursor,y
 tay
 pla
 sta (lat_other),y
 rts
