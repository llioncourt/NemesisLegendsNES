; MSX stage six uses two mobile cores with two independently breakable arms each.
; Gradius NES joint and hull records are mounted on the MSX pose paths.
arm_live=$500
arm_cx=$502
arm_cy=$504
arm_walk=$506
arm_hp=$508
arm_limb=$50a             ; four arms, first/second of core 0 followed by core 1
arm_integrity=$50e
arm_reload=$512
node_x=$520               ; four arms of six nodes
node_y=$538
node_angle=$550
arm_timer=$568
arm_step=$569
arm_work=$56a
arm_body=$56c
arm_low=$56d
arm_end=$570
arm_index=$571
arm_sequence_on=$572

arms_clear:
 lda #0
 ldx #$77
@zero:
 sta arm_live,x
 dex
 bpl @zero
 rts

arms_step:
 lda room
 cmp #5
 bne @done
 lda #SIXTH_BANK
 sta $9000
 jmp s6_batteries
@done:
 rts

 include "stage6_bridges.asm"

arm_root_picture:
 lda s6_root_mode,x
 beq @whole
 cmp #2
 beq @last
 ldy #20
 bne @blink
@whole:
 ldy #18
@blink:
 lda s6_root_age,x
 and #16
 cmp #16
 tya
 adc #0
 rts
@last:
 lda #21
 rts

limb_start:
 db 0,6,12,18
limb_tip:
 db 5,11,17,23

arms_shot:
 lda #COMBAT_BANK
 sta $9000
 jmp arm_bullet

arms_draw:
 lda arm_sequence_on
 bne @active
 rts
@active:
 lda ticks
 and #1
 sta arm_body
 lda #2
 sta arm_index
@core:
 ldx arm_body
 lda arm_live,x
 beq @next
 lda arm_cx,x
 sta obj_x
 lda arm_cy,x
 sta obj_y
 lda #47
 jsr smooth_anchor
 ldx arm_body
 jsr arm_root_picture
 clc
 adc #ARM_HEAD
 jsr draw_shape
 lda arm_body
 asl a
 sta arm_work
 jsr arm_draw_limb
 inc arm_work
 jsr arm_draw_limb
@next:
 lda arm_body
 eor #1
 sta arm_body
 dec arm_index
 bne @core
 rts
arm_draw_limb:
 ldy arm_work
 lda arm_limb,y
 beq @done
 ldx limb_start,y
 lda limb_tip,y
 sta arm_end
@part:
 stx look_hi
 lda s6_node_valid,x
 beq @skip
 lda node_x,x
 sta obj_x
 lda node_y,x
 sta obj_y
 lda #49
 jsr smooth_anchor
 cpx arm_end
 bne @link
 lda node_angle,x
 lsr a
 lsr a
 and #15
 clc
 adc #ARM_HEAD
 jmp draw_shape
@link:
 ldy arm_work
 lda limb_start,y
 clc
 adc arm_weak
 cmp look_hi
 beq @weak
 lda #ARM_HEAD+16
 bne @draw
@weak:
 lda #ARM_HEAD+17
@draw:
 jsr draw_shape
@skip:
 ldx look_hi
 cpx arm_end
 beq @done
 inx
 jmp @part
@done:
 rts
