; RC-758 radar and ending player. The display and the SCC score keep separate
; clocks. The VRC7 IRQ latches are loaded one interrupt ahead, as in V5.
lat_film_mode=$7200
lat_film_id=$7201
lat_film_reveal=$7202
lat_film_timer=$7203
lat_film_tick=$7205
lat_film_song=$7206
lat_film_pc=$7207
lat_film_pb=$7209
lat_film_pages=$7210
lat_irq_total=$7230
lat_irq_first=$7231
lat_irq_second=$7232
lat_irq_index=$7233
lat_view_index=$7234
lat_view_mask=$7235
lat_film_card=$7236
lat_film_directory=$7238
lat_irq_reload=$7240
lat_irq_deck=$7280
lat_irq_mask=$72c0

lat_film_quiet:
 jsr blank_field
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
 lda #0
 sta fm_active
 lda #1
 sta lat_film_mode
 lda #255
 sta lat_film_id
 sta lat_film_reveal
 ldx #0
@hide:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @hide
 lda #0
 sta $2003
 lda #2
 sta $4014
 rts

lat_film_clock:
 lda lat_frames
 cmp lat_film_tick
 beq lat_film_clock
 sta lat_film_tick
 lda music_off
 bne @buttons
 lda #END_CODE_BANK
 sta $9000
 lda lat_film_song
 jsr fm_score_step
@buttons:
 jmp lat_poll_pad

lat_film_vblank:
 ; The first band's pages go in before the IRQ enable. That fixed delay
 ; puts the enable on line 242, so each band interrupt lands two lines
 ; ahead of its band and the raster writes fall in the horizontal blank
 ; before it (latis_story.film_cues).
 ldx #0
 jsr lat_film_chr
 lda #0
 sta $f000
 sta lat_irq_index
 lda lat_irq_first
 sta $e010
 lda #3
 sta $f000
 lda lat_irq_second
 sta $e010
 lda gofer_on
 beq @picture
 lda gofer_oam_ready
 beq @picture
 lda #0
 sta gofer_oam_ready
 sta $2003
 lda #2
 sta $4014
@picture:
 lda #0
 sta $2005
 sta $2005
 lda #$a0
 sta $2000
 lda #$1e
 sta $2001
 rts

lat_film_raster:
 sta $f010
 tya
 pha
 ldx lat_irq_index
 lda lat_irq_reload,x
 sta $e010
 lda lat_irq_deck,x
 bmi @mask
 tax
 jsr lat_film_chr
 ldx lat_irq_index
@mask:
 lda lat_irq_mask,x
 sta $2001
 pla
 tay
 inc lat_irq_index
 lda lat_irq_index
 cmp lat_irq_total
 bcc @next
 lda #0
 sta $f000
@next:
 rts
; Four CHR writes within 16 cycles (Y is lost), so a band switch fits in
; the horizontal blank before the band's first line. Writes on that line
; drew it with the previous band's pages: the dotted lines across the
; pictures.
lat_film_chr:
 lda lat_film_pages,x
 ldy lat_film_pages+1,x
 sta $a000
 sty $a010
 lda lat_film_pages+2,x
 ldy lat_film_pages+3,x
 sta $b000
 sty $b010
 rts

lat_film_get:
 ldy #0
 lda (lat_ptr),y
 inc lat_ptr
 bne @byte
 inc lat_ptr+1
@byte:
 ; N and Z must follow the byte: the packet decoders branch on them
 ; (late_movie_packet, the arena lines). INC left them on the pointer.
 ora #0
 rts

lat_film_shutter:
 cmp lat_film_reveal
 beq @done
 sta lat_film_reveal
 tax
 lda lat_shutter_bank,x
 sta $9000
 lda lat_shutter_lo,x
 sta lat_ptr
 lda lat_shutter_hi,x
 sta lat_ptr+1
 jsr lat_film_get
 sta lat_irq_total
 jsr lat_film_get
 sta lat_irq_first
 jsr lat_film_get
 sta lat_irq_second
 ldx #0
@event:
 jsr lat_film_get
 sta lat_irq_reload,x
 jsr lat_film_get
 sta lat_irq_deck,x
 jsr lat_film_get
 sta lat_irq_mask,x
 inx
 cpx lat_irq_total
 bcc @event
@done:
 rts

; A is the source picture, X the number of visible scanlines per tile.
lat_film_show:
 sta lat_film_card
 txa
 cmp lat_film_reveal
 bne @prepare
 lda lat_film_card
 cmp lat_film_id
 bne @prepare
 rts
@prepare:
 sei
 lda #0
 sta $2000
 sta $f000
 lda lat_film_card
 cmp lat_film_id
 bne @image
 txa
 jsr lat_film_shutter
 jmp @activate
@image:
 sta lat_film_id
 stx lat_view_mask
 ldx #0
 stx $2001
 stx lat_ptr+1
 ; Directory offsets span two pages.
 asl a
 rol lat_ptr+1
 sta lat_ptr
 lda lat_ptr+1
 sta lat_other+1
 lda lat_ptr
 sta lat_other
 asl a
 rol lat_ptr+1
 clc
 adc lat_other
 sta lat_ptr
 lda lat_ptr+1
 adc lat_other+1
 sta lat_ptr+1
 lda lat_ptr
 clc
 adc #<LAT_PICTURE_DIRECTORY
 sta lat_ptr
 lda lat_ptr+1
 adc #>LAT_PICTURE_DIRECTORY
 sta lat_ptr+1
 lda #LAT_PICTURE_BANK
 sta $9000
 ldy #5
@directory:
 lda (lat_ptr),y
 sta lat_film_directory,y
 dey
 bpl @directory
 lda lat_film_directory+3
 sta $9000
 lda lat_film_directory+4
 sta lat_ptr
 lda lat_film_directory+5
 sta lat_ptr+1
 ldy #31
@pages:
 lda (lat_ptr),y
 sta lat_film_pages,y
 dey
 bpl @pages
 ; Disable both interrupts while borrowing the V5 sample bank at $8000.
 lda #2
 sta $8000
 jsr late_movie
 lda #3
 sta $8000
 lda lat_view_mask
 jsr lat_film_shutter
@activate:
 bit $2002
 lda #0
 sta $2005
 sta $2005
 lda lat_frames
 sta lat_film_tick
 cli
 lda #$a0
 sta $2000
 rts

lat_radar:
 jsr lat_film_quiet
 lda #LAT_MUSIC_RADAR
 sta lat_film_song
 lda #0
 sta lat_view_index
 lda #<1800
 sta lat_film_timer
 lda #>1800
 sta lat_film_timer+1
@draw:
 lda lat_remaining
 asl a
 clc
 adc lat_remaining
 adc lat_view_index
 ldx cin_japanese
 beq @page
 adc #24
@page:
 tax
 lda lat_radar_screen,x
 ldx #8
 jsr lat_film_show
@wait:
 jsr lat_film_clock
 sta lat_scratch
 and #$d0
 bne @confirm
 lda lat_film_timer
 bne @down
 dec lat_film_timer+1
@down:
 dec lat_film_timer
 lda lat_film_timer
 ora lat_film_timer+1
 beq @confirm
 lda lat_scratch
 and #12
 beq @wait
 ldy #1
 lda lat_remaining
 cmp #7
 bne @max
 iny
@max:
 lda lat_scratch
 and #8
 beq @next
 dec lat_view_index
 bpl @draw
 sty lat_view_index
 jmp @draw
@next:
 cpy lat_view_index
 beq @wrap
 inc lat_view_index
 jmp @draw
@wrap:
 lda #0
 sta lat_view_index
 jmp @draw
@confirm:
 ldx #0
 ldy lat_view_index
@find:
 lda lat_masks,x
 and lat_remaining
 beq @again
 dey
 bmi @selected
@again:
 inx
 bne @find
@selected:
 txa
 clc
 adc #3
 jmp lat_next_order

lat_ending:
 lda lat_prophecy
 beq @pick
 lda #2
@pick:
 ora cin_japanese
lat_film_preview:
 tax
 lda lat_story_lo,x
 sta lat_film_pc
 lda lat_story_hi,x
 sta lat_film_pc+1
 lda lat_story_bank,x
 sta lat_film_pb
 txa
 lsr a
 tax
 lda lat_ending_music,x
 sta lat_film_song
 jsr lat_film_quiet
@cue:
 lda lat_film_pb
 sta $9000
 lda lat_film_pc
 sta lat_ptr
 lda lat_film_pc+1
 sta lat_ptr+1
 jsr lat_film_get
 cmp #255
 beq @exit
 sta lat_film_card
 jsr lat_film_get
 tax
 jsr lat_film_get
 sta lat_film_timer
 jsr lat_film_get
 sta lat_film_timer+1
 lda lat_ptr
 sta lat_film_pc
 lda lat_ptr+1
 sta lat_film_pc+1
 cpx #16
 bcc @show
 cpx #32
 bne @pilot
 lda lat_level_flags
 and #1
 beq @cue
 bne @normal
@pilot:
 txa
 and #3
 sta lat_scratch
 lda two_players
 beq @one
 lda #2
 bne @matches
@one:
 lda player
@matches:
 cmp lat_scratch
 bne @cue
@normal:
 ldx #8
@show:
 lda lat_film_card
 jsr lat_film_show
@wait:
 jsr lat_film_clock
 ldx cin_preview
 beq @time
 and #$50
 beq @time
 and #$40
 beq @exit
 jmp latis_finish_preview
@time:
 lda lat_film_timer
 bne @low
 dec lat_film_timer+1
@low:
 dec lat_film_timer
 lda lat_film_timer
 ora lat_film_timer+1
 bne @wait
 jmp @cue
@exit:
 lda cin_preview
 beq @complete
 jmp latis_next_preview
@complete:
 lda #35
 jmp gofer_commit
lat_ending_music:
 db LAT_MUSIC_END0,LAT_MUSIC_END1

latis_cinema:
 tay
 ldx #0
 beq latis_old_kernel
latis_next_preview:
 ldx #1
 bne latis_old_kernel
latis_finish_preview:
 ldx #2
latis_old_kernel:
 jsr blank_field
 stx lat_film_card
 ldx #255
 txs
 lda #>(frame_loop-1)
 pha
 lda #<(frame_loop-1)
 pha
 ldx lat_film_card
 lda lat_return_hi,x
 pha
 lda lat_return_lo,x
 pha
 tya
 ldx #4
 jmp latis_switch
lat_return_lo:
 db <(cin_begin_bridge-1),<(theater_next_bridge-1),<(cin_finish_preview_bridge-1)
lat_return_hi:
 db >(cin_begin_bridge-1),>(theater_next_bridge-1),>(cin_finish_preview_bridge-1)
