field_upper_page=$713b
field_last_page=$713c
p4_video:
 lda p4_phase
 cmp #3
 bcs @arena
 lda field_upper_page
 sta visible_chr+2
 lda field_last_page
 sta visible_chr+3
 jmp @objects
@arena:
 ldx p4_pattern_regs
 stx visible_chr
 ldx p4_pattern_regs+1
 stx visible_chr+1
 ldx p4_pattern_regs+2
 stx visible_chr+2
@objects:
 lda flow_state
 beq p4_obj_video
@done:
 rts
p4_obj_video:
 ldx p4_obj_index
 lda p4_obj_pages,x
 sta $c000
 lda p4_obj_pages+1,x
 sta $c010
 lda p4_obj_pages+2,x
 sta $d000
 lda p4_obj_pages+3,x
 sta $d010
 rts

campaign_exit:
 lda exit_normal,x
 cpx #SECOND_ROOM
 bcc @done
 ldy player
 pha
 lda p7_ret,y
 beq @out
 pla
 lda return_exit-SECOND_ROOM,x
 rts
@out:
 pla
@done:
 rts

cr_bridge:
 lda room
 cmp #27
 bcc @other
 lda #37
 sta $9000
 jmp vn_dispatch
@other:
 cmp #P6_ROOM+3
 bne @crystals
 lda #38
 sta $9000
 jmp p7_dispatch
@crystals:
 lda #P6_BANK
 sta $9000
 jmp cr_dispatch
vn_far:
 sty $9000
 jsr p4_indirect
 ldy #37
 sty $9000
 rts
p7_far:
 sty $9000
 jsr p4_indirect
 ldy #38
 sty $9000
 rts

; All three callers execute resident code after the cartridge window changes.
p7_restore_return:
 lda #P6_BANK
 sta $9000
 jsr cr_load_return
 lda #END_CODE_BANK
 sta $9000
 rts
home_place_bridge:
 lda #P6_BANK
 sta $9000
 jmp cr_place_ship
home_loss_bridge:
 lda #P6_BANK
 sta $9000
 jmp cr_return_loss

home_handoff_bridge:
 lda #SEVENTH_BANK
 sta $9000
 jsr p5_handoff
 lda #FLOW_BANK
 sta $9000
 rts
