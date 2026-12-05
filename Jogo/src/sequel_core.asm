; The mothership moves as background tiles in a fixed arena. A CHR switch
; changes its barriers while the nametable retains the terminal scenery.
play_scroll_y=$76f
core_frame=$770
core_boarded=$7094
core_state=$771
core_wait=$772
core_wait_hi=$773
core_dir=$774
core_steps=$775
core_seed=$776
core_stage=$77b
core_return_clock=$63be

sequel_encounter:
 lda room
 cmp #P6_ROOM
 bcc @old_encounter
 ldy #9
 jmp cr_bridge
@old_encounter:
 cmp #SECOND_ROOM
 beq core_start
 cmp #SECOND_ROOM+1
 bne @next_planet
 jmp cin_capture_bridge
@next_planet:
 cmp #P2_ROOM
 bne @interior_two
 jmp p2_start_bridge
@interior_two:
 cmp #P3_ROOM
 bne @side_route
 jmp p2_start_bridge
@side_route:
 cmp #P2_ROOM+1
 beq @capture
 cmp #P3_ROOM+1
 beq @capture
 cmp #P4_ROOM+1
 beq @capture
 cmp #P5_ROOM+1
 beq @capture
 jsr p4_room_test
 bne @other
 ldy #0
 jmp p4_bgate
@other:
 bcs @terminal
 lda #1
 sta advance
 rts
@capture:
 jmp cin_capture_bridge
@terminal:
 ; Hold the terminal scrolling column while preserving control and the HUD.
 lda #6
 sta boss
 rts

core_start:
 lda #0
 sta cin_fight
 sta cin_fight+1
 sta column_flag
 sta ppu_scroll
 sta ppu_nt
 sta play_scroll_y
 sta core_state
 sta core_return_clock
 sta core_boarded
 sta blend_valid
 sta boss_hits
 lda #$80                 ; preserve the horizontal scroll ring until the arena is displayed
 sta $e000
 lda core_desc+5
 sta boss_x
 lda core_desc+3
 clc
 adc #32
 sta boss_y
 lda #CORE_HP
 sta boss_hits
 lsr a
 sta core_frame
 lda #8
 sta core_wait
 lda #$b4
 sta core_seed
 lda #5
 sta boss
 jsr bolts_clear
 ldx #11
 lda #0
@actors:
 sta enemy,x
 dex
 bpl @actors
 ldx #0
@colors:
 lda core_colors,x
 sta scene_palette,x
 inx
 cpx #16
 bne @colors
 jmp live_enter

core_camera:
 jmp arena_moved

core_step:
 lda core_state
 cmp #4
 bcs @dispatch
 lda cin_fight+1
 cmp #4
 bcs @dispatch
 inc cin_fight
 bne @dispatch
 inc cin_fight+1
@dispatch:
 lda room
 cmp #P2_ROOM
 bcc @first_boss
 jmp p2_step_bridge
@first_boss:
 ldy player
 lda p7_ret,y
 beq @state
 lda core_state
 beq @entry
 cmp #3
 bcs @state
 dec core_return_clock
 bne @state
 jsr core_volley
 lda #CORE_RETURN_DELAY
 sec
 sbc n2_rank
 sta core_return_clock
 jmp @idle
@state:
 lda core_state
 beq @entry
 cmp #1
 beq @choose
 cmp #2
 beq @motion
 cmp #3
 bne @boarding
 jmp @fire_wait
@boarding:
 jmp core_board
@entry:
 dec core_wait
 bne @done
 lda #8
 sta core_wait
 lda boss_y
 sec
 sbc #8
 sta boss_y
 cmp #96
 bcs @camera
 inc core_state
 jsr core_volley
@camera:
 jmp core_camera
@done:
 rts
@choose:
 dec core_wait
 bne @done
 lda core_seed
 lsr a
 bcc @random
 eor #$b8
@random:
 sta core_seed
 and #3
 beq @horizontal
 lda shipy
 sec
 sbc #32
 cmp boss_y
 lda #1
 bcc @set
 lda #2
 bne @set
@horizontal:
 lda shipx
 cmp boss_x
 lda #3
 bcc @set
 lda #4
@set:
 sta core_dir
 cmp #3
 lda #8
 bcc @count
 lda #10
@count:
 sta temp
 lda core_seed
 and #3
 clc
 adc temp
 sta core_steps
 lda #1
 sta core_wait
 inc core_state
 rts
@motion:
 dec core_wait
 bne @done
 lda #4                    ; $40 speed crosses a whole number every four ticks
 sta core_wait
 dec core_steps
 beq @settle
 lda core_dir
 cmp #3
 bcs @x
 cmp #1
 bne @down
 lda boss_y
 cmp #40
 bcc @settle
 sec
 sbc #8
 jmp @set_y
@down:
 lda boss_y
 cmp #144
 bcs @settle
 clc
 adc #8
@set_y:
 sta boss_y
 jmp core_camera
@x:
 cmp #3
 bne @right
 lda boss_x
 cmp #40
 bcc @settle
 sec
 sbc #8
 jmp @set_x
@right:
 lda boss_x
 cmp #160
 bcs @settle
 clc
 adc #8
@set_x:
 sta boss_x
 jmp core_camera
@settle:
 ldy player
 lda p7_ret,y
 bne @idle
 inc core_state
 lda #4
 sta core_wait
 rts
@fire_wait:
 dec core_wait
 bne @done_fire
 jsr core_volley
@idle:
 lda #1
 sta core_state
 lda #8
 sta core_wait
@done_fire:
 rts

core_volley:
 ldy #5
@muzzle:
 lda boss_x
 clc
 adc core_muzzle_x,y
 cmp #224
 bcs @next
 sta fire_x
 lda boss_y
 clc
 adc core_muzzle_y,y
 cmp #208
 bcs @next
 sta fire_y
 jsr bolt_slot
 bcc @next
 lda #3
 sta bolt_active,x
 lda #0
 sta bolt_dx,x
 sta bolt_dy,x
 sta bolt_dy_hi,x
 lda #$f9                  ; first visit, p11:$ABFF = $0700 left
 sta bolt_dx_hi,x
@next:
 dey
 bpl @muzzle
 rts

core_hit:
 lda room
 cmp #P2_ROOM
 bcc @first_boss
 jmp p2_hit_bridge
@first_boss:
 ldx slot
 lda core_state
 beq @no
 cmp #4
 bcs @no
 lda shot_y,x
 sta target_y
 lda shot_x,x
 jsr core_wall
 bcc @no
 ldx slot
 lda shot_y,x
 sec
 sbc boss_y
 sec
 sbc #32
 clc
 adc #5
 cmp #12
 bcs @hull
 lda shot_x,x
 sec
 sbc boss_x
 sec
 sbc #16
 cmp #41
 bcs @hull
 dec boss_hits
 beq @open
 inc fx_request+SND_08
 lda boss_hits
 lsr a
 sta core_frame
 sec
 rts
@open:
 jsr blast_core
 lda #9
 sta core_frame
 lda #4
 sta core_state
 lda #<CORE_WINDOW
 sta core_wait
 lda #>CORE_WINDOW
 sta core_wait_hi
 jsr score_ten
 sec
 rts
@hull:
 inc fx_request+SND_05
 sec
 rts
@no:
 clc
 rts

core_wall:
 ldy room
 cpy #P2_ROOM
 bcc @first_boss
 jmp p2_wall_bridge
@first_boss:
 sec
 sbc boss_x
 bcc @air
 cmp #96
 bcs @air
 sta hull_x
 ldy core_state
 cpy #4
 bne @field
 cmp #65
 bcs @field
 lda target_y
 sec
 sbc boss_y
 bcc @air
 cmp #16
 bcc @field
 cmp #48
 bcc @air
@field:
 lda target_y
 sec
 sbc boss_y
 bcc @air
 cmp #80
 bcs @air
 tay
 jsr core_scanline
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

core_scanline:
 ldx room
 cpx #P2_ROOM
 bcc @first_boss
 jmp p2_hull_bridge
@first_boss:
 ldx core_frame
 lda core_hull_form_lo,x
 sta hull_ptr
 lda core_hull_form_hi,x
 sta hull_ptr+1
 lda (hull_ptr),y
 tax
 lda core_hull_ink_lo,x
 sta hull_ptr
 lda core_hull_ink_hi,x
 sta hull_ptr+1
 rts


core_board:
 lda core_boarded
 bne @accepted
 lda shipy
 sec
 sbc boss_y
 sec
 sbc #32
 clc
 adc #16
 cmp #32
 bcs @tick
 lda shipx
 sec
 sbc boss_x
 sec
 sbc #56
 clc
 adc #24
 cmp #40
 bcs @tick
 lda #1
 sta core_boarded
@accepted:
 lda blast_age+12
 bne @done
 lda #SECOND_ROOM+1
 bne @depart
@tick:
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
@depart:
 sta next_room
 lda #1
 sta advance
@done:
 rts
