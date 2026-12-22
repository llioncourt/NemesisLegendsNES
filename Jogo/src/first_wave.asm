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
