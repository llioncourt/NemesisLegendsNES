; Switchable RC-764 helpers. $8000 keeps the shared pilot OAM and $A000
; keeps the video kernel, including both hardware interrupt vectors.
gofer_aux_dispatch:
 cmp #1
 bne @screen
 jmp gofer_aux_contact
@screen:
 cmp #3
 bne @terrain
 jmp gofer_final_update
@terrain:
 cmp #4
 bne @pilot
 jmp gofer_final_terrain
@pilot:
 cmp #5
 bne @workshop
 jmp gofer_final_prepare
@workshop:
 cmp #6
 bne @columns
 jmp gofer_retry_origin
@columns:
 cmp #7
 bne @view
 jmp gofer_prime_window
@view:
 cmp #8
 bne @bay
 jmp gofer_prime_camera
@bay:
 cmp #9
 bne @pilot_art
 jmp gofer_pilot_bounds
@pilot_art:
 cmp #10
 bne @diagram
 jmp gofer_hull_contact
@diagram:
 cmp #11
 bne @shot
 jmp gofer_film_sprites
@shot:
 cmp #12
 bne @step
 jmp gofer_fly_begin
@step:
 cmp #13
 bne @work
 jmp gofer_fly_tick
@work:
 cmp #14
 bne @move_fire
 jmp gofer_impact
@move_fire:
 cmp #15
 bne @paint_fire
 jmp gofer_area_move
@paint_fire:
 cmp #16
 bne @card
 jmp gofer_area_draw
@card:
 cmp #17
 bne @gear
 jmp gofer_scc_voice
@gear:
 cmp #2
 beq gofer_aux_pilot
 ; Select the original kit and secret level already chosen by the campaign.
 lda gofer_cut_id
 sec
 sbc #14
 sta gofer_index
 asl a
 clc
 adc gofer_index
 clc
 adc #<GOFER_SERVICE_DIR
 sta brief_ptr
 lda #>GOFER_SERVICE_DIR
 adc #0
 sta brief_ptr+1
 lda #<gofer_picture_src
 sta brief_patch_ptr
 lda #>gofer_picture_src
 sta brief_patch_ptr+1
 lda #GOFER_SERVICE_BANK
 ldx #GOFER_AUX_BANK
 ldy #2
 jsr fixed_far_copy
 lda #$4f
 sta gofer_caption_bytes+4
 ldx #0
 lda gofer_index
 and #7
 beq @full
 inx
 lda #104                    ; 60 + 180 + 120 frames at p26:6EA4/6EB2/6EEB
 bne @duration
@full:
 lda #120
@duration:
 sta gofer_caption_ticks
 stx gofer_caption_ticks+1
 rts

gofer_film_sprites:
 lda #0
 sta gofer_fly_active
 sta gofer_oam_ready
 jmp gofer_load_sprites

gofer_aux_pilot:
 ldx #0
 stx oam_pos
 stx oam_full
 jsr gofer_load_sprites
 jmp gofer_card_ship
gofer_load_sprites:
 ldx #0
 lda sequel_obj_registers
 sta $c000
 lda sequel_obj_registers+1
 sta $c010
 lda sequel_obj_registers+2
 sta $d000
 lda sequel_obj_registers+3
 sta $d010
 lda #$3f
 sta $2006
 lda #16
 sta $2006
@palette:
 lda sprite_palettes,x
 sta $2007
 inx
 cpx #16
 bcc @palette
 rts
gofer_card_ship:
 lda #32
 sta obj_x
 lda #170
 sta obj_y
 lda #0
 ldx player
 beq @draw
 lda #POSES_PER_PLAYER
@draw:
 jsr lat_pose
 lda #0
 sta $2003
 lda #2
 sta $4014
 rts

gofer_aux_contact:
 lda lat_arena_mode
 cmp #2
 bne @none
 lda obj_x
 sta gofer_round_x
 lda obj_y
 sta gofer_round_y
 ldx #0
@part:
 lda lat_part_hp,x
 beq @next
 lda lat_part_yl,x
 sec
 sbc lat_arena_top
 sta gofer_weak_y
 lda lat_part_yh,x
 sbc #0
 bne @next
 lda gofer_round_y
 sec
 sbc gofer_weak_y
 bcc @above
 cmp lat_part_h,x
 bcs @next
 lda gofer_round_y
 jmp @store_y
@above:
 eor #255
 clc
 adc #1
 cmp gofer_height
 bcs @next
 lda gofer_weak_y
@store_y:
 sta obj_y
 lda gofer_round_x
 sec
 sbc lat_part_x,x
 bcc @left
 cmp lat_part_w,x
 bcs @next
 lda gofer_round_x
 sec
 rts
@left:
 eor #255
 clc
 adc #1
 cmp gofer_width
 bcs @next
 lda lat_part_x,x
 sta obj_x
 sec
 rts
@next:
 inx
 cpx lat_arena_parts
 bcc @part
 lda gofer_round_y
 sta obj_y
@none:
 clc
 rts

gofer_weak_y=$61b6

; RC-764 p05:BDD4 runs the two mouths on independent clocks. Defeating
; the five destructible columns ends the fight (p05:BE4E).
gofer_final_init=$61b7
gofer_top_phase=$61b8
gofer_top_clock=$61b9
gofer_low_phase=$61ba
gofer_low_clock=$61bb
gofer_low_left=$61bc
gofer_cleaned=$61bd
gofer_patch_part=$61be
gofer_patch_name=$61bf
gofer_patch_lo=$61c2
gofer_patch_hi=$61c3

gofer_final_update:
 lda lat_arena_mode
 cmp #2
 beq @fight
 clc
 rts
@fight:
 lda gofer_final_init
 bne @targets
 inc gofer_final_init
 lda #GOFER_FINAL_TOP_START
 sta gofer_top_clock
 lda #GOFER_FINAL_LOWER_START
 sta gofer_low_clock
 lda #0
 sta gofer_top_phase
 sta gofer_low_phase
 sta gofer_cleaned
@targets:
 ldx #4
@part:
 lda lat_part_hp,x
 bne @next
 lda gofer_final_bits,x
 and gofer_cleaned
 bne @next
 lda gofer_final_bits,x
 ora gofer_cleaned
 sta gofer_cleaned
 stx gofer_patch_part
 jsr gofer_final_address
 ldx gofer_patch_part
 lda lat_part_h,x
 lsr a
 lsr a
 lsr a
 sta gofer_patch_name
 ldy gofer_final_clean_offset,x
@strip:
 lda gofer_final_clean,y
 jsr gofer_final_tile
 jsr gofer_final_next_row
 iny
 dec gofer_patch_name
 bne @strip
 ldx gofer_patch_part
@next:
 dex
 bpl @part
 lda lat_boss_burst
 beq @emitters
 clc                         ; the shared countdown retains the full explosion
 rts
@emitters:
 dec gofer_top_clock
 bne @lower
 ldx gofer_top_phase
 lda gofer_final_top_ticks,x
 sta gofer_top_clock
 inx
 cpx #3
 bcc @phase
 ldx #0
@phase:
 stx gofer_top_phase
 cpx #2
 bne @upper_art
 ldy #0
 jsr gofer_final_spawn
@upper_art:
 ldy gofer_top_phase
 ldx #5
 jsr gofer_final_jaw
@lower:
 dec gofer_low_clock
 bne @done
 lda gofer_low_phase
 bne @salvo
 lda #GOFER_FINAL_LOWER_OPEN
 sta gofer_low_clock
 lda #GOFER_FINAL_LOWER_GROUP
 sta gofer_low_left
 inc gofer_low_phase
 bne @lower_art
@salvo:
 ldy #1
 jsr gofer_final_spawn
 lda #GOFER_FINAL_LOWER_GAP
 sta gofer_low_clock
 dec gofer_low_left
 bne @done
 lda #GOFER_FINAL_LOWER_REST
 sta gofer_low_clock
 dec gofer_low_phase
@lower_art:
 lda gofer_low_phase
 clc
 adc #3
 tay
 ldx #6
 jsr gofer_final_jaw
@done:
 sec
 rts

gofer_final_terrain:
 lda obj_y
 cmp #176
 bcs @air
 lsr a
 and #$7c                     ; four mask bytes per eight-pixel row
 sta lat_solid
 lda obj_x
 lsr a
 lsr a
 lsr a
 sta gofer_patch_name
 lsr a
 lsr a
 lsr a
 ora lat_solid
 tax
 lda gofer_patch_name
 and #7
 tay
 lda gofer_final_masks,x
 and gofer_final_bits,y
@store:
 sta lat_solid
 rts
@air:
 lda #0
 beq @store

gofer_final_address:
 lda gofer_final_ppu_lo,x
 sta gofer_patch_lo
 lda gofer_final_ppu_hi,x
 sta gofer_patch_hi
 rts

gofer_final_tile:
 ldx lat_count
 sta lat_queue+2,x
 lda gofer_patch_lo
 sta lat_queue+1,x
 lda gofer_patch_hi
 sta lat_queue,x
 inx
 inx
 inx
 stx lat_count
 rts

gofer_final_next_row:
 lda gofer_patch_lo
 clc
 adc #32
 sta gofer_patch_lo
 bcc @done
 inc gofer_patch_hi
@done:
 rts

gofer_final_jaw:
 jsr gofer_final_address
 tya
 asl a
 asl a
 tay
 ldx #2
 stx gofer_patch_name
@row:
 lda gofer_final_jaw_names,y
 jsr gofer_final_tile
 inc gofer_patch_lo
 iny
 lda gofer_final_jaw_names,y
 jsr gofer_final_tile
 dec gofer_patch_lo
 jsr gofer_final_next_row
 iny
 dec gofer_patch_name
 bne @row
 rts

gofer_final_spawn:
 ldx #11
@space:
 lda lat_kind,x
 beq @begin
 dex
 bpl @space
 rts
@begin:
 lda gofer_final_kind,y
 sta lat_kind,x
 lda gofer_final_health,y
 sta lat_hp,x
 lda gofer_final_fire_x,y
 sta lat_ax,x
 lda gofer_final_fire_y,y
 sta lat_ay,x
 sta lat_anchor,x
 lda #255
 sta gofer_group_of,x
 lda #0
 sta gofer_drop,x
 sta gofer_actor_class,x
 sta lat_age,x
 sta lat_phase,x
 sta lat_face,x
 sta gofer_kind_flags,x
 rts

; RC-764 p19:A957 compares the source checkpoint strictly against the current
; right edge. The first column after equality still starts at $20.
gofer_hull_contact:
 lda lat_safe
 beq @hull
 dec lat_safe
 rts
@hull:
 lda lat_shipy
 clc
 adc #8                         ; RC-764 p04:991B
 sta obj_y
 lda lat_shipx
 sta obj_x
 and #7
 cmp #4
 bcs @nose
 jsr lat_aux_probe
 lda lat_solid
 bne @hit
@nose:
 lda lat_shipx
 clc
 adc #8
 sta obj_x
 jsr lat_aux_probe
 lda lat_solid
 beq @clear
@hit:
 lda #0
 sta lat_pilot
 jmp lat_hit_pilot
@clear:
 rts

gofer_pilot_bounds:
 ldx gofer_on
 lda gofer_pilot_right,x
 sta lat_right_limit
 lda gofer_pilot_top,x
 sta lat_top_limit
 lda gofer_pilot_bottom,x
 sta lat_bottom_limit
 ldx #field_unpack_end-$6270-1
@copy:
 lda field_unpack_source,x
 sta $6270,x
 dex
 bpl @copy
 jmp field_unpack

; The map bank occupies $C000 while this short mount routine runs in WRAM.
; The header at $6200 occupies at most 105 bytes before the entry at $6270.
field_unpack_source:
 base $6270
field_unpack:
 lda lat_hdr+30
 sta lat_ptr
 lda lat_hdr+31
 sta lat_ptr+1
 lda lat_hdr+29
 sta $9000
 ldy #0
 lda (lat_ptr),y
 sta lat_other
 iny
 lda (lat_ptr),y
 sta lat_other+1
 iny
 lda (lat_ptr),y
 sta lat_sign
 ldx #0
@token:
 iny
 lda (lat_ptr),y
 beq @done
 cmp #$c0
 bcs @new
 cmp #$a0
 bcs @repeat
 sty lat_save_y
 tay
 lda lat_strip_lo-1,y
 sta lat_strip_lo,x
 lda lat_strip_hi-1,y
 sta lat_strip_hi,x
 ldy lat_save_y
 inx
 bne @token
@repeat:
 sbc #$9f
 sta lat_scratch
@same:
 lda lat_strip_lo-1,x
 sta lat_strip_lo,x
 lda lat_strip_hi-1,x
 sta lat_strip_hi,x
 inx
 dec lat_scratch
 bne @same
 beq @token
@new:
 sbc #$bf
 sta lat_scratch
@allocate:
 lda lat_other
 sta lat_strip_lo,x
 clc
 adc lat_sign
 sta lat_other
 lda lat_other+1
 sta lat_strip_hi,x
 adc #0
 sta lat_other+1
 inx
 dec lat_scratch
 bne @allocate
 beq @token
@done:
 rts
field_unpack_end:
 base field_unpack_source+(field_unpack_end-$6270)

gofer_prime_camera:
 lda gofer_restart_col
 sta lat_scroll
 sec
 sbc #31
 sta lat_x
 lda gofer_restart_col+1
 sta lat_scroll+1
 sbc #0
 sta lat_x+1
 lda #64
 sta lat_shipx
 sta gofer_deadline
 lda #80
 sta lat_shipy
 rts

gofer_retry_origin:
 ldy #1
 lda lat_hdr+51
 cmp lat_scroll+1
 bcc @checkpoint
 bne @begin
 lda lat_hdr+50
 cmp lat_scroll
 bcs @begin
@checkpoint:
 ldx lat_hdr+51
 lda lat_hdr+50
 rts
@begin:
 ldx #0
 lda #GOFER_FIRST_COLUMN
 rts

; p00:5236 primes 32 columns, including guns, scripted mobiles, doors and
; scenery. Normal sector timers start only after the initial picture is ready.
gofer_prime_window:
 lda #128
 sta gofer_priming
 lda lat_x
 sta lat_scroll
 lda lat_x+1
 sta lat_scroll+1
 lda #0
 sta gofer_entry_x
@column:
 jsr gofer_prime_event
 lda gofer_entry_x
 cmp #248
 beq @done
 clc
 adc #8
 sta gofer_entry_x
 inc lat_scroll
 bne @column
 inc lat_scroll+1
 bne @column
@done:
 lda #0
 sta gofer_priming
 rts

gofer_final_prepare:
 lda #0
 sta gofer_final_init
 ldx #43
@register:
 lda lat_boss_id
 cmp #16
 bne @bands
 lda gofer_final_raster,x
 jmp @save
@bands:
 txa
 and #3
 tay
 cpx #16
 bcc @first
 cpx #32
 bcc @middle
 lda lat_arena_head+30,y
 jmp @save
@middle:
 lda lat_arena_head+26,y
 jmp @save
@first:
 lda lat_arena_head,y
@save:
 sta gofer_guard_deck,x
 dex
 bpl @register
 rts

; p27:8ADF integrates two 16-bit coordinates through seven velocity changes.
gofer_fly_active=$61c4
gofer_fly_phase=$61c5
gofer_fly_left=$61c6
gofer_fly_y=$61c7
gofer_fly_x=$61c9
gofer_oam_ready=$61cb
gofer_fly_begin:
 lda gofer_cut_id
 beq @epilogue
 rts
@epilogue:
 lda gofer_caption_bytes
 cmp #GOFER_STAR_OUT
 bcc @regular
 cmp #GOFER_STAR_OUT_LAST+1
 bcc @outward
 cmp #GOFER_STAR_IN
 bcc @regular
 cmp #GOFER_STAR_IN_LAST+1
 bcs @regular
 lda #3
 bne @field
@outward:
 lda #2
@field:
 cmp gofer_fly_active
 bne @new_field
 rts
@new_field:
 sta gofer_fly_active
 lda gofer_star_pages
 sta $c000
 lda gofer_star_pages+1
 sta $c010
 lda gofer_star_pages+2
 sta $d000
 lda gofer_star_pages+3
 sta $d010
 lda #0
 sta gofer_star_seed
 lda #1
 sta gofer_star_delay
 jmp gofer_hide_flyby
@regular:
 lda gofer_fly_active
 beq @select
 lda sequel_obj_registers
 sta $c000
 lda sequel_obj_registers+1
 sta $c010
 lda sequel_obj_registers+2
 sta $d000
 lda sequel_obj_registers+3
 sta $d010
 jsr gofer_hide_flyby
@select:
 lda #0
 sta gofer_fly_active
 lda gofer_caption_bytes
 ldx player
 beq @flight
 cmp #GOFER_DISPLAY_SHIP_0
 beq @alternate_ship
 cmp #GOFER_DISPLAY_SHIP_1
 beq @alternate_ship
 cmp #GOFER_DISPLAY_SHIP_2
 bne @flight
@alternate_ship:
 inc gofer_caption_bytes
 rts
@flight:
 ldx #0
 cmp #GOFER_FLY_0
 beq @origin
 cmp #GOFER_FLY_1
 bne @done
 ldx #4
@origin:
 ldy #0
@coord:
 lda gofer_origin_0,x
 sta gofer_fly_y,y
 inx
 iny
 cpy #4
 bne @coord
 lda #0
 cpx #4
 beq @track
 lda #7
@track:
 tax
 stx gofer_fly_phase
 lda gofer_fly_time,x
 sta gofer_fly_left
 inc gofer_fly_active
@done:
 rts

gofer_hide_flyby:
 lda #$ff
 ldx #0
@hide:
 sta $200,x
 inx
 inx
 inx
 inx
 cpx #96                       ; both flight sprites and all 24 star slots
 bcc @hide
 lda #1
 sta gofer_oam_ready
 rts

gofer_fly_tick:
 lda gofer_fly_active
 cmp #2
 bcc @ship_path
 lda #2
 sta $8000
 jsr gofer_stars_tick
 lda #3
 sta $8000
 rts
@ship_path:
 ldx gofer_fly_phase
 clc
 lda gofer_fly_y
 adc gofer_fly_dy,x
 sta gofer_fly_y
 lda gofer_fly_y+1
 adc gofer_fly_dyhi,x
 sta gofer_fly_y+1
 clc
 adc #16                       ; RC-764 raster begins on NES line 16
 sta obj_y
 clc
 lda gofer_fly_x
 adc gofer_fly_dx,x
 sta gofer_fly_x
 lda gofer_fly_x+1
 adc gofer_fly_dxhi,x
 sta gofer_fly_x+1
 sta obj_x
 dec gofer_fly_left
 bne @draw
 inx
 cpx #7
 beq @last
 cpx #14
 beq @last
 stx gofer_fly_phase
 lda gofer_fly_time,x
 sta gofer_fly_left
@draw:
 lda #0
 sta oam_pos
 sta oam_full
 ldx player
 beq @ship
 lda #POSES_PER_PLAYER
@ship:
 jsr lat_pose
 lda #1
 sta gofer_oam_ready
 rts
@last:
 lda #0
 sta gofer_fly_active
 jmp gofer_hide_flyby

; p01:65C5 determines what happens to the shot independently of the
; enemy's hit points. Carry set lets a penetrating shot reach the next actor.
gofer_impact:
 ldx lat_cursor
 ldy lat_shotlive,x
 lda gofer_impact_rules,y
 beq @consume
 cmp #2
 beq @ignite
 sec
 rts
@consume:
 lda #0
 sta lat_shotlive,x
 clc
 rts
@ignite:
 lda #15
 sta lat_shotlive,x
 lda #0
 sta gofer_shot_age,x
 lda lat_shotx,x
 sec
 sbc #8
 bcs @x
 lda #0
@x:
 sta lat_shotx,x
 lda lat_shoty,x
 sec
 sbc #8
 bcs @y
 lda #0
@y:
 sta lat_shoty,x
 clc
 rts

gofer_area_move:
 ldx lat_cursor
 lda #GOFER_FLAME_SIZE
 sta gofer_width
 sta gofer_height
 lda gofer_shot_age,x
 cmp #GOFER_FLAME_LIFE
 bcs @expired
 lda lat_motion
 beq @keep
 lda lat_shotx,x
 sec
 sbc #8
 sta lat_shotx,x
 bcc @expired
@keep:
 clc
 rts
@expired:
 sec
 rts

gofer_area_draw:
 ldx lat_cursor
 lda gofer_shot_age,x
 tay
 lda gofer_fire_slot,y
 tay
 lda gofer_fire_offset,y
 clc
 adc lat_shoty,x
 sta obj_y
 lda gofer_fire_offset+1,y
 clc
 adc lat_shotx,x
 bcs @done
 sta obj_x
 lda gofer_shot_age,x
 tay
 lda gofer_fire_pose,y
 jmp lat_pose
@done:
 rts

; Convert the last speech/effect waveform to three native VRC7 partials.
; The eight score voices are silent during this RC-764 control request.
gofer_voice_frame=$61cc
gofer_voice_ptr=$61cd
gofer_voice_values=gs_bank     ; the voice replaces the regular score until its next reset
gofer_scc_voice:
 lda gofer_voice_frame
 bne @read
 lda gofer_voice_reference+1
 sta gofer_voice_ptr
 lda gofer_voice_reference+2
 sta gofer_voice_ptr+1
 ldy #0
@patch:
 tya
 tax
 lda gofer_voice_patch,y
 jsr gofer_voice_write
 iny
 cpy #8
 bcc @patch
@read:
 lda gofer_voice_frame
 cmp #GOFER_VOICE_FRAMES
 bcc @tone
 bne @done
 ldx #$20
@off:
 lda #0
 jsr gofer_voice_write
 inx
 cpx #$23
 bcc @off
 inc gofer_voice_frame
@done:
 rts
@tone:
 lda gofer_voice_ptr
 sta brief_ptr
 lda gofer_voice_ptr+1
 sta brief_ptr+1
 lda #<gofer_voice_values
 sta brief_patch_ptr
 lda #>gofer_voice_values
 sta brief_patch_ptr+1
 lda gofer_voice_reference
 ldx #GOFER_AUX_BANK
 ldy #8
 jsr fixed_far_copy
 clc
 lda gofer_voice_ptr
 adc #9
 sta gofer_voice_ptr
 bcc @output
 inc gofer_voice_ptr+1
@output:
 ldy #0
@fm:
 ldx gofer_voice_registers,y
 lda gofer_voice_values,y
 jsr gofer_voice_write
 iny
 cpy #9
 bcc @fm
 inc gofer_voice_frame
 rts
gofer_voice_registers:
 db $30,$10,$20,$31,$11,$21,$32,$12,$22
gofer_voice_write:
 stx $9010
 nop
 nop
 nop
 sta $9030
 tya
 pha
 ldy #9
@wait:
 dey
 bne @wait
 pla
 tay
 rts

 include "gofer_final.inc"
; The Gradius II score line of the Salamander panel (lat_meter reads it with
; this bank at $C000). These ports do not count points yet: all zeros.
lat_panel_line:
 db $c1,$d9,0,$c0,$c0,$c0,$c0,$c0,$c0,$c0,0,0,$d1,$d2,0
 db $dc,$cc,$d8,$db,$ce,0,$c0,$c0,$c0,$c0,$c0,$c0,$c0
