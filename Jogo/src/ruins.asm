; Field RAM is released when the boss takes over the arena window.
p3_row=$7480
p3_kind=$7540
p3_health=$7600
p3_visible_mask=$6300
p3_pending=$76c0
p3_id=$7700
p3_order=$7701
p3_rownum=$7702
p3_dx=$7703
p3_dy=$7704
p3_offset=$7705
p3_code=$7706
p3_limit=$7707
p3_probe_row=$7708
p3_clip_l=$7709
p3_clip_r=$770a
p3_delta_hi=$770b
p3_width=$770c
p3_cursor=$770d
p3_best=$770e
p3_chosen=$770f
p3_phase=$7710
p3_low_edge=$7711
p3_seen=$6100
p3_budget=$7744
p3_dirty_count=$7745
p3_first_row=$7746
p3_end_row=$7747
p3_ppu_hi=$7748
p3_ppu_lo=$7749
p3_seen_count=$774a
p3_dirty_top=$7760
p3_dirty_end=$77a0
p3_list=$80
p3_seq=$84
p3_table=$82
p3_target=$88
p3_active_ptr=$8a
p3_neighbor_ptr=$8c

p3_reset:
 ; On a campaign warp keep earned rank. Direct entry/death uses the MSX
 ; highest ordinary planet divided by two (p01:$68AA).
 lda #P3_BASE_RANK
 ldy flow_state
 cpy #2
 bne @fresh
 ldy n2_rank
 cpy #16
 bcs @fresh
 cpy #P3_BASE_RANK
 bcc @fresh
 tya
 pha
 lda n2_rankfrac
 jmp @save
@fresh:
 pha
 lda #0
@save:
 pha
 ldx #0
 lda #0
@clear:
 sta $6500,x
 sta $6600,x
 sta $6700,x
 inx
 bne @clear
 ldx #63
@ring:
 sta p3_pending,x
 dex
 bpl @ring
 sta p3_cursor
 sta p3_dirty_count
 sta p3_phase
 sta p3_gap6
 sta p3_count6
 sta p3_carry_i
 sta p3_schedule
 sta p3_prize_chain
 pla
 sta n2_rankfrac
 pla
 sta n2_rank
 ldx player
 lda p7_ret,x
 beq @field_rank
 lda home_rank,x
 sta n2_rank
 lda home_fraction,x
 sta n2_rankfrac
@field_rank:
 lda #N2_GATE_WAIT
 sta n2_grace
 ldx #0
@rows:
 lda #0
 sta p3_seen,x
 lda p3_initial_y,x
 sta p3_row,x
 lda p3_initial_k,x
 sta p3_kind,x
 lda p3_initial_hp,x
 sta p3_health,x
 inx
 cpx #P3_ALL
 bne @rows
 ldx #3
@hatches:
 lda #0
 sta p3_hatch_armed,x
 lda #48
 sta p3_hatch_wait,x
 lda #6
 sta p3_hatch_left,x
 dex
 bpl @hatches
 rts

; Apply the selected field's overlapping rectangles in cartridge drawing order.
p3_column:
 ldy world
 lda room
 cmp #P3_CAVE
 beq @cave
 lda world_hi
 bne @high
 lda p3_lanes0,y
 jmp @set
@high:
 lda p3_lanes0+256,y
 jmp @set
@cave:
 lda world_hi
 bne @cave_high
 lda p3_lanes1,y
 jmp @set
@cave_high:
 lda p3_lanes1+256,y
@set:
 tay
 lda p3_run_lo,y
 sta p3_seq
 lda p3_run_hi,y
 sta p3_seq+1
 ldy #0
@piece:
 lda (p3_seq),y
 cmp #255
 bne @near_p3_column_0_0
 jmp @cache
@near_p3_column_0_0:
 sty p3_order
 tax
 stx p3_id
 lda p3_kind,x
 bne @near_p3_column_1_0
 jmp @next
@near_p3_column_1_0:
 cmp #19
 bne @near_p3_column_1_1
 jmp @next
@near_p3_column_1_1:
 tay
 lda p3_form_lo,y
 sta p3_table
 lda p3_form_hi,y
 sta p3_table+1
 lda p3_w,y
 sta p3_width
 lda p3_h,y
 sta p3_limit
 lda p3_row,x
 sta p3_rownum
 lda world
 sec
 sbc p3_left,x
 sta p3_offset
@cell:
 ldy p3_offset
 lda (p3_table),y
 tay
 lda p3_native,y
 sta p3_code
 ldx p3_rownum
 cpx #22
 bcs @next
 cpx #8
 bcc @ink0
 cpx #16
 bcc @ink1
 lda p3_ink2,y
 jmp @install
@ink0:
 lda p3_ink0,y
 jmp @install
@ink1:
 lda p3_ink1,y
@install:
 sta column,x
 txa
 and #7
 tay
 lda bit_masks,y
 sta p3_dx
 txa
 lsr a
 lsr a
 lsr a
 tay
 ldx p3_id
 lda p3_kind,x
 cmp #18
 bcs @air
 lda p3_code
 beq @air
 cmp #P3_SOLID
 bcs @air
 lda p3_dx
 ora column+22,y
 jmp @mask
@air:
 lda p3_dx
 eor #255
 and column+22,y
@mask:
 sta column+22,y
 inc p3_rownum
 lda p3_width
 clc
 adc p3_offset
 sta p3_offset
 dec p3_limit
 bne @cell
@next:
 ldy p3_order
 iny
 jmp @piece
@cache:
 lda world
 and #63
 tax
 lda column+22
 sta p3_visible_mask,x
 lda column+23
 sta p3_visible_mask+64,x
 lda column+24
 sta p3_visible_mask+128,x
 lda p3_pending,x
 beq @done
 dec p3_dirty_count
 lda #0
 sta p3_pending,x
@done:
 rts

p3_wall:
 lda boss
 beq @field
 cmp #7
 beq @field
 lda mo_original
 beq @air
 sec
 rts
@field:
 txa
 and #$18
 asl a
 asl a
 asl a
 sta p3_dx
 lda world
 and #63
 ora p3_dx
 tay
 lda p3_visible_mask,y
 and temp
 beq @air
 sec
 rts
@air:
 clc
 rts

p3_active_list:
 lda cam_hi
 lsr a
 lda cam
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 ldy room
 cpy #P3_CAVE
 bne @list
 ora #16
@list:
 tay
 lda p3_active_lo,y
 sta p3_active_ptr
 lda p3_active_hi,y
 sta p3_active_ptr+1
 ldy #0
 rts

; Clip to the visible 256 pixels without wrapping at either edge.
p3_project:
 ldy p3_kind,x
 lda p3_w,y
 sta p3_width
 lda p3_left,x
 sec
 sbc cam
 sta p3_dx
 lda p3_high,x
 sbc cam_hi
 sta p3_delta_hi
 beq @right
 cmp #255
 bne @off
 lda p3_dx
 clc
 adc p3_width
 bcc @off
 beq @off
 jmp @pixels
@right:
 lda p3_dx
 cmp #33
 bcs @off
 cmp #32
 bne @pixels
 lda fine
 beq @off
 lda #$ff
 sec
 sbc fine
 clc
 adc #1
 sta p3_clip_l
 lda #255
 sta p3_clip_r
 sec
 rts
@pixels:
 lda p3_dx
 asl a
 asl a
 asl a
 sec
 sbc fine
 sta p3_clip_l
 lda p3_delta_hi
 sbc #0
 sta p3_delta_hi
 lda p3_width
 asl a
 asl a
 asl a
 sec
 sbc #1
 clc
 adc p3_clip_l
 ldy p3_delta_hi
 bmi @left
 bcc @end
 lda #255
 jmp @end
@left:
 bcc @off
 ldy #0
 sty p3_clip_l
@end:
 sta p3_clip_r
 sec
 rts
@off:
 clc
 rts

p3_mark:
 lda p3_row,x
 beq @top
 sec
 sbc #1
@top:
 sta p3_probe_row
 ldy p3_initial_k,x
 lda p3_h,y
 clc
 adc p3_row,x
 cmp #22
 bcc @bottom
 lda #22
@bottom:
 sta p3_low_edge
 lda p3_w,y
 sta p3_width
 lda p3_left,x
 and #63
 tay
@mark:
 lda p3_pending,y
 bne @merge
 inc p3_dirty_count
 lda p3_probe_row
 sta p3_dirty_top,y
 lda p3_low_edge
 sta p3_dirty_end,y
 jmp @set
@merge:
 lda p3_probe_row
 cmp p3_dirty_top,y
 bcs @end
 sta p3_dirty_top,y
@end:
 lda p3_low_edge
 cmp p3_dirty_end,y
 bcc @set
 sta p3_dirty_end,y
@set:
 lda #1
 sta p3_pending,y
 iny
 tya
 and #63
 tay
 dec p3_width
 bne @mark
 ldx p3_id
 rts

p3_dirty:
 lda #33
 sta p3_limit
@find:
 ldy p3_cursor
 iny
 cpy #33
 bcc @set
 ldy #0
@set:
 sty p3_cursor
 tya
 clc
 adc cam
 sta world
 lda cam_hi
 adc #0
 sta world_hi
 lda world
 and #63
 tay
 lda p3_pending,y
 bne @found
 dec p3_limit
 bne @find
 clc
 rts
@found:
 sec
 rts

; Publish up to 96 immediate PPU writes, plus the two increment-mode writes.
; Each column is vertical. Only the rows covered by the old or new object move.
; The regular streamer gets its own frame at every incoming 8-pixel boundary.
p3_flush:
 lda p3_dirty_count
 bne @work
 rts
@work:
 lda live_pending
 ora live_prepared
 beq @start
 rts
@start:
 lda room
 cmp #P3_ROOM
 bne @buffer
 lda distance_hi
 beq @buffer
 lda distance
 cmp #254
 bcc @buffer
 rts
@buffer:
 lda #<arena_commands
 sta p3_list
 lda #>arena_commands
 sta p3_list+1
p3_flush_limit:
 lda #96
 sta p3_budget
 lda #0
 sta p3_seen_count
 lda #$a4
 ldx #0
 jsr p3_emit
@column:
 lda p3_dirty_count
 beq @finish
 jsr p3_dirty
 bcc @finish
 lda world
 and #63
 tay
 lda p3_dirty_top,y
 sta p3_first_row
 lda p3_dirty_end,y
 sta p3_end_row
 sec
 sbc p3_first_row
 clc
 adc #2
 cmp p3_budget
 bcc @reserve
 bne @finish
@reserve:
 sta p3_dx
 lda p3_budget
 sec
 sbc p3_dx
 sta p3_budget
 jsr prepare_column
 lda p3_first_row
 clc
 adc #4
 pha
 lsr a
 lsr a
 lsr a
 ora #$20
 ldx write_x
 cpx #32
 bcc @nt
 ora #4
@nt:
 ldx #6
 jsr p3_emit
 pla
 asl a
 asl a
 asl a
 asl a
 asl a
 sta p3_ppu_lo
 lda write_x
 and #31
 ora p3_ppu_lo
 ldx #6
 jsr p3_emit
@tiles:
 ldy p3_first_row
 lda column,y
 ldx #7
 jsr p3_emit
 inc p3_first_row
 lda p3_first_row
 cmp p3_end_row
 bcc @tiles
 inc p3_seen_count
 jmp @column
@finish:
 lda p3_seen_count
 beq @empty
 lda #$a0
 ldx #0
 jsr p3_emit
 ldy #0
 lda #$60
 sta (p3_list),y
 lda #1
 sta p2_anim_pending
@empty:
 rts

p3_emit:
 ldy #1
 sta (p3_list),y
 dey
 lda #$a9
 sta (p3_list),y
 iny
 iny
 lda #$8d
 sta (p3_list),y
 iny
 txa
 sta (p3_list),y
 iny
 lda #$20
 sta (p3_list),y
 lda p3_list
 clc
 adc #5
 sta p3_list
 bcc @done
 inc p3_list+1
@done:
 rts

; Check a full native object's horizontal span against terrain and neighboring pieces.
p3_blocked:
 cmp #22
 bcs @blocked
 sta p3_probe_row
 and #7
 tay
 lda bit_masks,y
 sta p3_dx
 lda p3_probe_row
 cmp #8
 bcc @top
 cmp #16
 bcc @middle
 lda p3_basewall2,x
 jmp @base
@top:
 lda p3_basewall0,x
 jmp @base
@middle:
 lda p3_basewall1,x
@base:
 and p3_dx
 bne @blocked
 lda p3_neighbor_lo,x
 sta p3_neighbor_ptr
 lda p3_neighbor_hi,x
 sta p3_neighbor_ptr+1
 ldy #0
@neighbor:
 sty p3_dy
 lda (p3_neighbor_ptr),y
 cmp #255
 beq @free
 tax
 lda p3_kind,x
 beq @skip
 lda p3_probe_row
 sec
 sbc p3_row,x
 cmp #8
 bcs @skip
 sta p3_low_edge
 lda p3_kind,x
 cmp p3_initial_k,x
 beq @ordinary
 iny
@ordinary:
 iny
 lda (p3_neighbor_ptr),y
 ldx p3_low_edge
 and bit_masks,x
 bne @blocked
 ldy p3_dy
@skip:
 iny
 iny
 iny
 jmp @neighbor
@blocked:
 ldx p3_id
 sec
 rts
@free:
 ldx p3_id
 clc
 rts

p3_features:
 inc p3_phase
 jsr p3_active_list
@loop:
 lda (p3_active_ptr),y
 cmp #255
 bne @available
 rts
@available:
 sty p3_order
 tax
 stx p3_id
 lda p3_kind,x
 beq @next
 jsr p3_project
 bcc @next
 ldy p3_kind,x
 cpy #18
 bne @architecture
 jsr p3_collect
 jmp @next
@architecture:
 ldy p3_initial_k,x
 lda p3_seen,x
 bne @ready
 inc p3_seen,x
 cpy #5
 bcc @ready
 cpy #14
 bcs @ready
 lda n2_rank
 cmp #6
 bcc @ready
 lda p3_health,x
 clc
 adc #4
 sta p3_health,x
@ready:
 cpy #11
 bcs @next
 lda p3_phase
 and #3
 bne @next
 cpy #5
 bcs @floor
 lda p3_clip_r
 cmp #255
 beq @next
@floor:
 lda p3_row,x
 clc
 adc p3_h,y
 jsr p3_blocked
 bcs @next
 lda p3_flags,x
 beq @fall
 lda p3_row,x
 beq @fall
 sec
 sbc #1
 jsr p3_blocked
 bcs @next
@fall:
 inc p3_row,x
 jsr p3_mark
@next:
 ldy p3_order
 iny
 jmp @loop
@done:
 rts

p3_collect:
 lda shipx
 clc
 adc #6
 bcs @vertical
 cmp p3_clip_l
 bcc @done
@vertical:
 lda p3_clip_r
 clc
 adc #6
 bcs @y
 cmp shipx
 bcc @done
@y:
 lda p3_row,x
 asl a
 asl a
 asl a
 clc
 adc #32
 sta p3_dx
 lda shipy
 sec
 sbc p3_dx
 clc
 adc #4
 cmp #24
 bcs @done
 lda #0
 sta p3_kind,x
 jsr p3_mark
 ldy p3_prize_chain
 cpy #6
 bcs @value
 inc p3_prize_chain
@value:
 lda p3_prize_points,y
 tay
@score:
 jsr score_ten
 dey
 bne @score
 inc fx_request+SND_0D
@done:
 rts

p3_hit:
 lda #255
 sta p3_chosen
 sta p3_best
 jsr p3_active_list
@search:
 lda (p3_active_ptr),y
 cmp #255
 beq @choose
 sty p3_order
 tax
 lda p3_kind,x
 cmp #5
 bcc @next
 cmp #16
 bcc @test
 cmp #19
 bne @next
@test:
 jsr p3_project
 bcc @next
 lda p3_clip_l
 cmp win_hi
 bcc @x
 bne @next
@x:
 lda p3_clip_r
 cmp win_lo
 bcc @next
 lda p3_row,x
 asl a
 asl a
 asl a
 clc
 adc #32
 cmp win_hi+1
 bcc @y
 bne @next
@y:
 sta p3_dy
 ldy p3_kind,x
 lda p3_h,y
 asl a
 asl a
 asl a
 sec
 sbc #1
 clc
 adc p3_dy
 cmp win_lo+1
 bcc @next
 lda p3_clip_l
 cmp win_lo
 bcs @dist
 lda win_lo
@dist:
 cmp p3_best
 bcs @next
 sta p3_best
 stx p3_chosen
@next:
 ldy p3_order
 iny
 jmp @search
@choose:
 ldx p3_chosen
 cpx #255
 beq @miss
 stx p3_id
 lda p3_kind,x
 cmp #19
 bne @damage
 dec p3_kind,x
 jmp @changed
@damage:
 dec p3_health,x
 beq @destroy
 lda p3_health,x
 cmp #4
 bcs @sound
 ldy p3_initial_k,x
 cpy #14
 bcs @sound
 lda p3_broken,y
 cmp p3_kind,x
 beq @sound
 sta p3_kind,x
 jmp @changed
@sound:
 inc fx_request+SND_04
 jmp @return
@destroy:
 jsr p3_project
 lda p3_clip_r
 sec
 sbc p3_clip_l
 lsr a
 clc
 adc p3_clip_l
 sta fx_x
 ldx p3_id
 lda p3_row,x
 asl a
 asl a
 asl a
 clc
 adc #44
 sta fx_y
 lda #1
 jsr blast_spawn
 ldx p3_id
 lda #0
 sta p3_kind,x
 inc fx_request+SND_09
 ldy #10
@award:
 jsr score_ten
 dey
 bne @award
 ldx p3_id
@changed:
 jsr p3_mark
@return:
 lda p3_best
 sta beam_sample
 ldx slot
 sec
 rts
@miss:
 ldx slot
 clc
 rts

