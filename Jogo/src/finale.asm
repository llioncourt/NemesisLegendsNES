; MSX p01:$6F43 and p02:$87F3. Final fortress guns move with their world
; columns. The six wall placements use the four-character table from MSX bank 5.
fort_state=$580
fort_wait=$581
fort_wait_hi=$582
fort_angles=$583
fort_health=$585
fort_turn=$587
fort_shot_delay=$589
fort_wall=$58b
fort_shutter=$591
fort_shutter_tick=$592
fort_cursor=$593
fort_index=$594
fort_screen_x=$595
fort_redraw=$596
fort_aimed=$597
fort_bit=$598
fort_ptr=$80
fort_amount=$82
fort_panel_y=$83
fort_col_lo=$84
fort_col_hi=$85

s8_fort_step:
 lda boss
 cmp #4
 beq @inactive
 lda distance_hi
 beq @inactive
 lda distance
 cmp fort_start
 bcc @inactive
 lda fort_state
 bne @cycle
 lda #1
 sta fort_state
 ldx #1
@crew:
 lda fort_guard_hp,x
 sta fort_health,x
 lda s8_shot_start,x
 sta fort_shot_delay,x
 lda s8_turn_start,x
 sta fort_turn,x
 dex
 bpl @crew
 lda #7
 sta fort_angles+1
 lda #0
 jsr s8_mark
 lda #1
 jsr s8_mark
@cycle:
 jsr fort_guns
 lda fort_state
 cmp #1
 bne @waiting
 lda distance
 cmp fort_door
 bcc @inactive
 inc fort_state
 jmp fort_set_timer
@inactive:
 rts
@waiting:
 cmp #2
 bne @beyond
 lda shipx
 sec
 sbc #8
 cmp fort_y_limit
 bcs @close
 lda s8_guard_lost
 bne @close
 jsr fort_countdown
 bne @inactive
@close:
 lda #3
 sta fort_state
 lda #0
 sta fort_shutter
 sta boss
 lda #32
 sta fort_shutter_tick
 lda #2
 jsr s8_mark
 jmp fort_set_timer
@beyond:
 lda fort_shutter
 cmp #6
 bcs @walls
 dec fort_shutter_tick
 bne @walls
 inc fort_shutter
 lda #32
 sta fort_shutter_tick
 lda #2
 jsr s8_mark
@walls:
 lda boss
 cmp #7
 bne @inactive
 lda fort_state
 cmp #4
 beq @last_effects
 ldx #11
@alive:
 lda enemy,x
 bne @limit
 dex
 bpl @alive
 ; The last destruction frame reaches the display before the outgoing warp.
@last_effects:
 ldx #12
@effects:
 lda blast_age,x
 bne @inactive
 dex
 bpl @effects
 jmp start_dissolve
@limit:
 jsr fort_countdown
 bne @inactive
 lda #4
 sta fort_state
 jmp @last_effects

fort_set_timer:
 lda fort_hold
 sta fort_wait
 lda fort_hold+1
 sta fort_wait_hi
 rts
fort_countdown:
 lda fort_wait
 bne @one
 dec fort_wait_hi
@one:
 dec fort_wait
 lda fort_wait
 ora fort_wait_hi
 rts

s8_fort_column:
 lda distance_hi
 cmp #1
 bne @done
 lda fort_state
 cmp #3
 bne @done
 ldy #0
@wall:
 sty s8_index
 lda distance
 cmp fort_wall_x,y
 bne @next
 lda #248
 sta s2_x
 lda fort_wall_y,y
 clc
 adc #8
 sta s2_y
 lda #22
 jsr eighth_alloc
 bcc @next
 ldy s8_index
 txa
 sta s8_block_slot,y
 tya
 sta enemy_phase,x
 clc
 adc #27
 sta s2_pose,x
 lda #S8_BLOCK_HP
 sta fort_wall,y
 lda #255
 sta enemy_x,x
 tya
 clc
 adc #3
 jsr s8_mark
@next:
 ldy s8_index
 iny
 cpy #6
 bcc @wall
 lda distance
 cmp fort_stop
 bne @done
 lda #7
 sta boss
@done:
 rts

fort_guns:
 ; The angular selector uses the original 16x16 quadrant lookup and both
 ; original turret aim tables. Every six updates the barrel turns one position.
 lda fort_start
 jsr s8_project
 lda s8_left_hi
 bne @gone
 lda s8_left
 bne @visible
@gone:
 ldx #1
@remove:
 stx fort_index
 lda fort_health,x
 beq @other
 lda #0
 sta fort_health,x
 txa
 jsr s8_mark
@other:
 ldx fort_index
 dex
 bpl @remove
 rts
@visible:
 sta fort_screen_x
 ldx #1
@crew:
 stx fort_index
 lda fort_health,x
 bne @active
 jmp @next
@active:
 dec fort_turn,x
 beq @rotate
 jmp @trigger
@rotate:
 lda #6
 sta fort_turn,x
 lda shipy
 sec
 sbc #8
 sec
 sbc fort_gun_y,x
 bcs @down
 eor #$ff
 clc
 adc #1
 ldy #1
 bne @sy
@down:
 ldy #0
@sy:
 sty bolt_sign_y
 and #$f0
 sta temp
 lda fort_screen_x
 clc
 adc #56
 sta fire_x
 lda shipx
 sec
 sbc #8
 sec
 sbc fire_x
 bcs @right
 eor #$ff
 clc
 adc #1
 ldy #1
 bne @sx
@right:
 ldy #0
@sx:
 sty bolt_sign_x
 lsr a
 lsr a
 lsr a
 lsr a
 ora temp
 tay
 lda aim_angle,y
 ldy bolt_sign_y
 cpy bolt_sign_x
 beq @offset
 eor #$ff
 clc
 adc #1
@offset:
 ldy bolt_sign_x
 beq @lookup
 clc
 adc #$80
@lookup:
 cpx #0
 bne @upper
 sec
 sbc #$80
 cmp #64
 bcs @low_default
 lsr a
 lsr a
 tay
 lda fort_aim,y
 jmp @select
@low_default:
 lda #1
 bne @select
@upper:
 sec
 sbc #$40
 cmp #64
 bcs @high_default
 lsr a
 lsr a
 tay
 lda fort_aim+16,y
 jmp @select
@high_default:
 lda #8
@select:
 sta fort_aimed
 lda s8_random
 lsr a
 bcc @seed
 eor #$b8
@seed:
 sta s8_random
 and #3
 tay
 lda s8_aim_jitter,y
 clc
 adc fort_aimed
 cmp fort_angles,x
 beq @trigger
 bcc @minus
 inc fort_angles,x
 jmp @changed
@minus:
 dec fort_angles,x
@changed:
 txa
 jsr s8_mark
 ldx fort_index
@trigger:
 dec fort_shot_delay,x
 bne @next
 lda #16
 sta fort_shot_delay,x
 jsr s8_muzzle
 bcc @next
 lda fire_x
 clc
 adc #8
 bcs @next
 sta fire_x
 lda fire_y
 clc
 adc #8
 sta fire_y
 jsr fire_aimed
@next:
 ldx fort_index
 dex
 bmi @done
 jmp @crew
@done:
 rts

s8_aim_jitter:
 db $ff,0,1,0

; Sign-extend the barrel X displacement. A negative offset near the left
; side and a positive offset beyond the right are both outside the field.
s8_muzzle:
 lda fort_angles,x
 asl a
 tay
 lda fort_gun_y,x
 clc
 adc fort_muzzle,y
 sta fire_y
 lda fort_muzzle+1,y
 bmi @negative
 clc
 adc fort_screen_x
 bcs @outside
 bcc @ok
@negative:
 clc
 adc fort_screen_x
 bcc @outside
@ok:
 sta fire_x
 sec
 rts
@outside:
 clc
 rts

s8_hurt_gun:
 ldy slot
 lda shot_kind,y
 cmp #3
 beq @laser
 lda #S7_GUN_POWER
 bne @power
@laser:
 lda #S7_GUN_LASER
@power:
 sta s8_damage
 lda fort_health,x
 sec
 sbc s8_damage
 beq @destroy
 bcc @destroy
 sta fort_health,x
 inc fx_request+SND_04
 jmp @hit
@destroy:
 lda #0
 sta fort_health,x
 inc s8_guard_lost
 txa
 jsr s8_mark
 ldx fort_index
 lda fort_screen_x
 clc
 adc #16
 bcc @place
 lda #255
@place:
 sta fx_x
 lda fort_gun_y,x
 ldy fort_index
 beq @lower
 clc
 adc #16
 bne @burst
@lower:
 sec
 sbc #16
@burst:
 sta fx_y
 inc fx_request+SND_0A
 lda #3
 jsr blast_spawn
 jsr score_ten
@hit:
 ldx slot
 sec
 rts
