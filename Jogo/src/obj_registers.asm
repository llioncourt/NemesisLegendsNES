; Reuse the fixed-bank space vacated by the V5 NMI. The original IRQ's
; absolute tail jump to $E2F2 remains in place.
 base $e247
 jsr physical_obj_page
 sta $c000
 inx
 jsr physical_obj_page
 sta $c010
 inx
 jsr physical_obj_page
 sta $d000
 inx
 jsr physical_obj_page
 sta $d010
 rts
physical_obj_page:
 cpx #OBJ_FIRST
 bcc @identity
 cpx #OBJ_END
 bcs @identity
 lda obj_page_map-OBJ_FIRST,x
 rts
@identity:
 txa
 rts
 include "obj_registers.inc"
