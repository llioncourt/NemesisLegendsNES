; Nemesis 2 cutscenes run against the video clock, independently of flight pace.
; $6020..27 extends the alternating save slots. The working values below are
; explicitly initialized on boot and are never trusted as a saved game.
cin_trophy=$6040
cin_award=$6042
cin_fight=$6043
cin_japanese=$6045
cin_preview=$6046
cin_track=$6047
cin_script=$6048
cin_pc=$6049
cin_clock=$604b
cin_age=$604d
cin_main=$604e
cin_alt=$604f
cin_mask=$6050
cin_threshold=$6051
cin_group=$6052
cin_frame=$6053
cin_goal=$6054
cin_left=$6055
cin_offset=$6056
cin_batch=$6057
cin_rank=$6058
cin_x=$6059
cin_y=$605a
cin_depart_age=$605b
cin_mode_gfx=$605c
cin_previous_ticks=$605d
cin_previous_flow=$605e
cin_auto=$605f
cin_previous_pause=$6060
cin_previous_advance=$6061
cin_radio=$6062
cin_sample=$6063
cin_nt_pose=$6064
cin_shadow=$6066
cin_write_count=$6067
cin_previous_ink=$6080
cin_addr_bytes=$60a0
cin_ink_bytes=$60e0

cin_route:
 lda secret_run
 beq @normal
 jmp cin_enter_next
@normal:
 ldx room
 cpx #P6_ROOM
 bne @ordinary
 lda #CIN_CRYSTAL
 jmp cin_start
@ordinary:
 cpx #7
 bne @cart
 lda next_room
 cmp #ROOM_COUNT
 bcc @travel
 jmp cin_end_first
@cart:
 cpx #8
 bcc @travel
 cpx #SECOND_ROOM
 bcc @passage
 lda cin_msx_stage-SECOND_ROOM,x
 cmp #9
 bcs @passage
 cmp #7
 beq @transmission
 cmp #0
 bne @ordinary_exit
 jmp @ending
@ordinary_exit:
 ldx next_room
 cpx #ROOM_COUNT
 bcs @hold
 cpx #SECOND_ROOM
 bcc @travel
 lda cin_msx_stage-SECOND_ROOM,x
 cmp #8
 bne @travel
 ; Board the defeated hull in place. The time was frozen on the killing hit.
 lda #0
 sta cin_award
 lda cin_fight+1
 cmp #>CIN_SLOW
 bcc @earned
 bne cin_enter_next
 lda cin_fight
 cmp #<CIN_SLOW
 bcs cin_enter_next
@earned:
 inc cin_award
 lda cin_fight+1
 cmp #>CIN_QUICK
 bcc @two
 bne cin_enter_next
 lda cin_fight
 cmp #<CIN_QUICK
 bcs cin_enter_next
@two:
 inc cin_award
@passage:
 jmp cin_enter_next
@travel:
 lda next_room
 cmp #ROOM_COUNT
 bcs @hold
 lda room
 cmp #SECOND_ROOM
 bcc @warp
 ldx player
 lda p7_ret,x
 bne cin_enter_next
@warp:
 jmp flow_travel_begin
@hold:
 lda #0
 sta advance
 rts
@transmission:
 ; p01:$7C75 adds half a rank before the return. Keep it across the
 ; cinematic and its field-RAM reuse, independently for each pilot.
 ldx player
 lda n2_rankfrac
 clc
 adc #CR_RETURN_STEP
 sta home_fraction,x
 lda n2_rank
 adc #0
 cmp #16
 bcc @keep_rank
 lda #15
@keep_rank:
 sta home_rank,x
 lda #CIN_RETURN_EN
 ldx cin_japanese
 beq @play
 lda #CIN_RETURN_JP
 bne @play
@ending:
 lda #CIN_ENDING_EN
 ldx cin_japanese
 beq @play
 lda #CIN_ENDING_JP
@play:
 jmp cin_start

cin_enter_next:
 jsr home_handoff_bridge
 jsr blank_field
 lda next_room
 cmp #ROOM_COUNT
 bcs @complete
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
 sta advance
 jsr save_progress
 jmp enter_room
@complete:
 jmp $e000

cin_capture:
 lda death
 bne @unreached
 lda cin_auto
 bne @alive
@unreached:
 rts
@alive:
 ldx player
 lda cin_trophy,x
 sta cin_rank
 clc
 adc cin_award
 cmp #8
 bcc @ready
 lda #7
 sec
 sbc cin_rank
 sta cin_award
@ready:
 lda shipx
 sta cin_x
 lda shipy
 sta cin_y
 lda cin_award
 clc
 adc #CIN_CAPTURE0
cin_start:
 sta cin_script
 jsr cin_quiet_bridge
 lda cin_script
 tax
 lda cin_sound,x
 sta cin_track
 lda cin_script_lo,x
 sta cin_pc
 lda cin_script_hi,x
 sta cin_pc+1
 lda #0
 sta fm_active
 sta fade_level
 sta cin_clock
 sta cin_clock+1
 sta cin_left
 sta cin_depart_age
 sta cin_mode_gfx
 sta cin_radio
 sta advance
 lda #$ff
 sta cin_group
 sta cin_frame
 lda #9
 sta ending_mode
 jmp cin_new_cue

cin_tick:
 lda cin_preview
 beq @ordinary
 lda pressed
 and #$40
 beq @ordinary
 jmp cin_preview_done
@ordinary:
 lda cin_script
 cmp #CIN_AFTERWORD
 bne @skip
 lda cin_main
 cmp #CIN_THE_END
 bne @confirm
 lda pressed
 and #$20
 beq @skip
 lda #CIN_THE_END+1
 sta cin_main
 jmp cin_display
@confirm:
 cmp #CIN_THE_END+1
 bne @skip
 lda cin_preview
 cmp #2
 bne @manual
 inc cin_age
 lda cin_age
 cmp #120
 bcs @extend
@manual:
 lda pressed
 and #$90
 bne @extend
 jmp cin_display
@extend:
 lda #0
 sta cin_age
 sta cin_clock+1
 lda #CIN_EXTEND_WAIT
 sta cin_clock
 lda #CIN_THE_END+3
 sta cin_main
 lda #<cin_afterword_end
 sta cin_pc
 lda #>cin_afterword_end
 sta cin_pc+1
 jmp cin_display
@skip:
 lda pressed
 and #$10
 beq @next
 jmp cin_finished
@next:
 lda cin_script
 cmp #CIN_CAPTURE0
 bcc @timer
 cmp #CIN_CAPTURE2+1
 bcs @timer
 lda cin_main
 cmp #CIN_CAP
 bne @timer
 jsr cin_steer
 bcs @timer
 jmp cin_sprite
@timer:
 inc cin_age
 lda cin_clock
 bne @low
 dec cin_clock+1
@low:
 dec cin_clock
 lda cin_clock
 ora cin_clock+1
 bne cin_display
cin_new_cue:
 lda cin_pc
 sta brief_ptr
 lda cin_pc+1
 sta brief_ptr+1
 ldy #0
 lda (brief_ptr),y
 cmp #255
 bne @load
 jmp cin_finished
@load:
 sta cin_main
 iny
 lda (brief_ptr),y
 sta cin_alt
 iny
 lda (brief_ptr),y
 sta cin_mask
 iny
 lda (brief_ptr),y
 sta cin_threshold
 iny
 lda (brief_ptr),y
 sta cin_clock
 iny
 lda (brief_ptr),y
 sta cin_clock+1
 lda cin_pc
 clc
 adc #6
 sta cin_pc
 bcc @phase
 inc cin_pc+1
@phase:
 lda #0
 sta cin_age
 lda cin_main
 cmp #CIN_RADIO_JP
 beq @alarm
 cmp #243
 bne @award
@alarm:
 inc cin_radio
 jmp cin_display
@award:
 cmp #240
 bcc cin_display
 cmp #242
 bcs @depart
 lda #CIN_ACQUIRE_TUNE
 bne @sound
@depart:
 bne cin_display
 lda #CIN_EXIT_TUNE
@sound:
 sta cin_track
 lda #0
 sta fm_active
cin_display:
 jsr cin_sprite
 lda cin_left
 beq @pick
 jmp cin_fill
@pick:
 lda cin_main
 cmp #244
 beq @fade
 cmp #243
 beq @sos
 cmp #240
 bcs @reward
 ldx cin_mask
 beq @paint
 lda cin_age
 and cin_mask
 cmp cin_threshold
 lda cin_main
 bcc @paint
 lda cin_alt
 jmp @paint
@fade:
 ; Original ending fades before the restoration text; each NES palette
 ; brightness step is published with the regular VBlank palette transfer.
 jmp cin_fade
@sos:
 ldx #CIN_ALERT
 lda cin_age
 and #8
 bne @message
 inx
@message:
 lda cin_age
 and #127
 cmp #100
 bcs @from_x
 inx
 inx
@from_x:
 txa
 jmp @paint
@reward:
 ldx cin_script
 cpx #CIN_CAPTURE0
 bne @weapon
 lda #CIN_CAP+11
 bne @paint
@weapon:
 cpx #CIN_CAPTURE1
 bne @two
 lda cin_rank
 clc
 adc #CIN_CAP+12
 jmp @meter
@two:
 lda cin_rank
 asl a
 clc
 adc #CIN_CAP+19
 ldx cin_main
 cpx #240
 beq @meter
 cpx #245
 beq @meter
 clc
 adc #1
@meter:
 sec
 sbc #CIN_CAP+12
 tax
 lda cin_main
 cmp #242
 bcs @steady
 lda cin_age
 and #4
 beq @steady
 lda cin_badge_lit,x
 jmp @paint
@steady:
 lda cin_badge_dim,x
@paint:
 cmp cin_frame
 beq @done
 sta cin_goal
 tax
 lda cin_group_of,x
 cmp cin_group
 bne cin_load
 jmp cin_patch
@done:
 rts

cin_load:
 sta cin_group
 tax
 jsr blank_field
 sta brief_visible
 sta brief_pending
 sta brief_count
 sta brief_commit
 sta brief_chart_count
 sta bridge_dirty
 sta brief_ship_anchor
 sta ending_patch
 lda #$80
 sta $e000
 lda cin_chr0,x
 sta $a000
 lda cin_chr1,x
 sta $a010
 lda cin_chr2,x
 sta $b000
 lda cin_chr3,x
 sta $b010
 lda cin_overlay,x
 sta cin_mode_gfx
 lda #BRIEF_OBJ
 ldy cin_mode_gfx
 cpy #1
 bne @objects
 lda ship_axis_page
@objects:
 sta $c000
 clc
 adc #1
 sta $c010
 adc #1
 sta $d000
 adc #1
 sta $d010
 lda cin_first_frame,x
 sta cin_frame
 sta cin_nt_pose
 sta cin_nt_pose+1
 lda cin_base_lo,x
 sta brief_ptr
 lda cin_base_hi,x
 sta brief_ptr+1
 lda cin_base_bank,x
 jmp brief_transfer

cin_patch:
 lda brief_visible
 eor #1
 ldy cin_preview
 beq @shadow
 lda #0
@shadow:
 sta cin_shadow
 ldy cin_group
 lda cin_variables,y
 sta cin_left
 lda #0
 sta cin_offset
 lda cin_ink_lo,x
 sta brief_ptr
 lda cin_ink_hi,x
 sta brief_ptr+1
 lda #<brief_new_palette
 sta brief_patch_ptr
 lda #>brief_new_palette
 sta brief_patch_ptr+1
 lda cin_ink_bank,x
 ldx #16
 jsr cin_read
 lda cin_left
 bne cin_fill
 lda #0
 sta cin_write_count
 jmp cin_finish_delta
cin_fill:
 lda #0
 sta cin_write_count
@chunk:
 lda #24
 sec
 sbc cin_write_count
 cmp cin_left
 bcc @limit
 lda cin_left
@limit:
 sta cin_batch
 lda cin_offset
 asl a
 sta brief_ptr
 lda #0
 rol a
 sta brief_ptr+1
 ldy cin_group
 lda cin_cells_lo,y
 sec
 adc brief_ptr
 sta brief_ptr
 lda cin_cells_hi,y
 adc brief_ptr+1
 sta brief_ptr+1
 lda #<cin_addr_bytes
 sta brief_patch_ptr
 lda #>cin_addr_bytes
 sta brief_patch_ptr+1
 lda cin_batch
 asl a
 tax
 lda cin_cells_bank,y
 jsr cin_read
 ldx cin_shadow
 ldy cin_nt_pose,x
 jsr cin_variant_ptr
 lda #<cin_previous_ink
 sta brief_patch_ptr
 lda #>cin_previous_ink
 sta brief_patch_ptr+1
 lda cin_ink_bank,y
 ldx cin_batch
 jsr cin_read
 ldy cin_goal
 jsr cin_variant_ptr
 lda #<cin_ink_bytes
 sta brief_patch_ptr
 lda #>cin_ink_bytes
 sta brief_patch_ptr+1
 lda cin_ink_bank,y
 ldx cin_batch
 jsr cin_read
 ldy #0
 lda cin_write_count
 asl a
 clc
 adc cin_write_count
 tax
@record:
 lda cin_ink_bytes,y
 cmp cin_previous_ink,y
 beq @unchanged
 tya
 asl a
 tay
 lda cin_addr_bytes,y
 sta brief_buffer,x
 inx
 lda cin_addr_bytes+1,y
 sta brief_buffer,x
 inx
 tya
 lsr a
 tay
 lda cin_ink_bytes,y
 sta brief_buffer,x
 inx
 inc cin_write_count
@unchanged:
 iny
 cpy cin_batch
 bcc @record
 lda cin_offset
 clc
 adc cin_batch
 sta cin_offset
 lda cin_left
 sec
 sbc cin_batch
 sta cin_left
 beq cin_finish_delta
 lda cin_write_count
 cmp #24
 bcs @full
 jmp @chunk
@full:
 sta brief_count
 rts

cin_variant_ptr:
 lda cin_ink_lo,y
 clc
 adc #16
 sta brief_ptr
 lda cin_ink_hi,y
 adc #0
 sta brief_ptr+1
 lda cin_offset
 clc
 adc brief_ptr
 sta brief_ptr
 bcc @ready
 inc brief_ptr+1
@ready:
 rts

cin_finish_delta:
 lda cin_write_count
 bne @publish
 ; The shadow already has these tiles. One harmless write commits its palette.
 lda #$20
 sta brief_buffer
 lda #0
 sta brief_buffer+1
 ldy cin_group
 lda cin_blank_tile,y
 sta brief_buffer+2
 lda #1
@publish:
 sta brief_count
 lda #1
 sta brief_commit
 lda cin_goal
 sta cin_frame
 ldx cin_shadow
 sta cin_nt_pose,x
 rts

cin_fade:
 lda cin_age
 and #7
 bne @done
 lda cin_age
 lsr a
 lsr a
 lsr a
 sta cin_batch
 ldy cin_frame
 lda cin_ink_lo,y
 sta brief_ptr
 lda cin_ink_hi,y
 sta brief_ptr+1
 lda #<brief_new_palette
 sta brief_patch_ptr
 lda #>brief_new_palette
 sta brief_patch_ptr+1
 lda cin_ink_bank,y
 ldx #16
 jsr cin_read
 ldx #15
@ink:
 lda brief_new_palette,x
 ldy cin_batch
 beq @store
@shade:
 sec
 sbc #16
 bcc @black
 dey
 bne @shade
 beq @store
@black:
 lda #$0f
@store:
 sta brief_new_palette,x
 dex
 bpl @ink
 ; Both tables contain the same still image on this cut.
 ldy cin_group
 lda cin_blank_tile,y
 sta brief_buffer+2
 lda #$20
 sta brief_buffer
 lda #0
 sta brief_buffer+1
 lda #1
 sta brief_count
 sta brief_commit
@done:
 rts

cin_sprite:
 lda #0
 sta oam_pos
 sta oam_full
 lda cin_mode_gfx
 beq @hide
 cmp #1
 bne @portrait
 lda cin_main
 cmp #242
 bne @ship
 lda cin_x
 cmp #246
 bcs @hide
 lda cin_depart_age
 lsr a
 lsr a
 clc
 adc cin_x
 bcs @gone
 sta cin_x
 inc cin_depart_age
 jmp @ship
@gone:
 lda #255
 sta cin_x
 bne @hide
@ship:
 lda cin_x
 sta obj_x
 lda cin_y
 sta obj_y
 lda #0
 ldx player
 beq @draw
 lda #POSES_PER_PLAYER
 bne @draw
@portrait:
 lda #128
 sta obj_x
 lda #119
 ldy cin_mode_gfx
 cpy #3
 bne @anchor
 ldy cin_frame
 cpy #8
 bcs @anchor
 lda cin_pilot_y,y
@anchor:
 ldy cin_script
 cpy #CIN_INTRO_JP
 bne @ys
 ldy cin_frame
 cpy #CIN_JP_SHIP
 bne @ys
 lda #54
@ys:
 sta obj_y
 lda player
 clc
 adc #BRIEFING_SHIP_POSE
@draw:
 jsr draw_shape
@hide:
 ldx oam_pos
 lda #$ff
@row:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @row
 lda #1
 sta bridge_dirty
 rts
cin_pilot_y:
 db 155,150,144,139,134,129,124,119

cin_finished:
 lda cin_preview
 cmp #2
 bne @normal
 lda cin_script
 cmp #CIN_AFTERWORD
 bne @advance
 lda cin_main
 cmp #CIN_THE_END+2
 bne @advance
 lda #0
 sta cin_age
 lda #CIN_THE_END+1
 sta cin_main
 jmp cin_display
@advance:
 jmp theater_next_bridge
@normal:
 lda cin_script
 cmp #CIN_ENDING_EN
 beq @credits
 cmp #CIN_ENDING_JP
 bne @exit
@credits:
 lda #CIN_AFTERWORD
 jmp cin_start
@exit:
 lda cin_preview
 beq @campaign
 jmp cin_preview_done
@campaign:
 lda cin_script
 cmp #CIN_AFTERWORD
 bne @latis
 lda #CIN_LATIS_OPENING
 jmp cin_start
@latis:
 cmp #CIN_LATIS_OPENING
 bne @operation
 lda #CIN_LATIS_1
 jmp cin_start
@operation:
 cmp #CIN_LATIS_1
 bcc @sequel
 cmp #CIN_LATIS_3_JP
 bcc @international
 sec
 sbc #CIN_LATIS_3_JP-3
 jmp latis_enter
@international:
 sec
 sbc #CIN_LATIS_1-1
 jmp latis_enter
@sequel:
 cmp #CIN_RETURN_EN
 beq @home
 cmp #CIN_RETURN_JP
 bne @story
@home:
 ldx player
 lda #1
 sta p7_ret,x
 sta home_arrival,x
 jmp cin_enter_next
@story:
 cmp #CIN_PILOT
 bne @intro
 jmp cin_launch_bridge
@intro:
 cmp #CIN_INTRO_JP
 bne @capture
 lda #CIN_PILOT
 jmp cin_start
@capture:
 cmp #CIN_CAPTURE0
 bcc @next
 cmp #CIN_CAPTURE2+1
 bcs @next
 ldx player
 lda cin_rank
 clc
 adc cin_award
 sta cin_trophy,x
 lda #0
 sta cin_award
@next:
 jmp cin_enter_next

cin_menu:
cin_preview_done:
 jmp cin_finish_preview_bridge

; p02:8653 starts the autopilot when a living ship passes the core. The
; interior keeps scrolling until its terminal column, while both axes center.
cin_interior:
 lda cin_auto
 bne @move
 ldx room
 cpx #SECOND_ROOM
 bcc @control
 lda cin_msx_stage-SECOND_ROOM,x
 cmp #8
 bne @control
 lda death
 bne @control
 lda distance
 cmp #CIN_CORE_COL
 bcc @control
 sec
 sbc #CIN_CORE_COL
 cmp #CIN_CORE_X/8
 bcs @engage
 asl a
 asl a
 asl a
 eor #$ff
 sec
 adc #CIN_CORE_X
 cmp shipx
 bcc @engage
 bne @control
@engage:
 inc cin_auto
 jsr bolts_clear
 jsr arms_clear
 lda #0
 sta capsule
 sta laser_on
 ldx #11
@clear:
 sta enemy,x
 cpx #9
 bcs @older
 sta shots,x
@older:
 dex
 bpl @clear
@move:
 lda shipx
 sta cin_x
 lda shipy
 sta cin_y
 jsr cin_steer
 lda cin_x
 sta shipx
 lda cin_y
 sta shipy
 jsr position_options
 sec
 rts
@control:
 clc
 rts

cin_steer:
 lda cin_x
 cmp #CIN_CENTER_X
 beq @y
 bcc @right
 dec cin_x
 bcs @y
@right:
 inc cin_x
@y:
 lda cin_y
 cmp #CIN_CENTER_Y
 beq @arrived
 bcc @down
 dec cin_y
 bcs @arrived
@down:
 inc cin_y
@arrived:
 lda cin_x
 eor #CIN_CENTER_X
 sta cin_batch
 lda cin_y
 eor #CIN_CENTER_Y
 ora cin_batch
 bne @moving
 sec
 rts
@moving:
 clc
 rts

; A shot may enter on any variant. Install that variant in each active
; nametable before enabling rendering, even when it lasts a single tick.
cin_first_pose:
 ldx cin_goal
 cpx cin_frame
 beq @ink
 jsr cin_patch
@batch:
 lda #0
 jsr cin_initial_cells
 lda cin_preview
 bne @next
 lda #4
 jsr cin_initial_cells
@next:
 lda cin_left
 beq @ink
 jsr cin_fill
 jmp @batch
@ink:
 lda cin_goal
 sta cin_nt_pose
 sta cin_nt_pose+1
 lda #0
 sta brief_count
 sta brief_commit
 jsr cin_sprite
 ldx cin_goal
 lda cin_ink_lo,x
 sta brief_ptr
 lda cin_ink_hi,x
 sta brief_ptr+1
 lda cin_ink_bank,x
 rts

cin_initial_cells:
 sta brief_last
 bit $2002
 ldx brief_count
 ldy #0
@write:
 lda brief_buffer,y
 ora brief_last
 sta $2006
 iny
 lda brief_buffer,y
 sta $2006
 iny
 lda brief_buffer,y
 sta $2007
 iny
 dex
 bne @write
 rts


latis_enter:
 cmp #1
 bne @room
 jsr lat_fresh_state
 lda #1
@room:
 clc
 adc #27
 sta room
 cmp room_reached
 bcc @save
 sta room_reached
@save:
 jsr save_progress
 jmp latis_resume

; Fifteen bytes extend each campaign journal slot. Store the checksum before
; the existing save routine commits its marker. Slot offsets remain compatible.
gofer_save_room:
 cmp #255
 beq gofer_save_end
 ; The journal lives in the old flight window. Remap it while this code is
 ; executing at $C000, then restore the late chapter kernel through its gate.
 sta room
 cmp room_reached
 bcc @slot
 sta room_reached
@slot:
 cmp #35
 bne @commit
 lda gofer_on
 bne @commit
 ldx #6
 lda #0
@clean:
 sta lat_inventory+8,x
 dex
 bpl @clean
 lda lat_frames
 and #3
 sta lat_relic_seed
@commit:
 lda #4
 sta $8010
 jsr save_progress
 jmp latis_resume

gofer_save_end:
 lda #4
 sta $8010
 jsr save_progress
 jmp $e000

lat_fresh_state:
 ldx #14
 lda #0
@clear:
 sta lat_inventory,x
 dex
 bpl @clear
 lda #3
 sta lat_lives
 sta lat_lives+1
 lda speed
 and #7
 sta lat_pspeed
 sta lat_pspeed+1
 lda weapon
 sta lat_pweapon
 sta lat_pweapon+1
 lda shield
 sta lat_pshield
 sta lat_pshield+1
 lda ticks
 and #3
 sta lat_relic_seed
 rts

lat_record_state:
 stx lat_journal_slot
 lda state_sram+3,x
 eor #$93
 sta lat_journal_sum
 txa
 asl a
 clc
 adc lat_journal_slot
 tax
 ldy #0
@first:
 lda lat_inventory,y
 sta $6068,x
 eor lat_journal_sum
 sta lat_journal_sum
 iny
 inx
 cpy #11
 bcc @first
 stx lat_journal_last
 ldx lat_journal_slot
@tail:
 lda lat_inventory,y
 sta $6028,x
 eor lat_journal_sum
 sta lat_journal_sum
 iny
 inx
 cpy #15
 bcc @tail
 ldx lat_journal_last
 lda lat_journal_sum
 sta $6068,x
 ldx lat_journal_slot
 rts

lat_read_state:
 ldx saved_slot
 bpl @slot
 jmp lat_fresh_state
@slot:
 stx lat_journal_slot
 lda state_sram+3,x
 eor #$93
 sta lat_journal_sum
 txa
 asl a
 clc
 adc lat_journal_slot
 tax
 ldy #0
@first:
 lda $6068,x
 sta lat_inventory,y
 eor lat_journal_sum
 sta lat_journal_sum
 iny
 inx
 cpy #11
 bcc @first
 stx lat_journal_last
 ldx lat_journal_slot
@tail:
 lda $6028,x
 sta lat_inventory,y
 eor lat_journal_sum
 sta lat_journal_sum
 iny
 inx
 cpy #15
 bcc @tail
 ldx lat_journal_last
 lda $6068,x
 cmp lat_journal_sum
 beq @ok
 jmp lat_fresh_state
@ok:
 rts
