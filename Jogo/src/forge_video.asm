; Gameplay always calls this code through the permanent $8000 window.
; $6800 holds precisely the physical nametable visible at $2000 on entry.
; No VRC7 mirroring change is required to show the menu.
forge_nt_copy=$6800
forge_values=$6d20          ; ten eight-tile fields, below the stage 6 velocity tables
forge_old_pal=$6c00         ; all sixteen background colors
forge_queue=$6f00           ; 97 bytes at most; Theater reuses this page only with the menu closed
forge_prev=$6c10
forge_pos=$6c11
forge_from=$6c12
forge_cursor_hi=$6c13
forge_theater_parent=$6c14
forge_bank_kind=$6c4c
forge_track=$6c4d
forge_playing=$6c4e
forge_stage=$6c4f
forge_idx=$6c50
forge_delta=$6c51
forge_size=$6c52
forge_stash=$6c60
forge_invincible=$7f7
forge_ptr=$8c

blank_field:
 ; Mask IRQ across the transition. With NMI off, disarm the field split
 ; before restoring I so no pending IRQ can re-enable NMI during a load.
 php
 sei
 lda #0
 sta $2000
 sta $2001
 sta $f000
 sta hud_split_armed
 sta ready
 bit $2002
 plp
 rts

forge_silence:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
forge_return:
 lda #FORGE_BANK
 sta $9000
 rts

forge_settings_write:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_save_settings
 jmp forge_return

forge_chapter_access:
 lda #END_CODE_BANK
 sta $9000
 jsr chapter_access
 jmp forge_return             ; LDA/STA preserve the carry result

forge_story:
 jsr blank_field
 lda #0
 sta menu_mode
 sta shown_menu
 sta fm_active
 sta brief_scene
 sta paused
 lda #8
 sta ending_mode
 lda #END_CODE_BANK
 sta $9000
 jsr brief_open_scene
 sec
 rts

forge_audio_tick:
 lda forge_bank_kind
 cmp #3
 bne @old_bank
 lda #FX_BANK
 sta $9000
 jsr fx_preview
 jmp @status
@old_bank:
 cmp #1
 beq @fm
 lda forge_track
 ldx forge_bank_kind
 beq @bgm
 clc
 adc #FORGE_BGM_COUNT
@bgm:
 tax
 lda preview_apu_id,x
 jsr music_selected
 lda sound_pos_hi
 ora sound_pos_hi+1
 ora sound_pos_hi+2
 jmp @status
@fm:
 lda #END_CODE_BANK
 sta $9000
 lda forge_track
 jsr fm_score_step
 ldx #7
 lda #0
@lanes:
 ora fm_highpos,x
 dex
 bpl @lanes
@status:
 beq @finished
 jmp forge_return
@finished:
 lda #0
 sta forge_playing
 jmp forge_return

forge_resume_audio:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_pause_audio
 lda #0
 sta shown_menu
 sta menu_mode
 sta action_edges
 jsr draw_all
 jsr pause_rebuild
 lda video_frame
 sta last_video
 lda #1
 sta ready
 lda #$a0
 sta $2000
 sec
 rts

; The foreground publishes complete commands before setting ready. Even the
; equipment page fits in one VBlank, with the PRG window untouched.
forge_vblank:
 lda #0
 sta $f000
 sta hud_split_armed
 bit $2002
 lda ready
 beq @scroll
 lda #$a0
 sta $2000
 ldy #0
@packet:
 lda forge_queue,y
 beq @scroll
 sta $2006
 iny
 lda forge_queue,y
 sta $2006
 iny
 ldx forge_queue,y
 iny
@tiles:
 lda forge_queue,y
 sta $2007
 iny
 dex
 bne @tiles
 beq @packet
@scroll:
 bit $2002
 lda #$a0
 sta $2000
 lda #0
 sta $2005
 sta $2005
 sta ready
 lda #$0a
 sta $2001
 rts

sequel_reduce:
 ldx #4
@volume:
 txa
 ora #$30
 sta fm_dest
 lda fm_presets,x
 clc
 adc fade_level
 jsr fm_write
 dex
 bpl @volume
 lda audio_notes
 cmp #$ff
 beq @second
 lda #$b9
 sec
 sbc fade_level
 jsr music_write_0
@second:
 lda audio_notes+1
 cmp #$ff
 beq @done
 lda #$76
 sec
 sbc fade_level
 jsr music_write_4
@done:
 rts

chapter_access:
 lda menu_debug
 bne @yes
 lda room
 cmp #SECOND_ROOM
 bcs @yes
 ldx saved_slot
 bmi @journal
 lda state_sram+2,x
 cmp #SECOND_ROOM
 bcs @yes
@journal:
 lda state_sram+8
 cmp #$a2
 bne @no
 lda state_sram+9
 cmp #$5d
 bne @no
@yes:
 sec
 rts
@no:
 clc
 rts

