; RC-758 flight window. Both interrupt vectors stay in this bank while $C000
; selects map strips, actor tables or sound. Every PPU update is published as
; a unit at VBlank. The field and the fixed meter use separate CIRAM pages.
lat_hdr=$6200
lat_blocks_lo=$6600
lat_blocks_hi=$6700
lat_strip_lo=$6c60
lat_strip_hi=$6d60
lat_queue=$6400
lat_attrs=$6500
lat_stage=$6520+32
lat_frames=$6541
lat_tick=$6542
lat_off=$6543
lat_count=$6544
lat_x=$6545
lat_y=$6547
lat_px=$6549
lat_py=$654a
lat_show_x=$654b
lat_show_y=$654c
lat_next_x=$654d
lat_next_y=$654e
lat_x0=$654f
lat_y0=$6550
lat_col=$6551
lat_row=$6552
lat_dim=$6553
lat_tile=$6554
lat_color=$6555
lat_solid=$6556
lat_aloc=$6557
lat_q=$6558
lat_flags=$6559
lat_scroll=$655a
lat_path=$655c
lat_action=$655e
lat_target=$655f
lat_counter=$6561
lat_remaining=$6562
lat_stamp=$6563
lat_anim=$6564
lat_shipx=$6565
lat_shipy=$6567
lat_dir=$6569
lat_lives=lat_inventory
lat_shotx=$6570
lat_shoty=$6580
lat_shotlive=$6590
lat_cool=$65a0
lat_pad=$65a2
lat_oldpad=$65a4
lat_group=$65a6
lat_hitset=$65a7
lat_panel_row=$6100              ; 28 tiles of panel row 6 (page B, columns 2-29)
lat_window_rows=$6130            ; twelve bytes from lat_window_table
lat_ext_latch=$6131
lat_panel_latch=$6132
lat_ext_y=$6133
lat_ext_lo=$6134
lat_wait_ext=$6135
lat_wait_panel=$6136
lat_ext_tiles=$613d              ; two bytes
lat_ext_count=$613c
lat_panel_lo=$6137               ; eighth byte of lat_window_table
lat_draw_limit=$6138             ; actors from this y down are not drawn
lat_out_limit=$6139              ; actors moving down are removed here
LATE_WINDOW_BANK=ACTOR_BANK      ; late_window.asm, at $C000
LATE_SCORE_BANK=COMBAT_BANK      ; late_panel.asm, at $C000
lat_text_at=$613a                ; low byte of the page B text that gofer_hud_upload sends
lat_text_end=$613b               ; its length
lat_score_row=gofer_hud_text     ; the score line, row 7 columns 5-29 (25 bytes to $6157)
lat_score2=score_bcd+3           ; second pilot's score, units of 10 points like score_bcd
lat_gain_lo=$428                 ; points waiting for the score, units of 100, per pilot
lat_gain_hi=$42a
lat_score_steps=$42c
lat_score_dirty=$42d
lat_score_tmp=$42e
lat_score_n=$42f
lat_extend=$430                  ; per pilot: the next 100 000 points for an extra life (BCD)
lat_box=$432                     ; per pilot: the chosen gauge box (MSX IY+11), 0 or 1-7
lat_level=$432                   ; lat_level + 2 * box + pilot: the box's level (IY+12-18)
lat_sub=$442                     ; per pilot: the panel weapon (IY+41)
lat_opts=$444                    ; per pilot: options (IY+30)
lat_main=$446                    ; per pilot: the main weapon (IY+40), 0 to reset
lat_arms_box=$448
lat_arms_x=$449
LAT_WAIT_EXT=3
LAT_WAIT_PANEL=19
GOFER_WAIT_EXT=1
GOFER_WAIT_PANEL=8
lat_ptr=$90
lat_other=$92
lat_gx=$94
lat_gy=$96
lat_save_x=$98
lat_save_y=$9a
lat_vaddr=$9c
lat_tx=$9e
lat_ty=$9f
lat_scratch=$a0
lat_sign=$a1
lat_right_limit=$a2
lat_top_limit=$a3
lat_bottom_limit=$a4

 jmp lat_start
 jmp lat_film_preview

gofer_film_entry:
 pha
 jsr blank_field
 lda #GOFER_BANK
 sta $9000
 pla
 jmp gofer_preview

gofer_begin:
 jsr blank_field
 ldx #GOFER_BANK
 stx $9000
 jmp gofer_mount

gofer_commit:
 pha
 jsr blank_field
 lda #FLOW_BANK
 sta $9000
 pla
 jmp gofer_save_room

; Both interrupt entries remain mapped while the fourth chapter borrows $C000.
gofer_auxiliary:
 ldx #GOFER_AUX_BANK
 stx $9000
 jsr gofer_aux_dispatch
 php
 pha
 lda #GOFER_BANK
 sta $9000
 pla
 plp
 rts

lat_aux_probe:
 jsr lat_wall
 ldx #GOFER_AUX_BANK
 stx $9000
 rts
 pad $a047,$ff
 jmp lat_nmi

gofer_hud_banks:
 lda gofer_footer_regs
 sta $a000
 lda gofer_footer_regs+1
 sta $a010
 lda gofer_footer_regs+2
 sta $b000
 lda gofer_footer_regs+3
 sta $b010
 rts
lat_pilot_shape:
 ldy lat_pilot
 lda lat_pshield,y
 beq @body
 lda pose
 clc
 adc #8
 jmp lat_ship_pose
@body:
 lda pose
 jmp lat_ship_pose
; Salamander row 6: first pilot's lives, then the Gradius II meter.
lat_panel_build:
 jsr lat_panel_lives
 lda gofer_on
 bne @send                       ; the fourth chapter builds its own meter
 ldx #23
@meter:
 lda lat_meter_row,x
 sta lat_panel_row+4,x
 dex
 bpl @meter
@send:
 lda #1
 sta gofer_hud_pending
 rts

; Nemesis 3 slot X (0-7) as three Gradius II cells, state in gofer_index:
; 0 open (empty frame), 2 marked (lit box), 4 full or locked (frame with the
; bowtie of the MSX bar), 6 full and marked. X is kept.
gofer_panel_slot:
 txa
 pha
 sta lat_scratch
 asl a
 adc lat_scratch
 tay
 lda gofer_index
 lsr a
 sta lat_scratch
 asl a
 adc lat_scratch
 tax
 lda gofer_slot_cells,x
 sta lat_panel_row+4,y
 lda gofer_slot_cells+1,x
 sta lat_panel_row+5,y
 lda gofer_slot_cells+2,x
 sta lat_panel_row+6,y
 pla
 tax
 rts

 pad $a0ca,$ff
 jmp lat_irq

lat_start:
 lda room
 cmp #35
 bcc @salamander
 jmp gofer_begin
@salamander:
 lda #0
 sta gofer_on
 lda #21
 sta lat_field_rows
 sei
 ldx #$ff
 txs
 ldx #0
 stx $2000
 stx $2001
 stx $f000
 stx ready
 stx paused
 stx lat_film_mode
 stx lat_count
 stx lat_frames
 stx lat_tick
 stx lat_cool
 stx lat_cool+1
 stx lat_anim
 stx lat_stamp
 stx lat_group
 stx lat_hitset
 stx lat_path
 stx lat_path+1
 stx lat_action
 stx ending_mode
 lda #$40
 sta $4017
 lda #$82
 sta $e000
 ldx #15
 lda #0
@weapons:
 sta lat_shotlive,x
 dex
 bpl @weapons
 lda room
 sec
 sbc #27
 sta lat_stage
 tax
 dex
 lda lat_heads_bank,x
 sta $9000
 lda lat_heads_lo,x
 sta lat_ptr
 lda lat_heads_hi,x
 sta lat_ptr+1
 ldy #LAT_HEADER_SIZE-1
@header:
 lda (lat_ptr),y
 sta lat_hdr,y
 dey
 bpl @header
 ldx #3
@coords:
 lda lat_hdr+20,x
 sta lat_x,x
 dex
 bpl @coords
 lda lat_x
 and #31
 sta lat_px
 lda lat_y
 and #3
 sta lat_py
 jsr lat_block_index
 ldx #0
 stx lat_path
 stx lat_scroll+1
 lda #31
 sta lat_scroll
 lda #64
 sta lat_shipx
 lda #40
 sta lat_shipx+1
 lda #80
 sta lat_shipy
 lda #104
 sta lat_shipy+1
 jsr lat_read_path
 jsr lat_init_objects
 jsr lat_load_art
 jsr lat_configure_objects
 jsr lat_prime
 lda #0
 sta fm_active
 sta fade_level
 jsr lat_music_init
 jsr lat_oam
 lda #0
 sta $2003
 lda #2
 sta $4014
 cli
 lda #$a0
 sta $2000
 jmp lat_frame

lat_chr:
 lda lat_hdr
 sta $a000
 lda lat_hdr+1
 sta $a010
 lda lat_hdr+2
 sta $b000
 lda lat_hdr+3
 sta $b010
 rts

lat_configure_objects:
 ldx lat_stage
 lda lat_vertical-1,x
 sta axis
 tax
 lda ship_axis_page,x
 sta $c000
 clc
 adc #1
 sta $c010
 ldx lat_stage
 lda lat_sprites_0-1,x
 sta $d000
 lda lat_sprites_1-1,x
 sta $d010
 rts

lat_prime:
 lda #LATE_WINDOW_BANK
 sta $9000
 jsr lat_window
 lda #1
 sta lat_off
 jsr lat_chr
 bit $2002
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 ldx #0
@bg:
 lda lat_hdr+4,x
 sta $2007
 inx
 cpx #16
 bcc @bg
 lda axis
 asl a
 asl a
 asl a
 asl a
 tax
 ldy #16
@obj:
 lda sprite_palettes,x
 sta $2007
 inx
 dey
 bne @obj
 lda #$83
 sta $e000
 jsr lat_clear_nt
 lda #LATE_WINDOW_BANK
 sta $9000
 jsr lat_meter
 lda #$82
 sta $e000
 jsr lat_clear_nt
 ldx #63
 lda #0
@attrs:
 sta lat_attrs,x
 dex
 bpl @attrs
 lda #$80                        ; vertical mirroring: $24xx reaches page B
 sta $e000
 lda #0
 sta lat_row
@preload:
 lda lat_row                     ; column by column: each one draws the floor below
 jsr lat_column_at
 inc lat_row
 lda lat_row
 cmp #32
 bcc @preload
 lda #0
 sta lat_off
 jsr lat_publication
 lda lat_next_x
 sta lat_show_x
 lda lat_next_y
 sta lat_show_y
 rts

lat_clear_nt:
 bit $2002
 lda #$20
 sta $2006
 lda #0
 sta $2006
 ldy #4
 ldx #0
@page:
 sta $2007
 inx
 bne @page
 dey
 bne @page
 rts

; Lives icon and two digits, as in Gradius II. X is kept.
lat_panel_lives:
 lda #$e4
 sta lat_panel_row
 lda lat_lives
 ldy #$c0
@tens:
 cmp #10
 bcc @units
 sbc #10
 iny
 bne @tens
@units:
 ora #$c0
 sta lat_panel_row+2
 sty lat_panel_row+1
 lda #0
 sta lat_panel_row+3
 rts

; Row 6, then the text of gofer_hud_text at lat_text_at: the score line on
; row 7 (lat_score_text) or, in the fourth chapter, the marked slot's name on
; row 5 (gofer_name_ready). Uploaded to page B in a quiet VBlank.
gofer_hud_upload:
 lda gofer_hud_pending
 beq @done
 lda lat_count
 ora lat_arena_pending
 bne @done
 lda #$83
 sta $e000
 bit $2002
 lda #$20
 sta $2006
 lda #$c2
 sta $2006
 ldx #0
@meter:
 lda lat_panel_row,x
 sta $2007
 inx
 cpx #28
 bcc @meter
 lda #$20                        ; row 7: the score line, or row 5: the
 sta $2006                       ; marked slot's name (Nemesis 3)
 lda lat_text_at
 sta $2006
 ldx #0
@label:
 lda gofer_hud_text,x
 sta $2007
 inx
 cpx lat_text_end
 bcc @label
 lda #$82
 sta $e000
 lda #0
 sta gofer_hud_pending
@done:
 rts

lat_origin:
 lda lat_x
 sta lat_gx
 lda lat_x+1
 sta lat_gx+1
 lda lat_y
 sta lat_gy
 lda lat_y+1
 sta lat_gy+1
 lda lat_px
 sta lat_tx
 lda lat_py
 sta lat_ty
 rts

lat_next_yrow:
 inc lat_gy
 bne @physical
 inc lat_gy+1
@physical:
 inc lat_ty
 lda lat_ty
 cmp #30
 bcc @done
 lda #0
 sta lat_ty
@done:
 rts

lat_row_strip:
 lda lat_gx
 sta lat_save_x
 lda lat_gx+1
 sta lat_save_x+1
 lda lat_tx
 sta lat_x0
 lda #32
 sta lat_dim
@cell:
 jsr lat_sample
 jsr lat_paint
 inc lat_gx
 bne @screen
 inc lat_gx+1
@screen:
 inc lat_tx
 lda lat_tx
 and #31
 sta lat_tx
 dec lat_dim
 bne @cell
 lda lat_save_x
 sta lat_gx
 lda lat_save_x+1
 sta lat_gx+1
 lda lat_x0
 sta lat_tx
 rts

; A = columns right of the camera origin.
lat_column_at:
 sta lat_scratch
 jsr lat_origin
 lda lat_gx
 clc
 adc lat_scratch
 sta lat_gx
 bcc @screen
 inc lat_gx+1
@screen:
 lda lat_tx
 clc
 adc lat_scratch
 and #31
 sta lat_tx
lat_column_strip:
 lda lat_window_rows
 sta lat_dim
@cell:
 jsr lat_sample
 jsr lat_paint
 ldx lat_dim
 cpx #3
 bcs @down
 lda lat_tile
 sta lat_ext_tiles-1,x           ; the window's last two rows
@down:
 jsr lat_next_yrow
 dec lat_dim
 bne @cell
; Below the map window (page B rows 0-4, or 1-4 in the fourth chapter) the
; column repeats its last two rows, alternating, in their palettes: the
; floor or ceiling of the field continues to line 207. Row 5 (lines 208-215,
; still with the field's patterns) gets the field's empty cell. Same queue
; as the field; the NMI writes it with vertical mirroring.
lat_floor_column:
 lda #27
 sec
 sbc lat_window_rows
 sta lat_ext_count
 lda lat_ext_lo
 ora lat_tx
 sta lat_vaddr
 lda #$24
 sta lat_vaddr+1
@row:
 lda lat_hdr+53                  ; page B row 5, the gap above the panel: empty cell
 ldx lat_ext_count
 dex
 beq @cell
 txa
 sec
 adc lat_window_rows
 and #1
 tax
 lda lat_ext_tiles,x
@cell:
 jsr lat_emit
 lda lat_vaddr
 clc
 adc #32
 sta lat_vaddr
 dec lat_ext_count
 bne @row
 ldy lat_aloc
 lda lat_attrs,y
 ldx lat_q
 beq @top
 lsr a
 lsr a
 lsr a
 lsr a
@top:
 and #$0f
 sta lat_ext_count
 asl a
 asl a
 asl a
 asl a
 ora lat_ext_count
 pha
 tya
 and #7
 ora #$c0
 sta lat_vaddr
 lda #$27
 sta lat_vaddr+1
 pla
 jsr lat_emit                    ; rows 0-3
 lda lat_vaddr
 ora #8
 sta lat_vaddr
 lda lat_ext_count
 ora #$f0
 jmp lat_emit                    ; row 4, and the panel palette on rows 6-7
@done:
 rts

lat_sample:
 ; Coordinates are relative to the cart field bounds, in eight-pixel cells.
 lda lat_gx+1
 cmp lat_hdr+25
 bcc @height
 bne @empty
 lda lat_gx
 cmp lat_hdr+24
 bcs @empty
@height:
 lda lat_gy+1
 cmp lat_hdr+27
 bcc @column
 bne @empty
 lda lat_gy
 cmp lat_hdr+26
 bcc @column
@empty:
 lda #0
 sta lat_color
 sta lat_solid
 lda lat_hdr+53
 sta lat_tile
 rts
@column:
 lda lat_gx+1
 lsr a
 sta lat_scratch
 lda lat_gx
 ror a
 lsr lat_scratch
 ror a
 tax
 lda lat_strip_lo,x
 sta lat_other
 lda lat_strip_hi,x
 sta lat_other+1
 lda lat_hdr+28
 sta $9000
 lda lat_gy+1
 lsr a
 lda lat_gy
 ror a
 sta lat_scratch
 lda lat_gy+1
 lsr a
 lsr a
 lda lat_scratch
 ror a
 tay
 lda (lat_other),y
 tax
 lda lat_blocks_lo,x
 sta lat_ptr
 lda lat_blocks_hi,x
 sta lat_ptr+1
 lda lat_hdr+32
 sta $9000
 jmp lat_mapped_cell
lat_block_index:
 lda #GOFER_BANK
 sta $9000
 jsr lat_install_sampler
 lda lat_hdr+33
 sta lat_ptr
 lda lat_hdr+34
 sta lat_ptr+1
 ldx #0
@block:
 lda lat_ptr
 sta lat_blocks_lo,x
 lda lat_ptr+1
 sta lat_blocks_hi,x
 clc
 lda lat_ptr
 adc #8
 sta lat_ptr
 bcc @next
 inc lat_ptr+1
@next:
 inx
 cpx lat_hdr+54
 bne @block
 lda lat_ptr
 sta lat_row_base
 lda lat_ptr+1
 sta lat_row_base+1
 rts
lat_masks:
 db 1,2,4,8,16,32,64,128

lat_paint:
 lda lat_ty
 lsr a
 lsr a
 lsr a
 ora #$20
 sta lat_vaddr+1
 lda lat_ty
 asl a
 asl a
 asl a
 asl a
 asl a
 ora lat_tx
 sta lat_vaddr
 lda lat_tile
 jsr lat_emit
 lda lat_ty
 and #$1c
 asl a
 sta lat_scratch
 lda lat_tx
 lsr a
 lsr a
 ora lat_scratch
 sta lat_aloc
 lda lat_ty
 and #2
 sta lat_scratch
 lda lat_tx
 lsr a
 and #1
 ora lat_scratch
 tax
 lda lat_color
@bits:
 cpx #0
 beq @merge
 asl a
 asl a
 dex
 bne @bits
@merge:
 sta lat_scratch
 lda lat_ty
 and #2
 sta lat_q
 lda lat_tx
 lsr a
 and #1
 ora lat_q
 tax
 ldy lat_aloc
 lda lat_attrs,y
 and lat_keep,x
 ora lat_scratch
 cmp lat_attrs,y
 beq @done
 sta lat_attrs,y
 pha
 tya
 ora #$c0
 sta lat_vaddr
 lda #$23
 sta lat_vaddr+1
 pla
 jmp lat_emit
@done:
 rts
lat_keep:
 db $fc,$f3,$cf,$3f

lat_emit:
 ldx lat_off
 beq @queue
 ldx lat_vaddr+1
 stx $2006
 ldx lat_vaddr
 stx $2006
 sta $2007
 rts
@queue:
 ldy lat_count
 ldx lat_vaddr+1
 stx lat_scratch
 pha
 lda lat_scratch
 sta lat_queue,y
 iny
 lda lat_vaddr
 sta lat_queue,y
 iny
 pla
 sta lat_queue,y
 iny
 sty lat_count
 rts

lat_publication:
 lda lat_px
 asl a
 asl a
 asl a
 sta lat_next_x
 lda lat_py
 asl a
 asl a
 asl a
 sta lat_next_y
 rts

lat_nmi:
 pha
 txa
 pha
 tya
 pha
 bit $2002
 bmi @vertical
 jmp @return
@vertical:
 inc lat_frames
 lda lat_film_mode
 beq @field
 cmp #2
 bcc @plates
 jsr gofer_wr_text_nmi
 jmp @return
@plates:
 jsr lat_film_vblank
 jmp @return
@field:
 lda gofer_on
 beq @single
 jsr gofer_wr_vblank
 jmp @set_mirror
@single:
 lda #0
 sta $f000
 lda lat_ext_latch
 sta $e010
 lda #2
 sta $f000
 lda #10
 sta gofer_irq_step              ; the next interrupt ends the map window
 jsr gofer_hud_upload
@mirroring:
 lda #$80                        ; vertical: field at $2000, floor at $2400
@set_mirror:
 sta $e000
 lda #$a0
 sta $2000
 lda ready
 beq @scroll
 ldy #0
@write:
 cpy lat_count
 beq @oam
 lda lat_queue,y
 sta $2006
 iny
 lda lat_queue,y
 sta $2006
 iny
 lda lat_queue,y
 sta $2007
 iny
 bne @write
@oam:
 lda #0
 sta $2003
 lda #2
 sta $4014
 lda lat_next_x
 sta lat_show_x
 lda lat_next_y
 sta lat_show_y
 lda #0
 sta lat_count
@scroll:
 jsr lat_arena_publish
 lda #0
 sta ready
 lda #$1e
 sta $2001
@return:
 pla
 tay
 pla
 tax
 pla
 rti

lat_irq:
 pha
 lda lat_film_mode
 beq @field
 txa
 pha
 jsr lat_film_raster
 pla
 tax
 pla
 rti
@field:
 lda gofer_on
 beq @footer
 lda gofer_irq_step
 cmp #10
 bcs @footer                     ; the two splits after the field's bands
 txa
 pha
 jsr gofer_wr_raster
 pla
 tax
 bcs @footer
 pla
 rti
@footer:
 ; Both splits come two lines early. The page and address changes wait for
 ; the horizontal blank before the line, as the band CHR writes do.
 txa
 pha
 lda gofer_irq_step
 cmp #11
 bcs @panel
 ; Below the map window: page B rows 0-5 with the field's horizontal scroll
 ; (the floor that continues it), keeping the field's patterns.
 inc gofer_irq_step
 sta $f010
 lda lat_panel_latch          ; the panel split, two lines before 216
 sta $e010
 lda #2
 sta $f000
 lda #0
 bit $2002
 sta $2006
 lda lat_ext_y
 sta $2005
 lda lat_show_x
 sta $2005
 lsr a
 lsr a
 lsr a
 ora lat_ext_lo
 ldx lat_wait_ext
@wait:
 dex
 bne @wait
 ldx lat_arena_reg
 beq @floor
 ldx #BLANK_PAGE                 ; under a boss room the rows below stay blank
 stx $a000
 stx $a010
 stx $b000
 stx $b010
@floor:
 ldx #$83
 stx $e000
 sta $2006
 pla
 tax
 pla
 rti
@panel:
 lda #0
 sta $f000
 lda gofer_on
 beq @original
 jsr gofer_hud_banks
 jmp @origin
@original:
 lda #BLANK_PAGE
 sta $a000
 lda #COMMON_HUD
 sta $b010
@origin:
 lda #0                          ; not $20: address bit 13 is fine Y bit 1,
 bit $2002                       ; and the panel came out 2 lines high
 sta $2006                       ; (one-screen B: any nametable is page B)
 lda lat_panel_lo                ; page B row 5 at line 216 (row 4 at 208)
 ldx lat_wait_panel
@hold:
 dex
 bne @hold
 sta $2006
 pla
 tax
 pla
 rti

lat_read_path:
 lda lat_hdr+35
 sta $9000
 lda lat_hdr+36
 clc
 adc lat_path
 sta lat_ptr
 lda lat_hdr+37
 adc lat_path+1
 sta lat_ptr+1
 ldy #0
 lda (lat_ptr),y
 sta lat_action
 iny
 lda (lat_ptr),y
 sta lat_target
 sta lat_counter
 iny
 lda (lat_ptr),y
 sta lat_target+1
 lda lat_path
 clc
 adc #5
 sta lat_path
 bcc @done
 inc lat_path+1
@done:
 rts

lat_camera:
 lda lat_action
 bne @active
 jmp lat_end_course
@active:
 bmi @turn
 cmp #5
 bcs @encounter
 lda lat_scroll+1
 cmp lat_target+1
 bne @advance
 lda lat_scroll
 cmp lat_target
 beq @arrived
@advance:
 inc lat_scroll
 bne @motion
 inc lat_scroll+1
@motion:
 lda lat_action
 jmp lat_move_view
@turn:
 lda lat_counter
 cmp lat_target+1
 beq @arrived
 bcc @inc
 dec lat_counter
 jmp @dir
@inc:
 inc lat_counter
@dir:
 lda lat_action
 and #$7f
 jmp lat_move_view
@encounter:
 jmp lat_boss_step
@arrived:
 jmp lat_read_path
@done:
 rts

lat_move_view:
 sta lat_motion
 lda gofer_on
 bne @shift
 jsr lat_field_events
@shift:
 lda lat_motion
 cmp #2
 beq @up
 cmp #3
 beq @down
 cmp #4
 beq @left
 inc lat_x
 bne @rx
 inc lat_x+1
@rx:
 inc lat_px
 lda lat_px
 and #31
 sta lat_px
 lda #31
 jmp lat_column_at
@left:
 lda lat_x
 bne @lx
 dec lat_x+1
@lx:
 dec lat_x
 dec lat_px
 lda lat_px
 and #31
 sta lat_px
 jsr lat_origin
 jmp lat_column_strip
@up:
 lda lat_y
 bne @uy
 dec lat_y+1
@uy:
 dec lat_y
 lda lat_py
 bne @py
 lda #30
 sta lat_py
@py:
 dec lat_py
 jsr lat_origin
 jmp lat_row_strip
@down:
 inc lat_y
 bne @dy
 inc lat_y+1
@dy:
 inc lat_py
 lda lat_py
 cmp #30
 bcc @origin
 lda #0
 sta lat_py
@origin:
 jsr lat_origin
 ldx lat_window_rows
 dex
@bottom:
 jsr lat_next_yrow
 dex
 bne @bottom
 jmp lat_row_strip

lat_frame:
 lda ready
 bne lat_frame
 lda lat_frames
 cmp lat_tick
 beq lat_frame
 sta lat_tick
 jsr lat_controls
 jsr lat_audio
 lda paused
 bne @present
 lda #0
 sta lat_motion
 inc lat_anim
 lda lat_anim
 and #7
 bne @ship
 jsr lat_camera
@ship:
 jsr lat_pilots
 jsr lat_hidden_tick
 jsr lat_projectiles
 jsr lat_actors
@present:
 jsr lat_oam
 jsr lat_present
 lda #1
 sta ready
 jmp lat_frame

; Once a frame in both chapters (gofer_frame comes through gofer_gate, which
; maps bank 35 again): the publication, the points of this frame into the
; score, and the gauge of the MSX (the Salamander only).
lat_present:
 jsr lat_publication
 lda #LATE_SCORE_BANK
 sta $9000
 jsr lat_score_tick
 lda #LATIS_ARMS_BANK
 sta $9000
 jmp lat_arms_tick

; A scoring event of the MSX (lat_points, units of 100 points). X = event
; times 2, Y = pilot. lat_score_tick moves the points into the score.
lat_gain:
 lda lat_points,x
 clc
 adc lat_gain_lo,y
 sta lat_gain_lo,y
 lda lat_points+1,x
 adc lat_gain_hi,y
 sta lat_gain_hi,y
 rts
; MSX values, read back by the build against the MSX cartridge: an enemy
; shot down 1 (p02:8C8D), the capsule 5 (p02:97F8), a boss 100 (p02:9C22),
; the stage 7 core 500 (p12:A065).
LAT_KILL=0
LAT_CAPSULE=2
LAT_BOSS=4
LAT_CORE=6
lat_points:
 dw 1,5,100,500

lat_controls:
 jsr lat_poll_pad
 jsr lat_forge_keys
 and #$10
 jmp lat_pause_edge

; A = pad 1 buttons pressed this frame, preserved. The Konami code opens
; Silicon Forge here as menu_input does in the first two chapters.
lat_forge_keys:
 beq @done
 pha
 ldx menu_progress
 cmp lat_forge_code,x
 beq @right
 ldx #0
 cmp lat_forge_code
 bne @store
 inx
@store:
 stx menu_progress
 pla
@done:
 rts
@right:
 inx
 stx menu_progress
 cpx #10
 pla
 bcc @done
 lda #1
 sta menu_debug
 jmp late_forge_open
lat_forge_code:
 db $08,$08,$04,$04,$02,$01,$02,$01,$40,$80

lat_poll_pad:
 lda lat_pad
 sta lat_oldpad
 lda lat_pad+1
 sta lat_oldpad+1
 lda #1
 sta $4016
 lda #0
 sta $4016
 sta lat_pad
 sta lat_pad+1
 ldx #8
@bit:
 lda $4016
 lsr a
 rol lat_pad
 lda $4017
 lsr a
 rol lat_pad+1
 dex
 bne @bit
 lda lat_oldpad
 eor #255
 and lat_pad
 rts
lat_pause_edge:
 beq @done
 lda paused
 eor #1
 sta paused
 beq @restore
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
 inc fx_request+SND_3B
 rts
@restore:
 lda #0
 sta fm_active
@done:
 rts

lat_oam:
 lda #0
 sta oam_pos
 sta oam_full
 jsr lat_draw_pilots
 jsr lat_draw_actors
 ldx oam_pos
 lda oam_full
 bne @done
 lda #255
@hide:
 sta $200,x
 inx
 inx
 inx
 inx
 bne @hide
@done:
 rts

lat_pose:
 tax
 lda oam_full
 bne @done
 lda shape_lo,x
 sta shape_ptr
 lda shape_hi,x
 sta shape_ptr+1
 jmp lat_pose_parts
@done:
 rts
lat_pose_parts:
 include "oam_parts.asm"

 include "latis_objects.asm"
 include "latis_tables.inc"
 include "latis_film.asm"
 include "latis_relic.asm"
lat_program_end:
 pad $c000,$ff
