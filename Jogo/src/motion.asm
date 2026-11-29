; Flight-only display anchors. The mapper exposes 8 KiB of writable cartridge
; RAM. These three volatile arrays sit beyond the persistent journal at $6000.
old_x=$6400
old_y=$6460
old_live=$64c0
blend_on=$7f0
blend_valid=$7f1
blend_phase=$7f2
blend_xreg=$7f3
blend_base=$7f4

save_motion:
 lda #1
 sta blend_valid
 sta old_live
 lda shipx
 sta old_x
 lda shipy
 sta old_y
 ldx #8
@shots:
 lda shots,x
 sta old_live+1,x
 lda shot_x,x
 sta old_x+1,x
 lda shot_y,x
 sta old_y+1,x
 dex
 bpl @shots
 ldx #1
@options:
 lda #0
 cpx options
 bcs @inactive
 lda #1
@inactive:
 sta old_live+10,x
 lda option_x,x
 sta old_x+10,x
 lda option_y,x
 sta old_y+10,x
 dex
 bpl @options
 ldx #11
@actors:
 lda enemy,x
 sta old_live+12,x
 lda enemy_x,x
 sta old_x+12,x
 lda enemy_y,x
 sta old_y+12,x
 lda lava_live,x
 sta old_live+35,x
 lda lava_x,x
 sta old_x+35,x
 lda lava_y,x
 sta old_y+35,x
 dex
 bpl @actors
 ldx #9
@bolts:
 lda bolt_active,x
 sta old_live+24,x
 lda bolt_x,x
 sta old_x+24,x
 lda bolt_y,x
 sta old_y+24,x
 dex
 bpl @bolts
 ldx #11
@drops:
 lda capsule
 beq @stale
 lda drop_kind,x
 ldy drop_delay,x
 beq @stale
 lda #0
@stale:
 sta old_live+73,x
 lda drop_x,x
 sta old_x+73,x
 lda drop_y,x
 sta old_y+73,x
 dex
 bpl @drops
 lda room
 cmp #3
 bne @arms
 ldx #7
@formation:
 lda s3_life,x
 sta old_live+85,x
 lda s3_body_x,x
 sta old_x+85,x
 lda s3_body_y,x
 sta old_y+85,x
 dex
 bpl @formation
@arms:
 lda arm_sequence_on
 beq @done
 ldx #1
@cores:
 lda arm_live,x
 sta old_live+47,x
 lda arm_cx,x
 sta old_x+47,x
 lda arm_cy,x
 sta old_y+47,x
 dex
 bpl @cores
 ldx #23
@links:
 lda #1
 sta old_live+49,x
 lda node_x,x
 sta old_x+49,x
 lda node_y,x
 sta old_y+49,x
 dex
 bpl @links
@done:
 rts

; A is the start of the slot range, X is the index. X is preserved.
; Each object gets its own old anchor, independent of OAM order and pose.
mix_anchor:
 stx blend_xreg
 sta blend_base
 txa
 clc
 adc blend_base
 tay
 lda old_live,y
 beq @done
 ldx blend_base
 cpx #12
 bne @shot
 ldx blend_xreg
 cmp enemy,x
 bne @done
@shot:
 lda blend_base
 cmp #1
 bne @bolt
 ldx blend_xreg
 lda shot_age,x
 cmp #2
 bcc @done
@bolt:
 lda blend_base
 cmp #24
 bne @mix
 ldx blend_xreg
 lda bolt_active,x
 cmp old_live,y
 bne @done
@mix:
 lda obj_x
 sec
 sbc old_x,y
 clc
 adc #12
 cmp #25
 bcs @done
 ora blend_phase
 tax
 lda obj_y
 sec
 sbc old_y,y
 clc
 adc #12
 cmp #25
 bcs @done
 ora blend_phase
 sta blend_base
 lda motion_offset,x
 clc
 adc old_x,y
 sta obj_x
 ldx blend_base
 lda motion_offset,x
 clc
 adc old_y,y
 sta obj_y
@done:
 ldx blend_xreg
 rts
