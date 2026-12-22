; Silicon Forge and chapter navigation. The switchable PRG window is owned
; by this menu except inside the permanent audio, room and story bridges.
forge_code:
 db $08,$08,$04,$04,$02,$01,$02,$01,$40,$80

menu_input:
 lda menu_mode
 bne forge_opened
 lda menu_debug
 beq @chapter
 lda held
 and #$60
 cmp #$60
 bne @chapter
 lda pressed
 and #$60
 beq @chapter
 bne @forge
@chapter:
 lda held
 and #$30
 cmp #$30
 bne @code
 lda pressed
 and #$30
 beq @pass
 lda #1
 bne @open
@code:
 lda pressed
 beq @pass
 ldx menu_progress
 cmp forge_code,x
 beq @correct
 ldx #0
 cmp forge_code
 bne @reset
 inx
@reset:
 stx menu_progress
@pass:
 clc
 rts
@correct:
 inx
 stx menu_progress
 cpx #10
 bcc @pass
 lda #1
 sta menu_debug
@forge:
 lda #2
@open:
 jmp forge_open_page

forge_opened:
 lda forge_playing
 beq @input
@audio:
 jsr forge_audio_tick
 lda forge_playing
 beq @finished_song
 dec audio_due
 bne @audio
 beq @input
@finished_song:
 jsr forge_refresh
@input:
 lda pressed
 and #$40
 beq @arrows
 jmp forge_back
@arrows:
 ldx menu_mode
 lda menu_count-1,x
 sta forge_size
 lda pressed
 and #8
 beq @down
 ldx menu_choice
 bne @previous
 ldx forge_size
@previous:
 dex
 jmp @moved
@down:
 lda pressed
 and #4
 beq @adjust
 ldx menu_choice
 inx
 cpx forge_size
 bcc @moved
 ldx #0
@moved:
 stx menu_choice
 jmp forge_refresh
@adjust:
 lda pressed
 and #$93
 beq @idle
 lda pressed
 and #2
 beq @right
 lda #$ff
 bne @direction
@right:
 lda #1
@direction:
 sta forge_delta
 ldx menu_choice
 lda menu_mode
 cmp #1
 bne @root
 jmp forge_chapters_action
@root:
 cmp #2
 bne @upgrades
 jmp forge_root_action
@upgrades:
 cmp #3
 bne @stage
 jmp forge_upgrade_action
@stage:
 cmp #4
 bne @sound
 jmp forge_stage_action
@sound:
 cmp #5
 bne @settings
 jmp forge_sound_action
@settings:
 cmp #7
 bne @preferences
 jmp theater_menu
@preferences:
 jmp forge_pref_action
@idle:
 sec
 rts

forge_confirm:
 lda pressed
 and #$90
 rts

forge_root_action:
 cpx #2
 beq @cheat
 jsr forge_confirm
 beq @idle
 cpx #0
 bne @open
 jmp forge_resume
@open:
 cpx #1
 bne @pages
 lda #2
 sta forge_theater_parent
 lda #7
 jmp forge_child
@pages:
 cpx #7
 bcs @other
 txa                      ; rows 3..6 open the corresponding page
 jmp forge_child
@other:
 bne @chapters
 jmp forge_retry
@chapters:
 cpx #8
 bne @title
 lda #1
 jmp forge_child
@title:
 jsr blank_field
 jmp $e000
@cheat:
 lda forge_invincible
 eor #1
 sta forge_invincible
 beq @updated
 lda #0
 sta death
@updated:
 jmp forge_refresh
@idle:
 sec
 rts

forge_child:
 ldx #2
 stx menu_parent
 ldx #0
 stx menu_choice
 jmp forge_new_page

forge_back:
 lda menu_mode
 cmp #7
 bne @normal
 lda forge_theater_parent
 cmp #4
 bne @normal
 lda #3
 sta menu_choice
 lda #4
 jmp forge_new_page
@normal:
 lda menu_parent
 bne @parent
 jmp forge_resume
@parent:
 jsr forge_stop
 ldx menu_mode
 lda forge_parent_row-1,x
 sta menu_choice
 lda #0
 sta menu_parent
 lda #2
 jmp forge_new_page
forge_parent_row:
 db 8,0,3,4,5,6,1

forge_chapters_action:
 jsr forge_confirm
 beq @idle
 cpx #4
 bne @chapter
 jmp forge_back
@chapter:
 cpx #0
 beq @first
 cpx #1
 bne @late
 jsr forge_chapter_access
 bcc @idle
 lda #0
 sta forge_late_room
 jmp forge_story
@late:
 ; Salamander and Nemesis 3 start at their first field with fresh upgrades.
 jsr forge_late_access
 bcc @idle
 lda forge_chapter_first,x
 sta forge_stage
 lda #0
 sta speed
 sta options
 sta missile_level
 sta weapon
 sta laser_level
 sta shield
 sta power_meter
 jmp forge_launch
@first:
 lda #0
 sta forge_stage
 sta speed
 sta options
 sta missile_level
 sta weapon
 sta laser_level
 sta shield
 sta power_meter
 jmp forge_launch
@idle:
 sec
 rts

; A=current value, Y=inclusive maximum. Both ends wrap, including level zero.
forge_change:
 clc
 adc forge_delta
 bmi @last
 sta forge_size
 cpy forge_size
 bcs @done
 lda #0
 rts
@last:
 tya
@done:
 rts

forge_upgrade_action:
 cpx #2
 beq @weapon
 cpx #3
 beq @laser
 cpx #6
 bne @numeric
 jmp forge_confirm_back
@numeric:
 ldy forge_upgrade_max,x
 lda forge_upgrade_zp,x
 tax
 lda $00,x
 jsr forge_change
 cpx #options
 bne @store
 jsr set_options
 jmp @hud
@store:
 sta $00,x
 jmp @hud
@laser:
 lda laser_level
 ldy #2
 jsr forge_change
 sta laser_level
 cmp #0
 beq @laser_off
 lda #4
 bne @equip
@laser_off:
 lda weapon
 cmp #4
 bne @hud
 lda #0
 beq @equip
@weapon:
 lda #0
 sta laser_level
 inx                       ; Double is the third equipment slot
 stx forge_size
 lda weapon
 cmp forge_size
 beq @standard
 txa
 bne @equip
@standard:
 lda #0
@equip:
 sta weapon
@hud:
 inc hud_dirty
 jmp forge_refresh
forge_upgrade_zp:
 db speed,missile_level,weapon,laser_level,options,shield
forge_upgrade_max:
 db 7,2,1,2,2,10

forge_confirm_back:
 jsr forge_confirm
 beq @idle
 jmp forge_back
@idle:
 sec
 rts

forge_stage_action:
 cpx #2
 bcc @edit
 beq @try
 cpx #3
 bne @back
 jsr forge_confirm
 beq @idle
 lda #0
 sta menu_choice
 lda #4
 sta forge_theater_parent
 lda #7
 jmp forge_new_page
@back:
 jmp forge_confirm_back
@try:
 jsr forge_confirm
 beq @idle
 jmp forge_launch
@edit:
 txa
 pha
 lda forge_stage
 jsr forge_chapter_of
 pla
 bne @room
 ; CHAPTER steps through the four games and starts at the first field.
 tya
 ldy #3
 jsr forge_change
 tay
 lda forge_chapter_first,y
 jmp @store
@room:
 ; STAGE wraps inside the rooms of the current chapter.
 sty forge_idx
 lda forge_stage
 sec
 sbc forge_chapter_first,y
 pha
 lda forge_chapter_last,y
 tay
 pla
 jsr forge_change
 ldy forge_idx
 clc
 adc forge_chapter_first,y
@store:
 sta forge_stage
 jmp forge_refresh
@idle:
 sec
 rts

forge_launch:
 lda #0
 sta forge_late_room          ; a new launch forgets a late room
 lda forge_stage
 cmp #SAL_ROOM
 bcc forge_launch_room
 jsr forge_late_state
forge_launch_room:
 ldx player
 lda #0
 sta p7_ret,x
 lda forge_stage
 cmp #27
 bne @room
 inc p7_ret,x
 lda #7
 sta home_rank,x
 lda #0
 sta home_fraction,x
 sta home_arrival,x
 lda forge_stage
@room:
 sta room
 ldx player
 sta pilot_room,x
 lda #0
 sta cin_award
 sta cam
 sta cam_hi
 sta pilot_cp,x
 sta pilot_cp+2,x
 beq forge_load_room
forge_retry:
 lda forge_late_room
 beq @field
 jmp forge_late_return
@field:
 ldx room
 lda cam_hi
 cmp checkpoint_hi,x
 bcc @start
 bne @middle
 lda cam
 cmp checkpoint_lo,x
 bcc @start
@middle:
 lda checkpoint_lo,x
 sta cam
 lda checkpoint_hi,x
 jmp @hi
@start:
 lda #0
 sta cam
@hi:
 sta cam_hi
forge_load_room:
 jsr blank_field
 jsr forge_silence
 lda #0
 sta menu_mode
 sta shown_menu
 jmp menu_chapter_load

forge_sound_action:
 cpx #0
 bne @track
 jsr forge_stop
 lda forge_bank_kind
 ldy #3
 jsr forge_change
 sta forge_bank_kind
 lda #0
 sta forge_track
 jmp forge_refresh
@track:
 cpx #1
 bne @command
 ldx forge_bank_kind
 ldy forge_track_last,x
 lda forge_track
 jsr forge_change
 sta forge_track
 lda forge_playing
 beq @refresh
 bne @play
@command:
 jsr forge_confirm
 beq @idle
 cpx #2
 beq @play
 cpx #3
 beq @stop
 jmp forge_back
@play:
 jsr forge_stop
 lda #$ff
 sta track_id
 lda #7
 sta $4015
 lda #1
 sta forge_playing
 lda forge_bank_kind
 cmp #3
 bne @refresh
 ldx forge_track
 inc fx_request,x
 jmp @refresh
@stop:
 jsr forge_stop
@refresh:
 jmp forge_refresh
@idle:
 sec
 rts

forge_stop:
 jsr forge_silence
 lda #0
 sta forge_playing
 sta fm_active
 rts
forge_track_last:
 db FORGE_BGM_COUNT-1,FORGE_FM_COUNT-1,FORGE_SFX_COUNT-1,SOUND_COUNT-1

forge_pref_action:
 cpx #3
 bne @pref
 jmp forge_confirm_back
@pref:
 cpx #1
 beq @music
 cpx #2
 beq @fire
 lda pace_mode
 ldy #2
 jsr forge_change
 sta pace_mode
 lda #0
 sta pace_phase
 sta blend_valid
 beq @save
@music:
 lda music_off
 eor #1
 sta music_off
 jmp @save
@fire:
 lda single_fire
 eor #1
 sta single_fire
@save:
 jsr forge_settings_write
 jmp forge_refresh

; Full nametable transfer only on page entry, with rendering disabled. Cursor
; moves, upgrades and the sound player publish small VBlank updates instead.
forge_new_page:
 sta menu_mode
 jsr blank_field
 jsr forge_nt_address
 lda #0
 ldx #0
 ldy #4
@clear:
 sta $2007
 inx
 bne @clear
 dey
 bne @clear
 lda #MENU_CHR
 sta $a000
 lda forge_logo_chr
 sta $a010
 lda forge_logo_chr+1
 sta $b000
 lda forge_logo_chr+2
 sta $b010
 lda #$3f
 sta $2006
 stx $2006
@ink:
 lda forge_colors,x
 sta $2007
 inx
 cpx #16
 bne @ink
 ldx menu_mode
 lda forge_pages_lo-1,x
 sta forge_ptr
 lda forge_pages_hi-1,x
 sta forge_ptr+1
@line:
 ldy #0
 lda (forge_ptr),y
 beq @done
 sta $2006
 iny
 lda (forge_ptr),y
 sta $2006
 iny
 lda (forge_ptr),y
 tax
 iny
@letters:
 lda (forge_ptr),y
 sta $2007
 iny
 dex
 bne @letters
 tya
 clc
 adc forge_ptr
 sta forge_ptr
 bcc @line
 inc forge_ptr+1
 bne @line
@done:
 lda #$ff
 sta forge_prev
 lda menu_mode
 sta shown_menu
 jsr forge_refresh
 lda video_frame
 sta last_video
 lda #$a0
 sta $2000
 sec
 rts

forge_refresh:
 lda #0
 sta ready
 ldx #79
 lda #0
@empty:
 sta forge_values,x
 dex
 bpl @empty
 lda menu_mode
 cmp #1
 bne @root
 jsr forge_chapter_access
 bcs @late_locks
 ldx #1
 lda #2
 jsr forge_word
@late_locks:
 ldx #2
@late_row:
 jsr forge_late_access
 bcs @late_next
 stx forge_idx
 lda #2
 jsr forge_word
 ldx forge_idx
@late_next:
 inx
 cpx #4
 bcc @late_row
 jmp @ready
@root:
 cmp #2
 bne @upgrades
 ldx #2
 lda forge_invincible
 jsr forge_word
 jmp @ready
@upgrades:
 cmp #3
 bne @stage
 ldx #0
@stat:
 stx forge_idx
 ldy forge_upgrade_zp,x
 lda $0000,y
 cpx #2
 bne @number
@gun:
 cmp #3
 beq @gun_on
 lda #0
 beq @flag
@gun_on:
 lda #1
@flag:
 jsr forge_word
 jmp @next
@number:
 jsr forge_number
@next:
 ldx forge_idx
 inx
 cpx #6
 bne @stat
 jmp @ready
@stage:
 cmp #4
 bne @sound
 lda forge_stage
 jsr forge_chapter_of
 iny
 tya
 ldx #0
 jsr forge_number
 ldx forge_stage
 lda forge_stage_text,x
 ldx #1
 jsr forge_word
 jmp @ready
@sound:
 cmp #5
 bne @pref
 lda forge_bank_kind
 cmp #3
 bne @library
 lda #23
 ldx #0
 jsr forge_word
 lda forge_track
 asl a
 asl a
 asl a
 tay
 ldx #8
@effect_name:
 lda forge_sfx_names,y
 sta forge_values,x
 iny
 inx
 cpx #16
 bne @effect_name
 jmp @play_value
@library:
 clc
 adc #16
 ldx #0
 jsr forge_word
 lda forge_track
 clc
 adc #1
 ldx #1
 jsr forge_number
@play_value:
 lda forge_playing
 beq @ready
 lda #19
 ldx #2
 jsr forge_word
 jmp @ready
@pref:
 cmp #7
 bne @usual_pref
 lda cin_japanese
 clc
 adc #24
 ldx #1
 jsr forge_word
 lda cin_sample
 beq @empty_capture
 cmp #8
 bcs @pair
 lda #27
 ldx #7
 jsr forge_word
 lda cin_sample
 ora #16
 sta forge_values+60
 jmp @ready
@pair:
 lda #28
 ldx #7
 jsr forge_word
 lda cin_sample
 clc
 adc #9
 sta forge_values+61
 clc
 adc #1
 sta forge_values+63
 jmp @ready
@empty_capture:
 lda #26
 ldx #7
 jsr forge_word
 jmp @ready
@usual_pref:
 lda pace_mode
 clc
 adc #20
 ldx #0
 jsr forge_word
 lda music_off
 eor #1
 ldx #1
 jsr forge_word
 lda single_fire
 eor #1
 ldx #2
 jsr forge_word
@ready:
 jsr forge_publish
 lda #1
 sta ready
 sec
 rts
forge_stage_text:
 db 3,4,5,6,7,8,9,10,11,12,13,14,3,15,4,15,5,15,11,6,15,7,15,8,12,13,9,29
 ; Salamander fields 1-7, then Nemesis 3 fields 1-11.
 db 3,4,5,6,7,8,9
 db 3,4,5,6,7,8,9,10,30,31,32

; Rooms 28-34 belong to the Salamander code bank and rooms 35-45 to Nemesis 3
; (lat_start sends 35 and above to gofer_begin).
SAL_ROOM = 28
N3_ROOM = 35
forge_late_room = $7fa        ; late room to re-enter after the menu, 0 = none
forge_chapter_first:
 db 0,SECOND_ROOM,SAL_ROOM,N3_ROOM
forge_chapter_last:
 db SECOND_ROOM-1,ROOM_COUNT-SECOND_ROOM-1,N3_ROOM-SAL_ROOM-1,10

; A=room. Y returns the chapter (0-3) that owns it.
forge_chapter_of:
 ldy #3
@scan:
 cmp forge_chapter_first,y
 bcs @found
 dey
 bne @scan
@found:
 rts

; X=chapter row 2 or 3. Carry is set when the chapter may be launched.
forge_late_access:
 lda menu_debug
 bne @open
 lda room_reached
 cmp forge_chapter_first,x
 rts
@open:
 sec
 rts

; The campaign runs lat_fresh_state when it first enters Salamander. The
; Silicon Forge launch stays in this bank, so it repeats the same RAM writes.
forge_late_state:
 ldx #14
 lda #0
@clear:
 sta lat_inventory,x
 dex
 bpl @clear
 sta gofer_on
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

; A = page. Shared by the flight kernel and the late-chapter entry.
forge_open_page:
 pha
 jsr forge_remember_field
 lda #0
 sta menu_choice
 sta menu_progress
 sta action_edges
 sta menu_parent
 pla
 jmp forge_new_page

; Silicon Forge opened from Salamander or Nemesis 3 (late_forge_open). Have
; Upgrade edits the Salamander pilot of player 1 through speed, weapon and
; shield, the variables lat_fresh_state carries into that chapter.
forge_open_late:
 lda forge_late_room
 cmp #N3_ROOM
 bcs @page
 lda lat_pspeed
 sta speed
 lda lat_pweapon
 sta weapon
 lda lat_pshield
 sta shield
@page:
 lda #2
 jmp forge_open_page

; Values are eight tiles wide. Single digits are intentionally unpadded.
forge_number:
 pha
 txa
 asl a
 asl a
 asl a
 tax
 pla
 ldy #0
@ten:
 cmp #10
 bcc @units
 sbc #10
 iny
 bne @ten
@units:
 pha
 tya
 beq @digit
 ora #16
 sta forge_values,x
 inx
@digit:
 pla
 ora #16
 sta forge_values,x
 rts
forge_word:
 asl a
 asl a
 asl a
 tay
 bcs forge_word_high       ; values 32 and above sit in the second page
 txa
 asl a
 asl a
 asl a
 tax
 lda #8
 sta forge_size
@copy:
 lda forge_value_text,y
 sta forge_values,x
 iny
 inx
 dec forge_size
 bne @copy
 rts
forge_word_high:
 txa
 asl a
 asl a
 asl a
 tax
 lda #8
 sta forge_size
@copy:
 lda forge_value_text+256,y
 sta forge_values,x
 iny
 inx
 dec forge_size
 bne @copy
 rts


forge_publish:
 ldy #0
 lda forge_prev
 bmi @selected
 cmp menu_choice
 beq @selected
 jsr forge_cursor_packet
 lda #0
 sta forge_queue,y
 iny
 lda forge_prev
 ldx #1
 jsr forge_stripe_packet
@selected:
 lda menu_choice
 sta forge_prev
 jsr forge_cursor_packet
 lda #30
 sta forge_queue,y
 iny
 lda menu_choice
 ldx #2
 jsr forge_stripe_packet
 ldx menu_mode
 lda forge_field_starts-1,x
 tax
 stx forge_from
@field:
 lda forge_fields,x
 beq @end
 sta forge_queue,y
 iny
 lda forge_fields+1,x
 sta forge_queue,y
 iny
 lda forge_fields+2,x
 sta forge_queue,y
 sta forge_size
 iny
 lda forge_fields+3,x
 tax
@copy:
 lda forge_values,x
 sta forge_queue,y
 iny
 inx
 dec forge_size
 bne @copy
 ldx forge_from
 inx
 inx
 inx
 inx
 stx forge_from
 jmp @field
@end:
 sta forge_queue,y
 rts

; Each row is two tile lines below the previous one (64 PPU bytes).
forge_cursor_packet:
 pha
 lsr a
 lsr a
 sta forge_cursor_hi
 pla
 and #3
 asl a
 asl a
 asl a
 asl a
 asl a
 asl a
 ldx menu_mode
 clc
 adc forge_cursor_origin-1,x
 sta forge_pos
 lda #$20
 adc forge_cursor_hi
 sta forge_queue,y
 iny
 lda forge_pos
 sta forge_queue,y
 iny
 lda #1
 sta forge_queue,y
 iny
 rts

; A selects the row and X the plain/lit stripe. The packet touches only
; the attribute bytes for that row, including the logo's shared boundary.
forge_stripe_packet:
 stx forge_size
 sta forge_pos
 asl a
 clc
 adc forge_pos
 ldx menu_mode
 adc forge_stripe_starts-1,x
 tax
 lda #$23
 sta forge_queue,y
 iny
 lda forge_stripe_rows,x
 sta forge_queue,y
 iny
 lda #8
 sta forge_queue,y
 iny
 txa
 clc
 adc forge_size
 tax
 lda forge_stripe_rows,x
 tax
 lda #8
 sta forge_size
@write:
 lda forge_stripes,x
 sta forge_queue,y
 inx
 iny
 dec forge_size
 bne @write
 rts

forge_nt_address:
 lda #$20
 sta $2006
 lda #0
 sta $2006
 rts

forge_remember_field:
 jsr blank_field
 jsr forge_nt_address
 lda $2007                  ; discard PPU read-ahead latch
 ldx #0
@p0:
 lda $2007
 sta forge_nt_copy,x
 inx
 bne @p0
@p1:
 lda $2007
 sta forge_nt_copy+$100,x
 inx
 bne @p1
@p2:
 lda $2007
 sta forge_nt_copy+$200,x
 inx
 bne @p2
@p3:
 lda $2007
 sta forge_nt_copy+$300,x
 inx
 bne @p3
@ink:
 lda scene_palette,x
 sta forge_old_pal,x
 inx
 cpx #16
 bne @ink
@audio:
 ; Independent native drivers and the cached pitches of all eight voices.
 ldx #5
@dirs:
 lda music_ptr,x
 sta forge_stash,x
 dex
 bpl @dirs
 ldx #11
@apu:
 lda sound_left,x
 sta forge_stash+6,x
 dex
 bpl @apu
 ldx #39
@fm:
 lda fm_active,x
 sta forge_stash+18,x
 dex
 bpl @fm
 ldx #7
@notes:
 lda audio_notes,x
 sta forge_stash+58,x
 dex
 bpl @notes
 ldx #15
@keep_phrase:
 lda fm_return_lo,x
 sta fm_saved_return,x
 dex
 bpl @keep_phrase
 ldx #7
@keep_levels:
 lda kgc_gain,x
 sta kgc_saved_gain,x
 dex
 bpl @keep_levels
 lda kgc_last_noise
 sta forge_stash+67
 lda fade_level
 sta forge_stash+68
 lda #0
 sta fade_level
 lda music_override
 sta forge_stash+66
 lda #0
 sta forge_bank_kind
 sta forge_track
 sta forge_playing
 lda room
 sta forge_stage
 jmp forge_silence

forge_resume:
 lda forge_late_room
 beq forge_field_resume
; RESUME, BACK and RETRY after a late-chapter opening restart that field with
; the lives and weapons it had. The Salamander pilot takes the Have Upgrade
; values of player 1.
forge_late_return:
 sta forge_stage
 cmp #N3_ROOM
 bcs @launch
 lda speed
 and #7
 sta lat_pspeed
 lda weapon
 sta lat_pweapon
 lda shield
 sta lat_pshield
@launch:
 lda #0
 sta forge_late_room
 jmp forge_launch_room
forge_field_resume:
 jsr blank_field
 jsr forge_silence
 jsr forge_nt_address
 ldx #0
@p0:
 lda forge_nt_copy,x
 sta $2007
 inx
 bne @p0
@p1:
 lda forge_nt_copy+$100,x
 sta $2007
 inx
 bne @p1
@p2:
 lda forge_nt_copy+$200,x
 sta $2007
 inx
 bne @p2
@p3:
 lda forge_nt_copy+$300,x
 sta $2007
 inx
 bne @p3
 stx packed_valid           ; the menu snapshot occupied the temporary map cache
 lda #$3f
 sta $2006
 stx $2006
@color:
 lda forge_old_pal,x
 sta $2007
 inx
 cpx #16
 bne @color
 ldx #5
@dirs:
 lda forge_stash,x
 sta music_ptr,x
 dex
 bpl @dirs
 ldx #11
@apu:
 lda forge_stash+6,x
 sta sound_left,x
 dex
 bpl @apu
 ldx #39
@fm:
 lda forge_stash+18,x
 sta fm_active,x
 dex
 bpl @fm
 ldx #7
@notes:
 lda forge_stash+58,x
 sta audio_notes,x
 dex
 bpl @notes
 ldx #7
@levels:
 lda kgc_saved_gain,x
 sta kgc_gain,x
 dex
 bpl @levels
 ldx #15
@resume_phrase:
 lda fm_saved_return,x
 sta fm_return_lo,x
 dex
 bpl @resume_phrase
 lda forge_stash+67
 sta kgc_last_noise
 lda forge_stash+68
 sta fade_level
 lda forge_stash+66
 sta music_override
 lda #$80
 ldx fm_active
 bne @control
 ora #$40
@control:
 sta $e000
 jmp forge_resume_audio
