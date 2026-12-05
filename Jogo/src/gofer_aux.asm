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

gofer_aux_pilot:
 ldx #0
 stx oam_pos
 stx oam_full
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
 rts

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

 include "gofer_final.inc"
