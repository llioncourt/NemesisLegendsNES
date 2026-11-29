; These entry points run in the actor bank and share the original field pools.
stage4_fliers:
 lda s4_sector
 and #1
 beq @track
 jsr s2_curves
@track:
 lda s4_sector
 and #2
 beq @done
 jmp s2_trackers
@done:
 rts

stage4_ground_spawn:
 pha
 lda s4_carrier
 beq @tag
 lda carrier_cursor
 and #15
 tay
 inc carrier_cursor             ; p03:$A5BE counts requests even when the pool is full
 lda carrier_schedule,y
@tag:
 sta carrier_next
 pla
 jsr s2_alloc
 bcc @done
 lda carrier_next
 sta enemy_drop,x
 stx ground_slot
 lda #0
 sta enemy_origin,x
 sta actor_yfrac,x
 sta actor_vfrac,x
 lda s2_y
 cmp #48
 bne @side
 inc enemy_origin,x
@side:
 lda #2
 ldy s2_x
 beq @velocity
 lda #$fe
@velocity:
 sta enemy_vx,x
 lda #$fa
 sta enemy_vy,x
 jsr s2_rng
 and #31
 clc
 adc #45
 sta actor_timer,x
 lda enemy,x
 cmp #5
 bne @done
 jmp ground_fit
@done:
 rts

stage4_ceiling_fit:
 lda enemy_y,x
 sec
 sbc #8
 sta target_y
 lda enemy_x,x
 jsr ground_wall
 bcs @down
 lda target_y
 sec
 sbc #8
 sta target_y
 lda enemy_x,x
 jsr ground_wall
 bcs @done
 lda enemy_y,x
 cmp #48
 bcc @done
 beq @done
 sec
 sbc #8
 sta enemy_y,x
 rts
@down:
 lda enemy_y,x
 cmp #188
 bcs @done
 clc
 adc #8
 sta enemy_y,x
@done:
 rts

stage4_draw_ceiling:
 lda oam_full
 bne @done
 jsr actor_pose
 sec
 sbc #FLIGHT_ENEMY+3
 tay
 lda s4_ceiling_lo,y
 sta shape_ptr
 lda s4_ceiling_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts
