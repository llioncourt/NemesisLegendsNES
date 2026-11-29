; Cross a continuous belt of stars while the old terrain exits to the left.
; All nametable writes are made through the normal NMI/ready handshake.
flow_depart:
 lda #1
 sta flow_state
 lda #0
 sta flow_travel
 sta flow_travel_hi
 sta flow_dirty
 sta flow_star_phase
 lda visible_nt
 asl a
 asl a
 asl a
 asl a
 asl a
 sta flow_phys
 lda visible_scroll
 and #7
 sta flow_fine
 lda visible_scroll
 lsr a
 lsr a
 lsr a
 ora flow_phys
 sta flow_phys
 rts

flow_approach:
 lda #0
 sta flow_travel
 sta flow_travel_hi
 sta flow_fine
 sta flow_next
 lda field_bias
 eor #32
 sta flow_phys
 ldx #31
@ink:
 lda scene_palette,x
 sta upload_palette,x
 dex
 bpl @ink
 lda #1
 sta palette_pending
 jmp flow_regs

flow_scroll:
 jsr flow_fortress_dissolve
 lda flow_travel_hi
 beq @motion
 lda flow_state
 cmp #2
 beq @arrived
 lda flow_travel
 cmp #8
 bcc @motion
 jmp flow_mount
@arrived:
 lda #0
 sta flow_state
 jmp flow_arrived
@motion:
 ; Accelerate as we leave the old arena and return to field speed on arrival.
 lda #4
 sta flow_step
 lda flow_state
 cmp #1
 bne @incoming
 lda flow_travel_hi
 bne @advance
 lda flow_travel
 cmp #8
 bcc @one
 cmp #24
 bcs @advance
 bcc @two
@incoming:
 lda flow_travel
 cmp #232
 bcc @advance
 cmp #248
 bcc @two
@one:
 lda #1
 bne @speed
@two:
 lda #2
@speed:
 sta flow_step
@advance:
 lda flow_phys
 sta flow_old_left
 jsr flow_right
 sta flow_old_right
 lda flow_star_phase
 clc
 adc flow_step
 sta flow_star_phase
 lda flow_travel
 clc
 adc flow_step
 sta flow_travel
 bcc @fine
 inc flow_travel_hi
@fine:
 lda flow_fine
 clc
 adc flow_step
 cmp #8
 bcc @within
 sbc #8
 inc flow_phys
 ldx flow_phys
 cpx #64
 bcc @within
 ldx #0
 stx flow_phys
@within:
 sta flow_fine
 jsr flow_regs
 jsr flow_right
 cmp flow_old_right
 beq @left
 ldx flow_state
 cpx #2
 beq @stream
 ldx flow_dirty
 sta flow_erase_col,x
 inc flow_dirty
@left:
 lda flow_phys
 cmp flow_old_left
 beq @done
 lda flow_state
 cmp #1
 bne @done
 ldx flow_dirty
 lda flow_old_left
 sta flow_erase_col,x
 inc flow_dirty
@done:
 rts
@stream:
 lda flow_next
 sta world
 lda #0
 sta world_hi
 inc flow_next
 jmp flow_column

flow_right:
 ldx flow_fine
 cpx #1
 lda flow_phys
 adc #31
 and #63
 rts
flow_regs:
 lda flow_phys
 asl a
 asl a
 asl a
 ora flow_fine
 sta ppu_scroll
 lda flow_phys
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 sta ppu_nt
 rts

flow_fortress_dissolve:
 lda flow_state
 cmp #1
 bne @done
 lda room
 cmp #7
 beq @fortress
 cmp #6
 bne @done
@fortress:
 lda boss
 cmp #4
 bne @done
 lda flow_travel_hi
 bne @last
 lda flow_travel
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 tax
 jmp @page
@last:
 ldx #7
@page:
 lda room
 cmp #7
 bne @install
 txa
 clc
 adc #8
 tax
@install:
 lda dissolve_chr,x
 sta bg_page
 sta bg_tail_base
@done:
 rts

flow_draw_stars:
 ldx #31
@star:
 txa
 asl a
 asl a
 asl a
 sec
 sbc flow_star_phase
 sta flow_star_x
 clc
 adc #3
 bcs @skip
 ldy flow_state
 dey
 beq @departing
 ldy flow_travel_hi
 bne @skip
 clc
 adc flow_travel
 bcs @skip
 bcc @show
@departing:
 ldy flow_travel_hi
 bne @show
 clc
 adc flow_travel
 bcc @skip
@show:
 lda oam_full
 bne @done
 ldy oam_pos
 lda flow_star_y,x
 sta $0200,y
 lda #FLOW_STAR_TILE
 sta $0201,y
 lda #0
 sta $0202,y
 lda flow_star_x
 sta $0203,y
 tya
 clc
 adc #4
 sta oam_pos
 bne @skip
 inc oam_full
 rts
@skip:
 dex
 bpl @star
@done:
 rts
