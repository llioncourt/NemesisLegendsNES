; Salamander and Nemesis 3 field start code at $C000 in ACTOR_BANK
; (LATE_WINDOW_BANK), out of the full bank 36: the screen values of the
; field and the panel rows. lat_prime calls both.

; Rows drawn from the map: the MSX window (21 or 22), or 26 in the vertical
; Salamander fields, where the map itself fills the screen down to line 207.
; The first raster split ends that window; the second shows the panel.
; Per screen: window rows, VBlank latch to two lines before the first split
; (237 - 8 * rows), latch from there to the panel split, page B row below
; the window (* 8 and * 32), the two waits into the horizontal blank
; (measured in the I/O log) and the panel's page B address. The Salamander
; shows page B row 5 at lines 208-223 (the field's empty cell, then blank
; patterns) and splits in line 215; the Nemesis 3, whose window ends at
; 175, keeps rows 0-3 for the floor and splits in line 207 to rows 4-7.
; Columns: Salamander, vertical Salamander, Nemesis 3.
lat_window:
 ldx #2
 lda gofer_on
 bne @copy
 ldx axis
@copy:
 ldy #0
@value:
 lda lat_window_table,x
 sta lat_window_rows,y
 inx
 inx
 inx
 iny
 cpy #12
 bne @value
 rts
lat_window_table:
 db 21,26,22
 db 237-8*21,237-8*26,237-8*22
 db 41+8*21,41+8*26,256-31
 db 0,8*5,0
 db 0,32*5,0
 db LAT_WAIT_EXT,LAT_WAIT_EXT,GOFER_WAIT_EXT
 db LAT_WAIT_PANEL,LAT_WAIT_PANEL,GOFER_WAIT_PANEL
 db $a0,$a0,$80
 ; Enemies leave at the bottom of the window. The MSX window ends at 168
 ; (drawn above 168, removed at 176); in vertical Salamander fields the
 ; window shows the map down to line 207, so they go on to the screen edge
 ; (owner's decision, 22/12/2026).
 db 168,208,168
 db 176,216,176
 ; Row 7 text that gofer_hud_upload sends: Salamander, the score line from
 ; column 5 (25 tiles); Nemesis 3, the marked slot's name from column 7.
 db $e5,$e5,$e7
 db 0,0,18                       ; Salamander: lat_score_text sets 25


; Page B, as the Nemesis screen: rows 0-4 continue the floor below the map
; window (lines 168-207), row 5 is blank, row 6 holds the lives and the
; meter (line 224) and row 7 the score line (line 232), in Gradius II tiles.
; The Salamander score line: "1P" here, the rest from lat_score_text (the
; first lat_score_tick of the field), sent by gofer_hud_upload.
lat_meter:
 lda gofer_on
 bne @footer_attrs
 lda lat_stage                   ; the first field starts the MSX gauge
 cmp #1
 bne @gauge
 lda #0
 sta lat_main
 sta lat_main+1
 sta lat_box
 sta lat_box+1
@gauge:
 lda score_bcd+2                 ; the next extra life of each pilot: the
 jsr @next                       ; 100 000 points above the score of now
 sta lat_extend
 lda score_bcd+5
 jsr @next
 sta lat_extend+1
 lda #0
 sta lat_score_row               ; until the line is built, one blank tile
 inc lat_score_dirty
 jsr lat_panel_build
 jsr gofer_hud_upload
 lda #$83
 sta $e000
 lda #$20
 sta $2006
 lda #$e2
 sta $2006
 lda #$c1                        ; 1P
 sta $2007
 lda #$d9
 sta $2007
@footer_attrs:
 lda #$23
 sta $2006
 lda #$c8
 sta $2006
 ldx #8
 lda #$f0                       ; rows 6 and 7 use the panel palette
@color:
 sta $2007
 dex
 bne @color
 rts
@next:                           ; A + 1 in BCD
 clc
 adc #1
 tay
 and #$0f
 cmp #$0a
 tya
 bcc @done
 adc #5
@done:
 rts
