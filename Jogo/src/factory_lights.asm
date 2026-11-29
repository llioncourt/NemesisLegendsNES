p4_light_step=$61df
p4_light_state=$61e0
p4_light_dirty=$61e2
p4_light_sector=$61e3
p4_light_end=$61e4
p4_light_phys=$61e5
p4_light_limit=$61e6
p4_light_clip=$61e7
p4_light_pos=$61e8
p4_light_value=$61e9

p4_light_tick:
 lda p4_light_step
 and #1
 tax
 lda p4_light_step
 lsr a
 clc
 adc #1
 sta p4_light_state,x
 inx
 stx p4_light_dirty
 inc p4_light_step
 lda p4_light_step
 and #3
 sta p4_light_step
 rts
p4_light_index:
 ; A holds the high byte, Y the low byte of an incoming world column.
 lsr a
 tya
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 tax
 rts
p4_light_pick:
 lda p4_ly,y
 asl a
 lda #0
 rol a
 tax
 lda p4_light_state,x
 beq @blank
 cmp #2
 beq @cross
 lda p4_dot,y
 rts
@cross:
 lda p4_cross,y
@blank:
 rts
p4_column_lights:
 lda world
 and #31
 sta p4_light_pos
 ldy world
 lda world_hi
 jsr p4_light_index
 lda p4_light_first+1,x
 sta p4_light_end
 ldy p4_light_first,x
@item:
 cpy p4_light_end
 bcs @done
 lda p4_lx,y
 cmp p4_light_pos
 bcc @next
 bne @done
 jsr p4_light_pick
 sta p4_light_value
 lda p4_ly,y
 and #31
 tax
 lda p4_light_value
 sta column,x
@next:
 iny
 bne @item
@done:
 rts
p4_light_flush:
 lda p4_light_dirty
 bne @near_done_86
 jmp @done
@near_done_86:
 lda p2_anim_pending
 beq @near_done_88
 jmp @done
@near_done_88:
 ldy cam
 lda cam_hi
 jsr p4_light_index
 cpx #16
 bcc @near_forget_93
 jmp @forget
@near_forget_93:
 stx p4_light_sector
 inx
 inx
 stx p4_light_limit
 lda #<arena_commands
 sta arena_list
 lda #>arena_commands
 sta arena_list+1
 lda cam
 and #31
 sta p4_light_clip
@sector:
 ldx p4_light_sector
 lda p4_light_first+1,x
 sta p4_light_end
 ldy p4_light_first,x
@entry:
 cpy p4_light_end
 bcs @advance
 ; On the first sector x >= fine-column, on the second x < fine-column.
 lda p4_light_limit
 sec
 sbc p4_light_sector
 cmp #2
 lda p4_lx,y
 bcc @last
 cmp p4_light_clip
 bcc @skip
 bcs @visible
@last:
 cmp p4_light_clip
 bcs @skip
@visible:
 jsr p4_light_pick
 sta p4_light_value
 inx
 cpx p4_light_dirty
 bne @skip
 sty p4_light_pos
 lda p4_ly,y
 and #31
 clc
 adc #4
 sta p4_light_phys
 lsr a
 lsr a
 lsr a
 ora #$20
 ldx p4_light_sector
 pha
 txa
 and #1
 asl a
 asl a
 sta p4_walk
 pla
 ora p4_walk
 ldy #6
 jsr p4_light_write
 lda p4_light_phys
 asl a
 asl a
 asl a
 asl a
 asl a
 ldy p4_light_pos
 ora p4_lx,y
 ldy #6
 jsr p4_light_write
 lda p4_light_value
 ldy #7
 jsr p4_light_write
 ldy p4_light_pos
@skip:
 iny
 bne @entry
@advance:
 inc p4_light_sector
 lda p4_light_sector
 cmp p4_light_limit
 bcs @near_sector_174
 jmp @sector
@near_sector_174:
 ldy #0
 lda #$60
 sta (arena_list),y
 lda #1
 sta p2_anim_pending
@forget:
 lda #0
 sta p4_light_dirty
@done:
 rts
p4_light_write:
 pha
 sty p4_part
 ldy #0
 lda #$a9
 sta (arena_list),y
 iny
 pla
 sta (arena_list),y
 iny
 lda #$8d
 sta (arena_list),y
 iny
 lda p4_part
 sta (arena_list),y
 iny
 lda #$20
 sta (arena_list),y
 clc
 lda arena_list
 adc #5
 sta arena_list
 bcc @done
 inc arena_list+1
@done:
 rts
