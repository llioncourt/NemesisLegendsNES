; In VBlank, upload the complete prepared palette and restore a non-palette
; VRAM address before the PPU leaves forced blank.
write_scene_palette:
 bit $2002
 lda #$20
 sta $2000
 lda #$3f
 sta $2006
 ldx #0
 stx $2006
@entry:
 lda upload_palette,x
 sta $2007
 inx
 cpx #32
 bne @entry
 lda #$20
 sta $2006
 lda #0
 sta $2006
 sta palette_pending
 rts

; Pair the background CHR snapshot and OAM even if an NMI interrupts a draw.
pause_bg_page:
 ldx ready
 beq @latched
 ldx palette_pending
 bne @latched
 ldx object_page
 stx displayed_oam
 ldx pause_chr
 stx displayed_pause_chr
@latched:
 ldx displayed_oam
 cpx #>pause_oam
 bne @done
 cmp #P5_FIELD_PAGE
 beq @done
 cmp #CR_FIELD_PAGE
 beq @done
 lda displayed_pause_chr
@done:
 rts

; Cold boot, respawn and explicit stage selection load the full scene palette.
cold_palette:
 ldx #31
@copy:
 lda scene_palette,x
 sta upload_palette,x
 dex
 bpl @copy
 bit $2002
@wait:
 bit $2002
 bpl @wait
 jmp write_scene_palette
