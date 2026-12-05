; The playlist IDs are stable. Each performance dispatches to the original
; campaign renderer, with both language cuts and every cartridge reward outcome.
theater_id=$6c15
theater_language=$6c16
theater_room=$6c17
theater_column=$6c18
theater_oam=$6c19
theater_music=$6c1a
theater_palette_pending=$6c1b
theater_displayed_oam=$6c1c
theater_displayed_chr=$6c1d
theater_campaign_audio=$6c20
theater_saved_debris=forge_values ; never used for UI fields until the show has closed
THEATER_BAYS=56
THEATER_COUNT=85

theater_solo:
 db 0,0,0,1,2,4,5,6,21,23,20
theater_reel:
 db 0,1,1,2,2,3
 db 4,4,4,4,4,4,4,4,4,4,4,4,4,4
 db 2,2,2,2,2,2
 db 2,2,2,2,2,2,2,2,2,2,2
 db 5,5,5,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6
theater_argument:
 db 0,10,0,CIN_INTRO_JP,CIN_PILOT,11
 db 0,1,2,3,4,5,6,7,8,9,10,11,12,13
 db CIN_CRYSTAL,CIN_RETURN_EN,CIN_RETURN_JP,CIN_ENDING_EN,CIN_ENDING_JP,CIN_AFTERWORD
 db CIN_LATIS_OPENING,CIN_LATIS_1,CIN_LATIS_2,CIN_LATIS_3,CIN_LATIS_4,CIN_LATIS_5,CIN_LATIS_6,CIN_LATIS_7
 db CIN_LATIS_3_JP,CIN_LATIS_4_JP,CIN_LATIS_5_JP
 db 0,1,2,3,2,3,4,5,6,0,1,7,8,9,10,11,12,13,14
theater_entry_lo:
 db <theater_escape,<theater_brief,<cin_begin_bridge,<cin_launch_bridge,<theater_capture,<latis_preview_bridge,<gofer_preview_bridge
theater_entry_hi:
 db >theater_escape,>theater_brief,>cin_begin_bridge,>cin_launch_bridge,>theater_capture,>latis_preview_bridge,>gofer_preview_bridge

theater_menu:
 ldx menu_choice
 cpx #1
 bne @capture
 lda cin_japanese
 eor #1
 sta cin_japanese
 sta state_sram+$1a
 eor #$ff
 sta state_sram+$1b
 jmp forge_refresh
@capture:
 cpx #7
 bne @confirm
 lda pressed
 and #3
 beq @confirm
 lda cin_sample
 ldy #13
 jsr forge_change
 sta cin_sample
 jmp forge_refresh
@confirm:
 jsr forge_confirm
 bne @start
 sec
 rts
@start:
 jsr blank_field
 jsr forge_silence
 ldx #0
@backup:
 lda $600,x
 sta $6f00,x
 lda $200,x
 sta $7f00,x
 inx
 bne @backup
 ldx #63
@debris:
 lda $700,x
 sta theater_saved_debris,x
 dex
 bpl @debris
 ldx #5
@audio:
 lda campaign_song,x
 sta theater_campaign_audio,x
 dex
 bpl @audio
 lda cin_japanese
 sta theater_language
 lda room
 sta theater_room
 lda column_flag
 sta theater_column
 lda palette_pending
 sta theater_palette_pending
 lda displayed_oam
 sta theater_displayed_oam
 lda displayed_pause_chr
 sta theater_displayed_chr
 lda object_page
 sta theater_oam
 lda music_override
 sta theater_music
 lda ticks
 sta cin_previous_ticks
 lda paused
 sta cin_previous_pause
 lda advance
 sta cin_previous_advance
 lda flow_state
 sta cin_previous_flow
 lda #0
 sta flow_state
 sta room
 sta advance
 sta paused
 sta menu_mode
 sta shown_menu
 sta palette_pending
 sta fm_active
 sta action_edges
 lda #2
 sta object_page
 ldx menu_choice
 bne @single
 sta cin_preview
 lda #0
 sta theater_id
 jmp theater_dispatch
@single:
 lda #1
 sta cin_preview
 lda theater_solo,x
 cpx #10
 beq @selection
 cpx #7
 beq @sample
 cpx #4
 beq @language
 cpx #8
 bcc @selection
@language:
 clc
 adc cin_japanese
 jmp @selection
@sample:
 clc
 adc cin_sample
@selection:
 sta theater_id
 jmp theater_dispatch

theater_next:
 lda cin_preview
 cmp #2
 bne theater_exit
 inc theater_id
 lda theater_id
 cmp #THEATER_COUNT
 bcs theater_exit
 jmp theater_dispatch

theater_exit:
 jsr blank_field
 jsr forge_silence
 lda #0
 sta ending_mode
 sta cin_preview
 sta fm_active
 sta room_loaded
 sta action_edges
 lda theater_language
 sta cin_japanese
 lda theater_room
 sta room
 lda theater_column
 sta column_flag
 lda theater_palette_pending
 sta palette_pending
 lda theater_displayed_oam
 sta displayed_oam
 lda theater_displayed_chr
 sta displayed_pause_chr
 lda theater_oam
 sta object_page
 lda theater_music
 sta music_override
 lda cin_previous_pause
 sta paused
 lda cin_previous_advance
 sta advance
 lda cin_previous_flow
 sta flow_state
 lda cin_previous_ticks
 sta ticks
 ldx #5
@audio:
 lda theater_campaign_audio,x
 sta campaign_song,x
 dex
 bpl @audio
 ldx #63
@debris:
 lda theater_saved_debris,x
 sta $700,x
 dex
 bpl @debris
 ldx #0
@restore:
 lda $6f00,x
 sta $600,x
 lda $7f00,x
 sta $200,x
 inx
 bne @restore
 jsr flow_set_obj
 lda boss
 cmp #5
 beq @boss
 cmp #1
 bne @palette
@boss:
 lda #BOSS_FX_PAGE
 sta $d010
@palette:
 bit $2002
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 tax
@ink:
 lda scene_palette,x
 sta $2007
 inx
 cpx #32
 bne @ink
 lda #7
 jmp forge_new_page

theater_dispatch:
 jsr blank_field
 lda cin_preview
 cmp #2
 bne @silence
 lda theater_id
 cmp #2                    ; the chapter crest and English prologue share one score
 beq @select
@silence:
 jsr forge_silence
 lda #0
 sta fm_active
@select:
 lda #0
 sta ending_patch
 ldx theater_id
 cpx #THEATER_BAYS
 bcc @listed
 txa
 sec
 sbc #THEATER_BAYS
 cmp #28
 bcc @kit
 lda #15
 jmp gofer_preview_bridge
@kit:
 ldy #0
@group:
 cmp #7
 bcc @level
 sbc #7
 iny
 bne @group
@level:
 clc
 adc theater_bay_offset,y
 jmp gofer_preview_bridge
@listed:
 ldy theater_reel,x
 lda theater_entry_lo,y
 sta forge_ptr
 lda theater_entry_hi,y
 sta forge_ptr+1
 lda theater_argument,x
 jmp (forge_ptr)
theater_bay_offset:
 db 16,24,32,40

theater_brief:
 ldx #0                    ; panel zero selects the international prologue
 stx cin_japanese
 jmp theater_brief_bridge

theater_capture:
 tax
 lda #80
 sta cin_x
 lda #104
 sta cin_y
 txa
 beq @empty
 cmp #8
 bcs @pair
 sec
 sbc #1
 sta cin_rank
 lda #CIN_CAPTURE1
 jmp cin_begin_bridge
@pair:
 sbc #8
 sta cin_rank
 lda #CIN_CAPTURE2
 jmp cin_begin_bridge
@empty:
 sta cin_rank
 lda #CIN_CAPTURE0
 jmp cin_begin_bridge
; The last 32 live fortress columns under the escape, using the same room CHR.
; The flown ship is selected by the active pilot and animated by the original
; quarter-pixel acceleration. Only nametable zero is touched in Theater.
theater_escape:
 lda #0
 sta brief_visible
 sta brief_pending
 sta brief_count
 sta brief_commit
 sta brief_chart_count
 sta bridge_dirty
 sta brief_ship_anchor
 sta ending_frac
 sta ending_vel_frac
 lda #64
 sta cin_x
 lda #3
 sta ending_speed
 lda #8
 sta ending_mode
 lda #12
 sta brief_scene
 lda ending_track
 sta music_override
 lda room_chr+7
 sta $a000
 clc
 adc #1
 sta $a010
 adc #1
 sta $b000
 lda #COMMON_HUD
 sta $b010
 lda ship_axis_page
 sta $c000
 clc
 adc #1
 sta $c010
 adc #1
 sta $d000
 adc #1
 sta $d010
 lda #<theater_fortress
 sta brief_ptr
 lda #>theater_fortress
 sta brief_ptr+1
 lda #FORGE_BANK
 jmp brief_transfer

theater_escape_tick:
 lda ending_vel_frac
 clc
 adc #$40
 sta ending_vel_frac
 bcc @fly
 inc ending_speed
@fly:
 lda ending_frac
 clc
 adc ending_vel_frac
 sta ending_frac
 lda cin_x
 adc ending_speed
 bcs @planet
 cmp #240
 bcs @planet
 sta cin_x
 sta obj_x
 lda #120
 sta obj_y
 lda #0
 sta oam_pos
 sta oam_full
 ldx player
 beq @draw
 lda #POSES_PER_PLAYER
@draw:
 jsr draw_shape
 ldx oam_pos
 lda #$ff
@hide:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @hide
 lda #1
 sta bridge_dirty
 rts
@planet:
 ldx #0
 lda #$ff
@clear:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @clear
 jmp theater_planet_bridge


gofer_preview_bridge:
 pha
 jsr blank_field
 lda #LAT_CODE_BANK
 sta $8010
 pla
 jmp gofer_film_entry

latis_preview_bridge:
 pha
 jsr blank_field
 lda #LAT_CODE_BANK
 sta $8010
 pla
 jmp $a003
