; Working records use the space occupied by star debris during the ending.
; The room setup clears them on entry and checkpoint retry.
mo_wait=$660
mo_burst=$68c
mo_display=$6b8
mo_index=$7cf
mo_pending=$7d0
mo_hi=$7d1
mo_lo=$7d5
mo_tile=$7d9
mo_cam_lo=$7dd
mo_cam_hi=$7de
mo_screen=$7df
mo_anchor=$7e0
aim_kind=$7e1
mo_draw_open=$7e2
mo_hp=$6600
mo_edit_cursor=$6630
mo_dead_count=$6660
mo_lane_pos=$6661
mo_row=$6662
mo_col=$6663
mo_original=$6664
mo_pixel=$6665
mo_segment=$6666
mo_batch_pos=$6667
mo_end_edit=$6668
mo_bit=$6669

moai_clear:
 lda #0
 sta mo_dead_count
 ldx #MO_COUNT-1
@slot:
 sta mo_burst,x
 sta mo_display,x
 sta mo_edit_cursor,x
 lda mo_hp_native
 sta mo_hp,x
 lda #24
 sta mo_wait,x
 lda #0
 dex
 bpl @slot
 rts

moai_step:
 lda cam
 sta mo_cam_lo
 lda cam_hi
 sta mo_cam_hi
 ldx #3
@shift:
 asl mo_cam_lo
 rol mo_cam_hi
 dex
 bne @shift
 lda mo_cam_lo
 ora fine
 sta mo_cam_lo
 ldx #0
@each:
 stx mo_index
 lda mo_hp,x
 bne @alive
 lda mo_edit_cursor,x
 beq @dead
 lda mo_pending
 bne @dead
 jsr moai_rubble_batch
@dead:
 jmp @next
@alive:
 lda mo_xlo,x
 sec
 sbc mo_cam_lo
 sta mo_screen
 lda mo_xhi,x
 sbc mo_cam_hi
 bne @next
 lda mo_screen
 sec
 sbc mo_offset,x
 bcc @close
 sta mo_anchor
 cmp #24
 bcc @close
 lda mo_wait,x
 beq @trigger
 dec mo_wait,x
 bne @sync
@trigger:
 lda mo_burst,x
 beq @test_angle
 dec mo_burst,x
 beq @reload
 lda #4                    ; p01:$6093
 sta mo_wait,x
 lda mo_screen
 sta fire_x
 lda mo_y,x
 sta fire_y
 lda #4                    ; ring from Gradius II actor $37
 jsr fire_typed
 bcc @aimed
 jsr n1_ring_speed
@aimed:
 ldx mo_index
 jmp @sync
@reload:
 lda n1_moai_gap           ; p01:$60BA: $40 - 2*E111
 sta mo_wait,x
 bne @sync
@test_angle:
 jsr moai_sees_ship
 bcc @sync
 lda #16                   ; p01:$6124/$6128
 sta mo_wait,x
 sta mo_burst,x
 bne @sync
@close:
 lda #0
 sta mo_burst,x
@sync:
 lda mo_pending
 bne @next
 lda mo_burst,x
 beq @visible
 lda #1
@visible:
 cmp mo_display,x
 beq @next
 sta mo_display,x
 jsr moai_queue
@next:
 inx
 cpx #MO_COUNT
 bcs @end
 jmp @each
@end:
 rts

moai_sees_ship:
 ldy mo_kind,x
 cpy #2
 bcs @flat
 lda mo_anchor_y,x
 clc
 adc #64
 cmp shipy
 bcc @no
 cpy #1
 beq @right
 lda mo_anchor
 clc
 adc #20
 cmp shipx
 rts
@right:
 lda mo_anchor
 sec
 sbc #52
 bcc @no
 cmp shipx
 bcs @no
 sec
 rts
@flat:
 lda mo_anchor_y,x
 cpy #3
 beq @above
 clc
 adc #24
 cmp shipy
 bcs @no
 sec
 rts
@above:
 cmp shipy
 rts
@no:
 clc
 rts

moai_queue:
 sta mo_draw_open
 txa
 asl a
 asl a
 tay
 ldx #0
@tile:
 lda mo_addr_hi,y
 sta mo_hi,x
 lda mo_addr_lo,y
 sta mo_lo,x
 lda mo_draw_open
 beq @closed
 lda mo_open,y
 jmp @put
@closed:
 lda mo_shut,y
@put:
 sta mo_tile,x
 iny
 inx
 cpx #4
 bcc @tile
 lda #1
 sta mo_pending
 ldx mo_index
 rts

; Lookup at most the statues overlapping one world column (zero terminator).
moai_lane:
 ldy world
 lda world_hi
 beq @first
 lda mo_lanes+256,y
 rts
@first:
 lda mo_lanes,y
 rts

; The MSX accepts a shot only during the open-mouth burst ($7936).
; The Famicom art supplies the actual point of contact on screen.
moai_hit:
 ldx slot
 lda cam
 asl a
 asl a
 asl a
 ora fine
 clc
 adc shot_x,x
 sta mo_pixel
 lda shot_x,x
 clc
 adc fine
 ror a
 lsr a
 lsr a
 clc
 adc cam
 sta world
 lda cam_hi
 adc #0
 sta world_hi
 cmp room_width_hi+2
 bcc @lane
 bne @miss
 lda world
 cmp room_width_lo+2
 bcc @lane
@miss:
 ldx slot
 clc
 rts
@lane:
 jsr moai_lane
 tay
 sty mo_lane_pos
@candidate:
 lda mo_lane_ids,y
 beq @miss
 tax
 dex
 lda mo_burst,x
 beq @next
 lda mo_y,x
 sec
 ldy slot
 sbc shot_y,y
 clc
 adc #8
 cmp #16
 bcs @next_saved
 ; The weapon dispatcher already walks the visible beam. This point covers
 ; only the local mouth, so a second length never extends past a wall.
 lda #1
 sta mo_segment
 ldy slot
@width:
 lda mo_xlo,x
 sec
 sbc mo_pixel
 cmp mo_segment
 bcc @accepted
 clc
 adc #16
 bcc @next_saved
@accepted:
 lda shot_kind,y
 cmp #3
 beq @laser
 lda mo_normal_damage
 jmp @damage
@laser:
 lda mo_laser_damage
@damage:
 sta mo_bit
 lda mo_hp,x
 sec
 sbc mo_bit
 beq @destroy
 bcc @destroy
 sta mo_hp,x
 sec
 rts
@destroy:
 inc fx_request+SND_07
 jsr blast_impact
 lda #0
 sta mo_hp,x
 sta mo_burst,x
 lda #1
 sta mo_edit_cursor,x
 inc mo_dead_count
 jsr score_ten
 sec
 rts
@next_saved:
 ldy mo_lane_pos
@next:
 iny
 sty mo_lane_pos
 jmp @candidate

; Up to four cells are published in each VBlank that has no column/HUD upload.
; Short final batches repeat the last write. Each instance has its own cursor.
moai_rubble_batch:
 ldy mo_kind,x
 lda mo_death_end,y
 sta mo_end_edit
 lda mo_death_start,y
 clc
 adc mo_edit_cursor,x
 tay
 dey
 lda #0
 sta mo_batch_pos
@cell:
 ldx mo_index
 lda mo_left_lo,x
 clc
 adc mo_edit_x,y
 clc
 adc field_bias
 sta mo_col
 lda mo_top,x
 clc
 adc mo_edit_y,y
 clc
 adc #4
 sta mo_row
 asl a
 asl a
 asl a
 asl a
 asl a
 sta mo_bit
 lda mo_col
 and #31
 ora mo_bit
 ldx mo_batch_pos
 sta mo_lo,x
 lda mo_col
 and #32
 lsr a
 lsr a
 lsr a
 ora #$20
 sta mo_bit
 lda mo_row
 lsr a
 lsr a
 lsr a
 ora mo_bit
 sta mo_hi,x
 lda mo_edit_tile,y
 sta mo_tile,x
 inc mo_batch_pos
 iny
 ldx mo_index
 inc mo_edit_cursor,x
 cpy mo_end_edit
 beq @last
 lda mo_batch_pos
 cmp #4
 bcc @cell
 bcs @ready
@last:
 lda #0
 sta mo_edit_cursor,x
 ldx mo_batch_pos
@pad:
 cpx #4
 bcs @ready
 lda mo_lo-1,x
 sta mo_lo,x
 lda mo_hi-1,x
 sta mo_hi,x
 lda mo_tile-1,x
 sta mo_tile,x
 inx
 bne @pad
@ready:
 lda #1
 sta mo_pending
 ldx mo_index
 rts

; A changed tile follows the wreck's solid mask. Other tiles retain their
; original map collision. This is also used by missiles and walking actors.
moai_wall:
 lda target_y
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 sta mo_row
 jsr moai_lane
 tay
@candidate:
 lda mo_lane_ids,y
 beq @original
 sty mo_lane_pos
 tax
 dex
 lda mo_hp,x
 bne @next
 lda mo_row
 sec
 sbc mo_top,x
 cmp #6
 bcs @next
 sta mo_segment
 lda world
 sec
 sbc mo_left_lo,x
 tay
 lda bit_masks,y
 sta mo_bit
 lda mo_kind,x
 asl a
 sta mo_col
 asl a
 clc
 adc mo_col
 adc mo_segment
 tay
 lda mo_changed,y
 and mo_bit
 beq @next
 lda mo_solid,y
 and mo_bit
 beq @air
 sec
 rts
@next:
 ldy mo_lane_pos
 iny
 jmp @candidate
@original:
 lda mo_original
 beq @air
 sec
 rts
@air:
 clc
 rts
