; The $8000 bank remains mapped while a shot or palette is read at $C000.
campaign_blank:
 lda room
 cmp #28
 bcs latis_resume
 jmp blank_field
latis_resume:
 jsr blank_field
 lda #LAT_CODE_BANK
 sta $8010
 jmp $a000

latis_switch:
 stx $8010
 rts

; Salamander and Nemesis 3 keep no snapshot of their field, so Silicon Forge
; runs over the flight kernel (as start.asm boots it) on the first Nemesis
; room, unseen behind the menu. RESUME and RETRY re-enter forge_late_room.
late_forge_open:
 sei
 ldx #$ff
 txs
 lda room
 sta forge_late_room
 lda #$c0
 sta $e000
 lda #4
 sta $8010                 ; flight kernel and its NMI at $A000
 lda #0
 sta room
 sta cam
 sta cam_hi
 sta paused
 jsr enter_room
 lda #0
 sta room_loaded
 lda #FORGE_BANK
 sta $9000
 jsr forge_open_late
 lda forge_late_room           ; Stage Select starts at the late field
 sta forge_stage
 jmp frame_loop

lat_extra_slot:
 lda room
 cmp #28
 bcc @done
 lda #FLOW_BANK
 sta $9000
 jmp lat_record_state
@done:
 rts

cin_read:
 sta $9000
 ldy #0
@copy:
 lda (brief_ptr),y
 sta (brief_patch_ptr),y
 iny
 dex
 bne @copy
 lda #FLOW_BANK
 sta $9000
 rts

cin_tick_bridge:
 lda #FLOW_BANK
 sta $9000
 jmp cin_tick
cin_intro_bridge:
 lda #CIN_INTRO_JP
 bne cin_begin_bridge
cin_pilot_bridge:
 lda #CIN_PILOT
cin_begin_bridge:
 ldx #FLOW_BANK
 stx $9000
 jmp cin_start
cin_capture_bridge:
 lda #FLOW_BANK
 sta $9000
 jmp cin_capture
cin_finish_preview_bridge:
 ldx #FORGE_BANK
 stx $9000
 jmp theater_exit
theater_next_bridge:
 ldx #FORGE_BANK
 stx $9000
 jmp theater_next
theater_escape_bridge:
 ldx #FORGE_BANK
 stx $9000
 jmp theater_escape_tick
theater_poll:
 lda pressed
 and #$50
 beq @idle
 and #$40
 beq @skip
 jsr cin_finish_preview_bridge
 sec
 rts
@skip:
 jsr theater_next_bridge
 sec
 rts
@idle:
 clc
 rts
theater_planet_bridge:
 lda #END_CODE_BANK
 sta $9000
 jmp ending_screen
cin_launch_bridge:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
 lda #0
 sta fm_active
 lda #8
 sta ending_mode
 lda #11
 sta brief_scene
 jmp brief_open_scene
theater_brief_bridge:
 sta brief_scene
 lda #END_CODE_BANK
 sta $9000
 lda #8
 sta ending_mode
 jmp brief_open_scene

cin_end_first:
 lda #END_CODE_BANK
 sta $9000
 jmp start_ending

cin_interior_bridge:
 lda #FLOW_BANK
 sta $9000
 jmp cin_interior

cin_quiet_bridge:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
 lda #FLOW_BANK
 sta $9000
 rts

