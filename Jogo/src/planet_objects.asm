; Visibility is determined with the full camera coordinate, including the checkpoint page.
n2_project:
 lda n2_fx_left,x
 sec
 sbc cam
 sta n2_delta
 lda n2_fx_hi,x
 sbc cam_hi
 sta n2_high
 beq @right
 cmp #255
 bne @off
 lda n2_delta
 clc
 adc n2_fx_width,x
 bcc @off
 jmp @pixels
@right:
 lda n2_delta
 cmp #32
 bcs @off
@pixels:
 lda n2_delta
 asl a
 asl a
 asl a
 sec
 sbc fine
 sta n2_scrx
 lda n2_high
 sbc #0
 sta n2_high
 sec
 rts
@off:
 clc
 rts

n2_features:
 ldx #11
@each:
 stx n2_ft
 jsr n2_project
 bcc @next
 cpx #4
 bcs @rotor
 lda n2_hp,x
 beq @next
 lda n2_high
 bne @next
 lda n2_scrx
 cmp #32
 bcc @next
 jsr n2_hatch
 jmp @reload
@rotor:
 jsr n2_rotor
@reload:
 ldx n2_ft
@next:
 dex
 bpl @each
 rts

n2_mark:
 lda n2_bitsize,x
 ora n2_pending,x
 sta n2_pending,x
 rts
n2_bitsize:
 db 63,63,63,63,15,15,15,15,15,15,15,15
n2_hatch:
 dec n2_timer,x
 bne @done
 lda n2_dir,x
 cmp #2
 beq @emit
 cmp #4
 beq @reset
 clc
 adc #1
 sta n2_dir,x
 tay
 lda n2_hatch_seq,y
 sta n2_frame,x
 lda #8
 sta n2_timer,x
 jmp n2_mark
@emit:
 lda n2_time2,x
 beq @closing
 jsr n2_hatchling
 ldx n2_ft
 dec n2_time2,x
 lda n2_time2,x
 and #1
 tay
 lda n2_hatch_gap,y
 sta n2_timer,x
 rts
@closing:
 lda #3
 sta n2_dir,x
 lda #1
 sta n2_frame,x
 lda #8
 sta n2_timer,x
 jmp n2_mark
@reset:
 lda #0
 sta n2_dir,x
 sta n2_frame,x
 lda #5
 sta n2_time2,x
 lda n2_rank
 asl a
 eor #255
 clc
 adc #65
 sta n2_timer,x
 jmp n2_mark
@done:
 rts
n2_hatch_seq:
 db 0,1,2,1,0
n2_hatch_gap:
 db 4,8

n2_hatchling:
 lda n2_scrx
 clc
 adc #16
 bcs @done
 sta s2_x
 lda n2_fx_flags,x
 tay
 lda n2_child_dy,y
 clc
 adc n2_fx_y,x
 sta s2_y
 lda #29
 jsr n2_alloc
 bcc @done
 stx n2_slot
 ldy n2_ft
 lda n2_fx_flags,y
 tay
 lda n2_child_vy,y
 sta enemy_vy,x
 lda #24
 sta s2_pose,x
 ; Each pair follows the same predecessor without treating a reused slot as its parent.
 ldy n2_ft
 lda n2_time2,y
 and #1
 bne @leader
 lda n2_tail_parent,y
 cmp #12
 bcs @leader
 sta n2_link,x
 tay
 lda n2_parent_tag,y
 sta n2_follower_tag,x
@leader:
 ldy n2_ft
 txa
 sta n2_tail_parent,y
 asl a
 asl a
 asl a
 tay
 lda #8
 sta n2_low
@prime:
 lda s2_x
 sta n2_follow_x,y
 lda s2_y
 sta n2_follow_y,y
 iny
 dec n2_low
 bne @prime
@done:
 rts
n2_child_dy:
 db 0,24
n2_child_vy:
 db $fc,4

n2_rotor:
 inc n2_time2,x
 lda n2_time2,x
 and #7
 bne @fire
 lda n2_fx_flags,x
 and #64
 bne @blink
 lda n2_fx_flags,x
 bmi @reverse
 inc n2_dir,x
 lda n2_dir,x
 cmp #14
 bcc @changed
 lda #0
 beq @dir
@reverse:
 dec n2_dir,x
 bpl @changed
 lda #13
@dir:
 sta n2_dir,x
@changed:
 jsr n2_mark
@blink:
 lda n2_time2,x
 and #15
 bne @fire
 inc n2_frame,x
 lda n2_frame,x
 cmp #6
 bcc @updated
 lda #0
 sta n2_frame,x
@updated:
 jsr n2_mark
@fire:
 dec n2_timer,x
 beq @continue_227
 jmp @done
@continue_227:
 lda n2_rank
 ldy n2_fx_flags,x
 cpy #64
 bne @index
 clc
 adc #8
@index:
 cmp #16
 bcc @period
 lda #15
@period:
 tay
 lda n2_rotor_reload,y
 sta n2_timer,x
 lda n2_high
 beq @continue_243
 jmp @done
@continue_243:
 ldy n2_frame,x
 lda n2_rotor_cycle,y
 beq @left
 cmp #2
 beq @continue_248
 jmp @done
@continue_248:
 lda n2_scrx
 clc
 adc #24
 bcs @done
 cmp shipx
 bcs @done
 bcc @muzzle
@left:
 lda n2_scrx
 sec
 sbc #8
 bcc @done
 cmp shipx
 bcc @done
@muzzle:
 sta s2_x
 lda n2_dir,x
 sec
 sbc #5
 bpl @past
 eor #255
 clc
 adc #1
 jmp @height
@past:
 eor #255
 clc
 adc #15
@height:
 asl a
 asl a
 asl a
 clc
 adc #64
 sta s2_y
 lda #30
 jsr n2_alloc
 bcc @done
 stx n2_slot
 lda #26
 sta s2_pose,x
 jmp n2_aim_rotor
@done:
 rts

n2_aim_rotor:
 ; Native actor $34 owns an enemy slot. Its velocity is independent of the ten bullet slots.
 lda #0
 sta n2_facing
 sta n2_side
 lda shipx
 sec
 sbc s2_x
 bcs @posx
 eor #255
 clc
 adc #1
 inc n2_facing
@posx:
 sta n2_low
 lda shipy
 sec
 sbc s2_y
 bcs @posy
 eor #255
 clc
 adc #1
 inc n2_side
@posy:
 sta n2_high
 cmp #32
 bcs @angle
 lda n2_low
 cmp #32
 bcs @angle
 lda n2_rank
 cmp #5
 bcs @angle
 jmp planet_release
@angle:
 lda n2_high
 and #$f0
 sta n2_high
 lda n2_low
 lsr a
 lsr a
 lsr a
 lsr a
 ora n2_high
 tay
 lda n2_aim_angle,y
 tay
 lda n2_aim_lo,y
 sta s2_vyfrac,x
 lda n2_aim_hi,y
 sta enemy_vy,x
 lda n2_side
 beq @horizontal
 lda #0
 sec
 sbc s2_vyfrac,x
 sta s2_vyfrac,x
 lda #0
 sbc enemy_vy,x
 sta enemy_vy,x
@horizontal:
 tya
 eor #63
 tay
 lda n2_aim_lo,y
 sta s2_vxfrac,x
 lda n2_aim_hi,y
 sta enemy_vx,x
 lda n2_facing
 beq @done
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
 rts
@done:
 rts

; Redraw one column in ordinary VBlanks. Each installation has a pending bit
; per column, so neither a slow NMI nor overlapping installations lose updates.
n2_dirty:
 ldx #12
 stx n2_low
@find:
 ldx n2_dirty_cursor
 inx
 cpx #12
 bcc @selected
 ldx #0
@selected:
 stx n2_dirty_cursor
 lda n2_pending,x
 beq @next
 ldy n2_dirty_dx,x
@bit:
 lda bit_masks,y
 and n2_pending,x
 bne @clear
 iny
 tya
 cmp n2_fx_width,x
 bcc @bit
 ldy #0
 beq @bit
@clear:
 tya
 clc
 adc #1
 cmp n2_fx_width,x
 bcc @remember
 lda #0
@remember:
 sta n2_dirty_dx,x
 lda n2_pending,x
 eor bit_masks,y
 sta n2_pending,x
 tya
 clc
 adc n2_fx_left,x
 sta world
 lda n2_fx_hi,x
 adc #0
 sta world_hi
 lda world
 sec
 sbc cam
 sta n2_delta
 lda world_hi
 sbc cam_hi
 bne @find
 lda n2_delta
 cmp #33
 bcs @find
 sec
 rts
@next:
 dec n2_low
 bne @find
 clc
 rts

n2_hatch_hit:
 lda #255
 sta n2_winner
 sta n2_hit_best
 ldx #3
@each:
 stx n2_ft
 lda n2_hp,x
 beq @next
 jsr n2_project
 bcc @next
 lda n2_fx_y,x
 clc
 adc #23
 cmp win_lo+1
 bcc @next
 lda win_hi+1
 cmp n2_fx_y,x
 bcc @next
 lda n2_scrx
 clc
 adc #47
 ldy n2_high
 bne @clipped_left
 bcc @right
 lda #255
@right:
 cmp win_lo
 bcc @next
 lda n2_scrx
 cmp win_hi
 bcc @overlap
 bne @next
@overlap:
 cmp win_lo
 bcs @closest
 bcc @bound
@clipped_left:
 bcc @next
 cmp win_lo
 bcc @next
@bound:
 lda win_lo
@closest:
 cmp n2_hit_best
 bcs @next
 sta n2_hit_best
 stx n2_winner
@next:
 dex
 bpl @each
 ldx n2_winner
 bmi @miss
 dec n2_hp,x
 beq @destroyed
 inc fx_request+SND_04
 jmp @hit
@destroyed:
 lda #3
 sta n2_frame,x
 jsr n2_mark
 jsr n2_project
 lda n2_scrx
 clc
 adc #24
 sta fx_x
 lda n2_fx_y,x
 clc
 adc #12
 sta fx_y
 lda #1
 jsr blast_spawn
 inc fx_request+SND_09
@hit:
 lda n2_hit_best
 sta beam_sample
 ldx slot
 sec
 rts
@miss:
 ldx slot
 clc
 rts

; The original title and portraits are nametable art. Flight and launch use
; the two Life Force ships and an OAM starfield whose speed changes with the cut.
n2_cinema:
 lda brief_scene
 cmp #3
 beq @run
 cmp #8
 beq @run
 cmp #10
 bcs @run
 rts
@run:
 lda bridge_age
 cmp #255
 beq @clock
 inc bridge_age
@clock:
 lda #0
 sta oam_full
 sta oam_pos
 lda brief_scene
 cmp #10
 bcs @space
 lda brief_ship_anchor
 sta obj_y
 lda brief_ship_x
 sta obj_x
 lda brief_scene
 cmp #3
 bne @hangar
 lda bridge_age
 cmp #48
 bcs @big
 clc
 adc #84
 sta obj_x
 jmp @big
@hangar:
 lda ticks
 and #63
 lsr a
 lsr a
 lsr a
 tay
 lda n2_hover,y
 clc
 adc obj_y
 sta obj_y
@big:
 jsr n2_closeup
 jmp @hide
@space:
 lda brief_scene
 cmp #10
 beq @title
 lda bridge_age
 cmp #42
 bcs @small
 lsr a
 sta n2_delta
 lda #124
 sec
 sbc n2_delta
 sta obj_x
 lda #130
 sta obj_y
 jsr n2_closeup
 jmp @stars
@small:
 lda bridge_age
 sec
 sbc #42
 lsr a
 sta n2_delta
 lda #104
 sec
 sbc n2_delta
 cmp entry_x
 bcs @pilot
 lda entry_x
@pilot:
 sta obj_x
 lda entry_y
 sta obj_y
 ldy player
 lda n2_launch_ship_lo,y
 sta shape_ptr
 lda n2_launch_ship_hi,y
 sta shape_ptr+1
 jsr draw_shape_ptr
 jmp @stars
@title:
 lda bridge_age
 cmp #36
 bcc @stars
 cmp #146
 bcs @stars
 sec
 sbc #36
 asl a
 clc
 adc #16
 sta obj_x
 lda #176
 sta obj_y
 jsr n2_closeup
@stars:
 ldx #17
@star:
 stx n2_ft
 lda bridge_age
 ldy n2_star_depth,x
@speed:
 asl a
 dey
 bne @speed
 sta n2_delta
 lda n2_star_seed,x
 sec
 sbc n2_delta
 ldy oam_pos
 sta $203,y
 lda n2_star_y,x
 sta $200,y
 lda n2_star_depth,x
 ldx brief_scene
 cpx #11
 bne @length
 clc
 adc #1
@length:
 asl a
 clc
 adc #239
 sta $201,y
 lda #0
 sta $202,y
 tya
 clc
 adc #4
 sta oam_pos
 ldx n2_ft
 dex
 bpl @star
@hide:
 ldx oam_pos
 lda #255
@tail:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @tail
 lda #1
 sta bridge_dirty
 rts
n2_closeup:
 lda player
 clc
 adc #BRIEFING_SHIP_POSE
 jmp draw_shape
n2_hover:
 db 0,0,1,1,0,0,$ff,$ff
n2_star_depth:
 db 1,2,1,3,2,1,3,2,1,3,2,1,2,1,3,1,2,1
n2_star_seed:
 db 4,58,190,33,120,225,48,112,192,14,136,205,61,151,9,123,226,79
n2_star_y:
 db 26,36,45,53,147,156,186,198,208,216,58,38,192,182,151,26,212,48
