; The first chapter's native ending. Position, individual shapes and score text
; come from the MSX commands. No frame sequence or video is played from PRG.
ending_mode=$59a
ending_time=$59b
ending_phase=$59c
ending_patch=$59d
ending_char=$59e
ending_rng=$59f
ending_rate=$5a0
ending_speed=$5a1
ending_frac=$5a2
ending_vel_frac=$5a3
debris_type=$600
debris_x=$620
debris_y=$640
debris_fx=$660
debris_fy=$680
debris_age=$6a0
debris_vx=$6c0
debris_vxh=$6e0
debris_vy=$700
debris_vyh=$720

start_ending:
 lda ending_track
 sta music_override
 lda #0
 sta advance
 sta boss
 sta fort_state
 sta capsule
 sta options
 sta arm_sequence_on
 sta laser_on
 sta death
 sta ending_frac
 sta ending_vel_frac
 ldx #11
@clear:
 sta enemy,x
 dex
 bpl @clear
 ldx #8
@shots:
 sta shots,x
 dex
 bpl @shots
 jsr bolts_clear
 lda #3
 sta ending_speed
 lda #1
 sta ending_mode
 rts

ending_step:
 lda ending_mode
 cmp #9
 bne @legacy
 jmp cin_tick_bridge
@legacy:
 cmp #7
 bcc @first_game
 jmp brief_step
@first_game:
 cmp #1
 bne @scene
 lda ending_vel_frac
 clc
 adc #$40
 sta ending_vel_frac
 bcc @fly
 inc ending_speed
@fly:
 lda ending_frac
 clc
 adc ending_vel_frac
 sta ending_frac
 lda shipx
 adc ending_speed
 bcs @scene_start
 cmp #240
 bcs @scene_start
 sta shipx
 rts
@scene_start:
 jmp ending_screen
@scene:
 cmp #2
 bne @planet
 dec ending_rate
 bne @particles
 lda #3
 sta ending_rate
 jsr create_debris
 dec ending_time
 bne @particles
 inc ending_mode
 lda ending_track+2
 sta music_override
 lda #16
 sta ending_time
 lda #1
 sta ending_phase
 sta ending_patch
@particles:
 jmp move_debris
@planet:
 cmp #3
 bne @meter
 jsr move_debris
 dec ending_time
 bne @done
 lda #16
 sta ending_time
 inc ending_phase
 lda #1
 sta ending_patch
 lda ending_phase
 cmp #4
 bcc @done
 inc ending_mode
 lda ending_track+3
 sta music_override
 lda #0
 sta ending_phase
 lda #64
 sta ending_time
@done:
 rts
@meter:
 cmp #4
 bne @black
 jsr move_debris
 dec ending_time
 bne @done
 inc ending_phase
 ldx ending_phase
 cpx #6
 bcs @blackout
 lda ending_meter_time,x
 sta ending_time
 lda #2
 sta ending_patch
 rts
@blackout:
 inc ending_mode
 lda #72                   ; $20 plus $28 in the original two hold states
 sta ending_time
 lda #3
 sta ending_patch
 rts
@black:
 cmp #5
 bne @text
 dec ending_time
 bne @done
 inc ending_mode
 lda ending_track+4
 sta music_override
 lda #0
 sta ending_char
 lda #1
 sta ending_time
 rts
@text:
 cmp #6
 bne @done
 dec ending_time
 bne @done
 ldx ending_char
 cpx #END_GLYPHS
 bcs @award
 lda ending_text_delay,x
 sta ending_time
 lda #4
 sta ending_patch
 inc ending_char
 rts
@award:
 lda cin_preview
 bne @hold
 lda score_bcd+2
 clc
 adc #5
 sta temp
 and #15
 cmp #10
 bcc @score
 clc
 lda temp
 adc #6
 sta temp
@score:
 lda temp
 cmp #$a0
 bcc @write
 sec
 sbc #$a0
@write:
 sta score_bcd+2
@hold:
 lda #180
 sta ending_time
 inc ending_mode
 rts

ending_screen:
 jsr blank_field
 sta $4015
 sta ready
 sta column_flag
 sta ending_phase
 sta ending_patch
 sta ending_char
 ldx #31
@empty:
 sta debris_type,x
 dex
 bpl @empty
 lda #END_BG
 sta $a000
 clc
 adc #1
 sta $a010
 adc #1
 sta $b000
 adc #1
 sta $b010
 lda #END_SPRITES
 sta $c000
 clc
 adc #1
 sta $c010
 adc #1
 sta $d000
 adc #1
 sta $d010
 bit $2002
 lda #$20
 sta $2006
 lda #0
 sta $2006
 ldy #4
 ldx #0
@blank:
 sta $2007
 inx
 bne @blank
 dey
 bne @blank
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 ldx #0
@palette:
 lda ending_palette,x
 sta $2007
 inx
 cpx #16
 bne @palette
 lda #$0f
 sta $2007
 lda #END_INK
 sta $2007
 lda #192
 sta ending_time
 lda #3
 sta ending_rate
 lda #$5d
 sta ending_rng
 lda #2
 sta ending_mode
 lda ending_track+1
 sta music_override
 lda #7
 sta $4015
 lda #1
 sta ending_patch
 sta ready
 sta room_loaded
 bit $2002
 lda #$a0
 sta $2000
 rts

ending_random:
 lda ending_rng
 lsr a
 bcc @store
 eor #$b8
@store:
 sta ending_rng
 rts

create_debris:
 ldx #31
@slot:
 lda debris_type,x
 beq @spawn
 dex
 bpl @slot
 rts
@spawn:
 jsr ending_random
 and #31
 tay
 and #16
 sta debris_type,x
 inc debris_type,x
 lda #128
 sta debris_x,x
 lda #56
 sta debris_y,x
 lda #0
 sta debris_fx,x
 sta debris_fy,x
 sta debris_age,x
 jsr ending_random
 clc
 adc debris_dx,y
 sta debris_vx,x
 lda debris_dxh,y
 adc #0
 sta debris_vxh,x
 jsr ending_random
 clc
 adc debris_dy,y
 sta debris_vy,x
 lda debris_dyh,y
 adc #0
 sta debris_vyh,x
 rts

move_debris:
 ldx #31
@loop:
 lda debris_type,x
 beq @next
 inc debris_age,x
 lda debris_fx,x
 clc
 adc debris_vx,x
 sta debris_fx,x
 lda debris_x,x
 adc debris_vxh,x
 cmp #248
 bcs @off
 sta debris_x,x
 lda debris_fy,x
 clc
 adc debris_vy,x
 sta debris_fy,x
 lda debris_y,x
 adc debris_vyh,x
 cmp #192
 bcs @off
 sta debris_y,x
 jmp @next
@off:
 lda #0
 sta debris_type,x
@next:
 dex
 bpl @loop
 rts

ending_draw:
 ldy #0
 lda ending_mode
 cmp #5
 bcs @hide
 ldx #31
@next:
 lda debris_type,x
 beq @skip
 cmp #1
 bne @two
 lda debris_age,x
 cmp #36
 bcs @frame3
 cmp #24
 bcs @frame2
 cmp #12
 bcs @frame1
 bcc @frame0
@two:
 lda debris_age,x
 cmp #96
 bcs @frame1
@frame0:
 lda #1
 bne @sprite
@frame1:
 lda #5
 bne @sprite
@frame2:
 lda #9
 bne @sprite
@frame3:
 lda #13
@sprite:
 sta $0201,y
 clc
 adc #2
 sta $0205,y
 lda debris_y,x
 clc
 adc #23
 sta $0200,y
 sta $0204,y
 lda #0
 sta $0202,y
 sta $0206,y
 lda debris_x,x
 sta $0203,y
 clc
 adc #8
 sta $0207,y
 tya
 clc
 adc #8
 tay
 beq @done
@skip:
 dex
 bpl @next
@hide:
 lda #$ff
@unused:
 sta $0200,y
 iny
 iny
 iny
 iny
 bne @unused
@done:
 rts
