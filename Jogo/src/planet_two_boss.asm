; Type four at p11:AD29. World 2 shoots four character beams per volley.
; The displayed damage index follows the ten existing type-one CHR sets.
p2_head=$6300
p2_length=$6310
p2_ray_y=$6320
p2_ray_phase=$6330
p2_ray_port=$6340
p2_old_left=$6350
p2_old_right=$6370
p2_line=$6390
p2_ray_stop=$63b0
p2_bottom=$63b1
p2_left_bound=$63b2
p2_right_bound=$63b3
p2_top_bound=$63b4
p2_salvo=$63b5
p2_gap=$63b6
p2_motion=$63b7
p2_fraction=$63b8
p2_rank_speed=$63b9
p2_probe=$63ba
p2_boss_xcol=$63bb
p2_again=$63bc
p2_full_scan=$63bd
p2_write_count=$63be

p2_start:
 lda #0
 sta cin_fight
 sta cin_fight+1
 sta column_flag
 sta ppu_scroll
 sta ppu_nt
 sta play_scroll_y
 sta core_state
 sta core_steps
 sta core_dir
 sta core_boarded
 sta blend_valid
 sta big_destroyed
 sta big_hull_gone
 sta rock_head
 sta rock_tail
 sta p2_effect
 sta p2_item_live
 sta capsule
 ldx #$be
@clear:
 sta $6300,x
 dex
 cpx #255
 bne @clear
 ldx #25
 lda #32
@span:
 sta p2_old_left,x
 dex
 bpl @span
 lda n2_rank
 asl a
 clc
 adc #64
 sta p2_rank_speed
 lda p2_desc+5
 sta boss_x
 lda p2_desc+3
 clc
 adc #32
 sta boss_y
 lda #P2_HP
 sta boss_hits
 lda #18
 sta core_frame
 lda #8
 sta core_wait
 lda #$b4
 sta core_seed
 lda #5
 sta boss
 lda #$80
 sta $e000
 jsr bolts_clear
 ldx #11
 lda #0
@actors:
 sta enemy,x
 dex
 bpl @actors
 ldx #15
@colors:
 lda p2_colors,x
 sta scene_palette,x
 dex
 bpl @colors
 jmp live_enter

p2_boss_step:
 lda p2_again
 beq @ready
 jmp arena_moved
@ready:
 lda core_state
 beq @enter
 cmp #4
 bne @combat
 jmp p2_board
@enter:
 dec core_wait
 bne @done
 lda #8
 sta core_wait
 lda boss_y
 sec
 sbc #8
 sta boss_y
 cmp #32+24
 bcs @camera
 inc core_state
 lda #1
 sta p2_gap
 sta p2_motion
@camera:
 jmp arena_moved
@done:
 rts
@combat:
 jsr p2_move_hull
 jsr p2_move_rays
 dec p2_gap
 bne @done
 lda p2_salvo
 bne @fire
 ldy player
 lda p7_ret,y
 tay
 lda home_salvo_count,y
 sta p2_salvo
 lda home_salvo_wait,y
 sta p2_gap
 rts
@fire:
 jsr p2_volley
 dec p2_salvo
 ldy #0
 lda room
 cmp #P2_ROOM
 beq @interval
 iny
@interval:
 lda home_ray_wait,y
 ldx p2_salvo
 bne @reload
 lda #60
@reload:
 sta p2_gap
 jmp arena_moved

p2_move_hull:
 lda core_steps
 bne @motion
 dec p2_motion
 beq @continue_139
 jmp @done
@continue_139:
 lda core_seed
 lsr a
 bcc @seed
 eor #$b8
@seed:
 sta core_seed
 and #15
 cmp #12
 bcs @horizontal
 lda boss_y
 clc
 adc #56
 cmp shipy
 lda #1
 bcs @choose
 lda #2
 bne @choose
@horizontal:
 lda shipx
 cmp boss_x
 lda #3
 bcc @choose
 lda #4
@choose:
 sta core_dir
 cmp #3
 lda #8
 bcc @count
 lda #10
@count:
 sta core_steps
 lda core_seed
 and #3
 clc
 adc core_steps
 sta core_steps
 lda #255
 sta p2_fraction
@motion:
 lda p2_fraction
 clc
 adc p2_rank_speed
 sta p2_fraction
 bcc @done
 dec core_steps
 beq @rest
 ldx core_dir
 cpx #3
 bcs @x
 lda boss_y
 cpx #1
 bne @down
 cmp #40
 bcc @halt
 sec
 sbc #8
 jmp @y
@down:
 cmp #144
 bcs @halt
 clc
 adc #8
@y:
 sta boss_y
 jmp arena_moved
@x:
 lda boss_x
 cpx #3
 bne @right
 cmp #40
 bcc @halt
 sec
 sbc #8
 jmp @set_x
@right:
 cmp #168
 bcs @halt
 clc
 adc #8
@set_x:
 sta boss_x
 jmp arena_moved
@halt:
 lda #0
 sta core_steps
@rest:
 lda #16
 sta p2_motion
@done:
 rts

p2_volley:
 ldy #3
@port:
 lda p2_muzzle_y,y
 clc
 adc boss_y
 bcs @next
 cmp #208
 bcs @next
 sta fire_y
 lda boss_x
 clc
 adc p2_muzzle_x,y
 bcs @next
 lsr a
 lsr a
 lsr a
 sta p2_boss_xcol
 ldx #11
@free:
 lda p2_length,x
 beq @emit
 dex
 bpl @free
 rts
@emit:
 lda p2_boss_xcol
 sta p2_head,x
 lda #1
 sta p2_length,x
 lda #0
 sta p2_ray_phase,x
 tya
 sta p2_ray_port,x
 lda fire_y
 sta p2_ray_y,x
@next:
 dey
 bpl @port
 inc fx_request+SND_08
 rts

p2_move_rays:
 ldx #11
@ray:
 lda p2_length,x
 beq @next
 lda p2_ray_phase,x
 cmp #2
 beq @shrink
 lda p2_head,x
 beq @edge
 dec p2_head,x
 lda p2_ray_phase,x
 bne @changed
 ldy p2_ray_port,x
 lda boss_y
 clc
 adc p2_muzzle_y,y
 bcs @erase
 cmp #208
 bcs @erase
 sta p2_ray_y,x
 inc p2_length,x
 ldy #0
 lda room
 cmp #P2_ROOM
 beq @length
 iny
@length:
 lda p2_length,x
 cmp home_ray_length,y
 bcc @changed
 inc p2_ray_phase,x
 bne @changed
@edge:
 lda #2
 sta p2_ray_phase,x
@shrink:
 dec p2_length,x
 jmp @changed
@erase:
 lda #0
 sta p2_length,x
@changed:
 lda #1
 sta arena_request
@next:
 dex
 bpl @ray
 rts

p2_hull_scan:
 ldx core_frame
 lda p2_hull_form_lo-10,x
 sta hull_ptr
 lda p2_hull_form_hi-10,x
 sta hull_ptr+1
 lda (hull_ptr),y
 tax
 lda p2_hull_ink_lo,x
 sta hull_ptr
 lda p2_hull_ink_hi,x
 sta hull_ptr+1
 rts

p2_boss_wall:
 sta p2_probe
 ldx #11
@ray:
 lda p2_length,x
 beq @next
 lda target_y
 sec
 sbc p2_ray_y,x
 cmp #3
 bcs @next
 lda p2_probe
 lsr a
 lsr a
 lsr a
 sec
 sbc p2_head,x
 bcc @next
 cmp p2_length,x
 bcs @next
 sec
 rts
@next:
 dex
 bpl @ray
 lda p2_probe
p2_hull_wall:
 sec
 sbc boss_x
 bcc @air
 cmp #96
 bcs @air
 sta hull_x
 lda target_y
 sec
 sbc boss_y
 bcc @air
 cmp #128
 bcs @air
 tay
 lda core_state
 cmp #4
 bne @mask
 tya
 sec
 sbc #P2_DOOR_Y-8
 cmp #32
 bcs @mask
 lda hull_x
 cmp #P2_CORE_X+20
 bcc @air
@mask:
 jsr p2_hull_scan
 lda hull_x
 and #7
 tax
 lda hull_x
 lsr a
 lsr a
 lsr a
 tay
 lda (hull_ptr),y
 and bit_masks,x
 beq @air
 sec
 rts
@air:
 clc
 rts

p2_boss_hit:
 lda core_state
 bne @continue_403
 jmp @miss
@continue_403:
 cmp #4
 bcc @continue_405
 jmp @miss
@continue_405:
 ldx slot
 lda shot_y,x
 sta target_y
 lda shot_x,x
 jsr p2_hull_wall
 bcc @miss
 ldx slot
 lda shot_y,x
 sec
 sbc boss_y
 sec
 sbc #P2_DOOR_Y
 cmp #16
 bcs @armor
 lda shot_x,x
 sec
 sbc boss_x
 sec
 sbc #P2_BARRIER_X
 cmp #P2_CORE_X+24-P2_BARRIER_X
 bcs @armor
 dec boss_hits
 beq @breach
 ldy boss_hits
 lda p2_damage,y
 clc
 adc #10
 sta core_frame
 inc fx_request+SND_08
 sec
 rts
@breach:
 lda #19
 sta core_frame
 lda #4
 sta core_state
 lda #<CORE_WINDOW
 sta core_wait
 lda #>CORE_WINDOW
 sta core_wait_hi
 lda boss_x
 clc
 adc #P2_CORE_X+8
 sta fx_x
 lda boss_y
 clc
 adc #P2_DOOR_Y+8
 sta fx_y
 lda #2
 jsr blast_spawn
 inc fx_request+SND_09
 ldx #11
 lda #0
@clear:
 sta p2_length,x
 dex
 bpl @clear
 jsr arena_moved
 jsr score_ten
 sec
 rts
@armor:
 inc fx_request+SND_05
 sec
 rts
@miss:
 clc
 rts

p2_board:
 lda core_boarded
 bne @boarding
 lda shipy
 sec
 sbc boss_y
 sec
 sbc #P2_DOOR_Y-8
 cmp #32
 bcs @wait
 lda shipx
 sec
 sbc boss_x
 sec
 sbc #P2_CORE_X-20
 cmp #40
 bcs @wait
 inc core_boarded
@boarding:
 lda blast_age+12
 bne @done
 lda room
 cmp #P3_ROOM
 bne @old_board
 lda #P3_ROOM+1
 bne @warp
@old_board:
 lda #P2_ROOM+1
 bne @warp
@wait:
 lda core_wait
 bne @dec
 dec core_wait_hi
@dec:
 dec core_wait
 lda core_wait
 ora core_wait_hi
 bne @done
 ldx room
 jsr campaign_exit
@warp:
 sta next_room
 lda #1
 sta advance
@done:
 rts
