; Chapter IV is single player. The second pilot's four journal bytes carry its
; eight-position cursor, configuration and packed levels under a version bit.
gofer_cursor=lat_lives+1
gofer_traits=lat_pspeed+1
gofer_packed_a=lat_pweapon+1
gofer_packed_b=lat_pshield+1
gofer_secret=lat_inventory+10
gofer_levels=$63c0
gofer_last_life=$63c8
gofer_hud_pending=$6120
gofer_footer_regs=$6121
gofer_hud_text=$613f              ; 25 bytes: the slot name (18) or the score line, before gofer_trail_x

gofer_restore_gear:
 lda lat_inventory+14
 and #$40
 bne @unpack
 lda lat_inventory+14
 ora #$40
 sta lat_inventory+14
 lda #0
 sta gofer_cursor
 sta gofer_traits
 sta gofer_packed_a
 sta gofer_packed_b
 sta gofer_secret
 lda lat_taken
 lsr a
@old_items:
 beq @unpack
 lsr a
 bcc @old_items
 inc gofer_secret
 jmp @old_items
@unpack:
 lda #0
 sta gofer_hud_pending
 lda lat_lives
 sta gofer_last_life
 lda lat_pspeed
 sta gofer_levels
 lda gofer_packed_a
 ldx #1
@pair:
 pha
 and #3
 sta gofer_levels,x
 pla
 lsr a
 lsr a
 inx
 cpx #5
 bne @second
 lda gofer_packed_b
@second:
 cpx #7
 bcc @pair
 lda #0
 ldy lat_pshield
 beq @shield
 lda #1
@shield:
 sta gofer_levels+7
 ldx #3
@deck:
 lda gofer_hud_deck,x
 sta gofer_footer_regs,x
 dex
 bpl @deck
 jmp gofer_init_arms

gofer_pack_gear:
 ldx #4
 lda #0
@pack:
 asl a
 asl a
 ora gofer_levels,x
 dex
 bne @pack
 sta gofer_packed_a
 lda gofer_levels+6
 asl a
 asl a
 ora gofer_levels+5
 sta gofer_packed_b
 rts

gofer_limit:
 txa
 sta gofer_index
 lda gofer_secret
 asl a
 asl a
 asl a
 ora gofer_index
 tay
 lda gofer_gear_caps,y
 rts

gofer_purchase:
 lda lat_lives
 cmp gofer_last_life
 beq @shield
 sta gofer_last_life
 bcs @shield
 lda #0
 ldx #7
@lost:
 sta gofer_levels,x
 dex
 bpl @lost
 sta gofer_cursor
 jsr gofer_pack_gear
 lda lat_stage
 cmp #4
 beq @meter
 lda #6
 jsr gofer_auxiliary
 jmp gofer_pick_origin
@meter:
 jmp gofer_prepare_hud
@shield:
 lda lat_pshield
 bne @keys
 lda gofer_levels+7
 beq @keys
 lda #0
 sta gofer_levels+7
 jsr gofer_prepare_hud
@keys:
 lda lat_oldpad
 eor #255
 and lat_pad
 bpl @done
 ldx gofer_cursor
 beq @done
 dex
 jsr gofer_limit
 sta gofer_index
 lda gofer_levels,x
 cpx #2
 bne @cap
 cmp gofer_index
 bcc @cap
 lda #0
@cap:
 cmp gofer_index
 bcs @done
 clc
 adc #1
 sta gofer_levels,x
 cpx #0
 bne @equipment
 sta lat_pspeed
 jmp @bought
@equipment:
 cpx #7
 bne @weapons
 lda gofer_traits
 lsr a
 lsr a
 and #1
 tay
 lda gofer_shield_hp,y
 sta lat_pshield
 jmp @bought
@weapons:
 cpx #2
 bcc @bought
 cpx #6
 bcs @bought
 lda #0
 cpx #2
 beq @tail
 sta gofer_levels+2
@tail:
 cpx #3
 beq @double
 sta gofer_levels+3
@double:
 cpx #4
 bcs @bought
 sta gofer_levels+4
 sta gofer_levels+5
@bought:
 lda #0
 sta gofer_cursor
 jsr gofer_pack_gear
 inc fx_request+SND_07
 jmp gofer_prepare_hud
@done:
 rts

gofer_prepare_hud:
 lda #0
 sta gofer_hud_pending
 ldx #0
@buttons:
 jsr gofer_limit
 cmp gofer_levels,x
 beq @check_tail
 lda #0
 beq @state
@check_tail:
 lda #4
 cpx #2
 bne @state
 lda #0
@state:
 sta gofer_index
 txa
 clc
 adc #1
 cmp gofer_cursor
 bne @form
 inc gofer_index
 inc gofer_index
@form:
 jsr gofer_panel_slot            ; three Gradius II cells, X kept
 inx
 cpx #8
 bcc @buttons
 jsr lat_panel_lives
 ldx gofer_cursor
 beq @empty
 dex
 jsr gofer_limit
 cmp gofer_levels,x
 bne @label
 cpx #2
 bne @empty
@label:
 cpx #0
 bne @other
 lda gofer_levels
 clc
 adc #1
 bne @lookup
@other:
 cpx #7
 bne @gear
 lda gofer_traits
 lsr a
 lsr a
 and #1
 clc
 adc #10
 bne @lookup
@gear:
 txa
 asl a
 asl a
 sta gofer_index
 lda gofer_traits
 and #3
 asl a
 asl a
 asl a
 asl a
 asl a
 ora gofer_index
 sta gofer_index
 lda gofer_levels,x
 cpx #2
 bne @index
 and #1
@index:
 ora gofer_index
 clc
 adc #<GOFER_NAME_PTR
 sta brief_ptr
 lda #>GOFER_NAME_PTR
 adc #0
 sta brief_ptr+1
 lda #<gofer_data
 sta brief_patch_ptr
 lda #>gofer_data
 sta brief_patch_ptr+1
 lda #GOFER_NAME_BANK
 ldy #0
 ldx #GOFER_BANK
 jsr fixed_far_copy
 lda gofer_data
 jmp @lookup
@empty:
 lda #0
@lookup:
 ; Eighteen native name bytes per label, stored as 16*n + 2*n.
 asl a
 sta gofer_index
 lda #0
 sta brief_ptr+1
 lda gofer_index
 asl a
 rol brief_ptr+1
 asl a
 rol brief_ptr+1
 asl a
 rol brief_ptr+1
 clc
 adc gofer_index
 bcc @base
 inc brief_ptr+1
@base:
 clc
 adc #<GOFER_LABEL_PTR
 sta brief_ptr
 lda brief_ptr+1
 adc #>GOFER_LABEL_PTR
 sta brief_ptr+1
 lda #<gofer_hud_text
 sta brief_patch_ptr
 lda #>gofer_hud_text
 sta brief_patch_ptr+1
 lda #GOFER_LABEL_BANK
 ldx #GOFER_BANK
 ldy #17
 jsr fixed_far_copy
 jmp gofer_name_ready            ; row 5, then the score line (late_score.asm)

; RC-764 p26:680B selects the loadout, shield and Multiple in that order.
; Configuration operates on the two NES Life Force pilot graphics.
gofer_station=$61c0
gofer_pick=$61c1
gofer_picker:
 lda #0
 sta gofer_station
 sta gofer_pick
 sta gofer_pick+1
 sta gofer_pick+2
 jsr gofer_gate
 dw lat_poll_pad
 lda #3
 sta lat_film_mode
@paint:
 jsr blank_field
 ldx gofer_station
 lda gofer_choose_bank,x
 sta gofer_picture_src
 lda gofer_choose_lo,x
 sta gofer_picture_src+1
 lda gofer_choose_hi,x
 sta gofer_picture_src+2
 jsr gofer_paint_card
 ldx gofer_station
 lda gofer_pick,x
 asl a
 clc
 adc #11
 lsr a
 lsr a
 lsr a
 clc
 adc #$20
 sta $2006
 lda gofer_pick,x
 asl a
 clc
 adc #11
 asl a
 asl a
 asl a
 asl a
 asl a
 ora #5
 sta $2006
 lda #30
 sta $2007
 jsr gofer_sprite_regs
 lda #$3f
 sta $2006
 lda #16
 sta $2006
 ldx #0
@ink:
 lda sprite_palettes,x
 sta $2007
 inx
 cpx #16
 bcc @ink
 ldx #0
 lda #255
@hide:
 sta $200,x
 inx
 bne @hide
 stx oam_pos
 stx oam_full
 lda #120
 sta obj_x
 lda #64
 sta obj_y
 ldx player
 lda #0
 jsr gofer_gate
 dw lat_ship_pose
 lda #0
 sta $2003
 lda #2
 sta $4014
 jsr gofer_card_on
@wait:
 lda lat_frames
 cmp gofer_caption_clock
 beq @wait
 sta gofer_caption_clock
 jsr gofer_gate
 dw lat_poll_pad
 ldx gofer_station
 tay
 and #$90
 bne @continue
 tya
 and #$40
 bne @back
 tya
 and #15
 beq @wait
 and #10
 beq @next
 lda gofer_pick,x
 bne @minus
 lda gofer_picker_sizes,x
@minus:
 sec
 sbc #1
 jmp @save
@next:
 lda gofer_pick,x
 clc
 adc #1
 cmp gofer_picker_sizes,x
 bcc @save
 lda #0
@save:
 sta gofer_pick,x
 jmp @paint
@back:
 cpx #0
 beq @wait
 dec gofer_station
 jmp @paint
@continue:
 inc gofer_station
 cpx #2
 beq @finish
 jmp @paint
@finish:
 lda gofer_pick+2
 asl a
 asl a
 asl a
 ora gofer_pick
 sta gofer_traits
 lda gofer_pick+1
 asl a
 asl a
 ora gofer_traits
 sta gofer_traits
 lda lat_inventory+14
 ora #32
 sta lat_inventory+14
 lda #0
 sta lat_film_mode
 lda #35
 jmp gofer_commit
gofer_picker_sizes:
 db 4,2,3
