; The four item assignments come from p00:587A. The mixed cartridge condition
; preserves item 1. Its native proximity test activates the Crystal Breeze.
lat_inventory=$7350
lat_relic_seed=lat_inventory+11
lat_taken=lat_inventory+12
lat_journal_slot=$7360
lat_journal_sum=$7361
lat_journal_last=$7362
lat_hidden_item=$7363
lat_hidden_x=$7364
lat_hidden_y=$7365
lat_hidden_slot=$7366
lat_hidden_index=$7367
lat_hidden_last=$7368

lat_pilot_inventory:
 lda gofer_on
 and gofer_reentry
 beq @stored
 rts
@stored:
 lda #FLOW_BANK
 sta $9000
 jmp lat_read_state

lat_hidden_tick:
 lda lat_motion
 beq @check
 lda lat_hidden_item
 beq @search
 lda axis
 bne @vertical
 lda lat_hidden_x
 sec
 sbc #8
 sta lat_hidden_x
 bcs @check
 bcc @gone
@vertical:
 lda lat_hidden_y
 clc
 adc #8
 sta lat_hidden_y
 cmp lat_draw_limit              ; the window's bottom (208 in vertical fields)
 bcs @gone
@check:
 jmp @contact
@gone:
 lda #0
 sta lat_hidden_item
@search:
 ldx #0
 ldy #4
 lda lat_stage
 cmp #3
 beq @bounds
 ldx #4
 ldy #8
 cmp #5
 beq @bounds
 cmp #6
 bne @none
 ldx #8
 ldy #9
@bounds:
 sty lat_hidden_last
@site:
 lda lat_scroll
 cmp lat_hidden_lo,x
 bne @next
 lda lat_scroll+1
 cmp lat_hidden_hi,x
 beq @found
@next:
 inx
 cpx lat_hidden_last
 bcc @site
@none:
 rts
@found:
 stx lat_hidden_index
 lda lat_hidden_slots,x
 sta lat_hidden_slot
 tax
 lda lat_hidden_bit,x
 ldy lat_hidden_byte,x
 and lat_taken,y
 bne @none
 cpx #9
 beq @fifth
 lda lat_relic_seed
 asl a
 asl a
 asl a
 clc
 adc lat_relic_seed
 adc lat_hidden_slot
 tax
 lda lat_hidden_seed,x
 beq @done
 bne @save
@fifth:
 lda #5
@save:
 sta lat_hidden_item
 ldx lat_hidden_index
 lda lat_hidden_cross,x
 ldx axis
 bne @from_top
 sta lat_hidden_y
 lda #248
 sta lat_hidden_x
 bne @contact
@from_top:
 sta lat_hidden_x
 lda #0
 sta lat_hidden_y
@contact:
 lda lat_hidden_item
 beq @done
 ldy two_players
@pilot:
 lda lat_lives,y
 beq @another
 lda lat_shipx,y
 sec
 sbc lat_hidden_x
 clc
 adc #12
 cmp #17
 bcs @another
 lda lat_shipy,y
 sec
 sbc lat_hidden_y
 clc
 adc #12
 cmp #17
 bcs @another
 ldx lat_hidden_slot
 lda lat_hidden_bit,x
 ldy lat_hidden_byte,x
 ora lat_taken,y
 sta lat_taken,y
 lda lat_hidden_item
 tax
 lda #0
 sta lat_hidden_item
 cpx #1
 bne @clue
 inc lat_prophecy
 bne @sound
@clue:
 cpx #5
 bne @sound
 inc lat_level_flags
@sound:
 inc fx_request+SND_07
 rts
@another:
 dey
 bpl @pilot
@done:
 rts
lat_hidden_bit:
 db 1,2,4,8,16,32,64,128,1,2
lat_hidden_byte:
 db 0,0,0,0,0,0,0,0,1,1
