; Flight state is volatile cartridge RAM. These entry points stay mapped while
; the live display lists, terrain, actor and flight banks use the $C000 window.
flow_state=$7120
flow_phys=$7121
flow_fine=$7122
flow_travel=$7123
flow_travel_hi=$7124
flow_next=$7125
flow_star_phase=$7126
flow_dirty=$7127
flow_old_left=$7128
flow_old_right=$7129
flow_step=$712a
flow_obj_page=$712b
flow_star_x=$712c
field_bias=$7130
flow_erase_col=$7131
stone_x=$7133
stone_dx=$7134
stone_y=$7135

flow_begin:
 lda #FLOW_BANK
 sta $9000
 jmp cin_route
flow_travel_begin:
 lda #0
 sta advance
 sta column_flag
 sta arena_dirty
 sta arena_request
 sta fort_state
 sta fort_redraw
 sta gun_patch
 sta blend_valid
 sta mo_pending
 sta s2_storm
 sta capsule
 ldx #11
@actors:
 sta enemy,x
 dex
 bpl @actors
 jsr bolts_clear
 jsr lava_clear
 jsr arms_clear
 lda #FLOW_BANK
 sta $9000
 jmp flow_depart

flow_refresh:
 lda flow_state
 beq @done
 lda #FLOW_BANK
 sta $9000
 jmp flow_scroll
@done:
 rts

flow_draw:
 lda flow_state
 beq @done
 lda #FLOW_BANK
 sta $9000
 jmp flow_draw_stars
@done:
 rts

flow_column:
 jsr prepare_column
 lda #1
 sta column_flag
 rts

flow_arrived:
 jsr queue_leading_column
 jmp scroll_regs

flow_mount:
 lda next_room
 cmp #ROOM_COUNT
 bcc @field
 lda #0
 sta flow_state
 lda #END_CODE_BANK
 sta $9000
 jmp start_ending
@field:
 sta room
 ldx player
 sta pilot_room,x
 cmp room_reached
 bcc @checkpoint
 sta room_reached
@checkpoint:
 lda #0
 sta cam
 sta cam_hi
 sta pilot_cp,x
 sta pilot_cp+2,x
 jsr save_progress
 lda #2
 sta flow_state
 jsr warm_room
 lda #FLOW_BANK
 sta $9000
 jmp flow_approach

flow_erase_vblank:
 lda #$a4
 sta $2000
 ldy #0
@column:
 lda flow_erase_col,y
 and #32
 lsr a
 lsr a
 lsr a
 ora #$20
 sta $2006
 lda flow_erase_col,y
 and #31
 ora #$80
 sta $2006
 lda #0
 ldx #0
@air:
 sta $2007
 inx
 cpx #22
 bne @air
 iny
 cpy flow_dirty
 beq @done
 cpy #2
 bcc @column
@done:
 lda #0
 sta flow_dirty
 rts

flow_set_obj:
 lda p4_family
 beq @normal
 lda flow_state
 bne @normal
 jmp p4_obj_video
@normal:
 ldx flow_obj_page
 cpx #SPRITE_H
 bcc @shared
 cpx #S7_OBJECTS
 bcc @private
 cpx #S8_OBJECTS+1
 bcc @shared
@private:
 txa
 sta $c000
 clc
 adc #1
 sta $c010
 adc #1
 sta $d000
 adc #1
 cpx #SPRITE_V
 bne @final
 lda #SPRITE_H+3
@final:
 sta $d010
 rts
@shared:
 lda #SPRITE_H
 sta $c000
 inx
 stx $c010
 inx
 stx $d000
 lda #SPRITE_H+3
 sta $d010
 rts

p2_fast_column:
 lda #$a4
 sta $2000
 lda write_x
 and #32
 lsr a
 lsr a
 lsr a
 ora #$20
 sta $2006
 lda write_x
 and #31
 ora #$80
 sta $2006
 lda column+0
 sta $2007
 lda column+1
 sta $2007
 lda column+2
 sta $2007
 lda column+3
 sta $2007
 lda column+4
 sta $2007
 lda column+5
 sta $2007
 lda column+6
 sta $2007
 lda column+7
 sta $2007
 lda column+8
 sta $2007
 lda column+9
 sta $2007
 lda column+10
 sta $2007
 lda column+11
 sta $2007
 lda column+12
 sta $2007
 lda column+13
 sta $2007
 lda column+14
 sta $2007
 lda column+15
 sta $2007
 lda column+16
 sta $2007
 lda column+17
 sta $2007
 lda column+18
 sta $2007
 lda column+19
 sta $2007
 lda column+20
 sta $2007
 lda column+21
 sta $2007
 lda write_x
 and #3
 beq @attrs
 rts
@attrs:
 lda write_x
 and #32
 lsr a
 lsr a
 lsr a
 ora #$23
 tay
 lda write_x
 and #31
 lsr a
 lsr a
 ora #$c8
 sty $2006
 sta $2006
 ldx column+25
 stx $2007
 clc
 adc #8
 sty $2006
 sta $2006
 ldx column+26
 stx $2007
 clc
 adc #8
 sty $2006
 sta $2006
 ldx column+27
 stx $2007
 clc
 adc #8
 sty $2006
 sta $2006
 ldx column+28
 stx $2007
 clc
 adc #8
 sty $2006
 sta $2006
 ldx column+29
 stx $2007
 clc
 adc #8
 sty $2006
 sta $2006
 ldx column+30
 stx $2007
 rts

rock_bullet_sample:
 jsr field_wall
 bcc @finish
 jsr rock_break
 sec
@finish:
 jmp combat_return
