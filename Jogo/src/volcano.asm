; The two volcano mouths use the USA Gradius metasprite selected at $C4EE.
; Spawn cadence, launchtime, gravity and all velocity pairs are native MSX data.
lava_on=$7ea
lava_count=$7eb
lava_count_hi=$7ec
lava_mouth=$7ed
lava_rng=$7ee
lava_slot=$7ef
lava_live=$5b0
lava_x=$5bc
lava_y=$5c8
lava_fx=$5d4
lava_fy=$5e0
; Flight velocity arrays and ending debris are mutually exclusive.
; The FM sequencer remains live during flight and owns $740-$767.
lava_dx=$700
lava_dxh=$70c
lava_dy=$718
lava_dyh=$724

lava_clear:
 lda #0
 sta lava_on
 ldx #11
@clear:
 sta lava_live,x
 dex
 bpl @clear
 lda #$59
 sta lava_rng
 rts

lava_column:
 lda room
 beq @first
 cmp #3
 bne @done
 lda lava_on
 bne @follow
 lda distance_hi
 cmp #1
 bne @done
 lda distance
 cmp lava_stage4_col
 bne @done
 inc fx_request+SND_0F
 lda #2
 sta lava_on
 lda lava_stage4_x
 sta lava_mouth
 lda lava_duration+2
 sta lava_count
 lda lava_duration+3
 sta lava_count_hi
 rts
@follow:
 lda lava_mouth
 sec
 sbc #8
 sta lava_mouth
 bcs @done
 lda #0
 sta lava_on
 rts
@first:
 lda distance_hi
 cmp lava_stage1_hi
 bne @done
 lda distance
 cmp lava_stage1_lo
 bne @done
 inc fx_request+SND_0F
 lda #1
 sta lava_on
 lda lava_duration
 sta lava_count
 lda lava_duration+1
 sta lava_count_hi
 lda #6
 sta boss
@done:
 rts

lava_step:
 lda room
 beq @stage
 cmp #3
 beq @stage
 rts
@stage:
 lda lava_on
 beq @actors
 lda ticks
 and #1
 bne @actors
 lda lava_count
 bne @decrease
 dec lava_count_hi
@decrease:
 dec lava_count
 lda lava_count
 ora lava_count_hi
 bne @emit
 lda #0
 sta lava_on
 sta boss
 beq @actors
@emit:
 jsr lava_spawn
@actors:
 ldx #11
@loop:
 stx lava_slot
 lda lava_live,x
 bne @active
 jmp @next
@active:
 lda lava_fx,x
 clc
 adc lava_dx,x
 sta lava_fx,x
 lda lava_x,x
 adc lava_dxh,x
 sta lava_x,x
 lda lava_dxh,x
 bmi @left
 bcs @off
 bcc @height
@left:
 bcc @off
@height:
 lda lava_fy,x
 clc
 adc lava_dy,x
 sta lava_fy,x
 lda lava_y,x
 adc lava_dyh,x
 cmp #32
 bcc @off
 cmp #208
 bcs @off
 sta lava_y,x
 clc
 adc #8
 sta target_y
 lda lava_x,x
 jsr test_wall
 ldx lava_slot
 ; Ignore the mouth tile while the rock is inside its emission point.
 bcc @accelerate
 ldy #0
 lda room
 beq @wall_sign
 iny
 iny
@wall_sign:
 lda lava_dyh,x
 eor lava_gravity+1,y
 bpl @off
@accelerate:
 ldy #0
 lda room
 beq @gravity
 iny
 iny
@gravity:
 lda lava_dy,x
 clc
 adc lava_gravity,y
 sta lava_dy,x
 lda lava_dyh,x
 adc lava_gravity+1,y
 sta lava_dyh,x
 jmp @next
@off:
 lda #0
 sta lava_live,x
@next:
 dex
 bmi @done
 jmp @loop
@done:
 rts

lava_spawn:
 ldx #11
@free:
 lda lava_live,x
 beq @use
 dex
 bpl @free
 rts
@use:
 lda lava_rng
 lsr a
 bcc @random
 eor #$b8
@random:
 sta lava_rng
 and #7
 sta look
 lda room
 beq @floor
 lda lava_mouth
 sta lava_x,x
 lda #64
 sta lava_y,x
 lda #16
 ora look
 sta look
 lda lava_count
 cmp lava_fast+2
 bcc @sign
 bcs @slower
@floor:
 lda lava_count
 and #1
 tay
 lda lava_source_x,y
 sta lava_x,x
 lda lava_source_y,y
 sta lava_y,x
 lda lava_count_hi
 cmp lava_fast+1
 bcc @sign
 bne @slower
 lda lava_count
 cmp lava_fast
 bcc @sign
@slower:
 lda look
 ora #8
 sta look
@sign:
 ldy look
 lda lava_vy_lo,y
 sta lava_dy,x
 lda lava_vy_hi,y
 sta lava_dyh,x
 lda lava_vx_lo,y
 sta lava_dx,x
 lda lava_vx_hi,y
 sta lava_dxh,x
 ldy #2
 lda room
 beq @apply
 dey
@apply:
 tya
 and lava_count
 beq @set
 lda #0
 sec
 sbc lava_dx,x
 sta lava_dx,x
 lda #0
 sbc lava_dxh,x
 sta lava_dxh,x
@set:
 lda #0
 sta lava_fx,x
 sta lava_fy,x
 lda #1
 sta lava_live,x
 rts

lava_draw:
 ldx #11
@loop:
 lda lava_live,x
 beq @next
 stx look
 lda lava_x,x
 sta obj_x
 lda lava_y,x
 sta obj_y
 lda #35
 jsr smooth_anchor
 lda #CAPSULE_POSE+10
 jsr draw_shape
 ldx look
@next:
 dex
 bpl @loop
 rts
