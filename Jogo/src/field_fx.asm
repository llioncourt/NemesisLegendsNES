; Compiled register events run on the video clock, independently of game speed.
field_audio:
 lda cin_preview
 beq @field
 rts
@field:
 lda #15
 sta $4015
 lda lava_on
 beq @stop_rumble
 lda fx_owner+3
 bne @pending
 lda #1
 sta fx_request+SND_0F
 bne @pending
@stop_rumble:
 lda fx_owner+3
 cmp #SND_0F+1
 bne @pending
 lda #<fx_end
 sta fx_sound_l+3
 lda #>fx_end
 sta fx_sound_h+3
 lda #1
 sta fx_left+3
@pending:
 jsr fx_tick_channels
 jmp field_visual_tick

fx_preview:
 lda #15
 sta $4015
 jsr fx_tick_channels
 lda fx_owner
 ora fx_owner+1
 ora fx_owner+2
 ora fx_owner+3
 rts

fx_tick_channels:
 ldx #0
@requests:
 lda fx_request,x
 beq @next_request
 lda #0
 sta fx_request,x
 stx fx_command
 txa
 asl a
 asl a
 sta fx_table_index
 ldy #0
@allocate:
 ldx fx_table_index
 lda fx_sound_hi,x
 beq @skip_lane
 lda fx_command
 clc
 adc #1
 cmp fx_owner,y
 bcc @skip_lane
 sta fx_owner,y
 lda fx_sound_hi,x
 sta fx_sound_h,y
 lda fx_sound_lo,x
 sta fx_sound_l,y
 lda #1
 sta fx_left,y
@skip_lane:
 inc fx_table_index
 iny
 cpy #4
 bne @allocate
 ldx fx_command
@next_request:
 inx
 cpx #SOUND_COUNT
 bne @requests
 ldx #0
@lane:
 lda fx_owner,x
 beq @skip_lane_tick
 dec fx_left,x
 beq @due
@skip_lane_tick:
 jmp @next
@due:
 stx fx_lane
 lda fx_sound_l,x
 sta fx_stream
 lda fx_sound_h,x
 sta fx_stream+1
 ldy #0
 lda (fx_stream),y
 beq @release
 sta fx_left,x
 iny
 lda (fx_stream),y
 tax
 lda fx_format_lo,x
 sta fx_format
 lda fx_format_hi,x
 sta fx_format+1
 lda #2
 sta fx_read_cursor
 ldy #0
@write:
 lda (fx_format),y
 bmi @advance
 iny
 sty fx_format_pos
 sta fx_reg
 lda fx_lane
 asl a
 asl a
 ora fx_reg
 tax
 ldy fx_read_cursor
 lda (fx_stream),y
 sta $4000,x
 inc fx_read_cursor
 ldy fx_format_pos
 bne @write
@advance:
 ldx fx_lane
 lda fx_stream
 clc
 adc fx_read_cursor
 sta fx_sound_l,x
 lda fx_stream+1
 adc #0
 sta fx_sound_h,x
 jmp @next
@release:
 lda #0
 sta fx_owner,x
 ; $4003/$4007 reset phase. Restore only the lane whose effect ended.
 txa
 asl a
 asl a
 tay
 lda music_off
 ora shown_menu
 ora paused
 beq @song
 lda #$30
 cpx #2
 bne @mute
 lda #$80
@mute:
 sta $4000,y
 jmp @next
@song:
 lda music_shadow+1,y
 sta $4001,y
 lda music_shadow+2,y
 sta $4002,y
 lda music_shadow+3,y
 sta $4003,y
 lda music_shadow,y
 sta $4000,y
@next:
 inx
 cpx #4
 beq @visuals
 jmp @lane
@visuals:
 rts

field_visual_tick:
 ldx #12
@age:
 lda blast_age,x
 beq @skip
 cpx #12
 bne @decrement
 ldy big_destroyed
 beq @decrement
 cmp big_display_age
 bne @skip
 cmp #1
 bne @decrement
 ldy big_final_frame
 bne @skip
@decrement:
 dec blast_age,x
@skip:
 dex
 bpl @age
 lda big_tail
 beq @done
 dec big_tail
 lda big_tail
 cmp #BLAST_LENGTH_2+2
 beq @core
 ldy #4
@cue:
 cmp big_burst_time,y
 beq @side
 dey
 bpl @cue
 rts
@side:
 lda boss_x
 clc
 adc big_burst_x,y
 bcc @x
 lda #254
@x:
 sta fx_x
 lda boss_y
 clc
 adc big_burst_y,y
 sta fx_y
 inc fx_request+SND_08
 lda #3
 jmp blast_spawn
@core:
 inc big_hull_gone
 jsr arena_moved
 jmp blast_core
@done:
 rts
; The surrounding bursts start on the intact hull. The six native core
; frames take over its center after the surrounding structure breaks.
big_burst_time:
 db 74,65,55,46,39
big_burst_x:
 db 14,61,82,28,69
big_burst_y:
 db 31,15,45,48,28

field_draw_blasts:
 lda #0
 sta big_draw_age
 ldx #12
@slot:
 lda blast_age,x
 beq @skip
 lda oam_full
 bne @done
 stx fx_cursor
 ldy blast_kind,x
 lda blast_lengths,y
 sec
 sbc blast_age,x
 ; Divide age (0..29) by the five NTSC refreshes in Gradius $AE9E.
 ldy #0
@frame:
 cmp #5
 bcc @pose
 sbc #5
 iny
 bne @frame
@pose:
 tya
 ldy blast_kind,x
 clc
 adc blast_start,y
 tay
 lda blast_frames,y
 clc
 adc fx_pose_base
 tay
 lda blast_lo,y
 sta shape_ptr
 lda blast_hi,y
 sta shape_ptr+1
 lda blast_x,x
 sta obj_x
 lda blast_y,x
 sta obj_y
 jsr draw_shape_ptr
 ldx fx_cursor
 cpx #12
 bne @skip
 lda blast_age+12
 sta big_draw_age
 lda big_final_frame
 cmp #1
 bne @skip
 lda blast_age+12
 cmp #6
 bcs @skip
 lda #$80
 sta big_final_frame
@skip:
 dex
 bpl @slot
@done:
 rts
blast_start:
 db 0,6,12,18
fx_end:
 db 0
