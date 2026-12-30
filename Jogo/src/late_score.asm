; Late kernel scoring entries at $8000 (bank 3, mapped in the Salamander and
; in the Nemesis 3), out of the full banks 35 and 36. Main thread only: the
; NMI never comes here, and the Nemesis 3 lends $8000 to bank 2 only inside
; its own calls (fly-by stars, films).

GOFER_PARTS_BOSS=14              ; MSX boss 0x0E (stage 7): three parts

; Nemesis 3 points of the MSX, one pilot, units of 100 points (lat_points),
; read back by hud_audit against the cartridge: an enemy shot down, or taken
; by the blue capsule, 1 (p01:6533); the red and the blue capsule 5
; (p01:6A0D, p01:6A22); a boss 100 (p01:6BCD), except boss 0x0E (p01:6BC2),
; whose three parts give 100 each (p05:BC40). X and the pilot's other
; values are kept.
gofer_kill_score:
 lda #LAT_KILL
 jmp gofer_score
gofer_capsule_score:
 lda #LAT_CAPSULE
gofer_score:
 stx lat_score_tmp
 tax
 ldy #0
 jsr lat_gain
 ldx lat_score_tmp
 rts

; A boss beaten (lat_part_hit, bank 36). Salamander: to the pilot of the
; shot, the stage 7 core 500 (bosses 9 and 10).
lat_boss_score:
 lda gofer_on
 bne @gofer
 ldy lat_cursor
 lda lat_owner,y
 tay
 ldx #LAT_BOSS
 lda lat_boss_id
 cmp #9
 bcc @award
 ldx #LAT_CORE
@award:
 jmp lat_gain
@gofer:
 lda lat_boss_id
 cmp #GOFER_PARTS_BOSS
 bne gofer_boss_score
 rts

; A boss part destroyed (lat_part_hit, bank 36), X = the part, kept. Only
; boss 0x0E scores its parts; the Salamander has no boss 14.
lat_part_score:
 lda lat_boss_id
 cmp #GOFER_PARTS_BOSS
 bne lat_score_none
gofer_boss_score:
 lda #LAT_BOSS
 jmp gofer_score
lat_score_none:
 rts

; The end of gofer_prepare_hud (bank 35), after the copy of the marked slot's
; name into gofer_hud_text. The approved Nemesis 3 panel shows the name on
; row 5 (line 216) and the score line on row 7 (line 232). Both share the
; buffer: the name goes first, and the score line is built again after its
; upload (lat_score_tick waits for it).
gofer_name_ready:
 lda #$a7                        ; page B row 5, column 7
 sta lat_text_at
 lda #18
 sta lat_text_end
 sta lat_score_dirty
 sta gofer_hud_pending
 rts
