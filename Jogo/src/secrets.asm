; MSX p00:$45F5..$4692. At entry the 32 visible columns are numbered 0..31.
native_distance:
 clc
 lda cam
 adc #31
 sta distance
 lda cam_hi
 adc #0
 sta distance_hi
 rts

secret_column:
 lda #P3_BANK
 sta $9000
 jmp secret_column_banked
secret_contact:
 lda #P3_BANK
 sta $9000
 jmp secret_contact_banked
secret_drift:
 lda #P3_BANK
 sta $9000
 jmp secret_drift_banked

run_secret:
 lda secret_wait
 beq @rush
 dec secret_wait
 rts
@rush:
 lda #0
 sta fine
 inc cam
 bne @position
 inc cam_hi
@position:
 jsr native_distance
 jsr queue_leading_column
 jsr scroll_regs
 ldx room
 lda distance_hi
 cmp bonus_end_hi,x
 bcc @done
 bne @arrive
 lda distance
 cmp bonus_end_lo,x
 bcc @done
@arrive:
 lda #1
 sta advance
@done:
 rts

queue_leading_column:
 ; Preload the first tile just beyond the viewport for the next fine scroll.
 clc
 lda distance
 adc #1
 sta world
 lda distance_hi
 adc #0
 sta world_hi
 jsr prepare_column
 lda #1
 sta column_flag
 rts
