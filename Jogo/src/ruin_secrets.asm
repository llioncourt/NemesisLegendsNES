secret_column_banked:
 lda room
 cmp #P6_ROOM
 bcc @earlier
 cmp #P6_ROOM+2
 bcs @done
 sec
 sbc #P6_ROOM
 tax
 lda distance_hi
 cmp cr_gate_hi,x
 bne @done
 lda distance
 cmp cr_gate_lo,x
 bne @done
 lda cr_gate_y,x
 jmp @arm
@earlier:
 cmp #P3_ROOM
 bne @old
 lda distance_hi
 cmp #P3_GATE_HI
 bne @done
 lda distance
 cmp #P3_GATE_LO
 bne @done
 lda #P3_GATE_Y
@arm:
 sta secret_y
 lda #1
 sta secret_kind
 lda #248
 sta secret_x
@done:
 rts
@old:
 ldx #5
@search:
 lda gate_room,x
 cmp room
 bne @next
 lda gate_col_lo,x
 cmp distance
 bne @next
 lda gate_col_hi,x
 cmp distance_hi
 bne @next
 lda gate_kind,x
 sta secret_kind
 lda gate_y,x
 sta secret_y
 lda gate_spawn_x
 sta secret_x
 rts
@next:
 dex
 bpl @search
 rts

; The target is deliberately invisible, exactly as in p03:$B06A..$B0DC.
secret_contact_banked:
 lda death
 ora secret_run
 beq @check
 rts
@check:
 lda secret_kind
 bne @armed
 rts
@armed:
 lda shipy
 sec
 sbc secret_y
 clc
 adc #8
 ldx room
 cpx #P6_ROOM
 bcs @sequel_height
 cpx #P3_ROOM
 bne @original_height
@sequel_height:
 cmp #P3_GATE_HEIGHT
 jmp @vertical
@original_height:
 cmp #16
@vertical:
 bcs @done
 lda shipx
 sec
 sbc secret_x
 cmp #16
 bcs @done
 ldx room
 cpx #P6_ROOM
 bcs @open
 cpx #P3_ROOM
 beq @open
 cpx #1
 beq @open
 cpx #2
 beq @open
 cpx #6
 beq @open
 ldy player
 lda last_secret_type,y
 cmp secret_kind
 beq @done
 lda secret_kind
 sta last_secret_type,y
 lda #0
 sta secret_kind
 lda secret_visits,y
 clc
 adc #1
 sta secret_visits,y
 cmp #3
 bcc @done
 lda #0
 sta secret_visits,y
@open:
 lda exit_bonus,x
 cmp #$ff
 beq @done
 sta next_room
 lda gate_wait
 cpx #P6_ROOM
 bcs @sequel_delay
 cpx #P3_ROOM
 bne @delay
@sequel_delay:
 lda #64
@delay:
 sta secret_wait
 lda #1
 sta secret_run
 lda #0
 sta secret_kind
 sta boss
 sta laser_on
 sta group_left
 sta capsule
 ldx #11
@clear:
 sta enemy,x
 dex
 bpl @clear
@done:
 rts

secret_drift_banked:
 lda secret_kind
 beq @done
 lda secret_x
 sec
 sbc #8
 sta secret_x
 bcs @done
 lda #0
 sta secret_kind
@done:
 rts

