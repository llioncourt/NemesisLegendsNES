; Select an installation by absolute scroll column. The background and shot/pilot
; collisions consume the same native character, including a rotor's displayed phase.
np_feature=$67e0
np_dx=$67e1
np_state=$67e3
np_rel=$67e4
np_code_id=$67e5
np_saved_row=$67e6
np_base=$67e7
np_iptr=$82

np_find:
 lda world_hi
 cmp #2
 bcs @empty
 ldy world
 lda world_hi
 bne @second
 lda np_lane,y
 jmp @index
@second:
 lda np_lane+256,y
@index:
 cmp #NP_FEATURES
 bcs @empty
 tax
 stx np_feature
 lda world
 sec
 sbc np_left,x
 sta np_dx
 sec
 rts
@empty:
 clc
 rts

np_column:
 jsr np_find
 bcs @continue_43
 jmp @done
@continue_43:
 lda #0
 cpx #12
 bcs @store
 cpx #4
 bcc @hatch
 ldy n2_frame,x
 lda np_cycle,y
 asl a
 asl a
 asl a
 asl a
 ora n2_dir,x
 jmp @store
@hatch:
 lda n2_frame,x
@store:
 sta np_state
 lda world
 and #63
 tay
 lda np_state
 sta np_cached,y
 lda #0
 sta np_rel
@cell:
 jsr np_native
 sta np_code_id
 ldx np_feature
 lda np_top,x
 clc
 adc np_rel
 lsr a
 lsr a
 lsr a
 tay
 lda np_ink_lo,y
 sta np_iptr
 lda np_ink_hi,y
 sta np_iptr+1
 ldy np_code_id
 lda (np_iptr),y
 pha
 ldx np_feature
 lda np_top,x
 clc
 adc np_rel
 tay
 pla
 sta column,y
 inc np_rel
 lda np_rel
 cmp np_height,x
 bcc @cell
@done:
 rts

np_wall:
 stx np_saved_row
 jsr np_find
 bcc @under
 lda np_saved_row
 sec
 sbc np_top,x
 bcc @under
 cmp np_height,x
 bcs @under
 sta np_rel
 lda world
 and #63
 tay
 lda np_cached,y
 sta np_state
 jsr np_native
 beq @empty
 cmp #NP_SOLID
 bcs @empty
 ldx np_saved_row
 sec
 rts
@under:
 lda mo_original
 cmp #1
 ldx np_saved_row
 rts
@empty:
 ldx np_saved_row
 clc
 rts

np_native:
 ldx np_feature
 cpx #4
 bcs @structure
 lda np_state
 cmp #3
 bcc @open_hatch
 lda np_flags,x
 clc
 adc #6
 jmp @form
@open_hatch:
 ldy np_flags,x
 beq @form
 clc
 adc #3
@form:
 tay
 lda np_hatch_base,y
 clc
 adc np_dx
 sta np_base
 ldy np_rel
 lda np_row6,y
 clc
 adc np_base
 tay
 lda np_hatch,y
 rts
@structure:
 cpx #12
 bcs @gate
 lda np_state
 lsr a
 lsr a
 lsr a
 lsr a
 tay
 lda np_rotor_base,y
 clc
 adc np_dx
 sta np_base
 lda np_state
 and #15
 clc
 adc np_rel
 cmp #14
 bcc @shift
 sbc #14
@shift:
 asl a
 asl a
 clc
 adc np_base
 tay
 lda np_rotor,y
 rts
@gate:
 lda np_flags,x
 eor #1
 asl a
 asl a
 sta np_base
 lda np_dx
 asl a
 clc
 adc np_rel
 adc np_base
 tay
 lda np_gate,y
 rts
np_row6:
 db 0,6,12
np_hatch_base:
 db 0,18,36,54,72,90,108,126
np_rotor_base:
 db 0,56,112
