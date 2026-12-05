; Native pilot emitters for RC-764. A front shot, side weapon and missile
; originate independently at the hull and at each installed Multiple.
gofer_trail_x=$6158
gofer_trail_y=$6168
gofer_trail_pos=$6178
gofer_emit_x=$6179
gofer_emit_y=$617c
gofer_emitter=$617f
gofer_shot_age=$6180
gofer_shot_mode=$6190
gofer_shot_span=$61a0
gofer_width=$61b0
gofer_height=$61b1
gofer_fire_type=$61b2
gofer_piece_count=$61b3
gofer_round_x=$61b4
gofer_round_y=$61b5

gofer_init_arms:
 ldx #15
@trail:
 lda lat_shipx
 sta gofer_trail_x,x
 lda lat_shipy
 sta gofer_trail_y,x
 dex
 bpl @trail
 lda #0
 sta gofer_trail_pos
 rts

gofer_track_options:
 lda lat_shipx
 sta gofer_emit_x
 lda lat_shipy
 sta gofer_emit_y
 lda gofer_traits
 and #$18
 bne @configured
 lda lat_pad
 and #15
 beq @positions
 ldx gofer_trail_pos
 lda lat_shipx
 sta gofer_trail_x,x
 lda lat_shipy
 sta gofer_trail_y,x
 inx
 txa
 and #15
 sta gofer_trail_pos
@positions:
 lda gofer_trail_pos
 eor #8
 tax
 lda gofer_trail_x,x
 sta gofer_emit_x+1
 lda gofer_trail_y,x
 sta gofer_emit_y+1
 ldx gofer_trail_pos
 lda gofer_trail_x,x
 sta gofer_emit_x+2
 lda gofer_trail_y,x
 sta gofer_emit_y+2
 rts
@configured:
 ldx #1
@option:
 cmp #8
 bne @orbit
 txa
 sec
 sbc #1
 asl a
 tay
 lda gofer_fixed_offsets,y
 clc
 adc lat_shipy
 cmp #$e0                     ; p04:868C interprets the wrapped top margin
 bcc @fixed_bottom
 lda #0
@fixed_bottom:
 cmp #$a5
 bcc @fixed_y
 lda #$a5
@fixed_y:
 sta gofer_emit_y,x
 lda gofer_fixed_offsets+1,y
 clc
 adc lat_shipx
 cmp #$e8
 bcc @set_x
 lda #0
 beq @set_x
@orbit:
 lda lat_anim
 cpx #2
 beq @angle
 eor #8
@angle:
 and #15
 asl a
 tay
 lda gofer_orbit,y
 clc
 adc lat_shipy
 sta gofer_emit_y,x
 lda gofer_orbit+1,y
 bmi @left
 clc
 adc lat_shipx
 bcc @set_x
 lda #$f8                     ; positive overflow at p04:8642
 bne @set_x
@left:
 clc
 adc lat_shipx
 bcs @set_x
 lda #0
@set_x:
 sta gofer_emit_x,x
 inx
 cpx #3
 beq @done
 lda gofer_traits
 and #$18
 bne @option
@done:
 rts

gofer_fire_weapons:
 lda lat_shot_timer
 beq @trigger
 dec lat_shot_timer
 rts
@trigger:
 lda lat_pad
 and #$40
 beq @done
 lda #7
 sta lat_shot_timer
 ldx #0
 stx gofer_emitter
@emitter:
 lda gofer_levels+5
 beq @basic
 jsr gofer_hull_index
 lda gofer_laser_ids,y
 jmp @primary
@basic:
 lda #1
@primary:
 jsr gofer_emit
 lda gofer_levels+4
 beq @double
 tay
 lda gofer_extra_ids-1,y
 bne @secondary
@double:
 lda gofer_levels+3
 beq @tail
 clc
 adc #2
 bne @secondary
@tail:
 lda gofer_levels+2
 beq @missile
 cmp #2
 bne @rear
 lda #1
 bne @secondary
@rear:
 lda #2
@secondary:
 jsr gofer_emit
@missile:
 lda gofer_levels+1
 beq @next
 jsr gofer_hull_index
 lda gofer_missile_ids,y
 jsr gofer_emit
@next:
 inc gofer_emitter
 ldx gofer_levels+6
 cpx gofer_emitter
 bcs @emitter
@done:
 rts
gofer_hull_index:
 sec
 sbc #1
 sta gofer_index
 lda gofer_traits
 and #3
 sta gofer_data
 asl a
 adc gofer_data
 clc
 adc gofer_index
 tay
 rts

gofer_emit:
 sta gofer_fire_type
 ldx gofer_emitter
 ldy gofer_slot_start,x
@find:
 lda lat_shotlive,y
 beq @new
 iny
 tya
 cmp gofer_slot_end,x
 bcc @find
 rts
@new:
 lda gofer_fire_type
 sta lat_shotlive,y
 lda #0
 sta gofer_shot_age,y
 sta gofer_shot_mode,y
 sta gofer_shot_span,y
 txa
 sta lat_owner,y
 lda gofer_emit_y,x
 clc
 adc #8
 sta lat_shoty,y
 lda gofer_emit_x,x
 clc
 adc #8
 bcs @discard
 and #248
 sta lat_shotx,y
 cpx #0
 bne @done
 inc fx_request+SND_01
@done:
 rts
@discard:
 lda #0
 sta lat_shotlive,y
 rts
gofer_slot_start:
 db 0,6,11
gofer_slot_end:
 db 6,11,16

gofer_projectile_move:
 lda #8
 sta gofer_width
 lda #2
 sta gofer_height
 inc gofer_shot_age,x
 ldy lat_shotlive,x
 cpy #2
 beq @reverse
 cpy #3
 beq @up
 cpy #4
 beq @down
 cpy #5
 bcc @normal
 cpy #9
 bcc @beam
 cpy #11
 bcc @ripple
 cpy #13
 bcc @blaster
 cpy #15
 bcc @diagonal
 bne @missile
 lda #15
 jmp gofer_auxiliary
@missile:
 jmp gofer_missile_move
@normal:
 lda #GOFER_SHOT_SPEED
 jmp gofer_shot_right
@reverse:
 lda lat_shotx,x
 sec
 sbc #GOFER_SHOT_SPEED
 sta lat_shotx,x
 bcc @out
 clc
 rts
@up:
 lda lat_shoty,x
 sec
 sbc #GOFER_DOUBLE_SPEED
 bcc @out
 bcs @diag_y
@down:
 lda lat_shoty,x
 clc
 adc #GOFER_DOUBLE_SPEED
 cmp #176
 bcs @out
@diag_y:
 sta lat_shoty,x
 lda #GOFER_DOUBLE_SPEED
 jmp gofer_shot_right
@beam:
 jmp gofer_beam_move
@ripple:
 lda gofer_shot_age,x
 lsr a
 lsr a
 cmp #4
 bcc @wave
 lda #3
@wave:
 asl a
 asl a
 clc
 adc #8
 sta gofer_height
 lda #16
 sta gofer_width
 lda #8
 jmp gofer_shot_right
@blaster:
 jmp gofer_blast_move
@diagonal:
 lda #GOFER_DOUBLE_SPEED
 cpy #13
 beq @up
 bne @down
@out:
 sec
 rts

gofer_shot_right:
 clc
 adc lat_shotx,x
 sta lat_shotx,x
 rts

gofer_beam_move:
 lda gofer_shot_mode,x
 bne @flight
 ldy lat_owner,x
 lda gofer_emit_y,y
 clc
 adc #8
 sta lat_shoty,x
 lda gofer_emit_x,y
 clc
 adc #16
 bcs @out
 and #248
 sta lat_shotx,x
 lda gofer_shot_span,x
 clc
 adc #GOFER_LASER_GROW
 sta gofer_shot_span,x
 cmp #GOFER_LASER_LIFE
 bcs @release
 lda lat_pad
 and #$40
 bne @width
@release:
 inc gofer_shot_mode,x
 bne @width
@flight:
 lda #32
 jsr gofer_shot_right
 bcs @out
@width:
 lda gofer_shot_span,x
 asl a
 asl a
 asl a
 bne gofer_clip_span
@out:
 sec
 rts
gofer_blast_move:
 ldy lat_owner,x
 lda gofer_emit_y,y
 clc
 adc #8
 sta lat_shoty,x
 lda gofer_emit_x,y
 clc
 adc #16
 bcs @out
 sta lat_shotx,x
 lda gofer_shot_age,x
 cmp #16
 bcs @out
 cmp #8
 bcc @grow
 eor #15
 clc
 adc #1
@grow:
 asl a
 asl a
 asl a
 jmp gofer_clip_span
@out:
 sec
 rts
gofer_clip_span:
 sta gofer_width
 lda #8
 sta gofer_height
 lda lat_shotx,x
 eor #255
 cmp gofer_width
 bcs @ok
 sta gofer_width
@ok:
 clc
 rts

gofer_missile_move:
 lda #8
 sta gofer_height
 lda gofer_shot_mode,x
 bne @ground
 lda #2
 jsr gofer_shot_right
 bcs @out
 lda lat_shotx,x
 sta obj_x
 lda lat_shoty,x
 clc
 adc #4
 cmp #176
 bcs @out
 sta obj_y
 jsr gofer_gate
 dw lat_wall
 ldx lat_cursor
 lda lat_solid
 bne @land
 lda obj_y
 sta lat_shoty,x
 clc
 rts
@land:
 inc gofer_shot_mode,x
@ground:
 lda #4
 jmp gofer_shot_right
@out:
 sec
 rts

gofer_draw_weapons:
 ldx gofer_levels+6
@options:
 beq @shots
 stx gofer_emitter
 lda gofer_emit_x,x
 sta obj_x
 lda gofer_emit_y,x
 sta obj_y
 lda lat_anim
 lsr a
 lsr a
 sec
 sbc gofer_emitter
 clc
 adc #3
 and #3
 ldy player
 beq @phase
 ora #4
@phase:
 tay
 lda option_pose,y
 jsr gofer_gate
 dw lat_pose
 ldx gofer_emitter
 dex
 jmp @options
@shots:
 ldx #15
@round:
 stx lat_cursor
 lda lat_shotlive,x
 bne @visible_round
 jmp @next
@visible_round:
 tay
 lda lat_shotx,x
 sta obj_x
 lda lat_shoty,x
 sta obj_y
 cpy #5
 bcc @single
 cpy #9
 bcc @long
 cpy #11
 bcc @wave
 cpy #13
 bcc @long
 cpy #15
 beq @fire
 bcs @missile
@single:
 lda #15
 jsr gofer_pilot_obj
 jmp @next
@fire:
 lda #16
 jsr gofer_auxiliary
 jmp @next
@wave:
 lda gofer_shot_age,x
 lsr a
 lsr a
 cmp #3
 bcc @wave_frame
 lda #2
@wave_frame:
 clc
 adc #16
 jsr gofer_pilot_obj
 jmp @next
@long:
 lda gofer_shot_span,x
 cpy #9
 bcc @units
 lda gofer_shot_age,x
 cmp #8
 bcc @units
 eor #15
 clc
 adc #1
@units:
 clc
 adc #1
 lsr a
 sta gofer_piece_count
@line:
 lda #19
 jsr gofer_pilot_obj
 lda obj_x
 clc
 adc #16
 bcs @next
 sta obj_x
 dec gofer_piece_count
 bne @line
 jmp @next
@missile:
 lda lat_anim
 lsr a
 and #1
 clc
 adc #CAPSULE_POSE+5
 jsr gofer_gate
 dw lat_pose
@next:
 ldx lat_cursor
 dex
 bmi @done
 jmp @round
@done:
 rts
gofer_pilot_obj:
 ldx player
 jsr gofer_gate
 dw lat_ship_pose
 rts
