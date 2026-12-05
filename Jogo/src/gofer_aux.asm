; Switchable RC-764 helpers. $8000 keeps the shared pilot OAM and $A000
; keeps the video kernel, including both hardware interrupt vectors.
gofer_aux_dispatch:
 cmp #1
 bne @screen
 jmp gofer_aux_contact
@screen:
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
