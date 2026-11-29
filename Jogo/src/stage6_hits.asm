; A shot in the battery corridor can meet two hulls and four vulnerable
; joints. Intersect its occupied scanlines with those six NES silhouettes.
; Each weapon damages only the nearest contact, including a continuous laser.
s6_target=$6600
s6_winner=$6601
s6_best_x=$6602
s6_line=$6604
s6_last_line=$6605
s6_last_x=$6606
s6_row_byte=$6607
s6_first_bit=$6608
s6_first_x=$6609

s6_weapon_query:
 lda #$ff
 sta s6_winner
 sta s6_best_x
 lda #0
 sta s6_target
@target:
 ldx s6_target
 cpx #2
 bcs @joint
 lda arm_live,x
 beq @next
 lda arm_cx,x
 sta arm_ax
 lda arm_cy,x
 sta arm_ay
 lda #32
 sta arm_size
 jsr arm_root_picture
 jmp @test
@joint:
 dex
 dex
 txa
 lsr a
 tay
 lda arm_live,y
 beq @next
 lda arm_limb,x
 beq @next
 lda limb_start,x
 clc
 adc arm_weak
 tax
 lda s6_node_valid,x
 beq @next
 lda node_x,x
 sta arm_ax
 lda node_y,x
 sta arm_ay
 lda #8
 sta arm_size
 lda #17
@test:
 tax
 jsr s6_shape_contact
@next:
 inc s6_target
 lda s6_target
 cmp #6
 bcc @target
 ldx s6_winner
 bmi @miss
 cpx #2
 bcc @core
 dex
 dex
 jsr arm_damage_limb
 jmp @hit
@core:
 jsr arm_damage_root
@hit:
 lda s6_best_x
 sta beam_sample
 ldx slot
 sec
 rts
@miss:
 ldx slot
 clc
 rts

s6_shape_contact:
 lda win_hi
 cmp arm_ax
 bcs @reach_x
 rts
@reach_x:
 lda win_hi+1
 cmp arm_ay
 bcs @reach_y
 rts
@reach_y:
 lda win_lo
 sec
 sbc arm_ax
 bcc @vertical
 cmp arm_size
 bcs @miss
@vertical:
 lda win_lo+1
 cmp arm_ay
 bcs @first_y
 lda arm_ay
@first_y:
 sta s6_line
 sec
 sbc arm_ay
 cmp arm_size
 bcs @miss
 lda arm_ay
 clc
 adc arm_size
 bcs @end_y
 sec
 sbc #1
 cmp win_hi+1
 bcc @last
@end_y:
 lda win_hi+1
@last:
 sta s6_last_line
 lda arm_pixels_lo,x
 sta ink_ptr
 lda arm_pixels_hi,x
 sta ink_ptr+1
@row:
 lda profile
 bmi @beam
 lda s6_line
 sec
 sbc win_lo+1
 tax
 lda sc5_row_left,x
 sta s6_first_x
 lda sc5_row_right,x
 jmp @bounds
@beam:
 lda win_lo
 sta s6_first_x
 lda win_hi
@bounds:
 sec
 sbc arm_ax
 bcc @next
 cmp arm_size
 bcc @right
 lda arm_size
 sec
 sbc #1
@right:
 sta s6_last_x
 lda s6_first_x
 sec
 sbc arm_ax
 bcs @left
 lda #0
@left:
 cmp s6_last_x
 bcc @scan
 beq @scan
@next:
 inc s6_line
 lda s6_last_line
 cmp s6_line
 bcs @row
@miss:
 rts
@scan:
 sta s6_first_bit
 lda s6_line
 sec
 sbc arm_ay
 ldx arm_size
 cpx #32
 bne @stride
 asl a
 asl a
@stride:
 sta s6_row_byte
 lda s6_first_bit
 lsr a
 lsr a
 lsr a
 clc
 adc s6_row_byte
 tay
 lda s6_first_bit
 and #7
 tax
 lda (ink_ptr),y
 and span_from_lo,x
 sta ray_bits
 lda s6_first_bit
 and #$f8
 tax
@byte:
 lda ray_bits
 bne @pixel
 txa
 clc
 adc #8
 tax
 cpx s6_last_x
 beq @read
 bcs @next
@read:
 iny
 lda (ink_ptr),y
 sta ray_bits
 jmp @byte
@pixel:
 lsr a
 bcs @candidate
 inx
 bne @pixel
@candidate:
 cpx s6_last_x
 beq @inside
 bcs @next
@inside:
 txa
 clc
 adc arm_ax
 cmp s6_best_x
 bcc @record
 bne @next
 ldy s6_winner
 bpl @next
@record:
 sta s6_best_x
 lda s6_target
 sta s6_winner
 jmp @next
