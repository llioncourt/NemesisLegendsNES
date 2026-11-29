; Called in the actor bank, where interpolation tables are available.
carrier_next=$6e82
field_pose:
 lda enemy,x
 cmp #7
 beq @mount
 jmp actor_pose
@mount:
 lda enemy_phase,x
 clc
 adc #SECOND_TURRET
 rts
draw_field_actor:
 lda enemy_drop,x
 beq @plain
 lda enemy,x
 cmp #19
 bne @tint
 lda enemy_phase,x             ; p03:$AFB0 switches the spent form to ink 13
 cmp #2
 bcs @plain
@tint:
 lda oam_full
 bne @done
 lda oam_pos
 sta drop_oam
 jsr draw_actor_shape
 ldy drop_oam
@red:
 cpy oam_pos
 beq @done
 lda $0202,y
 and #$fc
 ora #1
 sta $0202,y
 iny
 iny
 iny
 iny
 jmp @red
@plain:
 jmp draw_actor_shape
@done:
 rts

draw_actor_shape:
 lda enemy,x
 cmp #23
 bcc @older
 jmp planet_draw
@older:
 lda room
 cmp #7
 bne @seventh
 lda enemy,x
 cmp #2
 beq @basic
 cmp #5
 beq @common
 cmp #22
 beq @done
 jmp eighth_draw
@seventh:
 cmp #6
 bne @sixth
 lda enemy,x
 cmp #2
 beq @basic
 jmp seventh_draw
@sixth:
 cmp #5
 bne @fifth
 jmp sixth_draw_actor
@fifth:
 cmp #4
 bne @old
 lda enemy,x
 cmp #2
 beq @basic
 jmp fifth_draw_actor
@old:
 lda enemy,x
 cmp #9
 bcc @common
 jmp third_draw_actor
@common:
 cmp #5
 bne @field
 lda enemy_origin,x
 beq @basic
 jmp stage4_draw_ceiling
@field:
 cmp #3
 beq @second
 cmp #4
 beq @second
 cmp #8
 beq @second
@basic:
 jsr field_pose
 jmp draw_shape
@second:
 lda room
 cmp #3
 bne @stone
 jmp third_draw_actor
@stone:
 lda oam_full
 bne @done
 ldy s2_pose,x
 lda s2_shapes_lo,y
 sta shape_ptr
 lda s2_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts

draw_drops:
 lda capsule
 beq @done
 ldx #11
@next:
 lda drop_kind,x
 beq @skip
 lda drop_delay,x
 bne @skip
 lda oam_full
 bne @done
 stx drop_index
 lda oam_pos
 sta drop_oam
 lda drop_x,x
 sta obj_x
 lda drop_y,x
 sta obj_y
 lda #73
 jsr smooth_anchor
 ldx drop_index
 lda drop_kind,x
 cmp #3
 bcc @capsule
 jsr p2_pickup_bridge
 jmp @skip
@capsule:
 lda ticks
 lsr a
 lsr a
 lsr a
 and #3
 cmp #3
 bne @pose
 lda #1
@pose:
 clc
 adc #CAPSULE_POSE
 jsr draw_shape
 ldx drop_index
 lda drop_kind,x
 cmp #2
 bne @skip
 ; The native red capsule uses OBJ palette 1. OBJ 0 has the blue ramp.
 ldy drop_oam
@tint:
 cpy oam_pos
 beq @skip
 lda $0202,y
 and #$fc
 sta $0202,y
 iny
 iny
 iny
 iny
 jmp @tint
@skip:
 dex
 bpl @next
@done:
 rts
