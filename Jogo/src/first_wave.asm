legacy_wave:
 lda room
 cmp #3
 bcc @groups
 cmp #8
 bcs @groups
 rts
@groups:
 lda group_left
 bne @done
 lda distance_hi
 bne @sector
 lda distance
 cmp #128
 bcs @sector
 and #7
 bne @done
 lda room
 beq @fighter_group
 cmp #1
 beq @fighter_group
 cmp #6
 bcc @sector
 cmp #8
 bcs @done
@fighter_group:
 jsr begin_squad
 bcc @done
 lda group_id
 and #1
 beq @above
 lda #176
 bne @level
@above:
 lda #32
@level:
 sta group_y
 lda #6
 sta group_left
 lda #1
 sta group_wait
 rts
@sector:
 lda distance
 and #7
 bne @done
 ldx room
 cpx #8
 bcs @done
 ; The per-sector bit mask and its producer IDs come from the MSX ROM.
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 and #15
 sta temp
 txa
 asl a
 asl a
 asl a
 asl a
 ora temp
 tax
 lda legacy_sectors,x
 beq @done
 sta room_mode
 and #4
 beq @jumper
 lda #5
 jsr spawn_ground
@jumper:
 lda room_mode
 and #8
 beq @done
 lda #6
 jsr spawn_ground
@done:
 rts

turning_step:
 lda enemy_vx,x
 bmi @towards
 clc
 adc enemy_x,x
 bcc @x
 jmp @remove
@towards:
 clc
 adc enemy_x,x
 bcs @x
 jmp @remove
@x:
 sta enemy_x,x
 lda enemy_y,x
 clc
 adc enemy_vy,x
 sta enemy_y,x
 lda enemy_phase,x
 beq @first
 cmp #1
 beq @reverse
 cmp #2
 beq @second
 cmp #3
 bne @done
 lda shipy
 sec
 sbc enemy_y,x
 clc
 adc #4
 cmp #9
 bcs @done
 inc enemy_phase,x
 lda #0
 sta enemy_vy,x
 rts
@first:
 lda #$81
 bne @turn
@second:
 lda #$51
@turn:
 sta temp
 lda enemy_y,x
 cmp #104
 bcc @test
 dec temp
 dec temp
@test:
 lda enemy_x,x
 cmp temp
 bcs @done
 inc enemy_phase,x
 lda #4
 sta enemy_vx,x
 lda enemy_y,x
 cmp #104
 lda #4
 bcc @vertical
 lda #$fc
@vertical:
 sta enemy_vy,x
 rts
@reverse:
 lda enemy_x,x
 cmp #$9f
 bcc @done
 inc enemy_phase,x
 lda #$fc
 sta enemy_vx,x
 lda #0
 sta enemy_vy,x
 lda enemy_y,x
 and #$f8
 sta enemy_y,x
@done:
 rts
@remove:
 jmp release_fighter


; Precompute the finite shot's true swept extent on every scanline. A laser
; already supplies two continuous horizontal segments in win_lo/win_hi.
fifth_sweep:
 ldx profile
 bmi @query
 lda win_lo+1
 sta ray_y
 lda sweep_offset,x
 sta sc5_sweep_idx
 ldx #0
@row:
 stx sc5_sweep_row
 ldx sc5_sweep_idx
 ldy sweep_row_left,x
 lda prior_x
 jsr signed_offset
 ldx sc5_sweep_row
 sta sc5_row_left,x
 ldx sc5_sweep_idx
 ldy sweep_row_right,x
 lda prior_x
 jsr signed_offset
 ldx sc5_sweep_row
 sta sc5_row_right,x
 inc sc5_sweep_idx
 inx
 inc ray_y
 lda win_hi+1
 cmp ray_y
 bcs @row
@query:
 lda room
 cmp #5
 bne @fifth
 jmp s6_weapon_query
@fifth:
 jmp combat_special
