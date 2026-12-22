; The resident loader can change $C000 while the code owning the story is banked out.
; The ending's debris slots are no longer live during the following chapter.
brief_ptr=$88
brief_patch_ptr=$8a
brief_scene=$600
brief_clock=$601
brief_target=$603
brief_visible=$604
brief_pending=$605
brief_patch_page=$606
brief_count=$607
brief_commit=$608
brief_last=$609
brief_new_palette=$610
brief_buffer=$630
brief_ship_x=$60a
brief_ship_anchor=$60b

brief_load:
 tax
 lda #0
 sta bridge_dirty
 sta bridge_age
 sta brief_chart_count
 sta brief_route_pos
 stx brief_target
 jsr blank_field
 sta ending_patch
 sta brief_pending
 sta brief_count
 sta brief_commit
 sta brief_visible
 lda #$80
 sta $e000
 lda brief_lo,x
 sta brief_ptr
 lda brief_hi,x
 sta brief_ptr+1
 lda brief_chr,x
 sta $a000
 clc
 adc #1
 sta $a010
 adc #1
 sta $b000
 adc #1
 sta $b010
 lda #BRIEF_OBJ
 sta $c000
 lda #BRIEF_OBJ+1
 sta $c010
 lda #BRIEF_OBJ+2
 sta $d000
 lda #BRIEF_OBJ+3
 sta $d010
 ldy brief_scene
 lda brief_ship_y,y
 sta brief_ship_anchor
 lda #128
 cpy #3
 bne @center
 lda #132
@center:
 sta brief_ship_x
 lda brief_bank,x
brief_transfer:
 sta $9000
 lda brief_ptr+1
 pha
 lda brief_ptr
 pha
 lda #$20
 jsr brief_copy_table
 lda cin_preview
 beq @two_tables
 pla
 pla
 jmp @ink
@two_tables:
 pla
 sta brief_ptr
 pla
 sta brief_ptr+1
 lda #$24
 jsr brief_copy_table
@ink:
 lda ending_mode
 cmp #9
 bne @palette
 lda #FLOW_BANK
 sta $9000
 jsr cin_first_pose
 sta $9000
@palette:
 bit $2002
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 ldy #0
@bg_palette:
 lda (brief_ptr),y
 sta $2007
 iny
 cpy #16
 bne @bg_palette
 ldx #0
@obj_palette:
 lda sprite_palettes,x
 sta $2007
 inx
 cpx #16
 bne @obj_palette
 lda ending_mode
 cmp #9
 beq @dma
 lda #0
 sta oam_pos
 sta oam_full
 lda brief_ship_anchor
 beq @clear_oam
 sta obj_y
 lda brief_ship_x
 sta obj_x
 lda player
 clc
 adc #BRIEFING_SHIP_POSE
 jsr draw_shape
@clear_oam:
 ldx oam_pos
 lda #$ff
@hide:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @hide
@dma:
 lda #0
 sta $2003
 lda #2
 sta $4014
 lda #END_CODE_BANK
 sta $9000
 bit $2002
 lda #0
 sta $2005
 sta $2005
 lda #1
 sta room_loaded
 sta ready
 lda #$a0
 sta $2000
 sec
 rts

; Copy an event into RAM before restoring the $C000 window for the sequencer.
; A score bank keeps its token table at $C000 (score_phrases.py): duration,
; pitch and, for the SCC+ arrangements, instrument and noise pages. Tokens
; $01-$FE read the table, $FF (duration 0) precedes a literal event and $00 a
; control word. $C100 is $80 in four-page banks; $C000 is the literal stride.
fm_read_event:
 lda fm_lowpos,x
 sta brief_ptr
 lda fm_highpos,x
 sta brief_ptr+1
 lda fm_bank,x
 sta $9000
 ldy #0
 lda (brief_ptr),y
 beq @loop
 tay
 lda $c000,y
 beq @literal
 sta fm_event
 lda $c100,y
 sta fm_pitch
 bit $c100
 bpl @token
 lda $c200,y
 sta kgc_patch
 lda $c300,y
 sta kgc_noise
@token:
 inc fm_lowpos,x
 bne @return
 inc fm_highpos,x
 bne @return
@literal:
 ldy #1
 lda (brief_ptr),y
 sta fm_event
 iny
 lda (brief_ptr),y
 sta fm_pitch
 bit $c100
 bpl @stride
 iny
 lda (brief_ptr),y
 sta kgc_patch
 iny
 lda (brief_ptr),y
 sta kgc_noise
@stride:
 lda $c000
 clc
 adc fm_lowpos,x
 sta fm_lowpos,x
 bcc @return
 inc fm_highpos,x
 bne @return
@loop:
 sta fm_event
 iny
 lda (brief_ptr),y
 sta fm_pitch
 iny
 lda (brief_ptr),y
 ldy #END_CODE_BANK
 sty $9000
 jmp fm_control
@return:
 lda #END_CODE_BANK
 sta $9000
 rts

brief_copy_table:
 bit $2002
 sta $2006
 lda #0
 sta $2006
 ldy #0
@pair:
 jsr brief_byte
 tax
 beq @done
 bmi @literal
 jsr brief_byte
@run:
 sta $2007
 dex
 bne @run
 jmp @pair
@literal:
 and #$7f
 tax
 inx
@copy:
 jsr brief_byte
 sta $2007
 dex
 bne @copy
 jmp @pair
@done:
 rts
brief_byte:
 lda (brief_ptr),y
 inc brief_ptr
 bne @done
 inc brief_ptr+1
@done:
 rts

brief_queue:
 tax
 stx brief_target
 lda brief_patch_lo,x
 sta brief_patch_ptr
 lda brief_patch_hi,x
 sta brief_patch_ptr+1
 lda brief_patch_bank,x
 sta brief_patch_page
 sta $9000
 ldy #0
 lda (brief_patch_ptr),y
 sta brief_pending
 ldx #0
@pal:
 iny
 lda (brief_patch_ptr),y
 sta brief_new_palette,x
 inx
 cpx #16
 bne @pal
 lda #17
 jsr brief_consume
brief_fill:
 lda brief_patch_page
 sta $9000
 lda brief_pending
 ldx bridge_dirty
 beq @standard_limit
 cmp #25
 bcc @limit
 lda #24                 ; reserve OAM DMA time in the moving chapter title
 bne @limit
@standard_limit:
 cmp #33
 bcc @limit
 lda #32
@limit:
 sta brief_count
 tax
 ldy #0
@copy:
 lda (brief_patch_ptr),y
 sta brief_buffer,y
 iny
 lda (brief_patch_ptr),y
 sta brief_buffer,y
 iny
 lda (brief_patch_ptr),y
 sta brief_buffer,y
 iny
 dex
 bne @copy
 tya
 jsr brief_consume
 lda brief_pending
 sec
 sbc brief_count
 sta brief_pending
 bne @restore
 lda #1
 sta brief_commit
@restore:
 lda #END_CODE_BANK
 sta $9000
 rts

brief_consume:
 clc
 adc brief_patch_ptr
 sta brief_patch_ptr
 bcc @same_bank
 inc brief_patch_ptr+1
@same_bank:
 rts

; At most 32 cell writes per VBlank. Update the invisible nametable and flip
; only when the whole delta and its palette have been written.
brief_nmi:
 lda ready
 beq @hold_oam
 lda bridge_dirty
 beq @hold_oam
 lda #0
 sta bridge_dirty
 sta $2003
 lda #2
 sta $4014
@hold_oam:
 lda ready
 beq @hold_chart
 ldx brief_chart_count
 beq @hold_chart
 bit $2002
 ldy #0
@chart_cell:
 lda brief_buffer,y
 sta $2006
 iny
 lda brief_buffer,y
 sta $2006
 iny
 lda brief_buffer,y
 sta $2007
 iny
 dex
 bne @chart_cell
 stx brief_chart_count
@hold_chart:
 bit $2002
 lda ready
 beq @scroll
 lda brief_count
 beq @scroll
 lda brief_visible
 eor #1
 ldx cin_preview
 beq @shadow
 lda #0
@shadow:
 asl a
 asl a
 sta brief_last
 ldx brief_count
 ldy #0
@cells:
 lda brief_buffer,y
 ora brief_last
 sta $2006
 iny
 lda brief_buffer,y
 sta $2006
 iny
 lda brief_buffer,y
 sta $2007
 iny
 dex
 bne @cells
 stx brief_count
 lda brief_commit
 beq @scroll
 stx brief_commit
 lda #$3f
 sta $2006
 stx $2006
@colors:
 lda brief_new_palette,x
 sta $2007
 inx
 cpx #16
 bne @colors
 lda brief_visible
 eor #1
 ldx cin_preview
 beq @flip
 lda #0
@flip:
 sta brief_visible
@scroll:
 bit $2002
 lda brief_visible
 ora #$a0
 sta $2000
 lda #0
 sta $2005
 sta $2005
 sta ready
 lda #$1e
 sta $2001
 rts
