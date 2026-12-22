; RC-758 boss descriptors have separate damage boxes and HP for each part.
; Build the encounter on the unused rows of the HUD nametable. Keep displaying
; the traveling field until all rows, attribute bytes and the new ink are ready.
lat_boss_step:
 lda lat_action
 cmp #6
 beq lat_guard_wave
 lda lat_boss_id
 bne @active
 lda lat_target
 ldx lat_action
 cpx #7
 bne @enter
 asl a
 lda #9
 adc #0
@enter:
 sta lat_boss_id
 jmp lat_start_arena
@active:
 rts

lat_guard_wave:
 lda lat_boss_frame
 bne @wait
 lda #1
 sta lat_boss_frame
 ldx #5
@guards:
 stx lat_variant
 lda lat_wave_ports,x
 sta lat_cross
 lda #$1c
 sta lat_entry
 lda #0
 sta lat_flags_in
 jsr lat_spawn_edge
 ldx lat_variant
 dex
 bpl @guards
 rts
@wait:
 ldx #11
@live:
 lda lat_kind,x
 cmp #$1c
 beq @done
 dex
 bpl @live
 lda #0
 sta lat_boss_frame
 jmp lat_read_path
@done:
 rts

lat_start_arena:
 tax
 lda lat_arena_bank-1,x
 sta $9000
 lda lat_arena_lo-1,x
 sta lat_ptr
 lda lat_arena_hi-1,x
 sta lat_ptr+1
 ldy #20
 lda (lat_ptr),y
 asl a
 asl a
 clc
 adc #22
 sta lat_scratch
 iny
 lda (lat_ptr),y
 sta lat_arena_parts
 asl a
 asl a
 asl a
 sec
 sbc lat_arena_parts
 clc
 adc lat_scratch
 tay
@header:
 dey
 lda (lat_ptr),y
 sta lat_arena_head,y
 tya
 bne @header
lat_prepare_arena:
 ldy lat_scratch
 ldx #0
@part:
 lda lat_arena_head,y
 sta lat_part_x,x
 iny
 iny
 lda lat_arena_head,y
 sta lat_part_yl,x
 iny
 lda lat_arena_head,y
 sta lat_part_yh,x
 iny
 lda lat_arena_head,y
 sta lat_part_w,x
 iny
 lda lat_arena_head,y
 sta lat_part_h,x
 iny
 lda lat_arena_head,y
 sta lat_part_hp,x
 iny
 inx
 cpx lat_arena_parts
 bcc @part
 lda #0
 sta lat_boss_age
 sta lat_boss_burst
 sta lat_arena_view
 ldx #11
@field_objects:
 sta lat_kind,x
 dex
 bpl @field_objects
lat_select_view:
 lda lat_arena_view
 asl a
 asl a
 tax
 lda lat_arena_head+22,x
 asl a
 asl a
 asl a
 sta lat_arena_top
 lda lat_arena_head+23,x
 sta lat_arena_b
 lda lat_arena_head+24,x
 sta lat_arena_p
 lda lat_arena_head+25,x
 sta lat_arena_p+1
 lda #0
 sta lat_arena_cursor
 sta lat_arena_pending
 lda #1
 sta lat_arena_mode
 rts

lat_arena_stream:
 lda lat_arena_mode
 cmp #1
 beq @queue
 jmp @fight
@queue:
 lda lat_arena_pending
 beq @empty
 rts
@empty:
 ldx lat_arena_cursor
 lda #32
 cpx lat_field_rows
 bcc @size
 lda #48
@size:
 sta gofer_line_target
 lda lat_arena_b
 sta $9000
 lda lat_arena_p
 sta lat_ptr
 lda lat_arena_p+1
 sta lat_ptr+1
 ldx #0
@packet:
 jsr lat_film_get
 bmi @literal
 sta gofer_line_kind
 jsr lat_film_get
@repeat:
 sta lat_arena_line,x
 inx
 dec gofer_line_kind
 bne @repeat
 beq @test
@literal:
 and #127
 sta gofer_line_kind
@one:
 jsr lat_film_get
 sta lat_arena_line,x
 inx
 dec gofer_line_kind
 bne @one
@test:
 cpx gofer_line_target
 bcc @packet
 lda lat_ptr
 sta lat_arena_p
 lda lat_ptr+1
 sta lat_arena_p+1
 ldx lat_arena_cursor
@addr:
 lda #$23
 sta lat_arena_high
 lda #$d0
 cpx lat_field_rows
 beq @low
 txa
 lsr a
 lsr a
 lsr a
 clc
 adc #$21
 sta lat_arena_high
 txa
 asl a
 asl a
 asl a
 asl a
 asl a
@low:
 sta lat_arena_low
 inc lat_arena_cursor
 lda gofer_line_target
 sta lat_arena_pending
@return:
 rts
@fight:
 cmp #2
 bne @return
 lda lat_boss_burst
 beq @attack
 dec lat_boss_burst
 bne @return
 lda #0
 sta lat_arena_reg
 sta lat_arena_mode
 sta lat_boss_id
 lda #2
 sta lat_arena_cam
 lda gofer_on
 bne @return
 jmp lat_read_path
@attack:
 inc lat_boss_age
 lda lat_boss_age
 and #31
 bne lat_arena_touch
 ldx #0
@port:
 lda lat_part_hp,x
 beq @next
 jsr lat_part_position
 bcs @next
 lda lat_part_x,x
 sta lat_ax+12
 sta lat_boss_x
 lda obj_y
 sta lat_ay+12
 sta lat_boss_y
 ldx #12
 jsr lat_enemy_fire
 jmp lat_arena_touch
@next:
 inx
 cpx lat_arena_parts
 bcc @port
lat_arena_touch:
 ldy two_players
@pilot:
 sty lat_pilot
 lda lat_shipx,y
 sta obj_x
 lda lat_shipy,y
 sta obj_y
 jsr lat_find_part
 bcc @other
 jsr lat_hit_pilot
@other:
 ldy lat_pilot
 dey
 bpl @pilot
 rts

lat_part_position:
 ; Use 16-bit Y for the seven sections of Enigma's 320-pixel hull.
 lda lat_part_yl,x
 sec
 sbc lat_arena_top
 sta lat_last_x
 lda lat_part_yh,x
 sbc #0
 bne @outside
 lda lat_last_x
 cmp lat_draw_limit              ; the window's bottom (168, or 208 in vertical fields)
 bcs @outside
 sta obj_y
 clc
 rts
@outside:
 sec
 rts

lat_find_part:
 lda obj_y
 sta lat_last_y
 ldx #0
@scan:
 lda lat_part_hp,x
 beq @next
 jsr lat_part_position
 bcs @next
 lda lat_last_y
 sec
 sbc obj_y
 bcc @next
 cmp lat_part_h,x
 bcs @next
 lda obj_x
 sec
 sbc lat_part_x,x
 bcc @next
 cmp lat_part_w,x
 bcs @next
 lda lat_last_y
 sta obj_y
 sec
 rts
@next:
 inx
 cpx lat_arena_parts
 bcc @scan
 lda lat_last_y
 sta obj_y
 clc
 rts

lat_part_hit:
 lda lat_arena_mode
 cmp #2
 bne @miss
 jsr lat_find_part
 bcc @miss
 dec lat_part_hp,x
 bne @hit
 lda lat_part_x,x
 sta lat_boss_x
 jsr lat_part_position
 lda obj_y
 sta lat_boss_y
 inc fx_request+SND_03
 ldx #0
 lda #0
 sta lat_alt
@parts:
 lda lat_part_hp,x
 beq @next
 inc lat_alt
 jsr lat_part_position
 bcc @hit
@next:
 inx
 cpx lat_arena_parts
 bcc @parts
 lda lat_alt
 beq @defeat
 inc lat_arena_view
 lda lat_arena_view
 cmp lat_arena_head+20
 bcc @view
 lda #0
 sta lat_arena_view
@view:
 jsr lat_select_view
 jmp @hit
@defeat:
 lda gofer_on                    ; Nemesis 3 also ends its bosses here, but
 bne @burst                      ; its lat_owner is the emitter, not a pilot
 ldy lat_cursor                  ; the pilot of the shot
 lda lat_owner,y
 tay
 ldx #LAT_BOSS
 lda lat_boss_id
 cmp #9
 bcc @award
 ldx #LAT_CORE                   ; bosses 9 and 10: the stage 7 core
@award:
 jsr lat_gain
@burst:
 lda #LAT_BURST_TIME
 sta lat_boss_burst
 inc fx_request+SND_0E
@hit:
 sec
 rts
@miss:
 clc
 rts

lat_boss_effect:
 lda lat_boss_burst
 beq @done
 and #7
 tax
 lda lat_burst_x,x
 clc
 adc lat_boss_x
 sta obj_x
 lda lat_burst_y,x
 clc
 adc lat_boss_y
 sta obj_y
 lda lat_boss_burst
 lsr a
 and #3
 cmp #3
 bcc @draw
 lda #2
@draw:
 clc
 adc #12
 ldx #0
 jmp lat_ship_pose
@done:
 rts
lat_burst_x:
 db 0,8,248,16,240,4,252,0
lat_burst_y:
 db 0,248,8,4,252,12,244,0

lat_arena_publish:
 lda ready
 beq @map
 ldy lat_arena_pending
 beq @map
 lda #$83
 sta $e000
 lda lat_arena_high
 sta $2006
 lda lat_arena_low
 sta $2006
 ldx #0
@write:
 lda lat_arena_line,x
 sta $2007
 inx
 dey
 bne @write
 sty lat_arena_pending
 lda lat_arena_cursor
 sec
 sbc #1
 cmp lat_field_rows
 bne @map
 lda #2
 sta lat_arena_mode
 lda #1
 sta lat_arena_reg
 sta lat_arena_cam
@map:
 lda lat_arena_cam
 beq @pages
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 ldx #0
 lda lat_arena_reg
 beq @ground
@ink:
 lda lat_arena_head+4,x
 sta $2007
 inx
 cpx #16
 bcc @ink
 bcs @clear
@ground:
 lda lat_hdr+4,x
 sta $2007
 inx
 cpx #16
 bcc @ground
@clear:
 lda #0
 sta lat_arena_cam
@pages:
 lda lat_arena_reg
 beq @field
 lda #$83
 sta $e000
 lda lat_arena_head
 sta $a000
 lda lat_arena_head+1
 sta $a010
 lda lat_arena_head+2
 sta $b000
 lda lat_arena_head+3
 sta $b010
 lda #0
 sta $2005
 lda #64
 sta $2005
 rts
@field:
 lda #$82
 sta $e000
 jsr lat_chr
 lda lat_show_x
 sta $2005
 lda lat_show_y
 sta $2005
 rts

lat_end_course:
 lda lat_stage
 cmp #1
 bne @middle
 lda #2
 jmp lat_next_order
@middle:
 cmp #7
 bne @outer
 lda #6
 jmp lat_next_order
@outer:
 cmp #6
 bne @record
 jmp lat_ending
@record:
 cmp #3
 bcc @remaining
 tax
 lda lat_planets
 ora lat_masks-3,x
 sta lat_planets
@remaining:
 lda lat_planets
 and #7
 cmp #7
 bne @select
 lda lat_prophecy
 beq @six
 lda #7
 bne lat_next_order
@six:
 lda #6
 bne lat_next_order
@select:
 lda lat_planets
 eor #7
 and #7
 sta lat_remaining
 cmp #1
 beq @three
 cmp #2
 beq @four
 cmp #4
 beq @five
 jmp lat_radar
@three:
 lda #3
 bne lat_next_order
@four:
 lda #4
 bne lat_next_order
@five:
 lda #5
lat_next_order:
 clc
 adc #CIN_LATIS_1-1
 ldx cin_japanese
 beq @show
 cmp #CIN_LATIS_3
 bcc @show
 cmp #CIN_LATIS_6
 bcs @show
 clc
 adc #CIN_LATIS_3_JP-CIN_LATIS_3
@show:
 jmp latis_cinema
