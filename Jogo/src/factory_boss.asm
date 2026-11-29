; The cartridge's two independent type-5 slots and the boarding mothership.
; All positions are character aligned, like the source background-object driver.
p4_live=$6200
p4_bx=$6202
p4_by=$6204
p4_frame=$6206
p4_hp=$6208
p4_delay=$620a
p4_mode=$620c
p4_stride=$620e
p4_axis=$6210
p4_prev_x=$6212
p4_prev_y=$6214
p4_prev_frame=$6216
p4_needed=$6218
p4_remaining=$6219
p4_spawn_timer=$621a
p4_slot=$621b
p4_reload=$621c
p4_ray=$621d
p4_yhit=$621e
p4_xhit=$621f
p4_dimx=$6220
p4_dimy=$6221
p4_line=$6223
p4_col=$6224
p4_base=$6225
p4_tile=$6226
p4_budget=$6227
p4_run=$6228
p4_beam_i=$6229
p4_scanrow=$622a
p4_turn=$622b
p4_xpos=$622c
p4_ypos=$622d
p4_which=$622e
p4_endx=$622f
p4_leftrow=$6240
p4_rightrow=$6260
p4_pattern_regs=$6278
p4_goal=$7480
p4_screen=$7800
p4_dst=$80
p4_shadow=$82
p4_body=$84

p4_bdispatch:
 sta p4_arg
 lda p4_bapi_lo,y
 sta p4_target
 lda p4_bapi_hi,y
 sta p4_target+1
 lda p4_arg
 jmp (p4_target)
p4_bapi_lo:
 db <p4_enter_battle,<p4_battle_tick,<p4_battle_wall,<p4_battle_hit,<p4_publish
p4_bapi_hi:
 db >p4_enter_battle,>p4_battle_tick,>p4_battle_wall,>p4_battle_hit,>p4_publish

p4_arena_base=$627c
p4_phys=$627d
p4_sky_row_ram=$6120
p4_sky_ink_ram=$6140

p4_enter_battle:
 ldx #11
@wait_fliers:
 lda enemy,x
 beq @next_actor
 lda #1
 sta p4_pending
 lda #7
 sta boss
 rts
@next_actor:
 dex
 bpl @wait_fliers
 lda #0
 sta p4_pending
 lda #3
 sta p4_phase
 lda #7
 sta boss
 lda #4
 sta p4_obj_index
 lda cam
 clc
 adc field_bias
 and #63
 sta p4_arena_base
 asl a
 asl a
 asl a
 sta ppu_scroll
 lda #0
 rol a
 sta ppu_nt
 lda #0
 sta fine
 sta play_scroll_y
 sta p4_live
 sta p4_live+1
 sta p4_scanrow
 sta p2_anim_pending
 sta p4_needed
 sta core_boarded
 lda #255
 sta p4_prev_frame
 sta p4_prev_frame+1
 ldx #2
@regs:
 lda p4_boss_chr,x
 sta p4_pattern_regs,x
 dex
 bpl @regs
 ldx #11
@palette:
 lda p4_boss_colors,x
 sta scene_palette,x
 sta upload_palette,x
 dex
 bpl @palette
 ldx #31
@full_inks:
 lda scene_palette,x
 sta upload_palette,x
 dex
 cpx #11
 bne @full_inks
 lda #1
 sta palette_pending
 sta p4_spawn_timer
 lda #10
 sta p4_remaining
 lda #P4_BG_ZERO
 ldx #0
@clear:
 sta p4_goal,x
 sta p4_goal+256,x
 sta p4_goal+448,x
 sta p4_screen,x
 sta p4_screen+256,x
 sta p4_screen+448,x
 inx
 bne @clear
 ldx #21
@empty:
 lda #32
 sta p4_leftrow,x
 lda #0
 sta p4_rightrow,x
 dex
 bpl @empty
 ; Preserve the stars and physical scroll origin of the final approach.
 ldx #31
@star:
 lda room
 cmp #P5_ROOM
 beq @fifth
 lda p4_sky_ink,x
 sta p4_sky_ink_ram,x
 lda p4_sky_y,x
 jmp @sky
@fifth:
 lda p5_sky_ink,x
 sta p4_sky_ink_ram,x
 lda p5_sky_y,x
@sky:
 sta p4_sky_row_ram,x
 tay
 cpy #22
 bcs @next
 lda p4_rlo,y
 sta p4_dst
 lda p4_rhi,y
 sta p4_dst+1
 lda p4_slo,y
 sta p4_shadow
 lda p4_shi,y
 sta p4_shadow+1
 lda #0
 sta p4_leftrow,y
 lda #32
 sta p4_rightrow,y
 txa
 tay
 lda p4_sky_ink_ram,x
 sta (p4_dst),y
 eor #255
 sta (p4_shadow),y
@next:
 dex
 bpl @star
 lda room
 cmp #P5_ROOM
 bne @ready
 jmp p4_enter_mother
@ready:
 rts

p4_battle_tick:
 lda p4_phase
 cmp #3
 beq @pieces
 cmp #4
 beq @interval
 cmp #6
 beq @boarding
 jmp p4_mother_step
@boarding:
 jmp p4_board_step
@interval:
 dec p4_spawn_timer
 bne @done
 jmp p4_enter_mother
@pieces:
 lda p4_remaining
 beq @move
 dec p4_spawn_timer
 bne @move
 ldx #0
 lda p4_live
 beq @new
 inx
 lda p4_live+1
 beq @new
 inc p4_spawn_timer
 bne @move
@new:
 lda #1
 sta p4_live,x
 sta p4_delay,x
 lda #24
 sta p4_hp,x
 lda #5
 sta p4_frame,x
 lda #31
 sta p4_bx,x
 lda p4_remaining
 and #1
 tay
 lda p4_piece_y,y
 sta p4_by,x
 lda #0
 sta p4_mode,x
 sta p4_axis,x
 lda #10
 sta p4_stride,x
 dec p4_remaining
 lda #144
 sta p4_spawn_timer
@move:
 ldx #1
@each:
 lda p4_live,x
 beq @next
 stx p4_slot
 jsr p4_piece_step
 ldx p4_slot
@next:
 dex
 bpl @each
 lda p4_remaining
 ora p4_live
 ora p4_live+1
 bne @done
 inc p4_phase
 lda #30
 sta p4_spawn_timer
@done:
 rts
p4_piece_y:
 db 4,13
p4_piece_step:
 dec p4_delay,x
 bne @done
 lda p4_mode,x
 beq @left
 cmp #1
 bne @exit
 jsr p4_volley
 ldx p4_slot
 lda #0
 sta p4_mode,x
 lda #8
 sta p4_stride,x
 lda #1
 bne @timer
@left:
 lda n2_rank
 lsr a
 tay
 lda p4_piece_period,y
 sta p4_delay,x
 dec p4_bx,x
 lda p4_bx,x
 cmp #2
 bcc @leave
 dec p4_stride,x
 bne @done
 inc p4_mode,x
 lda #10
 bne @timer
@leave:
 lda #2
 sta p4_mode,x
 lda p4_by,x
 asl a
 asl a
 asl a
 clc
 adc #56
 cmp shipy
 lda #1
 bcc @axis
 lda #255
@axis:
 sta p4_axis,x
@exit:
 lda p4_axis,x
 clc
 adc p4_by,x
 sta p4_by,x
 cmp #23
 bcc @again
 cmp #248
 bcs @again
 lda #0
 sta p4_live,x
 rts
@again:
 lda #1
@timer:
 sta p4_delay,x
@done:
 rts
p4_volley:
 ldy #3
@shot:
 sty p4_beam_i
 ldx p4_slot
 lda p4_bx,x
 asl a
 asl a
 asl a
 clc
 adc p4_muzzle_x,y
 bcc @skip
 sta fire_x
 lda p4_by,x
 asl a
 asl a
 asl a
 clc
 adc #32
 clc
 adc p4_muzzle_y,y
 cmp #208
 bcs @skip
 sta fire_y
 jsr bolt_slot
 bcc @skip
 ldy p4_beam_i
 lda #3
 sta bolt_active,x
 lda #0
 sta bolt_dx,x
 sta bolt_dy,x
 sta bolt_dy_hi,x
 lda p4_shot_dir,y
 eor #255
 clc
 adc #1
 sta bolt_dx_hi,x
@skip:
 ldy p4_beam_i
 dey
 bpl @shot
 inc fx_request+SND_02
 rts

p4_enter_mother:
 lda #5
 sta p4_phase
 lda #1
 sta p4_live
 lda #16
 sta p4_bx
 lda #24
 sta p4_by
 lda #35
 sta p4_hp
 lda #P4_MOTHER_OPEN-1
 sta p4_frame
 lda #8
 sta p4_delay
 lda #0
 sta cin_fight
 sta cin_fight+1
 sta p4_live+1
 sta p4_mode
 sta p4_turn
 rts
p4_mother_step:
 lda cin_fight+1
 cmp #4
 bcs @mode
 inc cin_fight
 bne @mode
 inc cin_fight+1
@mode:
 lda p4_mode
 bne @fight
 dec p4_delay
 beq @near_done_361
 jmp @done
@near_done_361:
 lda #8
 sta p4_delay
 dec p4_by
 lda p4_by
 cmp #8
 bcc @near_done_367
 jmp @done
@near_done_367:
 inc p4_mode
 lda #64
 sta p4_reload
 jsr p4_release_pair
 jmp p4_choose
@fight:
 cmp #2
 bcs @charge
 dec p4_reload
 bne @wander
 lda #2
 sta p4_mode
 lda #32
 sta p4_delay
 jsr p4_release_pair
 rts
@wander:
 dec p4_delay
 bne @done
 lda #4
 sta p4_delay
 lda p4_axis
 clc
 adc p4_by
 cmp #12
 bcs @turn
 sta p4_by
 dec p4_stride
 bne @done
@turn:
 jmp p4_choose
@charge:
 cmp #2
 bne @ram
 dec p4_delay
 bne @done
 inc p4_mode
 rts
@ram:
 cmp #3
 bne @return
 dec p4_bx
 lda p4_bx
 cmp #1
 bne @done
 inc p4_mode
 rts
@return:
 inc p4_bx
 lda p4_bx
 cmp #16
 bcc @done
 lda #1
 sta p4_mode
 inc p4_turn
 lda p4_turn
 and #3
 bne @rank_reload
 lda #32
 bne @reload
@rank_reload:
 lda n2_rank
 asl a
 eor #255
 clc
 adc #65
@reload:
 sta p4_reload
 jmp p4_choose
@done:
 rts
p4_choose:
 lda p4_by
 asl a
 asl a
 asl a
 clc
 adc #72
 cmp shipy
 lda #1
 bcc @dir
 lda #255
@dir:
 sta p4_axis
 lda #8
 sta p4_stride
 lda #4
 sta p4_delay
@done:
 rts
p4_release_pair:
 ldy #1
@child:
 sty p4_beam_i
 lda p4_bx
 asl a
 asl a
 asl a
 sta s2_x
 lda p4_by
 asl a
 asl a
 asl a
 clc
 adc p4_release_y,y
 sta s2_y
 lda #<n2_alloc
 sta p4_target
 lda #>n2_alloc
 sta p4_target+1
 lda #40
 ldy #PLANET_BANK
 jsr p4_bout
 bcc @next
 lda #255
 sta n2_link,x
 lda #0
 sta n2_clock,x
 sta n2_local,x
 lda #255
 sta n2_timer,x
@next:
 ldy p4_beam_i
 dey
 bpl @child
 rts
p4_release_y:
 db 48,96

p4_board_step:
 lda core_boarded
 bne @entered
 lda shipy
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 sec
 sbc p4_by
 cmp #4
 bcc @count
 cmp #8
 bcs @count
 lda shipx
 lsr a
 lsr a
 lsr a
 sec
 sbc p4_bx
 cmp #7
 bcc @count
 cmp #13
 bcs @count
 inc core_boarded
@entered:
 lda blast_age+12
 bne @done
 lda room
 clc
 adc #1
 bne @route
@count:
 lda p4_time
 bne @dec
 dec p4_time+1
@dec:
 dec p4_time
 lda p4_time
 ora p4_time+1
 bne @done
 ldx room
 jsr campaign_exit
@route:
 sta next_room
 lda #1
 sta advance
@done:
 rts

p4_geometry:
 lda p4_frame,x
 cmp #P4_MOTHER_FIRST
 bcs @mother
 lda #11
 sta p4_dimx
 lda #8
 bne @height
@mother:
 lda #14
 sta p4_dimx
 lda #12
@height:
 sta p4_dimy
 rts

p4_battle_wall:
 sta p4_ray
 lda target_y
 cmp #32
 bcs @near_air_575
 jmp @air
@near_air_575:
 cmp #208
 bcc @near_air_577
 jmp @air
@near_air_577:
 ldx #1
@shape:
 lda p4_live,x
 bne @near_next_581
 jmp @next
@near_next_581:
 stx p4_slot
 jsr p4_geometry
 lda p4_ray
 lsr a
 lsr a
 lsr a
 sec
 sbc p4_bx,x
 cmp p4_dimx
 bcc @near_next_622
 jmp @next
@near_next_622:
 sta p4_xhit
 lda target_y
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 sec
 sbc p4_by,x
 cmp p4_dimy
 bcs @next
 sta p4_yhit
 lda p4_phase
 cmp #6
 bne @solid
 lda p4_yhit
 sec
 sbc #4
 cmp #4
 bcs @solid
 lda p4_xhit
 cmp #13
 bcs @solid
 jmp @air
@solid:
 ldy p4_frame,x
 lda p4_hulls_lo,y
 sta p4_body
 lda p4_hulls_hi,y
 sta p4_body+1
 lda p4_xhit
 ldy p4_yhit
 beq @cell
@stride:
 clc
 adc p4_dimx
 dey
 bne @stride
@cell:
 tay
 lda (p4_body),y
 sta p4_tile
 lda #0
 sta p4_body+1
 lda p4_tile
 asl a
 rol p4_body+1
 asl a
 rol p4_body+1
 asl a
 rol p4_body+1
 clc
 adc #<p4_hull_ink
 sta p4_body
 lda #>p4_hull_ink
 adc p4_body+1
 sta p4_body+1
 lda p4_ray
 and #7
 tay
 lda p4_pixel_bit,y
 sta p4_tile
 lda target_y
 and #7
 tay
 lda (p4_body),y
 and p4_tile
 bne @hit
@next:
 dex
 bmi @near_shape_649
 jmp @shape
@near_shape_649:
@air:
 clc
 rts
@hit:
 sec
 rts
p4_pixel_bit:
 db $80,$40,$20,$10,8,4,2,1
p4_battle_hit:
 ldx slot
 lda shot_y,x
 sta target_y
 lda shot_x,x
 jsr p4_battle_wall
 bcc @miss
 ldx p4_slot
 lda p4_hp,x
 beq @armor
 lda p4_frame,x
 cmp #P4_MOTHER_FIRST
 bcs @mother
 lda p4_yhit
 sec
 sbc #3
 cmp #2
 bcs @armor
 lda p4_xhit
 sec
 sbc #3
 cmp #5
 bcs @armor
 dec p4_hp,x
 beq @explosion
 lda p4_hp,x
 sec
 sbc #1
 lsr a
 lsr a
 jmp @damage
@mother:
 lda p4_mode
 beq @armor
 lda p4_yhit
 sec
 sbc #5
 cmp #2
 bcs @armor
 lda p4_xhit
 sec
 sbc #6
 cmp #7
 bcs @armor
 dec p4_hp,x
 beq @explosion
 lda p4_hp,x
 sec
 sbc #1
 ldy #P4_MOTHER_FIRST
@divide:
 cmp #5
 bcc @quotient
 sbc #5
 iny
 bne @divide
@quotient:
 tya
@damage:
 sta p4_frame,x
 inc fx_request+SND_08
 sec
 rts
@armor:
 inc fx_request+SND_05
 sec
 rts
@miss:
 clc
 rts
@explosion:
 lda p4_bx,x
 asl a
 asl a
 asl a
 sta boss_x
 lda p4_by,x
 asl a
 asl a
 asl a
 clc
 adc #32
 sta boss_y
 lda p4_phase
 cmp #5
 beq @boardable
 lda #0
 sta p4_live,x
 jsr blast_core
 jsr score_ten
 sec
 rts
@boardable:
 inc p4_phase
 lda #P4_MOTHER_OPEN
 sta p4_frame
 lda #<CORE_WINDOW
 sta p4_time
 lda #>CORE_WINDOW
 sta p4_time+1
 jsr blast_core
 jsr score_ten
 sec
 rts

; Rebuild only dirty rectangles. The compositor first erases both previous
; hulls to the ROM starfield, then layers the active hulls. Each NMI list is
; limited to 112 stores, including the two PPUADDR writes for each run.
p4_publish:
 lda arena_dirty
 beq @check
 rts
@check:
 lda #0
 sta p4_needed
 ldx #1
@change:
 lda p4_live,x
 bne @compare
 lda p4_prev_frame,x
 cmp #255
 bne @changed
 beq @next
@compare:
 lda p4_frame,x
 cmp p4_prev_frame,x
 bne @changed
 lda p4_bx,x
 cmp p4_prev_x,x
 bne @changed
 lda p4_by,x
 cmp p4_prev_y,x
 beq @next
@changed:
 inc p4_needed
@next:
 dex
 bpl @change
 lda p4_needed
 beq @publish
 ldx #1
@erase:
 stx p4_which
 lda p4_prev_frame,x
 cmp #255
 beq @skip
 ldy p4_prev_x,x
 sty p4_xpos
 ldy p4_prev_y,x
 sty p4_ypos
 lda p4_prev_frame,x
 jsr p4_rect
@skip:
 ldx p4_which
 dex
 bpl @erase
 ldx #0
@paint:
 stx p4_which
 lda #255
 sta p4_prev_frame,x
 lda p4_live,x
 beq @skip2
 lda p4_bx,x
 sta p4_prev_x,x
 sta p4_xpos
 lda p4_by,x
 sta p4_prev_y,x
 sta p4_ypos
 lda p4_frame,x
 sta p4_prev_frame,x
 ora #$80
 jsr p4_rect
@skip2:
 ldx p4_which
 inx
 cpx #2
 bne @paint
@publish:
p4_publish_rows:
 ldx #<arena_commands
 ldy #>arena_commands
 stx arena_list
 sty arena_list+1
 lda #112
 sta p4_budget
 lda #0
 sta p4_line
@row:
 ldx p4_scanrow
 lda p4_leftrow,x
 cmp p4_rightrow,x
 bcc @near_complete_849
 jmp @complete
@near_complete_849:
 sta p4_col
 lda p4_rlo,x
 sta p4_dst
 lda p4_rhi,x
 sta p4_dst+1
 lda p4_slo,x
 sta p4_shadow
 lda p4_shi,x
 sta p4_shadow+1
 lda #0
 sta p4_run
@compare_cell:
 ldy p4_col
 lda (p4_dst),y
 cmp (p4_shadow),y
 beq @gap
 lda p4_budget
 cmp #3
 bcc @post
 lda p4_col
 clc
 adc p4_arena_base
 and #63
 sta p4_phys
 and #31
 beq @address
 lda p4_run
 bne @data
@address:
 lda p4_nt_hi,x
 ldy p4_phys
 cpy #32
 bcc @high
 ora #4
@high:
 ldy #6
 jsr p4_emit_store
 lda p4_phys
 and #31
 ora p4_nt_lo,x
 ldy #6
 jsr p4_emit_store
 inc p4_run
@data:
 ldy p4_col
 lda (p4_dst),y
 sta (p4_shadow),y
 ldy #7
 jsr p4_emit_store
 jmp @advance
@gap:
 lda #0
 sta p4_run
@advance:
 inc p4_col
 lda p4_col
 sta p4_leftrow,x
 cmp p4_rightrow,x
 bcc @compare_cell
@complete:
 lda #32
 sta p4_leftrow,x
 lda #0
 sta p4_rightrow,x
 inx
 cpx #22
 bcc @cursor
 ldx #0
@cursor:
 stx p4_scanrow
 inc p4_line
 lda p4_line
 cmp #22
 bcs @near_row_922
 jmp @row
@near_row_922:
@post:
 lda p4_budget
 cmp #112
 beq @done
 ldy #0
 lda #$60
 sta (arena_list),y
 lda #1
 sta arena_dirty
@done:
 rts
p4_emit_store:
 ; Immediate horizontal VRAM write, six 6502 cycles in VBlank.
 pha
 tya
 pha
 ldy #0
 lda #$a9
 sta (arena_list),y
 iny
 pla
 sta p4_part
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
 bcc @ok
 inc arena_list+1
@ok:
 dec p4_budget
 rts

p4_rect:
 sta p4_mode_draw
 and #127
 tay
 lda p4_hulls_lo,y
 sta p4_body
 lda p4_hulls_hi,y
 sta p4_body+1
 cpy #P4_MOTHER_FIRST
 bcs @mother
 lda #11
 ldy #8
 bne @size
@mother:
 lda #14
 ldy #12
@size:
 sta p4_dimx
 sty p4_dimy
 clc
 adc p4_xpos
 cmp #32
 bcc @right
 lda #32
@right:
 sta p4_endx
 lda #0
 sta p4_base
@row:
 ldx p4_ypos
 cpx #22
 bcs @next
 lda p4_rlo,x
 sta p4_dst
 lda p4_rhi,x
 sta p4_dst+1
 lda p4_xpos
 cmp p4_leftrow,x
 bcs @limit
 sta p4_leftrow,x
@limit:
 lda p4_endx
 cmp p4_rightrow,x
 bcc @start
 sta p4_rightrow,x
@start:
 ldy p4_xpos
 lda p4_mode_draw
 bmi @hull
@sky:
 txa
 cmp p4_sky_row_ram,y
 beq @star_color
 lda #P4_BG_ZERO
 jmp @restore
@star_color:
 lda p4_sky_ink_ram,y
@restore:
 sta (p4_dst),y
 iny
 cpy p4_endx
 bcc @sky
 jmp @next
@hull:
 sty p4_col
 ldy p4_base
@paint:
 lda (p4_body),y
 cmp #P4_BG_ZERO
 beq @transparent
 sty p4_walk
 ldy p4_col
 sta (p4_dst),y
 ldy p4_walk
@transparent:
 iny
 inc p4_col
 lda p4_col
 cmp p4_endx
 bcc @paint
@next:
 clc
 lda p4_base
 adc p4_dimx
 sta p4_base
 inc p4_ypos
 dec p4_dimy
 bne @row
 rts
p4_mode_draw=$627b
