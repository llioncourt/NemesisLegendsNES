menu_mode=$77c
menu_choice=$77d
menu_progress=$77e
menu_debug=$77f
forge_load_settings:
 jsr cin_boot
 lda state_sram+16
 eor state_sram+17
 cmp #$ff
 bne @done
 lda state_sram+16
 cmp #12
 bcs @done
 tax
 and #1
 sta single_fire
 txa
 lsr a
 and #1
 sta music_off
 txa
 lsr a
 lsr a
 sta pace_mode
@done:
 rts

forge_save_settings:
 lda pace_mode
 asl a
 ora music_off
 asl a
 ora single_fire
 sta state_sram+16
 eor #$ff
 sta state_sram+17
 rts

; Two four-byte journal entries. The new slot's marker is written last. The old
; slot survives a reset during a write. Sequence arithmetic wraps modulo 256.
load_save:
 ldx #0
 jsr check_save
 bcc @second
 stx saved_slot
@second:
 ldx #4
 jsr check_save
 bcc @choose
 ldy saved_slot
 bmi @pick
 lda state_sram+1,x
 sec
 sbc state_sram+1,y
 beq @choose
 bmi @choose
@pick:
 stx saved_slot
@choose:
 ldx saved_slot
 bmi @none
 lda state_sram+2,x
 sta room_reached
 sta room
@none:
 rts
check_save:
 lda state_sram,x
 cmp #$4e
 bne @bad
 lda state_sram+2,x
 cmp #ROOM_COUNT
 bcs @bad
 eor state_sram+1,x
 eor #$b6
 cmp state_sram+3,x
 bne @bad
 sec
 rts
@bad:
 clc
 rts

cin_boot:
 lda #8
 sta cin_sample
 lda #0
 sta cin_trophy
 sta cin_trophy+1
 sta p7_ret
 sta p7_ret+1
 sta cin_award
 sta cin_preview
 sta cin_japanese
 lda state_sram+$1a
 cmp #2
 bcs @save
 eor state_sram+$1b
 cmp #$ff
 bne @save
 lda state_sram+$1a
 sta cin_japanese
@save:
 lda setting
 beq @done
 ldx saved_slot
 bmi @done
 jsr p7_restore_return
 lda state_sram+$20,x
 cmp #8
 bcs @done
 lda state_sram+$21,x
 cmp #8
 bcs @done
 lda state_sram+$22,x
 cmp #3
 bcs @done
 eor state_sram+$21,x
 eor state_sram+$20,x
 eor state_sram+3,x
 eor #$69
 cmp state_sram+$23,x
 bne @done
 lda state_sram+$20,x
 sta cin_trophy
 lda state_sram+$21,x
 sta cin_trophy+1
 lda state_sram+$22,x
 sta cin_award
@done:
 rts

field_mute_music:
 lda #$30
 jsr music_write_0
 jsr music_write_4
 jsr music_write_c
 lda #$80
 jsr music_write_8
 jmp forge_fm_quiet

forge_quiet:
 lda #0
 ldx #SOUND_COUNT-1
@drop:
 sta fx_request,x
 dex
 bpl @drop
 ldx #3
@release:
 sta fx_owner,x
 dex
 bpl @release
 sta $4015
forge_fm_quiet:
 lda fm_active
 beq @done
 ldx #4
@voice:
 txa
 ora #$20
 sta fm_dest
 lda #0
 jsr fm_write
 dex
 bpl @voice
@done:
 rts

forge_pause_audio:
 lda paused
 ora music_off
 bne forge_quiet
 lda #15
 sta $4015
 ldx #0
@apu:
 lda audio_notes,x
 jsr play_note
 inx
 cpx #3
 bne @apu
 lda fm_active
 beq @done
@fm:
 lda audio_notes,x
 jsr fm_set_pitch
 inx
 cpx #8
 bne @fm
 jmp kgc_restore_levels
@done:
 rts
