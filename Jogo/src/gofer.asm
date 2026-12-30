; RC-764 flight. $8000 contains the original Life Force ship poses, $A000
; supplies the PPU and pilot routines, $C000 contains this chapter or data.
gofer_on=$7370
lat_field_rows=$7371
gofer_irq_step=$7372
gofer_acc=$7373
gofer_iy=$7374
gofer_index=$7375
gofer_bank=$7376
gofer_next=$7378              ; four independent far cursors
gofer_list=$7384
gofer_data=$7385
gofer_type=$7389
gofer_iypos=$738a
gofer_iflags=$738b
gofer_at=$738c
gofer_form=$738d
gofer_gap=$738e
gofer_deadline=$738f
gofer_door=$7390
gofer_dx=$7391
gofer_dy=$7392
gofer_rush=$7393
gofer_loose=$7394
gofer_direction=$7395
gofer_sun_count=$7396
gofer_saved_input=$7397
gofer_shot_dir=$7398
gofer_restart_col=$7399          ; active right edge, 16 bits
gofer_reentry=$739b
gofer_entry_x=$739c
gofer_priming=$739d
gofer_group_of=$6390              ; one of four source formation records per actor
gofer_group_tag=$63a0
gofer_group_alive=$63a4
gofer_group_left=$63a8
gofer_group_serial=$63ac
gofer_current_group=$63ad
gofer_drop=$63b0
gofer_piece_type=$73a0
gofer_piece_x=$73b0
gofer_piece_y=$73c0
gofer_piece_flags=$73d0
gofer_piece_age=$73e0
gofer_kind_flags=$73f0
gofer_actor_class=$75a0
gofer_map_bits=lat_inventory+8
gofer_revisit=lat_inventory+9

gofer_mount:
 ldy #0
 lda #GOFER_FIRST_COLUMN
 bne gofer_byte_origin
gofer_vortex_restart:
 ldy #1
 lda #GOFER_VORTEX_COLUMN
gofer_byte_origin:
 ldx #0
gofer_pick_origin:
 sta gofer_restart_col
 stx gofer_restart_col+1
 sty gofer_reentry
 sei
 ldx #255
 txs
 lda #$82
 sta $e000
 ldx #0
 stx $2000
 stx $2001
 stx $f000
 stx ready
 stx paused
 stx lat_film_mode
 stx lat_count
 stx lat_tick
 stx lat_frames
 stx lat_anim
 stx lat_path
 stx lat_path+1
 stx lat_x
 stx lat_x+1
 stx lat_y
 stx lat_y+1
 stx lat_py
 stx lat_px
 stx lat_arena_reg
 stx lat_arena_cam
 stx lat_arena_pending
 stx two_players
 stx axis
 stx ending_mode
 stx gofer_form
 stx gofer_door
 stx gofer_rush
 stx gofer_gap
 stx gofer_direction
 stx gofer_shot_dir
 stx gofer_group_serial
 stx gofer_sun_count
 stx gofer_fought
 stx gofer_batch
 stx gofer_wave_clock
 stx gofer_loose
 stx lat_arena_mode
 ldx #15
 lda #0
@channels:
 sta gofer_clocks,x
 sta gofer_wave_slot,x
 sta gofer_group_tag,x
 dex
 bpl @channels
 lda #1
 sta gofer_on
 lda #22
 sta lat_field_rows
 lda #8
 jsr gofer_auxiliary
 lda #$40
 sta $4017
 lda #0
 ldx #15
@weapons:
 sta lat_shotlive,x
 sta gofer_piece_type,x
 dex
 bpl @weapons
 jsr gofer_install
 lda room
 sec
 sbc #34
 sta lat_stage
 tax
 dex
 txa
 sta gofer_index
 asl a
 clc
 adc gofer_index
 clc
 adc #<GOFER_DIR
 sta brief_ptr
 lda #>GOFER_DIR
 adc #0
 sta brief_ptr+1
 lda #<gofer_data
 sta brief_patch_ptr
 lda #>gofer_data
 sta brief_patch_ptr+1
 ldx #GOFER_BANK
 ldy #2
 lda #GOFER_DIR_BANK
 jsr fixed_far_copy
 lda gofer_data+1
 sta brief_ptr
 lda gofer_data+2
 sta brief_ptr+1
 lda #<lat_hdr
 sta brief_patch_ptr
 lda #>lat_hdr
 sta brief_patch_ptr+1
 ldy #104
 lda gofer_data
 jsr fixed_far_copy
 ldx #47
@decks:
 ldy gofer_deck_offsets,x
 lda lat_hdr,y
 sta gofer_field_deck,x
 dex
 bpl @decks
 jsr lat_block_index
 ldx #0
@streams:
 ldy gofer_stream_header,x
 lda lat_hdr,y
 sta gofer_next,x
 inx
 cpx #12
 bcc @streams
 jsr gofer_gate
 dw lat_init_objects
 jsr gofer_restore_gear
 lda room
 cmp #35
 bne @course
 lda lat_inventory+14
 bmi @outfit
 ora #128
 sta lat_inventory+14
 lda #35
 ldx #1
 jmp gofer_between
@outfit:
 and #32
 bne @course
 jmp gofer_picker
@course:
 lda #7
 jsr gofer_auxiliary
 jsr gofer_gate
 dw lat_read_path
 lda lat_stage
 cmp #4
 bne @art
 lda #240
 sta gofer_rush
@art:
 jsr gofer_restore_screen
 jmp gofer_frame

gofer_restore_screen:
 jsr gofer_art_load
 jsr gofer_sprite_regs
 jsr gofer_gate
 dw lat_prime
 jsr gofer_prepare_hud
 jsr gofer_hud_upload
 jsr gofer_quiet
 lda #255
 sta gs_song
 jsr gofer_render
 lda #0
 sta $2003
 lda #2
 sta $4014
 cli
 lda #$a0
 sta $2000
 rts

gofer_field_deck=$75d0
gofer_deck_offsets:
 db 0,1,2,3,81,82,83,84,69,70,71,72,85,86,87,88,55,56,57,58,89,90,91,92
 db 73,74,75,76,93,94,95,96,59,60,61,62,97,98,99,100,77,78,79,80,101,102,103,104
gofer_install:
 ldx #gofer_wr_end-$7400-1
@resident:
 lda gofer_wr_source,x
 sta $7400,x
 dex
 cpx #255
 bne @resident
 ldx #gofer_text_end-$7500-1
@text:
 lda gofer_text_source,x
 sta $7500,x
 dex
 cpx #255
 bne @text
 rts

gofer_stream_header:
 db 41,42,43,44,45,46,47,48,49,66,67,68

gofer_sprite_regs:
 lda sequel_obj_registers
 sta $c000
 lda sequel_obj_registers+1
 sta $c010
 lda sequel_obj_registers+2
 sta $d000
 ldx lat_stage
 lda gofer_obj_bank3-1,x
 sta $d010
 rts

gofer_art_load:
 ldx #74
 lda #0
@clear:
 sta lat_nposes,x
 dex
 bpl @clear
 ldx lat_stage
 lda gofer_art_bank-1,x
 sta gofer_bank
 sta lat_chip
 lda gofer_art_lo-1,x
 sta lat_ptr
 lda gofer_art_hi-1,x
 sta lat_ptr+1
 lda #<lat_shape_read
 sta gofer_wr_ext+1
 lda #>lat_shape_read
 sta gofer_wr_ext+2
 jmp gofer_wr_far

; Run an $8000/$A000 routine (or a previously selected data-bank procedure)
; and regain bank 35 even if the callee read other $C000 banks.
gofer_gate:
 sta gofer_acc
 sty gofer_iy
 pla
 sta lat_ptr
 pla
 sta lat_ptr+1
 ldy #1
 lda (lat_ptr),y
 sta gofer_wr_call+1
 iny
 lda (lat_ptr),y
 sta gofer_wr_call+2
 lda lat_ptr
 clc
 adc #2
 tay
 lda lat_ptr+1
 adc #0
 pha
 tya
 pha
 ldy gofer_iy
 lda gofer_acc
 jmp gofer_wr_call

gofer_quiet:
 lda #END_CODE_BANK
 sta gofer_bank
 lda #<forge_quiet
 sta gofer_wr_ext+1
 lda #>forge_quiet
 sta gofer_wr_ext+2
 jsr gofer_wr_far
 lda #0
 sta fm_active
 rts

gofer_frame:
 lda ready
 bne gofer_frame
 lda lat_frames
 cmp lat_tick
 beq gofer_frame
 sta lat_tick
 jsr gofer_gate
 dw lat_controls
 jsr gofer_audio
 lda paused
 bne @draw
 lda #0
 sta lat_motion
 inc lat_anim
 jsr gofer_camera
 ldx #0
 stx lat_pilot
 jsr gofer_gate
 dw lat_move_pilot
 jsr gofer_purchase
 jsr gofer_door_touch
 jsr gofer_flight_combat
 lda #10
 jsr gofer_auxiliary
@draw:
 jsr gofer_render
 jsr gofer_gate
 dw lat_present                  ; publication, then the score of the frame
 lda #1
 sta ready
 jmp gofer_frame

gofer_audio:
 jsr gofer_conductor
 lda #FX_BANK
 sta gofer_bank
 lda #<fx_preview
 sta gofer_wr_ext+1
 lda #>fx_preview
 sta gofer_wr_ext+2
 jmp gofer_wr_far

gofer_camera:
 lda lat_action
 bne @dispatch
 lda lat_boss_id
 beq @finished
 rts
@finished:
 jmp gofer_next_room
@dispatch:
 cmp #1
 beq @scroll
 cmp #8
 bne @encounter
 jsr gofer_launch_boss
 jmp @advance_path
@encounter:
 jsr gofer_encounter
 bcc @done
@advance_path:
 jsr gofer_gate
 dw lat_read_path
 rts
@scroll:
 lda lat_target+1
 cmp lat_scroll+1
 bne @clock
 lda lat_target
 cmp lat_scroll
 beq @advance_path
@clock:
 lda lat_anim
 and #7
 bne @done
 inc lat_scroll
 bne @move
 inc lat_scroll+1
@move:
 jsr gofer_slide_door
 jsr gofer_events
 lda #1
 jsr gofer_gate
 dw lat_move_view
@done:
 rts

; Each stream retains its next entry. Entries sharing a column are all
; dispatched. P19:A000 has flagged high bytes, P19:A696 packs the Y coordinate.
gofer_events:
 ldx #0
@list:
 stx gofer_list
 lda gofer_list_offsets,x
 tax
 lda gofer_next+1,x
 sta brief_ptr
 lda gofer_next+2,x
 sta brief_ptr+1
 lda #<gofer_data
 sta brief_patch_ptr
 lda #>gofer_data
 sta brief_patch_ptr+1
 lda gofer_next,x
 ldx #GOFER_BANK
 ldy #3
 jsr fixed_far_copy
 ldx gofer_list
 lda gofer_data+1
 cmp #255
 bne @column
 lda gofer_data
 cmp #255
 beq @next
@column:
 lda gofer_data+1
 and gofer_high_mask,x
 cmp lat_scroll+1
 bcc @consume
 bne @next
 lda gofer_data
 cmp lat_scroll
 bcc @consume
 bne @next
 jsr gofer_dispatch
@consume:
 ldx gofer_list
 lda gofer_strides,x
 ldy gofer_list_offsets,x
 clc
 adc gofer_next+1,y
 sta gofer_next+1,y
 bcc @list
 lda gofer_next+2,y
 clc
 adc #1
 sta gofer_next+2,y
 jmp @list
@next:
 inx
 cpx #4
 bcc @list
 bit gofer_priming
 bmi @primed
 jmp gofer_sector
@primed:
 rts
gofer_strides:
 db 3,4,4,3
gofer_high_mask:
 db 255,3,255,7
gofer_list_offsets:
 db 0,3,6,9

gofer_dispatch:
 cpx #2
 beq @door
 bcs @piece
 lda gofer_entry_x
 sta gofer_at
 cpx #0
 bne @mobile
 lda gofer_data+2
 sta gofer_iflags
 and #31
 asl a
 asl a
 asl a
 sta gofer_iypos
 ldy lat_stage
 lda gofer_gun-1,y
 ldy #1
 jmp gofer_spawn
@mobile:
 lda gofer_data+1
 and #$c0
 sta gofer_iflags
 lda gofer_data+3
 sta gofer_iypos
 lda gofer_data+2
 ldy #2
 jmp gofer_spawn
@door:
 lda gofer_data+2
 and #15
 cmp lat_relic_seed
 bne @done
 lda gofer_door
 bne @done
 lda gofer_data+2
 lsr a
 lsr a
 lsr a
 lsr a
 tax
 lda gofer_mask,x
 ldy gofer_mask_byte,x
 and lat_taken,y
 bne @done
 stx gofer_door
 lda gofer_entry_x
 sta gofer_dx
 lda gofer_data+3
 sta gofer_dy
@done:
 rts
@piece:
 ldx #0
@free:
 lda gofer_piece_type,x
 beq @put
 inx
 cpx #8
 bcc @free
 rts
@put:
 lda gofer_data+2
 and #63
 sta gofer_piece_type,x
 lda gofer_data+2
 and #$c0
 sta gofer_piece_flags,x
 lda gofer_data+1
 and #248
 sta gofer_piece_y,x
 lda gofer_entry_x
 sta gofer_piece_x,x
 lda #0
 sta gofer_piece_age,x
 rts

gofer_mask:
 db 1,2,4,8,16,32,64,128,1,2,4,8,16
gofer_mask_byte:
 db 0,0,0,0,0,0,0,0,1,1,1,1,1

gofer_door_touch:
 lda gofer_door
 bne @near
 rts
@near:
 lda lat_shipy
 sec
 sbc gofer_dy
 clc
 adc #10
 cmp #9
 bcs @done
 lda lat_shipx
 sec
 sbc gofer_dx
 clc
 adc #9
 cmp #13
 bcs @done
 ldx gofer_door
 lda gofer_mask,x
 ldy gofer_mask_byte,x
 ora lat_taken,y
 sta lat_taken,y
 cpx #8
 bcc @upgrade
 cpx #11
 bcs @secret_board
 lda gofer_map_bits
 bne @mark
 txa
 clc
 adc #3
 tax
@mark:
 ldy gofer_door
 lda gofer_map_bits
 ora gofer_mask,y
 sta gofer_map_bits
 txa
 sec
 sbc #2
 tax
 bne @board
@secret_board:
 inx
@board:
 lda #0
 sta gofer_door
 lda #254
 jmp gofer_between
@upgrade:
 ldy #0
 lda gofer_secret
 cmp #7
 bcs @workshop
 inc gofer_secret
 ldy gofer_secret
@workshop:
 sty gofer_index
 lda gofer_traits
 and #3
 asl a
 asl a
 asl a
 ora gofer_index
 clc
 adc #14
 tax
 jmp @board
@done:
 rts

gofer_slide_door:
 lda gofer_door
 beq @done
 lda gofer_dx
 sec
 sbc #8
 bcs @update
 lda #0
 sta gofer_door
@update:
 sta gofer_dx
@done:
 rts

gofer_next_room:
 lda lat_stage
 cmp #11
 bne @computer
 jmp gofer_ending
@computer:
 cmp #3
 bne @fourth
 lda #38
 ldx #2
 jmp gofer_between
@fourth:
 cmp #4
 bne @maps
 lda #39
 ldx #3
 jmp gofer_between
@maps:
 cmp #9
 beq @check_maps
 lda gofer_revisit
 beq @next
 lda lat_stage
 cmp #10
 bcs @next
@check_maps:
 lda gofer_map_bits
 and #7
 cmp #7
 beq @enough
 lda #1
 sta gofer_revisit
 ldx #0
@missing:
 lda gofer_map_bits
 and gofer_mask,x
 beq @divert
 inx
 bne @missing
@divert:
 lda gofer_planets,x
 ldx #5
 jmp gofer_between
@enough:
 lda #0
 sta gofer_revisit
 lda #44
 ldx #4
 jmp gofer_between
@next:
 lda room
 clc
 adc #1
 jmp gofer_commit
gofer_planets:
 db 39,41,42

; All routines below the base directive are copied to WRAM before NMI.
gofer_wr_source:
 base $7400
gofer_wr_far:
 ldx gofer_bank
 stx $9000
gofer_wr_ext:
 jsr $ffff
 jmp gofer_wr_restore
gofer_wr_call:
 jsr $ffff
gofer_wr_restore:
 php
 pha
 lda #GOFER_BANK
 sta $9000
 pla
 plp
 rts
gofer_wr_score_byte:
 lda gs_bank,x
 sta $9000
 lda gs_pc_lo,x
 sta lat_ptr
 lda gs_pc_hi,x
 sta lat_ptr+1
 ldy #0
 lda (lat_ptr),y
 inc gs_pc_lo,x
 bne @done
 inc gs_pc_hi,x
@done:
 jmp gofer_wr_restore

gofer_wr_presets:
 lda #END_CODE_BANK
 sta $9000
 ldx #4
@voice:
 txa
 ora #$30
 sta fm_dest
 lda fm_presets,x
 jsr fm_write
 dex
 bpl @voice
 jmp gofer_wr_restore

gofer_wr_note:
 pha
 lda #END_CODE_BANK
 sta $9000
 pla
 cpx #3
 bcc @apu
 jsr fm_set_pitch
 jmp gofer_wr_restore
@apu:
 jsr chapter_note
 jmp gofer_wr_restore

gofer_wr_vblank:
 ; The counter starts first, at a fixed time. A HUD upload used to delay
 ; the start, and every band with it.
 lda #0
 sta $f000
 sta gofer_irq_step
 lda #221                      ; two lines ahead of each band
 sta $e010
 lda #3
 sta $f000
 lda #240
 sta $e010
 lda #>gofer_field_deck        ; the band loads read the arena's deck
 ldx lat_arena_reg
 beq @deck
 lda #>gofer_guard_deck
@deck:
 sta gofer_wr_deck0+2
 sta gofer_wr_deck1+2
 sta gofer_wr_deck2+2
 sta gofer_wr_deck3+2
 jsr gofer_hud_upload
 lda #$80                      ; vertical: field at $2000, floor at $2400
 ldx lat_boss_id
 cpx #16
 bne @mirror
 ldx lat_arena_reg             ; the final boss edits the visible arena nametable
 beq @mirror
 lda #$83
@mirror:
 rts
gofer_wr_raster:
 sta $f010
 ldx gofer_irq_step
 cpx #10
 bcs gofer_wr_hud
 ; The band interrupt comes two lines early. After this wait the four
 ; CHR writes span 16 cycles inside the horizontal blank before the band.
 ; Writing them on the band's first line drew it with the previous
 ; band's pages: the dotted lines across the field.
 tya
 pha
 ldy #8                        ; 43 cycles with the NOP
@wait:
 dey
 bne @wait
 nop
 txa
 asl a
 asl a
 tax
gofer_wr_deck0:
 lda gofer_field_deck+4,x      ; high bytes set by gofer_wr_vblank
gofer_wr_deck1:
 ldy gofer_field_deck+5,x
 sta $a000
 sty $a010
gofer_wr_deck2:
 lda gofer_field_deck+6,x
gofer_wr_deck3:
 ldy gofer_field_deck+7,x
 sta $b000
 sty $b010
 ; Band 10 is followed by the end of the window 16 lines later, two lines
 ; before line 176, with the same reload: lat_irq takes it from there.
 pla
 tay
 inc gofer_irq_step
 clc
 rts
gofer_wr_hud:
 rts                             ; CPX sets carry before reaching the footer
gofer_wr_text_nmi:
 lda #0
 sta $f000
 sta $2005
 sta $2005
 lda #$0a
 ldx lat_film_mode
 cpx #3
 bne @text
 lda #$1e
@text:
 sta $2001
 rts
gofer_wr_end:
 base gofer_wr_source+(gofer_wr_end-$7400)

gofer_guard_deck=$61d0
gofer_line_kind=$7589
gofer_line_target=$758a
gofer_fought=$758b
gofer_batch=$758c
gofer_batch_wait=$758d
gofer_batch_n=$758e
gofer_sector_num=$758f
gofer_wave_id=$7590
gofer_wave_y=$7591
gofer_wave_clock=$7592
gofer_zone_low=$7593
gofer_gate_flags=$7594
gofer_boss_seen=$7595

gofer_sector:
 lda lat_stage
 cmp #4
 beq @done
 lda lat_scroll+1
 cmp #4
 bcs @disable
 asl a
 asl a
 asl a
 sta gofer_sector_num
 lda lat_scroll
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 ora gofer_sector_num
 sta gofer_sector_num
 ldx #38
 jsr gofer_sector_byte
 sta gofer_zone_low
 lsr a
 lsr a
 lsr a
 lsr a
 sta gofer_loose
 lda lat_stage
 cmp #3
 bcc @done
 cmp #10
 bcs @done
 lda lat_scroll
 and #7
 ora gofer_form
 bne @done
 ldx #63
 jsr gofer_sector_byte
 cmp #$13
 bcc @done
 cmp #$17
 bcs @done
 sta gofer_wave_id
 jsr gofer_begin_group
 bcs @done
 lda gofer_wave_id
 sec
 sbc #$13
 asl a
 sta gofer_index
 inc gofer_direction
 lda gofer_direction
 and #1
 ora gofer_index
 tax
 lda gofer_y_entry,x
 sta gofer_wave_y
 lda #GOFER_GROUP_SIZE
 sta gofer_form
 lda #1
 sta gofer_gap
@done:
 rts
@disable:
 lda #0
 sta gofer_loose
 sta gofer_form
 rts
gofer_y_entry:
 db 16,144,48,112,16,144,0,160
gofer_sector_byte:
 lda lat_hdr+1,x
 clc
 adc gofer_sector_num
 sta brief_ptr
 lda lat_hdr+2,x
 adc #0
 sta brief_ptr+1
 lda #<gofer_data
 sta brief_patch_ptr
 lda #>gofer_data
 sta brief_patch_ptr+1
 lda lat_hdr,x
 ldx #GOFER_BANK
 ldy #0
 jsr fixed_far_copy
 lda gofer_data
 rts

gofer_spawn:
 sta gofer_type
 sty gofer_index
 cmp #75
 bcs @full
 ldx #0
@slot:
 lda lat_kind,x
 beq @create
 inx
 cpx #12
 bcc @slot
@full:
 sec
 rts
@create:
 ldy gofer_type
 lda gofer_actor_hp,y
 sta lat_hp,x
 tya
 sta lat_kind,x
 lda gofer_index
 sta gofer_actor_class,x
 lda gofer_at
 sta lat_ax,x
 lda gofer_iypos
 sta lat_ay,x
 sta lat_anchor,x
 lda gofer_iflags
 sta gofer_kind_flags,x
 jsr gofer_set_prize
 ldy gofer_type
 lda #0
 sta lat_age,x
 sta lat_phase,x
 sta lat_face,x
 cpy #2
 bne @ready
 lda gofer_shot_dir
 clc
 adc #3
 and #15
 sta gofer_shot_dir
 cmp #5
 bcc @two
 cmp #10
 bcs @ready
 inc lat_face,x
 bne @ready
@two:
 inc lat_face,x
 inc lat_face,x
@ready:
 clc
 rts

gofer_waves:
 lda gofer_deadline
 beq @working
 dec gofer_deadline
 rts
@working:
 lda lat_boss_id
 beq @field
 lda lat_stage
 cmp #9
 bne @done
@field:
 lda gofer_form
 beq @loose
 lda gofer_form
 cmp #GOFER_GROUP_SIZE
 bne @form
 ldx #11
 ldy #0
@count:
 lda lat_kind,x
 beq @unused
 iny
@unused:
 dex
 bpl @count
 cpy #7
 bcs @done
@form:
 dec gofer_gap
 bne @done
 lda gofer_wave_y
 sta gofer_iypos
 lda #248
 sta gofer_at
 lda #0
 sta gofer_iflags
 lda gofer_wave_id
 ldy #3
 jsr gofer_spawn
 bcs @retry
 ldy gofer_wave_id
 lda gofer_formation_time-$13,y
 sta gofer_gap
 dec gofer_form
 rts
@retry:
 inc gofer_gap
@done:
 rts
@loose:
 lda gofer_loose
 beq @done
 cmp #7
 bne @other
 lda gofer_batch
 bne @three
 lda #8
 sta gofer_batch
 lda #16
 sta gofer_batch_wait
 rts
@three:
 dec gofer_batch_wait
 bne @done
 lda #48
 sec
 sbc lat_rank
 sta gofer_batch_wait
 dec gofer_batch
 ldx gofer_batch
 lda gofer_wing_y,x
 sta gofer_iypos
 lda #247
 sta gofer_at
 lda #3
 sta gofer_batch_n
@wing:
 inc gofer_wave_clock
 lda gofer_wave_clock
 and #7
 tax
 lda gofer_wing_drop,x
 sta gofer_iflags
 lda #6
 ldy #2
 jsr gofer_spawn
 lda gofer_iypos
 clc
 adc #24
 sta gofer_iypos
 dec gofer_batch_n
 bne @wing
 rts
@other:
 jmp gofer_loose_step

gofer_encounter:
 lda gofer_rush
 beq @start
 dec gofer_rush
 bne @wait
 lda gofer_fought
 bne @start
 lda #20
 sta gofer_rush
 lda #255
 sta gofer_fought
@wait:
 clc
 rts
@start:
 lda lat_boss_id
 bne @wait
 lda gofer_fought
 cmp #1
 bne @launch
 lda #0
 sta gofer_fought
 sec
 rts
@launch:
 jsr gofer_launch_boss
 clc
 rts

gofer_launch_boss:
 ldx lat_target
 stx lat_boss_id
 lda #1
 sta gofer_fought
 lda gofer_guard_lo,x
 sta brief_ptr
 lda gofer_guard_hi,x
 sta brief_ptr+1
 lda #<lat_arena_head
 sta brief_patch_ptr
 lda #>lat_arena_head
 sta brief_patch_ptr+1
 ldy gofer_guard_size,x
 lda gofer_guard_bank,x
 ldx #GOFER_BANK
 jsr fixed_far_copy
 lda #5
 jsr gofer_auxiliary
 lda lat_arena_head+21
 sta lat_arena_parts
 lda #34
 sta lat_scratch
 jsr gofer_gate
 dw lat_prepare_arena
 rts

; The boss artwork is streamed into the second CIRAM page. Its top eight
; rows still contain the HUD and all visible rows commit before the swap.
gofer_flight_combat:
 jsr gofer_track_options
 jsr gofer_fire_weapons
 jsr gofer_waves
 jsr gofer_objects
 jsr gofer_shots
 jsr gofer_gate
 dw lat_bolts
 lda lat_boss_id
 beq @done
 cmp #16
 bne @shared
 lda #3
 jsr gofer_auxiliary
 bcc @shared
 jsr gofer_gate
 dw lat_arena_touch
 rts
@shared:
 jsr gofer_gate
 dw lat_arena_stream
@done:
 rts

gofer_objects:
 ldx #11
@next:
 stx lat_actor
 lda lat_kind,x
 bne @live
 jmp @continue
@live:
 bmi @effect
 inc lat_age,x
 lda gofer_actor_class,x
 cmp #1
 bne @fly
 lda lat_motion
 beq @fire
 lda lat_ax,x
 sec
 sbc #8
 bcc @clear
 sta lat_ax,x
@fire:
 lda lat_age,x
 and #63
 bne @touch
 jsr gofer_gate
 dw lat_enemy_fire
 jmp @touch
@fly:
 jsr gofer_enemy_move
 ldx lat_actor
 lda lat_kind,x
 beq @continue
@touch:
 lda lat_shipx
 sec
 sbc lat_ax,x
 ldy lat_kind,x
 cmp gofer_actor_width,y
 bcs @continue
 lda lat_shipy
 sec
 sbc lat_ay,x
 cmp gofer_actor_height,y
 bcs @continue
 lda #0
 sta lat_pilot
 jsr gofer_gate
 dw lat_hit_pilot
 jmp @continue
@effect:
 inc lat_age,x
 cmp #$80
 beq @explosion
 jsr gofer_capsule_tick
 jmp @continue
@explosion:
 lda lat_age,x
 cmp #GOFER_EXPLOSION_TICKS
 bcc @continue
 lda gofer_drop,x
 beq @clear
 clc
 adc #$80
 sta lat_kind,x
 lda lat_ax,x
 and #248
 sta lat_ax,x
 lda lat_ay,x
 and #248
 sta lat_ay,x
 jmp @continue
@clear:
 jsr gofer_leave_group
 lda #0
 sta lat_kind,x
@continue:
 ldx lat_actor
 dex
 bmi @pieces
 jmp @next
@pieces:
 jmp gofer_pieces

gofer_shots:
 ldx #15
@next:
 stx lat_cursor
 lda lat_shotlive,x
 bne @move_round
 jmp @more
@move_round:
 jsr gofer_projectile_move
 bcc @position
 jmp @remove
@position:
 lda lat_shotx,x
 sta obj_x
 lda lat_shoty,x
 sta obj_y
 jsr gofer_gate
 dw lat_wall
 lda lat_solid
 beq @battle
 ldx lat_cursor
 lda lat_shotlive,x
 cmp #15                        ; existing area fire can overlap its impact wall
 beq @battle
 cmp #$12
 beq @impact
 cmp #$16
 beq @impact
 jmp @remove
@battle:
 lda lat_boss_id
 beq @enemies
 lda #1
 jsr gofer_auxiliary
 bcc @enemies
 jsr gofer_gate
 dw lat_part_hit
 bcc @enemies
@impact:
 lda #14
 jsr gofer_auxiliary
 jmp @more
@enemies:
 ldx #11
@probe:
 lda lat_kind,x
 beq @skip
 bmi @skip
 tay
 lda obj_x
 sec
 sbc lat_ax,x
 bcc @right_side
 cmp gofer_actor_width,y
 bcc @vertical
 bcs @skip
@right_side:
 eor #255
 clc
 adc #1
 cmp gofer_width
 bcs @skip
@vertical:
 lda obj_y
 sec
 sbc lat_ay,x
 bcc @below
 cmp gofer_actor_height,y
 bcc @hit
 beq @hit
 bcs @skip
@below:
 eor #255
 clc
 adc #1
 cmp gofer_height
 bcs @skip
@hit:
 lda lat_hp,x
 cmp #255
 beq @skip
 stx lat_actor
 ldy lat_cursor
 lda lat_shotlive,y
 cmp #$11
 beq @defeat
 cmp #$15
 beq @defeat
 dec lat_hp,x
 bne @spent
@defeat:
 jsr gofer_defeat
@spent:
 lda #14
 jsr gofer_auxiliary
 bcc @more
 ldx lat_actor                   ; a piercing beam can also hit overlapping enemies
@skip:
 dex
 bpl @probe
 jmp @more
@remove:
 ldx lat_cursor
 lda #0
 sta lat_shotlive,x
@more:
 ldx lat_cursor
 dex
 bmi @done
 jmp @next
@done:
 rts

gofer_render:
 lda #0
 sta oam_pos
 sta oam_full
 jsr gofer_gate
 dw lat_draw_pilots
 jsr gofer_draw_weapons
 ldx #11
@objects:
 stx lat_actor
 lda lat_kind,x
 bne @visible
 jmp @next
@visible:
 lda lat_ax,x
 sta obj_x
 lda lat_ay,x
 sta obj_y
 lda lat_kind,x
 bmi @effect
 lda gofer_actor_class,x
 cmp #1
 bne @mobile
 lda lat_shipy
 sec
 sbc lat_ay,x
 bcs @abs
 eor #255
 clc
 adc #1
@abs:
 ldy #0
 cmp #12
 bcc @aim
 iny
 cmp #32
 bcc @aim
 iny
 cmp #56
 bcc @aim
 iny
 cmp #80
 bcc @aim
 iny
@aim:
 tya
 ldy gofer_kind_flags,x
 pha
 tya
 and #$20
 beq @lower
 pla
 clc
 adc #5
 bne @gun
@lower:
 pla
@gun:
 clc
 adc #SECOND_TURRET
 jmp @pose
@mobile:
 ldy lat_kind,x
 lda lat_nposes,y
 beq @donor
 jsr gofer_sat_frame
 ldx lat_actor
 ldy lat_kind,x
 sty gofer_index
 ldx gofer_index
 jsr gofer_gate
 dw lat_art_pose
 jmp @next
@donor:
 lda lat_age,x
 lsr a
 lsr a
 and #3
 cmp #3
 bcc @wing
 lda #1
@wing:
 clc
 adc #FLIGHT_ENEMY
 jmp @pose
@effect:
 cmp #$80
 beq @burst
 jsr gofer_capsule_draw
 jmp @next
@burst:
 lda lat_age,x
 lsr a
 lsr a
 clc
 adc #12
@pose:
 jsr gofer_gate
 dw lat_pose
@next:
 ldx lat_actor
 dex
 bmi @bolts_start
 jmp @objects
@bolts_start:
 ldx #7
@bolts:
 stx lat_actor
 lda lat_bullet_live,x
 beq @skip
 lda lat_bulletx,x
 sta obj_x
 lda lat_bullety,x
 sta obj_y
 lda #SECOND_TURRET+10
 jsr gofer_gate
 dw lat_pose
@skip:
 ldx lat_actor
 dex
 bpl @bolts
 jsr gofer_gate
 dw lat_boss_effect
 ldx oam_pos
 lda oam_full
 bne @full
 lda #255
@hide:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @hide
@full:
 rts

gofer_sat_frame:
 cpy #6
 bne @aim
 lda lat_age,x
 lsr a
@cycle:
 cmp #6
 bcc @wing_color
 sbc #6
 bcs @cycle
@wing_color:
 ldy gofer_kind_flags,x
 beq @wing_done
 clc
 adc #6
@wing_done:
 rts
@aim:
 cpy #43
 bne @vertical
 lda lat_shipy
 sec
 sbc #8
 bcs @lower
 lda #0
@lower:
 cmp lat_ay,x
 bcs @zero
 clc
 adc #16
 cmp lat_ay,x
 bcs @one
 lda #2
 rts
@vertical:
 cpy #48
 bne @side
 lda lat_anchor,x
 cmp #80
 lda #0
 bcs @high
 lda #2
@high:
 sta gofer_index
 lda lat_anim
 lsr a
 lsr a
 lsr a
 and #1
 ora gofer_index
 rts
@side:
 cpy #10
 bne @shot
 lda lat_anchor,x
 cmp #80
 bcc @zero
@one:
 lda #1
 rts
@shot:
 cpy #2
 bne @zero
 ldy lat_phase,x
 lda gofer_stone_color,y
 clc
 adc lat_face,x
 rts

@zero:
 lda #0
 rts
gofer_stone_color:
 db 0,3,6

 include "gofer_prizes.asm"
 include "gofer_equipment.asm"
 include "gofer_arms.asm"

gofer_clocks=$75b0
gofer_wave_slot=$75c0

gofer_loose_step:
 cmp #13
 bcs @done
 tax
 lda gofer_loose_actor,x
 beq @done
 sta gofer_type
 lda gofer_clocks,x
 beq @schedule
 dec gofer_clocks,x
 rts
@schedule:
 lda gofer_loose_delay,x
 sec
 sbc #1
 sta gofer_clocks,x
 inc gofer_wave_slot,x
 lda gofer_wave_slot,x
 and #7
 tay
 lda gofer_opening_y,y
 sta gofer_iypos
 lda #247
 sta gofer_at
 lda #0
 sta gofer_iflags
 cpx #1
 beq @sweep
 cpx #12
 beq @sweep
 cpx #2
 bne @release
 lda lat_anim
 and #$10
 beq @release
 lda #0
 sta gofer_iypos
 lda lat_frames
 ora #64
 sta gofer_at
 bne @release
@sweep:
 lda gofer_sweep_y,y
 sta gofer_iypos
 lda #0
 sta gofer_at
@release:
 lda gofer_type
 ldy #2
 jsr gofer_spawn
@done:
 rts

gofer_enemy_move:
 ldy lat_kind,x
 cpy #6
 bne @ordinary
 lda #GOFER_WING_EARLY
 ldy lat_scroll+1
 bne @fast
 ldy lat_scroll
 cpy #GOFER_WING_CHANGE
 bcc @wing
@fast:
 lda #GOFER_WING_LATE
@wing:
 sta gofer_index
 lda lat_ax,x
 sec
 sbc gofer_index
 bcc @out
 sta lat_ax,x
 lda lat_age,x
 and #31
 tay
 lda gofer_wing_curve,y
 clc
 adc lat_anchor,x
 sta lat_ay,x
 rts
@ordinary:
 cpy #2
 bne @direction
 inc lat_phase,x
 lda lat_phase,x
 cmp #3
 bcc @direction
 lda #0
 sta lat_phase,x
@direction:
 lda lat_ax,x
 cpy #$0a
 bne @left
 clc
 adc #2
 bcs @out
 sta lat_ax,x
 jmp @height
@left:
 sec
 sbc #2
 bcc @out
 sta lat_ax,x
@height:
 cpy #2
 beq @straight
 cpy #$13
 bcc @aim
 cpy #$17
 bcs @aim
 lda lat_age,x
 and #31
 tay
 lda gofer_osc,y
 clc
 adc lat_anchor,x
 sta lat_ay,x
 rts
@rise:
 dec lat_ay,x
 rts
@aim:
 lda lat_age,x
 and #7
 bne @straight
 lda lat_ay,x
 cmp lat_shipy
 beq @straight
 bcs @rise
 inc lat_ay,x
@straight:
 rts
@out:
 jsr gofer_leave_group
 lda #0
 sta lat_kind,x
 rts
gofer_osc:
 db 0,2,3,5,6,7,7,8,8,8,7,7,6,5,3,2
 db 0,254,253,251,250,249,249,248,248,248,249,249,250,251,253,254

gofer_pieces:
 ldx #7
@next:
 lda gofer_piece_type,x
 beq @skip
 inc gofer_piece_age,x
 cmp #12
 bne @move
 lda lat_stage
 cmp #3
 bne @move
 lda lat_scroll+1
 cmp #>GOFER_VORTEX_BEGIN
 bcc @move
 bne @eligible
 lda lat_scroll
 cmp #<GOFER_VORTEX_BEGIN
 bcc @move
@eligible:
 lda gofer_piece_flags,x
 bne @move
 lda gofer_piece_x,x
 cmp #224
 bcs @move
 lda lat_shipy
 clc
 adc #4
 sta gofer_index
 lda gofer_piece_y,x
 ldy #6
 jsr gofer_vortex_inside
 bcs @move
 lda lat_shipx
 clc
 adc #2
 sta gofer_index
 lda gofer_piece_x,x
 ldy #8
 jsr gofer_vortex_inside
 bcs @move
 jmp gofer_vortex_restart
@move:
 lda lat_motion
 beq @skip
 lda gofer_piece_x,x
 sec
 sbc #8
 sta gofer_piece_x,x
 bcs @skip
 lda #0
 sta gofer_piece_type,x
@skip:
 dex
 bpl @next
 rts

; A = top/left of the 56px tile, Y = positive-side tolerance.
gofer_vortex_inside:
 clc
 adc #28
 sec
 sbc gofer_index
 bcs @positive
 eor #255
 clc
 adc #1
 cmp #8
 rts
@positive:
 sty gofer_index
 cmp gofer_index
 rts

gofer_narrator=$7618
gofer_caption_ptr=$7619
gofer_caption_ticks=$761c
gofer_caption_bytes=$762a
gofer_caption_clock=$7624
gofer_cut_id=$761e
gofer_destination=$761f
gofer_end_extra=$7625
gofer_picture_src=$7626

gofer_preview:
 sei
 ldx #255
 txs
 cmp #2
 bcs @other
 sta gofer_end_extra
 lda #0
 beq @select
@other:
 sec
 sbc #1
@select:
 sta gofer_cut_id
 jsr gofer_install
 lda #1
 sta gofer_on
 jmp gofer_final_film
gofer_between:
 sta gofer_destination
 stx gofer_cut_id
 jmp gofer_final_film
gofer_ending:
 lda #0
 sta gofer_cut_id
 lda #255
 sta gofer_destination
 lda lat_taken+1
 and #8
 sta gofer_end_extra
gofer_final_film:
 jsr blank_field
 lda #11
 jsr gofer_auxiliary
 jsr gofer_quiet
 lda #255
 sta gs_song
 sta lat_film_id
 sta lat_film_reveal
 ldx #0
@hide:
 sta $200,x
 inx
 bne @hide
 lda #0
 sta $2003
 lda #2
 sta $4014
 sta lat_film_mode
 ldx #0
 lda cin_japanese
 bne @language
 inx
@language:
 lda gofer_cut_id
 cmp #14
 bcc @story
 lda #0
 jsr gofer_auxiliary
 jsr gofer_paint_card
 lda #2
 jsr gofer_auxiliary
 lda #3
 sta lat_film_mode
 jsr gofer_card_on
 jmp @wait
@story:
 cmp #0
 beq @final
 sec
 sbc #1
 asl a
 sta gofer_index
 txa
 ora gofer_index
 tax
 lda gofer_cut_bank,x
 sta gofer_narrator
 lda gofer_cut_lo,x
 sta gofer_caption_ptr
 lda gofer_cut_hi,x
 jmp @high
@final:
 lda gofer_end_bank,x
 sta gofer_narrator
 lda gofer_end_lo,x
 sta gofer_caption_ptr
 lda gofer_end_hi,x
@high:
 sta gofer_caption_ptr+1
@cue:
 lda gofer_caption_ptr
 sta brief_ptr
 lda gofer_caption_ptr+1
 sta brief_ptr+1
 lda #<gofer_caption_bytes
 sta brief_patch_ptr
 lda #>gofer_caption_bytes
 sta brief_patch_ptr+1
 lda gofer_narrator
 ldx #GOFER_BANK
 ldy #4
 jsr fixed_far_copy
 lda gofer_caption_bytes
 cmp #255
 bne @advance
 jmp @exit
@advance:
 clc
 lda gofer_caption_ptr
 adc #5
 sta gofer_caption_ptr
 bcc @filter
 inc gofer_caption_ptr+1
@filter:
 lda gofer_caption_bytes+1
 and #3
 beq @screen
 ldx gofer_end_extra
 beq @normal_route
 cmp #2
 beq @cue
 bne @screen
@normal_route:
 cmp #1
 beq @cue
@screen:
 lda gofer_caption_bytes+2
 sta gofer_caption_ticks
 lda gofer_caption_bytes+3
 sta gofer_caption_ticks+1
 lda gofer_caption_bytes+1
 bpl @text
 lda #1
 sta lat_film_mode
 lda #12
 jsr gofer_auxiliary
 lda gofer_caption_bytes
 ldx #8
 jsr gofer_gate
 dw lat_film_show
 lda lat_frames
 sta gofer_caption_clock
 jmp @wait
@text:
 lda #2
 sta lat_film_mode
 lda #255
 sta lat_film_id
 lda gofer_caption_bytes
 jsr gofer_caption
@wait:
 lda lat_frames
 cmp gofer_caption_clock
 beq @wait
 sta gofer_caption_clock
 lda gofer_fly_active
 beq @music_tick
 lda #13
 jsr gofer_auxiliary
@music_tick:
 lda music_off
 bne @pad
 lda gofer_caption_bytes+4
 jsr gofer_score_tick
@pad:
 jsr gofer_gate
 dw lat_poll_pad
 ldx cin_preview
 bne @theater_keys
 and #$10
 beq @time
 lda gofer_cut_id
 bne @exit
 jmp @time
@theater_keys:
 and #$50
 beq @time
 and #$40
 beq @exit
 jmp latis_finish_preview
@time:
 lda gofer_caption_ticks
 bne @low
 dec gofer_caption_ticks+1
@low:
 dec gofer_caption_ticks
 lda gofer_caption_ticks
 ora gofer_caption_ticks+1
 bne @wait
 lda gofer_cut_id
 cmp #14
 bcs @exit
 jmp @cue
@exit:
 jsr blank_field
 lda #0
 sta lat_film_mode
 lda cin_preview
 beq @campaign
 lda #0
 sta gofer_on
 jmp latis_next_preview
@campaign:
 lda gofer_destination
 cmp #254
 bne @route
 lda #0
 sta lat_count
 sta lat_arena_pending
 jmp gofer_restore_screen
@route:
 cmp #255
 beq @final_save
 jmp gofer_commit
@final_save:
 lda lat_inventory+14
 ora #1
 sta lat_inventory+14
 lda #255
 jmp gofer_commit

gofer_caption:
 sta gofer_index
 jsr blank_field
 lda #0
 sta brief_ptr+1
 lda gofer_index
 asl a
 rol brief_ptr+1
 clc
 adc gofer_index
 bcc @ptr
 inc brief_ptr+1
@ptr:
 clc
 adc #<GOFER_CAP_DIR
 sta brief_ptr
 lda brief_ptr+1
 adc #>GOFER_CAP_DIR
 sta brief_ptr+1
 lda #<gofer_picture_src
 sta brief_patch_ptr
 lda #>gofer_picture_src
 sta brief_patch_ptr+1
 lda #GOFER_CAP_BANK
 ldx #GOFER_BANK
 ldy #2
 jsr fixed_far_copy
 jsr gofer_paint_card
gofer_card_on:
 lda lat_frames
 sta gofer_caption_clock
 cli
 lda #$a0
 sta $2000
 rts
gofer_paint_card:
 lda gofer_picture_src
 sta gofer_bank
 lda gofer_picture_src+1
 sta lat_ptr
 lda gofer_picture_src+2
 sta lat_ptr+1
 lda #<gofer_text_screen
 sta gofer_wr_ext+1
 lda #>gofer_text_screen
 sta gofer_wr_ext+2
 jmp gofer_wr_far

gofer_text_source:
 base $7500
gofer_text_screen:
 lda #$82
 sta $e000
 jsr lat_film_get
 sta $a000
 jsr lat_film_get
 sta $a010
 jsr lat_film_get
 sta $b000
 jsr lat_film_get
 sta $b010
 bit $2002
 lda #$20
 sta $2006
 lda #0
 sta $2006
 jsr lat_film_get
 ldx #4
 ldy #0
@wipe:
 sta $2007
 iny
 bne @wipe
 dex
 bne @wipe
 jsr lat_film_get
 sta gofer_line_target
@row:
 jsr lat_film_get
 sta $2006
 jsr lat_film_get
 sta $2006
 jsr lat_film_get
 tax
@type:
 jsr lat_film_get
 sta $2007
 dex
 bne @type
 dec gofer_line_target
 bne @row
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 ldx #4
@palette:
 lda #$0f
 sta $2007
 lda #$30
 sta $2007
 sta $2007
 sta $2007
 dex
 bne @palette
 rts
gofer_text_end:
 base gofer_text_source+(gofer_text_end-$7500)

; Both late chapters use the same randomly addressable terrain format.
; The decoder executes from WRAM while the terrain bank is selected.
lat_row_base=$63fa
lat_install_sampler:
 ldx #lat_sampler_end-$6300-1
@copy:
 lda lat_sampler_source,x
 sta $6300,x
 dex
 cpx #255
 bne @copy
 lda #9
 jmp gofer_auxiliary
lat_sampler_source:
 base $6300
lat_mapped_cell:
 lda lat_gy
 and #3
 tay
 lda (lat_ptr),y
 sta lat_other
 tya
 tax
 ldy #4
 lda (lat_ptr),y
@high:
 cpx #0
 beq @row
 lsr a
 lsr a
 dex
 bne @high
@row:
 and #3
 sta lat_other+1
 asl lat_other
 rol lat_other+1
 asl lat_other
 rol lat_other+1
 clc
 lda lat_other
 adc lat_row_base
 sta lat_other
 lda lat_other+1
 adc lat_row_base+1
 sta lat_other+1
 lda lat_gx
 and #3
 tay
 lda (lat_other),y
 sta lat_tile
 lda lat_gy
 and #3
 asl a
 asl a
 sta lat_scratch
 tya
 ora lat_scratch
 tay
 and #7
 tax
 tya
 lsr a
 lsr a
 lsr a
 clc
 adc #6
 tay
 lda (lat_ptr),y
 and lat_masks,x
 sta lat_solid
 lda lat_gy
 and #2
 sta lat_scratch
 lda lat_gx
 lsr a
 and #1
 ora lat_scratch
 tax
 ldy #5
 lda (lat_ptr),y
@shift:
 cpx #0
 beq @ink
 lsr a
 lsr a
 dex
 bne @shift
@ink:
 and #3
 sta lat_color
 rts
gofer_prime_event:
 ldx #GOFER_BANK
 stx $9000
 jsr gofer_events
 ldx #GOFER_AUX_BANK
 stx $9000
 rts
lat_sampler_end:
 base lat_sampler_source+(lat_sampler_end-$6300)
