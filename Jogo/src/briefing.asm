; The first game's bonus screen leads into the international Nemesis 2 story.
; The gallery is driven by the same per-panel clock operands as the MSX code.
brief_step:
 lda ending_mode
 cmp #8
 beq @story
 lda pressed
 and #$90
 bne @start
 dec ending_time
 beq @continue_11
 jmp @done
@continue_11:
@start:
 lda cin_preview
 beq @chapter_title
 jmp theater_next_bridge
@chapter_title:
 lda #8
 sta ending_mode
 lda #10                 ; international chapter crest before the original narrative
 sta brief_scene
 jmp brief_open_scene
@story:
 lda brief_scene
 cmp #12
 bne @regular
 jmp theater_escape_bridge
@regular:
 lda cin_preview
 beq @run
 lda pressed
 and #$40
 beq @run
 jmp cin_finish_preview_bridge
@run:
 jsr bridge_motion
 lda pressed
 and #$10
 beq @advance_button
 lda brief_scene
 cmp #11
 beq @end_story
 jmp @launch
@advance_button:
 lda pressed
 and #$80
 bne @next_scene
 lda brief_clock
 bne @decrement
 lda brief_clock+1
 beq @next_scene
 dec brief_clock+1
@decrement:
 dec brief_clock
 lda brief_clock
 ora brief_clock+1
 bne @animate
@next_scene:
 ldx brief_scene
 cpx #10
 bne @last_panel
 lda cin_preview
 beq @prologue
 jmp theater_next_bridge
@prologue:
 lda #0
 sta brief_scene
 jmp brief_open_scene
@last_panel:
 cpx #11
 beq @end_story
 cpx #9
 beq @launch
 inc brief_scene
 jmp brief_open_scene
@launch:
 lda cin_preview
 beq @pilot
 jmp theater_next_bridge
@pilot:
 jmp cin_pilot_bridge
@end_story:
 jmp brief_complete
@animate:
 lda brief_pending
 beq @choose
 jmp brief_fill
@choose:
 ldx brief_scene
 cpx #7
 bne @other_scene
 jmp brief_map_step
@other_scene:
 cpx #9
 beq @portrait
 cpx #10
 beq @crest
 cpx #1
 beq @lights
 cpx #6
 bne @done
 lda ticks
 and #7
 bne @done
 lda brief_target
 cmp brief_first+7
 bcs @done
 clc
 adc #1
 cmp brief_first+7
 bcs @done
 jmp brief_queue
@portrait:
 lda ticks
 and #7
 bne @done
 lda brief_target
 clc
 adc #1
 cmp brief_first+10
 bcs @done
 jmp brief_queue
@crest:
 lda ticks
 and #7
 bne @done
 lda brief_target
 clc
 adc #1
 cmp brief_first+11
 bcs @done
 jmp brief_queue
@lights:
 lda ticks
 and #7
 bne @done
 lda brief_target
 cmp #3
 beq @dark
 lda #3
 bne @queue
@dark:
 lda #2
@queue:
 jmp brief_queue
@done:
 rts

brief_open_scene:
 ldx brief_scene
 bne @start
 lda cin_japanese
 beq @start
 jmp cin_intro_bridge
@start:
 lda brief_dur_lo,x
 sta brief_clock
 lda brief_dur_hi,x
 sta brief_clock+1
 lda brief_first,x
 jmp brief_load

brief_chart_count=$60e
brief_route_pos=$60f
brief_map_step:
 lda ticks
 and #7
 beq @step
 rts
@step:
 ldx #0
 ldy brief_route_pos
 cpy #30
 bcs @lights
 ; English keeps the same chart during the Japanese-only intermediate captions.
 cpy #12
 bcc @route
 lda brief_clock+1
 cmp #6
 bcs @lights
@route:
 lda brief_nav_hi,y
 sta brief_buffer,x
 inx
 lda brief_nav_lo,y
 sta brief_buffer,x
 inx
 lda brief_nav_tile,y
 sta brief_buffer,x
 inx
 inc brief_route_pos
@lights:
 lda #0
 sta brief_last
 lda ticks
 and #16
 beq @dark
 lda #5
@dark:
 sta bridge_age
 lda #0
 sta bridge_dirty
@label:
 ldy brief_last
 lda brief_lamp_hi,y
 sta brief_buffer,x
 inx
 lda brief_lamp_lo,y
 sta brief_buffer,x
 inx
 tya
 clc
 adc bridge_age
 tay
 lda brief_lamp_pixels,y
 sta brief_buffer,x
 inx
 inc brief_last
 lda brief_last
 cmp #5
 beq @another
 cmp #10
 bne @check
@another:
 clc
 lda bridge_age
 adc #5
 sta bridge_age
@check:
 lda brief_last
 cmp #15
 bcc @label
 lda #15
 cpx #45
 beq @publish
 lda #16
@publish:
 sta brief_chart_count
 rts
brief_lamp_lo:
 db $85,$86,$87,$88,$89,$ea,$eb,$ec,$ed,$ee,$38,$39,$3a,$3b,$3c
brief_lamp_hi:
 db $21,$21,$21,$21,$21,$21,$21,$21,$21,$21,$21,$21,$21,$21,$21
brief_lamp_pixels = brief_light_0

brief_complete:
 lda cin_preview
 beq @campaign
 jmp theater_next_bridge
@campaign:
 jsr unlock_second
 lda #SECOND_ROOM
 sta room
 sta room_reached
 ldx player
 sta pilot_room,x
 lda #0
 sta cin_trophy
 sta cin_trophy+1
 sta cin_award
 sta p7_ret,x
 sta cam
 sta cam_hi
 sta pilot_cp,x
 sta pilot_cp+2,x
 jsr save_progress
 jmp enter_room
