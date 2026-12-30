; RC-764 p01:7056/708C. Escaped members release a formation slot but do
; not count towards the six kills required by the capsule award at 65A5.
gofer_begin_group:
 inc gofer_group_serial
 bne @find
 inc gofer_group_serial
@find:
 ldy #0
@probe:
 lda gofer_group_tag,y
 beq @take
 iny
 cpy #4
 bcc @probe
 sec
 rts
@take:
 sty gofer_current_group
 lda gofer_group_serial
 sta gofer_group_tag,y
 lda #GOFER_GROUP_SIZE
 sta gofer_group_left,y
 sta gofer_group_alive,y
 clc
 rts

gofer_set_prize:
 lda #255
 sta gofer_group_of,x
 lda #0
 sta gofer_drop,x
 ldy gofer_index
 cpy #3
 bne @ordinary
 lda gofer_current_group
 sta gofer_group_of,x
 rts
@ordinary:
 lda gofer_iflags
 cpy #1
 bne @mobile
 and #64
 beq @done
 bne @red
@mobile:
 asl a
 bcs @blue
 bmi @red
 cmp #2                     ; C=1 in the type 6 formation table
 bne @done
@red:
 inc gofer_drop,x
 rts
@blue:
 lda #2
 sta gofer_drop,x
@done:
 rts

gofer_leave_group:
 ldy gofer_group_of,x
 bmi @done
 lda #255
 sta gofer_group_of,x
 lda gofer_group_alive,y
 sec
 sbc #1
 sta gofer_group_alive,y
 bne @done
 sta gofer_group_tag,y
@done:
 rts

gofer_defeat:
 jsr gofer_kill_score            ; MSX p01:6533: 1 (100 points), X kept
 ldy gofer_group_of,x
 bmi @effect
 lda gofer_group_left,y
 sec
 sbc #1
 sta gofer_group_left,y
 bne @release
 inc gofer_drop,x
 lda gofer_group_tag,y
 and #7
 bne @release
 inc gofer_drop,x
@release:
 jsr gofer_leave_group
@effect:
 lda lat_kind,x
 cmp #$19
 bne @burst
 lda gofer_drop,x
 beq @burst
 lda #3
 sta gofer_drop,x
@burst:
 lda #0
 sta lat_age,x
 lda #$80
 sta lat_kind,x
 inc fx_request+SND_03
 rts

gofer_capsule_tick:
 lda lat_shipx
 sec
 sbc lat_ax,x
 clc
 adc #6
 cmp #16
 bcs @scroll
 lda lat_shipy
 sec
 sbc lat_ay,x
 clc
 adc #6
 cmp #16
 bcs @scroll
 ldy lat_kind,x
 lda #0
 sta lat_kind,x
 inc fx_request+SND_07
 tya
 cmp #$82
 beq @smart
 cmp #$83
 bne @advance
 ; RC-764 p01:6A6A clears the option projectiles and enables the special.
 lda #1
 sta gofer_special
 rts
@advance:
 jsr gofer_capsule_score         ; MSX p01:6A0D: 5 (500 points)
 inc gofer_cursor
 lda gofer_cursor
 cmp #GOFER_METER_SIZE+1
 bcc @update
 lda #1
 sta gofer_cursor
@update:
 jmp gofer_prepare_hud
@done:
 rts
@scroll:
 lda lat_motion
 beq @done
 lda lat_ax,x
 sec
 sbc #8
 sta lat_ax,x
 bcs @done
 lda #0
 sta lat_kind,x
 rts
@smart:
 jsr gofer_capsule_score         ; MSX p01:6A22: 5, then 1 for each enemy
 ldx #11
@blast:
 ldy lat_kind,x
 beq @next
 bmi @next
 lda gofer_blue_target,y
 beq @next
 jsr gofer_defeat
@next:
 dex
 bpl @blast
 rts

gofer_capsule_draw:
 cmp #$82
 bne @normal
 lda oam_full
 bne @done
 lda oam_pos
 sta gofer_index
 lda #CAPSULE_POSE
 jsr gofer_gate
 dw lat_pose
 ldx gofer_index
@blue:
 cpx oam_pos
 beq @done
 lda $0202,x
 and #$fc                    ; Life Force horizontal OBJ palette 0, blue
 sta $0202,x
 inx
 inx
 inx
 inx
 jmp @blue
@normal:
 lda #CAPSULE_POSE
 jsr gofer_gate
 dw lat_pose
@done:
 rts

gofer_special=$63ae
