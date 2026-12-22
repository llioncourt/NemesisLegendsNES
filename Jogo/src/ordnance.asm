; Ten hostile-shot slots as in p01:$6635. The 8.8 component table is derived
; from the 64 sine samples at $6853, including the original integer truncation.
bolt_active=$600
bolt_x=$60a
bolt_y=$614
bolt_fx=$61e
bolt_fy=$628
bolt_dx=$632
bolt_dx_hi=$63c
bolt_dy=$646
bolt_dy_hi=$650
bolt_sign_x=$65a
bolt_sign_y=$65b
bolt_angle=$65c
bolt_power=$65d

bolts_clear:
 lda #0
 ldx #9
@loop:
 sta bolt_active,x
 dex
 bpl @loop
 rts

fire_aimed:
 lda #1
fire_typed:
 sta aim_kind
 ; Suppress close-range shots using the original $66F8 distance test.
 lda #0
 sta bolt_sign_x
 sta bolt_sign_y
 lda shipy
 sec
 sbc fire_y
 bcs @positive_y
 eor #$ff
 clc
 adc #1
 inc bolt_sign_y
@positive_y:
 and #$f0
 sta temp
 lda shipx
 sec
 sbc fire_x
 bcs @positive_x
 eor #$ff
 clc
 adc #1
 inc bolt_sign_x
@positive_x:
 tay
 clc
 adc temp
 bcs @far
 cmp #$30
 bcc @done
@far:
 tya
 lsr a
 lsr a
 lsr a
 lsr a
 ora temp
 tay
 lda aim_angle,y
 sta bolt_angle
 jsr bolt_slot
 bcc @done
 lda aim_kind
 sta bolt_active,x
 ldy bolt_angle
 jsr bolt_component
 sta bolt_dy,x
 tya
 sta bolt_dy_hi,x
 lda bolt_sign_y
 beq @horizontal
 lda #0
 sec
 sbc bolt_dy,x
 sta bolt_dy,x
 lda #0
 sbc bolt_dy_hi,x
 sta bolt_dy_hi,x
@horizontal:
 lda #63
 sec
 sbc bolt_angle
 tay
 jsr bolt_component
 sta bolt_dx,x
 tya
 sta bolt_dx_hi,x
 lda bolt_sign_x
 beq @fired
 lda #0
 sec
 sbc bolt_dx,x
 sta bolt_dx,x
 lda #0
 sbc bolt_dx_hi,x
 sta bolt_dx_hi,x
@fired:
 sec
 rts
@done:
 clc
 rts

bolt_component:
 ; Fields 1-4 and 6-8 take the speed of their E111 (n1_velocity); field 5
 ; and every later field keep the fixed table.
 lda room
 cmp #8
 bcs @fixed
 cmp #4
 bne @sixth
@fixed:
 lda aim_lo,y
 pha
 lda aim_hi,y
 jmp @pair
@sixth:
 lda s6_velocity_lo,y
 pha
 lda s6_velocity_hi,y
@pair:
 tay
 pla
 rts

bolt_slot:
 ldx #9
@free:
 lda bolt_active,x
 beq @use
 dex
 bpl @free
 clc
 rts
@use:
 lda #1
 sta bolt_active,x
 lda fire_x
 sta bolt_x,x
 lda fire_y
 sta bolt_y,x
 lda #0
 sta bolt_fx,x
 sta bolt_fy,x
 sec
 rts

bolts_step:
 lda room
 cmp #P2_ROOM
 bne @run
 lda p2_effect
 cmp #5
 bne @run
 lda ticks
 and #1
 beq @run
 rts
@run:
 ldx #9
@loop:
 lda bolt_active,x
 beq @next
 lda bolt_fx,x
 clc
 adc bolt_dx,x
 sta bolt_fx,x
 lda bolt_x,x
 adc bolt_dx_hi,x
 sta bolt_x,x
 lda bolt_dx_hi,x
 bmi @left
 bcs @off
 bcc @vertical
@left:
 bcc @off
@vertical:
 lda bolt_fy,x
 clc
 adc bolt_dy,x
 sta bolt_fy,x
 lda bolt_y,x
 adc bolt_dy_hi,x
 cmp #32
 bcc @off
 cmp #208
 bcs @off
 sta bolt_y,x
 lda bolt_active,x
 cmp #5
 bcc @pilot
 jsr stage4_bolt_wall
 bcs @off
@pilot:
 lda bolt_y,x
 sec
 sbc shipy
 clc
 adc #5
 cmp #11
 bcs @next
 lda bolt_x,x
 sec
 sbc shipx
 clc
 adc #6
 cmp #13
 bcs @next
 jsr harm
@off:
 lda #0
 sta bolt_active,x
@next:
 dex
 bpl @loop
 rts

bolts_draw:
 ldx #9
@loop:
 lda bolt_active,x
 beq @next
 stx look
 lda bolt_x,x
 sta obj_x
 lda bolt_y,x
 sta obj_y
 lda #24
 jsr smooth_anchor
 lda room
 cmp #SECOND_ROOM
 bcc @first_bolt
 lda ticks
 lsr a
 lsr a
 lsr a
 and #3
 clc
 adc #SECOND_TURRET+10
 jsr draw_shape
 jmp @restore
@first_bolt:
 lda bolt_active,x
 cmp #5
 bcc @ordinary
 jsr stage4_bolt_draw
 jmp @restore
@ordinary:
 cmp #4
 bne @gun
 lda ticks
 lsr a
 lsr a
 and #1
 clc
 adc #CAPSULE_POSE+8
 jsr draw_shape
 jmp @restore
@gun:
 cmp #2
 bne @arm
 lda #CAPSULE_POSE+11
 jsr draw_shape
 jmp @restore
@arm:
 lda obj_x
 sec
 sbc #12
 bcc @restore
 sta obj_x
 lda obj_y
 sec
 sbc #14
 sta obj_y
 lda #ARM_HEAD+22
 jsr draw_shape
@restore:
 ldx look
@next:
 dex
 bpl @loop
 rts

; Shot scan of combat.asm (shoot_actors): local_interval, the first test of
; actor_test, accepts a centre row c exactly when win_lo+1-7 <= c <=
; win_hi+1+8, both clamped to the screen.
near_bounds:
 lda win_lo+1
 sec
 sbc #7
 bcs @low
 lda #0
@low:
 sta near_lo+1
 lda win_hi+1
 clc
 adc #8
 bcc @high
 lda #255
@high:
 sta near_hi+1
 rts
