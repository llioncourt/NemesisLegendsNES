; Resident entry points shared by the field, actor and sequel banks.
scene_palette=$7d00
upload_palette=$7d20
pause_oam=$7c00
palette_pending=$e4
object_page=$e5
pause_chr=$e6
pause_epoch=$e7
displayed_oam=$eb
displayed_pause_chr=$ec

pause_switch:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
 jsr forge_pause_audio
 lda #FORGE_BANK
 sta $9000
 lda paused
 beq @live
 inc fx_request+SND_3B
 jmp make_pause_oam
@live:
 lda #2
 sta object_page
 rts

pause_refresh:
 lda #FX_BANK
 sta $9000
@tick:
 jsr fx_preview
 dec audio_due
 bne @tick
 lda video_frame
 sec
 sbc pause_epoch
 and #32
 beq @word
 lda #2
 bne @page
@word:
 lda ending_mode
 cmp #2
 bcs @overlay
 lda hud_pending
 cmp #1
 bne @overlay
 lda column_flag
 beq @overlay
 lda #2
 bne @page
@overlay:
 lda #>pause_oam
@page:
 sta object_page
 rts

pause_rebuild:
 lda paused
 beq @done
 lda #FORGE_BANK
 sta $9000
 jmp make_pause_oam
@done:
 rts
