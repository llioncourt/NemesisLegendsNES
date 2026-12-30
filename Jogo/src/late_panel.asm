; Salamander and Nemesis 3 score code that runs at $C000 in COMBAT_BANK
; (LATE_SCORE_BANK), out of the full bank 36, with the template of the
; panel's score line.

; The Gradius II score line of the Salamander panel, columns 2-29.
lat_panel_line:
 db $c1,$d9,0,$c0,$c0,$c0,$c0,$c0,$c0,$c0,0,0,$d1,$d2,0
 db $dc,$cc,$d8,$db,$ce,0,$c0,$c0,$c0,$c0,$c0,$c0,$c0

; Once a frame (lat_present, both chapters). The points of the frame wait in lat_gain, in
; units of 100 per pilot, and go into the score up to 8 units a frame. The
; first pilot's score is score_bcd, the one of the first two chapters, and
; the record is theirs too (high_bcd).
lat_score_tick:
 ldx #1
@pilot:
 lda lat_gain_lo,x
 ora lat_gain_hi,x
 beq @next
 lda #8
 sta lat_score_steps
@step:
 lda lat_gain_lo,x
 bne @low
 dec lat_gain_hi,x
@low:
 dec lat_gain_lo,x
 jsr lat_hundred
 lda lat_gain_lo,x
 ora lat_gain_hi,x
 beq @counted
 dec lat_score_steps
 bne @step
@counted:
 jsr lat_record
 jsr lat_extend_check
 inc lat_score_dirty
@next:
 dex
 bpl @pilot
 lda lat_score_dirty
 beq @done
 lda gofer_hud_pending           ; the Nemesis 3 slot name shares the buffer:
 beq @build                      ; while it waits for its upload (row 5),
 lda lat_text_at                 ; the score line waits too
 cmp #$e5
 bne @done
@build:
 jsr lat_score_text
@done:
 rts                             ; never switch $9000 here: this code runs there

; Y = 0 or 3: the first byte of pilot X's score (score_bcd or lat_score2).
lat_score_at:
 txa
 beq @first
 lda #3
@first:
 tay
 rts

; Pilot X (kept) + 100 points. The score is packed BCD in units of 10
; points (the panel adds the last 0), so 100 points are $10 in byte 0. It
; stops at 9 999 990, as the MSX stops at its last digits.
lat_hundred:
 jsr lat_score_at
 lda #3
 sta lat_score_n
 lda #$10
@byte:
 clc
 adc score_bcd,y
 sta lat_score_tmp
 and #$0f
 cmp #$0a
 lda lat_score_tmp
 bcc @tens
 adc #5                          ; carry set: + 6
@tens:
 cmp #$a0
 bcc @store
 sbc #$a0
 sta score_bcd,y
 iny
 lda #1
 dec lat_score_n
 bne @byte
 lda #$99
 dey
 sta score_bcd,y
 dey
 sta score_bcd,y
 dey
@store:
 sta score_bcd,y
 rts

; Pilot X (kept): a higher score becomes the record. From the top byte, the
; first byte that differs decides; bytes above it are equal, so only that
; byte and the ones below it are copied.
lat_record:
 txa
 pha
 jsr lat_score_at
 iny
 iny
 ldx #2
@compare:
 lda score_bcd,y
 cmp high_bcd,x
 bcc @done
 bne @copy
 dey
 dex
 bpl @compare
 bmi @done
@copy:
 lda score_bcd,y
 sta high_bcd,x
 dey
 dex
 bpl @copy
@done:
 pla
 tax
 rts

; Pilot X (kept): the MSX extra life (p00:5970-59C7): the next one is 100 000
; points above the last (p00:5988 adds $10 to the score's 10 000 byte), up
; to 99 lives. lat_extend is that 100 000 in BCD, byte 2 of the score. The
; Nemesis 3 has the same rule: the first at $10 in its 10 000 byte (p00:48B1),
; $10 more each time (p00:4943), no more past 99 lives (p00:497B).
lat_extend_check:
 jsr lat_score_at
 lda score_bcd+2,y
 cmp lat_extend,x
 bcc @done
 lda lat_extend,x
 clc
 adc #1
 sta lat_score_tmp
 and #$0f
 cmp #$0a
 lda lat_score_tmp
 bcc @store
 adc #5
@store:
 sta lat_extend,x
 lda lat_lives,x
 cmp #99
 bcs @done
 inc lat_lives,x
 txa
 pha
 jsr lat_panel_build             ; the lives on row 6
 pla
 tax
@done:
 rts

; Row 7 columns 5-29 for gofer_hud_upload: the first pilot's score and
; the record over the template line, in both chapters. X is not kept.
lat_score_text:
 ldx #24
@copy:
 lda lat_panel_line+3,x
 sta lat_score_row,x
 dex
 bpl @copy
 ldy #0
 ldx #2
@score:
 lda score_bcd,x
 jsr @pair
 dex
 bpl @score
 ldy #18
 ldx #2
@high:
 lda high_bcd,x
 jsr @pair
 dex
 bpl @high
 lda #0
 sta lat_score_dirty
 lda #$e5                        ; row 7 from column 5, 25 tiles
 sta lat_text_at
 lda #25
 sta lat_text_end
 lda #1
 sta gofer_hud_pending
 rts
@pair:
 pha
 lsr a
 lsr a
 lsr a
 lsr a
 ora #$c0
 sta lat_score_row,y
 pla
 and #$0f
 ora #$c0
 sta lat_score_row+1,y
 iny
 iny
 rts
