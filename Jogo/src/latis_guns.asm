; Salamander guns (MSX type 1 of the first event list, fields 1 and 2) turn the
; barrel to the pilot. In LATIS_ARMS_BANK at $C000; lat_frame calls
; lat_guns_aim once a frame, after lat_actors and before lat_oam.
;
; Every 4 frames the MSX gun takes the angle to the pilot (p02:80E9 calls
; p02:80AC): p01:7594 looks up a 16 x 16 table of 16-pixel cells, |dx| / 16 by
; |dy| / 16 (p01:763A), and adds the quadrant; p02:80B5 turns it a quarter in
; horizontal fields, folds it and cuts it at 0x2A and 0x54 into the aim 2, 1 or
; 0, added to the drawing of side and colour (p02:80D0, table p02:81AE).
; lat_gun_aims (latis_art.gun_aim_table, read back from the cartridge) keeps the
; aim of each cell for the four cases, two bits each:
;  case 0 horizontal field, pilot right of the gun   (aim 2 or 1)
;  case 1 horizontal field, pilot left               (aim 0 or 1)
;  case 2 vertical field, pilot below                (aim 2 or 1)
;  case 3 vertical field, pilot above                (aim 0 or 1)
; The pose is 3 * (event byte >> 5) + aim (latis_art.gun_poses), kept in
; lat_phase, which lat_draw_actors reads for type 1. The port's guns shoot at
; pilot 1 (lat_enemy_fire), so they aim at pilot 1.
; The first aim comes on the gun's first frame (age 1): the MSX starts at aim 0
; and turns within 4 frames, while the gun is still at the edge of the screen.
lat_guns_aim:
 lda gofer_on
 bne @done
 ldx #11
@actor:
 lda lat_kind,x
 cmp #1
 bne @next
 lda lat_age,x
 and #3
 cmp #1
 bne @next
 ldy #0                          ; Y: +1 pilot left, +2 pilot above
 lda lat_shipx
 sec
 sbc lat_ax,x                    ; p01:75B9
 bcs @dx
 eor #$ff
 adc #1                          ; |dx| (carry is clear here)
 iny
@dx:
 and #$f0
 sta lat_sel                     ; |dx| / 16 * 16 (p01:75C5)
 lda lat_shipy
 sec
 sbc lat_ay,x                    ; p01:75C8
 bcs @dy
 eor #$ff
 adc #1
 iny
 iny
@dy:
 lsr a
 lsr a
 lsr a
 lsr a
 ora lat_sel
 sta lat_sel                     ; the cell (p01:75E6)
 tya
 lsr a                           ; A = 1 pilot above, C = 1 pilot left
 ldy axis
 bne @height
 lda #0
 rol a                           ; horizontal fields: case 0 or 1
 bpl @case
@height:
 ora #2                          ; vertical fields: case 2 or 3
@case:
 ldy lat_sel
 sta lat_sel
 lda lat_gun_aims,y
 ldy lat_sel
 beq @aim
@shift:
 lsr a
 lsr a
 dey
 bne @shift
@aim:
 and #3
 sta lat_sel                     ; aim 0-2
 lda lat_face,x
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 and #3
 sta lat_cursor                  ; side and colour (p02:8092)
 asl a
 adc lat_cursor
 adc lat_sel
 sta lat_phase,x
@next:
 dex
 bpl @actor
@done:
 rts

 include "latis_guns_tables.inc"
