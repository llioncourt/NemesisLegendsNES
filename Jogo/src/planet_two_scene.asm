; Stage-local arrays. The 64-column caches follow the nametable ring.
p2_idle4=$6532
p2_idle10=$6533
p2_order4=$6534
p2_drop10=$6535
p2_left4=$6536
p2_angle=$6537
p2_speed_index=$6538
p2_first=$6539
p2_end=$653a
p2_effect=$653b
p2_seconds=$653c
p2_ticks_left=$653d
p2_item_live=$653e
p2_goal_y=$653f
p2_turns=$63c0
p2_old0=$6540
p2_old1=$6580
p2_state=$6680
p2_time=$66b0
p2_hp=$66e0
p2_phase=$6710
p2_burst=$6740
p2_pending=$6770
p2_ringtag=$67a0
p2_ix=$67e0
p2_dx=$67e1
p2_row=$67e2
p2_lane=$67e3
p2_shown=$67e4
p2_rel=$67e5
p2_sx=$67e6
p2_sxh=$67e7
p2_ix2=$67e8
p2_break_index=$67e9
p2_under=$67ea
p2_box=$67eb
p2_hitx=$67ec
p2_hity=$67ed
p2_width=$67ee
p2_height_tmp=$67ef
p2_cachebit=$67f0
p2_round=$67f1

p2_reset:
 ldx #P2_OBJECTS-1
@each:
 lda #0
 sta p2_turns,x
 lda #1
 sta p2_time,x
 lda p2_kind,x
 cmp #1
 bne @next
 lda #7
 sta p2_hp,x
 lda #48
 sta p2_time,x
 lda p2_top,x
 cmp #5
 bcs @next
 lda #8
 sta p2_state,x
@next:
 dex
 bpl @each
 jmp p2_anim_reset_bridge

; Keep a contiguous active range, including both objects that start at $013E.
p2_features:
 lda p2_effect
 beq @field
 dec p2_ticks_left
 bne @field
 lda #60
 sta p2_ticks_left
 dec p2_seconds
 bne @field
 lda #0
 sta p2_effect
 ldx #15
@history:
 lda shipx
 sta trail_x,x
 lda shipy
 sta trail_y,x
 dex
 bpl @history
@field:
 ldx p2_first
@retire:
 cpx #P2_OBJECTS
 bcs @range
 lda p2_left,x
 clc
 adc #5
 sta n2_delta
 lda p2_hi,x
 adc #0
 cmp cam_hi
 bcc @skip
 bne @range
 lda n2_delta
 cmp cam
 bcs @range
@skip:
 inx
 bne @retire
@range:
 stx p2_first
 cpx p2_end
 bcc @grow
 stx p2_end
@grow:
 ldx p2_end
@arrive:
 cpx #P2_OBJECTS
 bcs @active
 lda p2_hi,x
 cmp distance_hi
 bcc @add
 bne @active
 lda distance
 cmp p2_left,x
 bcc @active
@add:
 inx
 stx p2_end
 bne @arrive
@active:
 ldx p2_first
@each:
 cpx p2_end
 bcs @done
 stx p2_ix2
 jsr p2_screen
 lda p2_kind,x
 cmp #1
 bne @rock
 jsr p2_plant
 jmp @next
@rock:
 lda p2_state,x
 cmp p2_height,x
 bcs @next
 lda p2_sxh
 bmi @next
 lda p2_sx
 cmp #193
 bcs @next
 dec p2_time,x
 bne @next
 lda #7
 sta p2_time,x
 inc p2_state,x
 lda #15
 sta p2_pending,x
 lda p2_state,x
 and #1
 beq @next
 inc fx_request+SND_04
@next:
 ldx p2_ix2
 inx
 bne @each
@done:
 rts

p2_screen:
 lda p2_left,x
 sec
 sbc cam
 sta p2_sx
 lda p2_hi,x
 sbc cam_hi
 sta p2_sxh
 asl p2_sx
 rol p2_sxh
 asl p2_sx
 rol p2_sxh
 asl p2_sx
 rol p2_sxh
 lda p2_sx
 sec
 sbc fine
 sta p2_sx
 bcs @ok
 dec p2_sxh
@ok:
 rts

p2_plant:
 lda p2_sxh
 bne @exit
 lda p2_sx
 cmp #32
 bne @timer
 lda p2_phase,x
 cmp #6
 bcc @timer
 cmp #8
 bcs @timer
 lda #10
 sta p2_phase,x
 lda #6
 sta p2_burst,x
 dec p2_state,x
 lda #4
 sta p2_time,x
 jsr p2_mark_plant
@timer:
 lda p2_phase,x
 cmp #11
 bcs @exit
 dec p2_time,x
 bne @exit
 cmp #8
 bcc @living
 cmp #10
 bne @retire
 dec p2_burst,x
 beq @retire
 dec p2_state,x
 lda #4
 sta p2_time,x
 jmp p2_mark_plant
@retire:
 lda #11
 sta p2_phase,x
 jmp p2_plant_item
@exit:
 rts
@living:
 cmp #2
 bcs @age
 lda #8
 sta p2_time,x
 jmp p2_next_form
@age:
 bne @within_240
 jmp p2_four_ticks
@within_240:
 inc p2_turns,x
 lda p2_turns,x
 and #3
 sta p2_turns,x
 ldy p2_phase,x
 cpy #4
 beq @special
 cpy #6
 beq @special
 cmp #3
 beq @cycle
 cpy #3
 bne @five
 lda options
 cmp #2
 bcc @reload
 bcs @spit
@five:
 cpy #5
 bne @seven
 lda options
 bne @reload
 beq @spit
@seven:
 lda options
 beq @spit
 lda grace
 bne @reload
@spit:
 jsr p2_muzzle
 bcc @reload
 jsr p2_emit_spit
 jmp @reload
@special:
 lda p2_burst,x
 cmp #3
 beq @cycle
 cpy #4
 bne @bullet
 lda options
 beq @reload
@bullet:
 jsr p2_muzzle
 bcc @reload
 lda s2_x
 sta fire_x
 lda s2_y
 sta fire_y
 jsr fire_aimed
@reload:
 ldx p2_ix2
 inc p2_burst,x
 lda #1
 ldy p2_phase,x
 cpy #6
 bcc @wait
 lda #15
 ldy grace
 beq @wait
 lda n2_rank
 lsr a
 eor #255
 clc
 adc #13
@wait:
 sta p2_time,x
 rts
@cycle:
 lda p2_phase,x
 cmp #6
 bcc p2_four_ticks
 cmp #7
 bne @rank
 dec p2_phase,x
 dec p2_phase,x
@rank:
 lda n2_rank
 lsr a
 eor #255
 clc
 adc #17
 sta p2_time,x
 dec p2_state,x
 jmp p2_next_form
p2_four_ticks:
 lda #4
 sta p2_time,x
 lda #2
 sta p2_burst,x
 bne p2_advance_form
p2_next_form:
 lda #2
 ldy options
 cpy #2
 bcc @counter
 lda #1
@counter:
 sta p2_burst,x
p2_advance_form:
 inc p2_state,x
 inc p2_phase,x
p2_mark_plant:
 lda #31
 sta p2_pending,x
 rts

p2_muzzle:
 ldy p2_state,x
 lda p2_boxes,y
 bmi @off
 sec
 sbc #1
 asl a
 tay
 lda p2_top,x
 asl a
 asl a
 asl a
 clc
 adc #32
 adc p2_mouth,y
 sta s2_y
 lda p2_sx
 clc
 adc p2_mouth+1,y
 bcs @off
 sta s2_x
 ldy p2_turns,x
 lda p2_top,x
 cmp #5
 bcc @above
 lda shipy
 clc
 adc p2_scatter,y
 bcc @goal
 lda shipy
 jmp @goal
@above:
 lda shipy
 sec
 sbc p2_scatter,y
 bcs @goal
 lda shipy
@goal:
 sta p2_goal_y
 sec
 rts
@off:
 clc
 rts

p2_plant_item:
 lda p2_flags,x
 beq @done
 lda p2_item_live
 ora p2_effect
 bne @done
 ldy #11
@free:
 lda drop_kind,y
 beq @put
 dey
 bpl @free
 rts
@put:
 lda p2_flags,x
 cmp #1
 beq @slow
 lda #3
 bne @type
@slow:
 lda #5
@type:
 sta drop_kind,y
 lda p2_sx
 clc
 adc #8
 sta drop_x,y
 lda p2_top,x
 asl a
 asl a
 asl a
 clc
 adc #56
 sta drop_y,y
 lda #0
 sta drop_delay,y
 inc capsule
 inc p2_item_live
@done:
 rts

p2_orbit_options:
 ldx options
 beq @done
 dex
@one:
 lda ticks
 and #15
 cpx #0
 bne @angle
 eor #8
@angle:
 tay
 lda shipy
 clc
 adc p2_option_y,y
 sta option_y,x
 lda p2_option_x,y
 bmi @negative
 clc
 adc shipx
 bcc @store
 lda #248
 bne @store
@negative:
 clc
 adc shipx
 bcs @store
 lda #0
@store:
 sta option_x,x
 dex
 bpl @one
@done:
 rts

; Two placements may touch any physical column. For collisions, use the state
; last copied into that column, even if a new form is still queued for VBlank.
p2_get_lane:
 ldy world
 lda world_hi
 cmp #2
 bcs @none
 lda p2_lane
 bne @second
 lda world_hi
 bne @high0
 lda p2_lane0,y
 jmp @index
@high0:
 lda p2_lane0+256,y
 jmp @index
@second:
 lda world_hi
 bne @high1
 lda p2_lane1,y
 jmp @index
@high1:
 lda p2_lane1+256,y
@index:
 cmp #255
 beq @none
 tax
 stx p2_ix
 lda world
 sec
 sbc p2_left,x
 sta p2_dx
 sec
 rts
@none:
 clc
 rts

p2_native:
 ldx p2_ix
 lda p2_row
 sec
 sbc p2_top,x
 bcc @under
 cmp p2_height,x
 bcs @under
 sta p2_rel
 lda p2_kind,x
 cmp #1
 bne @rock
 ldy p2_shown
 lda p2_form_lo,y
 sta np_iptr
 lda p2_form_hi,y
 sta np_iptr+1
 lda p2_rel
 asl a
 asl a
 adc p2_rel
 adc p2_dx
 tay
 lda (np_iptr),y
 sec
 rts
@rock:
 lda p2_flags,x
 and #1
 bne @down
 lda p2_shown
 clc
 adc p2_rel
 sec
 sbc p2_height,x
 bcc @under
 jmp @pattern
@down:
 lda p2_shown
 sec
 sbc #1
 bcc @under
 sbc p2_rel
 bcc @under
 clc
 adc #16
@pattern:
 asl a
 asl a
 ora p2_dx
 tay
 lda p2_rocks,y
 sec
 rts
@under:
 clc
 rts

p2_column:
 lda #0
 sta p2_lane
@lane:
 jsr p2_get_lane
 bcc @next
 lda world
 and #63
 tay
 lda p2_state,x
 sta p2_shown
 ldx p2_lane
 bne @second
 sta p2_old0,y
 jmp @range
@second:
 sta p2_old1,y
@range:
 ldx p2_ix
 lda p2_top,x
 sta p2_row
 clc
 adc p2_height,x
 sta p2_height_tmp
@row:
 jsr p2_native
 bcc @advance
 pha
 lda p2_row
 lsr a
 lsr a
 lsr a
 tay
 lda p2_inks_lo,y
 sta np_iptr
 lda p2_inks_hi,y
 sta np_iptr+1
 pla
 tay
 lda (np_iptr),y
 ldy p2_row
 sta column,y
@advance:
 inc p2_row
 lda p2_row
 cmp p2_height_tmp
 bcc @row
@next:
 inc p2_lane
 lda p2_lane
 cmp #2
 bcc @lane
 ; Base-grid destructible cells stay erased after a neighbouring redraw.
 lda world
 and #63
 sta p2_cachebit
 tay
 lda rock_bits,y
 ora rock_bits+64,y
 ora rock_bits+128,y
 beq @done
 ldx #0
@broken:
 txa
 and #7
 tay
 lda bit_masks,y
 ldy p2_cachebit
 and rock_bits,y
 beq @more
 lda #0
 sta column,x
@more:
 inx
 txa
 and #7
 bne @test
 lda p2_cachebit
 clc
 adc #64
 sta p2_cachebit
@test:
 cpx #22
 bcc @broken
@done:
 jmp p2_anim_column_bridge

p2_wall:
 stx p2_row
 lda #1
 sta p2_lane
@lane:
 jsr p2_get_lane
 bcc @previous
 lda world
 and #63
 tay
 ldx p2_lane
 beq @first
 lda p2_old1,y
 jmp @resolve
@first:
 lda p2_old0,y
@resolve:
 sta p2_shown
 jsr p2_native
 bcc @previous
 cmp #1
 bcc @empty
 cmp #P2_SOLID
 bcs @empty
 ldx #0
 cmp #$af
 bcc @surface
 cmp #$b3
 bcs @surface
 ldx #2
@surface:
 stx p2_under
 ldx p2_row
 jmp rock_solid
@previous:
 dec p2_lane
 bpl @lane
 lda #1
 sta p2_under
 ldx p2_row
 lda mo_original
 beq @empty
 jmp rock_solid
@empty:
 ldx p2_row
 clc
 rts

p2_break_mask:
 lda p2_under
 beq @done
 cmp #2
 bne @base
 lda #255
 rts
@base:
 ldy p2_break_index
 ldx rock_row
 cpx #8
 bcs @mid
 lda p2_break0,y
 rts
@mid:
 cpx #16
 bcs @high
 lda p2_break1,y
 rts
@high:
 lda p2_break2,y
@done:
 rts

p2_dirty:
 ldx p2_first
 cpx p2_end
 bcs @none
 ldx p2_round
 cpx p2_first
 bcc @wrap
 cpx p2_end
 bcc @start
@wrap:
 ldx p2_first
@start:
 stx p2_ix2
@search:
 lda p2_pending,x
 beq @next
 ldy #0
@bit:
 lsr a
 bcs @draw
 iny
 bne @bit
@draw:
 lda bit_masks,y
 eor p2_pending,x
 sta p2_pending,x
 tya
 clc
 adc p2_left,x
 sta world
 lda p2_hi,x
 adc #0
 sta world_hi
 lda world
 sec
 sbc cam
 sta n2_delta
 lda world_hi
 sbc cam_hi
 bne @search
 lda n2_delta
 cmp #33
 bcs @search
 inx
 stx p2_round
 sec
 rts
@next:
 inx
 cpx p2_end
 bcc @last
 ldx p2_first
@last:
 cpx p2_ix2
 bne @search
@none:
 clc
 rts

; The vulnerable box follows the mouth of the currently displayed form.
p2_plant_hit:
 lda #255
 sta n2_hit_best
 sta n2_winner
 ldx p2_first
@each:
 cpx p2_end
 bcc @test_792
 jmp @selected
@test_792:
 lda p2_kind,x
 cmp #1
 bne @next
 lda p2_hp,x
 beq @next
 lda p2_phase,x
 cmp #8
 bcs @next
 ldy p2_state,x
 lda p2_boxes,y
 bmi @next
 sec
 sbc #1
 asl a
 asl a
 tay
 jsr p2_screen
 lda p2_sxh
 bne @next
 lda p2_top,x
 asl a
 asl a
 asl a
 clc
 adc #32
 adc p2_wounds,y
 sta p2_hity
 clc
 adc p2_wounds+2,y
 cmp win_lo+1
 beq @next
 bcc @next
 lda p2_hity
 cmp win_hi+1
 beq @hor
 bcs @next
@hor:
 lda p2_sx
 clc
 adc p2_wounds+1,y
 bcs @next
 sta p2_hitx
 clc
 adc p2_wounds+3,y
 bcs @right_edge
 cmp win_lo
 beq @next
 bcc @next
@right_edge:
 lda p2_hitx
 cmp win_hi
 beq @choose
 bcs @next
@choose:
 cmp win_lo
 bcs @closest
 lda win_lo
@closest:
 cmp n2_hit_best
 bcs @next
 sta n2_hit_best
 stx n2_winner
@next:
 inx
 jmp @each
@selected:
 ldx n2_winner
 bmi @miss
 dec p2_hp,x
 bne @armor
 lda p2_state,x
 ora #7
 sta p2_state,x
 lda #31
 sta p2_pending,x
 jsr p2_screen
 lda p2_sx
 clc
 adc #16
 sta fx_x
 lda p2_top,x
 asl a
 asl a
 asl a
 clc
 adc #52
 sta fx_y
 lda #9
 sta p2_phase,x
 lda #13
 sta p2_time,x
 lda #1
 jsr blast_spawn
 inc fx_request+SND_09
 jmp @hit
@armor:
 inc fx_request+SND_04
@hit:
 lda n2_hit_best
 sta beam_sample
 ldx slot
 sec
 rts
@miss:
 ldx slot
 clc
 rts
