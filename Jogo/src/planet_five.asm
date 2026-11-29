; Fifth outbound planet. The industrial mothership driver is shared with
; planet four. All other modes below execute in the stage-seven program window.
p5_active=$6100
p5_clock=$6120
p5_form=$6140
p5_hp=$6160
p5_wlo=$6180
p5_whi=$61a0
p5_y=$61c0
p5_action=$61e0
p5_shoot=$6200
p5_hole=$6220
p5_resume=$6240
p5_topdirty=$7480
p5_botdirty=$74c0
p5_dirty_cursor=$62ab
p5_segment=$62ac
p5_pulse=$62ad
p5_gap=$62ae
p5_side=$62af
p5_id=$62b0
p5_screen=$62b1
p5_diff=$62b2
p5_screen_y=$62b3
p5_prefix=$62b4
p5_limit=$62b5
p5_lane=$62b6
p5_gain=$62b7
p5_candidate=$62c5

p5_call:
 pha
 lda p5_calls_lo,y
 sta p4_target
 lda p5_calls_hi,y
 sta p4_target+1
 lda p5_calls_bank,y
 tay
 pla
 jmp p5_foreign
p5_calls_lo:
 db <p4_reset,<p3_opening,<p3_generator,<n2_generator,<n2_alloc,<p2_rng,<n2_move,<p4_actor,<p4_draw,<p4_mask,<n2_actor
p5_calls_hi:
 db >p4_reset,>p3_opening,>p3_generator,>n2_generator,>n2_alloc,>p2_rng,>n2_move,>p4_actor,>p4_draw,>p4_mask,>n2_actor
p5_calls_bank:
 db 1,P3_BANK,P3_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,PLANET_BANK,1,1,1,PLANET_BANK

p5_reset:
 ldy #0
 jsr p5_call
 lda #8
 sta p4_obj_index
 lda #0
 sta p3_gap6
 sta p3_count6
 ldx #P5_SITES-1
@site:
 lda p5_xlo,x
 sta p5_wlo,x
 lda p5_xhi,x
 sta p5_whi,x
 lda p5_top,x
 sta p5_y,x
 lda #0
 sta p5_active,x
 sta p5_form,x
 sta p5_action,x
 sta p5_resume,x
 lda #32
 sta p5_hp,x
 lda #1
 sta p5_clock,x
 cpx #P5_STATIC
 bcs @next
 lda p5_flags,x
 bne @next
 inc p5_active,x
@next:
 dex
 bpl @site
 ldx #63
@dirty:
 lda #0
 sta p5_botdirty,x
 lda #255
 sta p5_topdirty,x
 cpx #32
 bcs @all_tags
 sta p5_base_hi,x
@all_tags:
 dex
 bpl @dirty
 rts

p5_stop:
 lda #1
 sta p4_phase
 sta p5_segment
 lda #7
 sta boss
 lda #<P5_HOLD
 sta p4_time
 lda #>P5_HOLD
 sta p4_time+1
 lda #210
 sta p5_pulse
 lda #30
 sta p5_gap
 ldy #5
 jsr p5_call
 and #1
 sta p5_side
 rts

p5_tick:
 lda p4_pending
 beq @phase
 ldy #0
 jmp p4_bgate
@phase:
 lda p4_phase
 cmp #3
 bcc @field
 ldy #1
 jmp p4_bgate
@field:
 inc n2_age
 jsr p5_sites
 lda p4_phase
 cmp #1
 bne @opening
 jsr p5_event
@opening:
 lda n2_grace
 beq @waves
 dec n2_grace
 rts
@waves:
 ldy #1
 jsr p5_call
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 tay
 lda p5_sectors,y
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 jsr p5_generator
 pla
 ldx n2_rank
 cpx #10
 bcc @done
 and #15
 jmp p5_generator
@done:
 rts
p5_generator:
 cmp #4
 bne @loops
 ldy #3
 jmp p5_call
@loops:
 cmp #6
 bne @done
 ldy #2
 jmp p5_call
@done:
 ; MSX generator five is enabled only on the return journey (p01:71EA).
 rts

p5_event:
 lda p4_time
 bne @dec
 dec p4_time+1
@dec:
 dec p4_time
 lda p4_time
 ora p4_time+1
 bne @phase
 inc p4_phase
 lda #0
 sta p5_segment
 sta boss
 rts
@phase:
 dec p5_pulse
 bne @spawn
 lda p5_segment
 cmp #1
 bne @reopen
 inc p5_segment
 lda #30
 sta p5_pulse
 ldx #P5_GATES-1
@close:
 lda p5_active,x
 beq @next
 lda #5
 sta p5_action,x
 lda #1
 sta p5_clock,x
@next:
 dex
 bpl @close
 rts
@reopen:
 lda #1
 sta p5_segment
 lda #210
 sta p5_pulse
 inc p5_side
 rts
@spawn:
 lda p5_segment
 cmp #1
 bne @done
 dec p5_gap
 bne @done
 ldy #5
 jsr p5_call
 and #31
 clc
 adc #32
 sta p5_gap
 ldx #P5_STATIC
 ldy #0
@count:
 lda p5_active,x
 beq @skip
 iny
@skip:
 inx
 cpx #P5_GATES
 bcc @count
 cpy #2
 bcs @retry
 ldy #5
 jsr p5_call
 and #3
 cmp #3
 bcc @side
 lda #0
@side:
 clc
 adc #P5_STATIC
 ldx p5_side
 stx p5_diff
 lsr p5_diff
 bcc @index
 adc #2
@index:
 tax
 lda p5_active,x
 bne @retry
 lda #1
 sta p5_active,x
 sta p5_clock,x
 lda #32
 sta p5_hp,x
 lda #0
 sta p5_action,x
 sta p5_form,x
 jsr p5_mark
 rts
@retry:
 lda #1
 sta p5_gap
@done:
 rts

; Relative position in tiles. The left edge may be clipped by up to seven tiles.
p5_near:
 lda p5_wlo,x
 sec
 sbc cam
 sta p5_diff
 lda p5_whi,x
 sbc cam_hi
 beq @right
 cmp #255
 bne @off
 lda p5_diff
 cmp #249
 bcc @off
 bcs @pixels
@right:
 lda p5_diff
 cmp #32
 bcs @off
@pixels:
 asl a
 asl a
 asl a
 sec
 sbc fine
 sta p5_screen
 lda p5_y,x
 asl a
 asl a
 asl a
 clc
 adc #32
 sta p5_screen_y
 sec
 rts
@off:
 clc
 rts

p5_sites:
 ldx #P5_SITES-1
@item:
 stx p5_id
 jsr p5_near
 bcc @next
 cpx #P5_GATES
 bcc @gate
 jsr p5_pillar
 jmp @next
@gate:
 lda p5_active,x
 beq @next
 jsr p5_gate_step
@next:
 ldx p5_id
 dex
 bpl @item
 rts

p5_pillar:
 lda p5_active,x
 bne @clock
 inc p5_active,x
 ldy #5
 jsr p5_call
 and #7
 cmp #6
 bcc @height
 sbc #6
@height:
 clc
 adc #8
 sta p5_hole,x
 lda #4
 sta p5_hp,x
 lda #3
 sta p5_clock,x
 jsr p5_mark
@clock:
 dec p5_clock,x
 bne @repair
 lda #3
 sta p5_clock,x
 inc p5_form,x
 lda p5_form,x
 cmp #3
 bcc @changed
 lda #0
 sta p5_form,x
@changed:
 jsr p5_mark
@repair:
 lda p5_action,x
 beq @done
 dec p5_resume,x
 bne @done
 dec p5_action,x
 lda #24
 sta p5_resume,x
 jsr p5_mark
@done:
 rts

p5_gate_step:
 lda p5_action,x
 bne @clock
 lda p5_diff
 cmp #25
 bcc @near_done_382
 jmp @done
@near_done_382:
 inc p5_action,x
@clock:
 dec p5_clock,x
 beq @near_during_386
 jmp @during
@near_during_386:
 lda p5_action,x
 cmp #1
 beq @start
 cmp #2
 beq @open
 cmp #3
 beq @after
 cmp #4
 beq @shut
 ; Forced withdrawal during the terminal event.
 ldy #2
 lda p5_form,x
 beq @remove
 dec p5_form,x
 jmp @set
@start:
 inc p5_action,x
 ldy #4
 jmp @set
@open:
 inc p5_form,x
 lda p5_form,x
 cmp #4
 bcc @short
 inc p5_action,x
 ldy #5
 jsr p5_call
 and #15
 clc
 adc #1
 sta p5_shoot,x
 ldy #5
 jsr p5_call
 and #31
 clc
 adc #48
 tay
 jmp @set
@after:
 lda p5_segment
 beq @shutting
 lda #5
 sta p5_action,x
 ldy #2
 bne @set
@shutting:
 inc p5_action,x
@short:
 ldy #4
 bne @set
@shut:
 lda p5_form,x
 beq @again
 dec p5_form,x
 ldy #4
 bne @set
@again:
 lda #1
 sta p5_action,x
 ldy #50
 bne @set
@remove:
 lda #0
 sta p5_active,x
 jmp p5_mark
@set:
 tya
 sta p5_clock,x
 jmp p5_mark
@during:
 lda p5_action,x
 cmp #3
 bne @vibrate
 lda ticks
 and #3
 bne @fire
 inc p5_form,x
 lda p5_form,x
 cmp #8
 bcc @dirty
 lda #4
 sta p5_form,x
@dirty:
 jsr p5_mark
@fire:
 dec p5_shoot,x
 beq @emit
@done:
 rts
@emit:
 jmp p5_spawn_spore
@vibrate:
 cmp #1
 bne @done
 lda ticks
 and #7
 bne @done
 lda p5_form,x
 cmp #2
 bcc @osc
 lda #0
 sta p5_form,x
 jmp p5_mark
@osc:
 inc p5_form,x
 jmp p5_mark

p5_spawn_spore:
 ldy #5
 jsr p5_call
 and #7
 clc
 adc #1
 ldy p5_hp,x
 cpy #24
 bcs @reload
 asl a
 cpy #8
 bcs @reload
 asl a
@reload:
 sta p5_shoot,x
 lda p5_screen
 clc
 adc #32
 sta s2_x
 lda #20+8
 ldy p5_y,x
 cpy #8
 bcc @add
 lda #12+8
@add:
 clc
 adc p5_screen_y
 sta s2_y
 lda #41
 ldy #4
 jsr p5_call
 bcc @done
 ldy #5
 jsr p5_call
 and #7
 tay
 lda p5_spore_vyl,y
 sta s2_vyfrac,x
 lda p5_spore_vyh,y
 sta enemy_vy,x
 lda p5_spore_vxl,y
 sta s2_vxfrac,x
 lda p5_spore_vxh,y
 sta enemy_vx,x
 lda enemy_y,x
 cmp #168
 bcc @sign
 lda #0
 sec
 sbc s2_vyfrac,x
 sta s2_vyfrac,x
 lda #0
 sbc enemy_vy,x
 sta enemy_vy,x
@sign:
 ldy #5
 jsr p5_call
 and #1
 beq @done
 lda #0
 sec
 sbc s2_vxfrac,x
 sta s2_vxfrac,x
 lda #0
 sbc enemy_vx,x
 sta enemy_vx,x
@done:
 rts

p5_mark:
 lda p5_wlo,x
 and #63
 tay
 lda #8
 cpx #P5_GATES
 bcc @size
 lda #7
@size:
 sta p5_gain
@column:
 lda p5_topdirty,y
 cmp #255
 bne @pending
 inc p5_changes
@pending:
 lda p5_y,x
 cmp p5_topdirty,y
 bcs @end
 sta p5_topdirty,y
@end:
 lda p5_y,x
 cpx #P5_GATES
 bcs @pillar
 clc
 adc #6
 jmp @max
@pillar:
 clc
 adc #12
@max:
 cmp p5_botdirty,y
 bcc @next
 sta p5_botdirty,y
@next:
 iny
 tya
 and #63
 tay
 dec p5_gain
 bne @column
 rts

p5_actor:
 lda enemy,x
 cmp #40
 bne @spore
 ldy #7
 jmp p5_call
@spore:
 cmp #41
 bcs @accelerate
 ldy #10
 jmp p5_call
@accelerate:
 stx n2_slot
 inc actor_anim,x
 cmp #42
 beq @fragment
 lda n2_home,x
 cmp #168
 bcs @fall
 lda s2_vyfrac,x
 sec
 sbc #$88
 sta s2_vyfrac,x
 bcs @move
 dec enemy_vy,x
 jmp @move
@fall:
 lda #$88
 bne @add
@fragment:
 lda #$80
@add:
 clc
 adc s2_vyfrac,x
 sta s2_vyfrac,x
 bcc @move
 inc enemy_vy,x
@move:
 ldy #6
 jmp p5_call

p5_pose:
 lda enemy,x
 cmp #31
 bne @loop
 ldy n2_local,x
 lda p5_orbit,y
 tay
 rts
@loop:
 cmp #35
 bne @small
 lda actor_anim,x
 lsr a
 lsr a
 lsr a
 and #3
 tay
 lda p5_loop,y
 tay
 rts
@small:
 lda ticks
 lsr a
 lsr a
 and #3
 asl a
 sta p5_prefix
 lda actor_anim,x
 lsr a
 lsr a
 and #1
 ora p5_prefix
 tay
 lda enemy,x
 cmp #41
 bne @fragment
 lda p5_spore,y
 tay
 rts
@fragment:
 lda p5_shard,y
 tay
 rts
p5_draw:
 lda oam_full
 beq @space
 rts
@space:
 lda enemy,x
 cmp #34
 beq @shared
 cmp #40
 beq @shared
 jsr p5_pose
 lda p5_shapes_lo,y
 sta shape_ptr
 lda p5_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@shared:
 ldy #8
 jmp p5_call
p5_mask:
 lda enemy,x
 cmp #34
 beq @shared
 cmp #40
 beq @shared
 jsr p5_pose
 lda p5_masks_lo,y
 sta ink_ptr
 lda p5_masks_hi,y
 sta ink_ptr+1
 ldy #31
@copy:
 lda (ink_ptr),y
 sta n2_mask_copy,y
 dey
 bpl @copy
 lda #<n2_mask_copy
 sta ink_ptr
 lda #>n2_mask_copy
 sta ink_ptr+1
 rts
@shared:
 ldy #9
 jmp p5_call

p5_hit:
 lda p4_phase
 cmp #3
 bcc @sites
 ldy #3
 jmp p4_bgate
@sites:
 ldy slot
 lda shot_x,y
 clc
 adc fine
 ror a
 lsr a
 lsr a
 clc
 adc cam
 tay
 lda cam_hi
 adc #0
 beq @first
 cmp #1
 beq @second
 clc
 rts
@first:
 lda p5_hit_first,y
 jmp @candidates
@second:
 lda p5_hit_second,y
@candidates:
 tay
@loop:
 lda p5_candidates,y
 bpl @candidate
 clc
 rts
@candidate:
 iny
 sty p5_candidate
 tax
 lda p5_active,x
 bne @visible
 jmp @next
@visible:
 jsr p5_near
 bcs @bounds
 jmp @next
@bounds:
 ldy slot
 cpx #P5_GATES
 bcs @piece
 lda shot_y,y
 sec
 sbc p5_screen_y
 cmp #48
 bcc @near_next_764
 jmp @next
@near_next_764:
 dec p5_hp,x
 bne @hit
 lda #0
 sta p5_active,x
 jsr p5_mark
 lda p5_screen
 clc
 adc #32
 sta fx_x
 lda p5_screen_y
 clc
 adc #24
 sta fx_y
 lda #1
 jsr blast_spawn
 jsr score_ten
@hit:
 inc fx_request+SND_08
 sec
 rts
@piece:
 lda shot_kind,y
 cmp #4
 bne @near_next_790
 jmp @next
@near_next_790:
 lda shot_y,y
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 sec
 sbc p5_hole,x
 cmp #4
 bcs @next
 lda #24
 sta p5_resume,x
 dec p5_hp,x
 bne @shard
 lda #4
 sta p5_hp,x
 lda p5_action,x
 cmp #5
 bcs @shard
 inc p5_action,x
 jsr p5_mark
@shard:
 lda p5_action,x
 cmp #5
 bcs @pass
 ldy #5
 jsr p5_call
 and #15
 bne @hit
 lda p5_screen
 sec
 sbc #16
 cmp #224
 bcs @hit
 clc
 adc #24
 sta s2_x
 lda p5_hole,x
 asl a
 asl a
 asl a
 clc
 adc #48
 sta s2_y
 lda #42
 ldy #4
 jsr p5_call
 bcc @hit
 ldy #5
 jsr p5_call
 and #3
 tay
 lda p5_shard_vyl,y
 sta s2_vyfrac,x
 lda p5_shard_vyh,y
 sta enemy_vy,x
 lda p5_shard_vxl,y
 sta s2_vxfrac,x
 lda p5_shard_vxh,y
 sta enemy_vx,x
 jmp @hit
@next:
 ldy p5_candidate
 jmp @loop
@pass:
 clc
 rts
