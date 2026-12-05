; Runs once, from fixed PRG, when the existing V5 menu accepts A/Start.
 base $fb00
 sei
 lda #0
 sta $f000
 sta $2000
 sta $2001
 sta $4015
 sta $4010
 ldy $06               ; V5 menu 0 = New Game, 1 = Continue
 ldx #$ff
 txs                   ; leave the V5 interrupt and foreground stacks
 lda #$c0              ; vertical mirroring, PRG RAM writable, mute FM at entry
 sta $e000
 lda #3
 sta $8000             ; shared OAM, room directories, movement tables
 lda #4
 sta $8010             ; game at $A000, game NMI at $A047
 jmp $a000

; Both flight windows stay mapped during this native copy. X restores the
; caller's $C000 bank before RTS. Y counts down from length minus one.
 pad $fb29,$ff
fixed_far_copy:
 sta $9000
@copy:
 lda ($88),y
 sta ($8a),y
 dey
 bpl @copy
 stx $9000
 rts

; The title IRQ and music share the V5 presentation. Queue the cursor sound
; here and submit it from the music foreground; its sequencer is not reentrant.
 pad $fb40,$ff
title_cursor:
 lda $05
 and #8
 beq @down
 lda #0
 beq @choose
@down:
 lda $05
 and #4
 beq @select
 lda #1
 bne @choose
@select:
 lda $05
 and #$20
 beq @done
 lda $06
 eor #1
@choose:
 cmp $06
 beq @done
 sta $06
 lda #1
 sta $02fd                ; tile byte of hidden title sprite 63
@done:
 rts

 pad $fb70,$ff
title_audio:
 lda $02fd
 cmp #1
 bne @music
 ldx #0
 stx $02fd
 jsr $803d                ; Gradius II request $01, a seven-tick noise click
@music:
 jmp $81f8
