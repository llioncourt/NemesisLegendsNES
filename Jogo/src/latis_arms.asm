; LATIS_ARMS_BANK (bank 33): a whole 8 KiB code window for the late kernel,
; assembled at $C000 from latis_arms to latis_arms_end (the last section of
; flight.asm). The late kernel (latis.asm, bank 36 at $A000) maps it the way it
; maps the score bank:
;  lda #LATIS_ARMS_BANK
;  sta $9000
;  jsr a routine of this file
; build.py stops if latis_arms_end passes $E000, and reports the free bytes in
; prg_space.latis_arms. The bank is not data storage (BankData skips its slot),
; so tables made by build.py for this code go in an include of this file.
