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

; Salamander weapons of the MSX. Stage 1: the gauge. Each 0x29 capsule moves the pilot's box along (p02:97EB, in bank 36's
; lat_collect); button A activates it (p02:8934) and the box raises its weapon
; one level with its routine (table p02:8967). Levels as in the MSX record,
; per pilot X at lat_level + 2 * box + X: box 1 speed, 2 NORMAL, 3 missile,
; 4 RIPPLE, 5 LASER, 6 OPTION, 7 F.FIELD; $ff is full. The higher levels
; (TWIN, TRIPLE, HAWK WING, HOWMING, ARMING, METEO, SCREW) need IY+10 of 5
; and more, raised only by the 0x35 capsule, which the port has not: with
; IY+10 at 0 the table p02:8AF6 gives boxes 2 to 5 a single level.

; Once a frame (lat_frame), both pilots: the MSX new ship (p00:5D34) when
; lat_main is 0 (start of the chapter, or the pilot was lost), then button A.
lat_arms_tick:
 lda gofer_on                    ; the Nemesis 3 has its own (gofer_arms.asm)
 bne @done
 ldx two_players
@pilot:
 stx lat_arms_x
 lda lat_main,x
 bne @armed
 jsr lat_arms_reset
@armed:
 lda lat_lives,x
 beq @next
 lda lat_pad,x
 and #$80                        ; A, just pressed
 beq @next
 lda lat_oldpad,x
 and #$80
 bne @next
 lda lat_box,x
 beq @next
 sta lat_arms_box
 asl a
 ora lat_arms_x
 tay                             ; Y = 2 * box + pilot
 lda lat_level,y
 bmi @next                       ; full
 lda #0
 sta lat_box,x
 jsr lat_arms_raise
 inc fx_request+SND_0C           ; the MSX sound 0x0C
 ldx lat_arms_x
@next:
 dex
 bpl @pilot
@done:
 rts

; p00:5D34: the chosen box goes back to the first (if there was one), speed
; and boxes 3-7 to 0, NORMAL full (it is the weapon the ship has).
lat_arms_reset:
 lda lat_box,x
 beq @box
 lda #1
@box:
 sta lat_box,x
 lda #0
 sta lat_sub,x
 sta lat_opts,x
 txa
 ora #2
 tay
 lda #0
@level:
 sta lat_level,y
 iny
 iny
 cpy #16
 bcc @level
 lda #$ff
 sta lat_level+4,x               ; box 2 (NORMAL)
 lda lat_pspeed,x                ; the speed carried in (from Nemesis 2,
 cmp lat_arms_rules              ; or 0 after a loss) is box 1's level
 bcc @speed
 lda #$ff
@speed:
 sta lat_level+2,x
 lda lat_pshield,x               ; a shield carried in fills box 7
 beq @field
 lda #$ff
 sta lat_level+14,x
@field:
 lda lat_arms_rules+4
 sta lat_main,x                  ; IY+40 = 1, NORMAL
 rts

; Box lat_arms_box of pilot X one level up; the routine gets Y = its level
; index and X = the pilot.
lat_arms_raise:
 lda lat_arms_box
 asl a
 tay
 lda lat_arms_routines-1,y
 pha
 lda lat_arms_routines-2,y
 pha
 lda lat_arms_box
 asl a
 ora lat_arms_x
 tay
 rts
lat_arms_routines:
 dw lat_box_speed-1,lat_box_normal-1,lat_box_missile-1,lat_box_ripple-1
 dw lat_box_laser-1,lat_box_option-1,lat_box_field-1

; p02:8977: speed level + 1, full at 7; the speed is the level.
lat_box_speed:
 lda lat_level,y
 clc
 adc #1
 sta lat_pspeed,x
 cmp lat_arms_rules              ; full at 7
 bcc @store
 lda #$ff
@store:
 sta lat_level,y
 rts

; p02:8989 with one level: NORMAL, full; RIPPLE and LASER boxes open again.
lat_box_normal:
 lda lat_arms_rules+4
 bne lat_main_box
; p02:89E9: RIPPLE (IY+40 = 2); NORMAL and LASER boxes open again.
lat_box_ripple:
 lda lat_arms_rules+5
 bne lat_main_box
; p02:8A29: LASER (the table p02:8A4A gives 3); NORMAL and RIPPLE open.
lat_box_laser:
 lda lat_arms_rules+6
lat_main_box:
 sta lat_main,x
 lda #0
 sta lat_level+4,x               ; box 2
 sta lat_level+8,x               ; box 4
 sta lat_level+10,x              ; box 5
 lda #$ff
 sta lat_level,y                 ; the box just raised stays full
 rts

; p02:89D4 with one level: the 2WAY-B missile (IY+41 = 1), full.
lat_box_missile:
 lda #1
 sta lat_sub,x
 lda #$ff
 sta lat_level,y
 rts

; p02:8A4E: one more option (IY+30); with two pilots the options are counted
; together (0xE60B), up to 4 with one pilot and 3 with two. At the limit the
; box is full, for both pilots.
lat_box_option:
 inc lat_opts,x
 lda lat_opts,x
 sta lat_level,y
 ldy two_players
 beq @one
 clc
 adc lat_opts
 adc lat_opts+1
 sec
 sbc lat_opts,x                  ; the two pilots' options
@one:
 cmp lat_arms_rules+2,y
 bcc @done
 lda #$ff
 sta lat_level+12
 sta lat_level+13
@done:
 rts

; p02:8A87: F.FIELD, full at once; the shield takes ten hits (IY+22).
lat_box_field:
 lda #$ff
 sta lat_level,y
 lda lat_arms_rules+1
 sta lat_pshield,x
 rts

; MSX values, read back by the build against the MSX cartridge: the speed box
; is full at 7 (p02:897D cp 7), F.FIELD takes 10 hits (p02:8A9B), options up to
; 4 with one pilot and 3 with two (p02:8A57 ld c,3 and 8A60 inc c), and the
; main weapons NORMAL 1, RIPPLE 2 and LASER 3 (p02:89B3, 8A06, table 8A4B).
lat_arms_rules:
 db 7,10,4,3
 db 1,2,3
