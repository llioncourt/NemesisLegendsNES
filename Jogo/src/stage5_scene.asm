; Live installations persist in world coordinates. The eight native background
; slots and four independently destructible gun mechanisms have separate lives.
sc5_cursor=$65c0
sc5_active_count=$65c1
sc5_gun_count=$65c2
sc5_init=$65c3
sc5_live=$65c4
sc5_id=$65cc
sc5_hp=$65d4
sc5_frame=$65dc
sc5_shown=$65e4
sc5_clock=$65ec
sc5_glive=$65f4
sc5_gid=$65f8
sc5_gstep=$65fc
sc5_gmode=$6600
sc5_gclock=$6604
sc5_ghp=$6608
sc5_gy=$660c
sc5_target_count=$6610
sc5_state_end=$6611
sc5_slot_for_id=$63a0
sc5_gun_for_id=$63c1
sc5_tx=$6300
sc5_tx2=$630c
sc5_ty=$6318
sc5_ty2=$6324
sc5_target=$6330
sc5_row_left=$6340
sc5_row_right=$6360
sc5_sweep_idx=$66b4
sc5_sweep_row=$66b5
sc5_second_id=$66b6
sc5_best=$66b7
sc5_winner=$66b8
sc5_low_row=$66b9
sc5_upper=$66ba
sc5_contact_y=$66bb
sc5_queue_value=$6700
sc5_n=$66a0
sc5_rec=$66a1
sc5_top=$66a2
sc5_x=$66a3
sc5_at=$66a4
sc5_dx=$66a5
sc5_dy=$66a6
sc5_i=$66a7
sc5_j=$66a8
sc5_col=$66a9
sc5_row=$66aa
sc5_limit=$66ab
sc5_leftpx=$66ac
sc5_sign=$66ad
sc5_sx=$66ae
sc5_sy=$66af
sc5_angle=$66b0
sc5_shots=$66b1
sc5_sector_id=$66b2
sc5_pending_head=$66b3

; Find the first native trigger at a checkpoint once. Small installations
; only appear at the normal right-hand producer ($B4F1), never in its preload.
sc5_tick:
 lda sc5_init
 bne @live
 inc sc5_init
 ldx #0
@seek:
 cpx #S5_INSTALLATIONS
 bcs @live
 lda distance_hi
 cmp sc5_trigger_hi,x
 bcc @live
 bne @past
 lda distance
 cmp sc5_trigger,x
 bcc @live
 beq @live
@past:
 lda sc5_kind,x
 cmp #5
 bcc @skip
 lda sc5_left,x
 sec
 sbc cam
 sta sc5_dx
 lda sc5_left_hi,x
 sbc cam_hi
 bne @skip
 lda sc5_dx
 cmp #32
 bcs @skip
 jsr sc5_install
@skip:
 inc sc5_cursor
 ldx sc5_cursor
 jmp @seek
@live:
 ldx sc5_cursor
@match:
 cpx #S5_INSTALLATIONS
 bcs @objects
 lda sc5_trigger_hi,x
 cmp distance_hi
 bne @objects
 lda sc5_trigger,x
 cmp distance
 bne @objects
 jsr sc5_install
 inc sc5_cursor
 ldx sc5_cursor
 jmp @match
@objects:
 ldx #7
@slot:
 lda sc5_live,x
 beq @next
 stx sc5_n
 ldy sc5_id,x
 sty sc5_rec
 jsr sc5_screen
 bcs @visible
 ; When the object's right edge has left the window its graphics are
 ; already off screen; restoring physical nametables here would wrap.
 lda sc5_sign
 beq @next
 lda sc5_dx
 clc
 adc sc5_width,y
 bcs @edge
 lda #0
 sta sc5_live,x
 ldy sc5_id,x
 sta sc5_slot_for_id,y
 dec sc5_active_count
 jmp @next
@edge:
 jmp @publish
@visible:
 sta sc5_leftpx
 lda sc5_hp,x
 beq @publish
 lda sc5_kind,y
 cmp #5
 bcs @base
 jsr sc5_bud
 jmp @publish
@base:
 lda sc5_clock,x
 beq @publish
 dec sc5_clock,x
 bne @publish
 jsr sc5_mount
@publish:
 ldx sc5_n
 lda sc5_frame,x
 cmp sc5_shown,x
 beq @next
 jsr sc5_publish
@next:
 dex
 bpl @slot
 jmp sc5_guns_tick

sc5_install:
 stx sc5_rec
 ldy #7
@free:
 lda sc5_live,y
 beq @use
 dey
 bpl @free
 rts
@use:
 tya
 clc
 adc #1
 sta sc5_slot_for_id,x
 txa
 sta sc5_id,y
 lda #1
 sta sc5_frame,y
 sta sc5_live,y
 lda #0
 sta sc5_shown,y
 lda sc5_kind,x
 cmp #5
 bcs @large
 lda #15
 sta sc5_hp,y
 lda #8
 bne @ready
@large:
 lda #12
 sta sc5_hp,y
 lda #48
@ready:
 sta sc5_clock,y
 inc sc5_active_count
 rts

; Y = script row. Carry means the native object's left edge is on screen.
sc5_screen:
 lda sc5_left,y
 sec
 sbc cam
 sta sc5_dx
 lda sc5_left_hi,y
 sbc cam_hi
 sta sc5_sign
 bne @out
 lda sc5_dx
 cmp #32
 bcs @out
 asl a
 asl a
 asl a
 sec
 sbc fine
 bcc @out
 sec
 rts
@out:
 clc
 rts

sc5_bud:
 lda sc5_frame,x
 cmp #5
 bcs @mature
 dec sc5_clock,x
 bne @done
 inc sc5_frame,x
 lda #8
 sta sc5_clock,x
 rts
@mature:
 lda sc5_kind,y
 and #1
 beq @right
 lda sc5_leftpx
 sec
 sbc #32
 bcc @close
 cmp shipx
 bcs @open
 bcc @close
@right:
 lda sc5_leftpx
 clc
 adc #48
 bcs @close
 cmp shipx
 bcc @open
 beq @open
@close:
 lda #5
 sta sc5_frame,x
 rts
@open:
 lda sc5_frame,x
 cmp #6
 beq @fire
 lda #6
 sta sc5_frame,x
 lda #8
 sta sc5_clock,x
 rts
@fire:
 dec sc5_clock,x
 bne @done
 lda #8
 sta sc5_clock,x
 lda sc5_y,y
 clc
 adc #56
 sta s2_y
 lda sc5_kind,y
 tay
 lda sc5_leftpx
 clc
 adc sc5_mouth_dx-1,y
 sta s2_x
 jsr fifth_bud_shot
 ldx sc5_n
@done:
 rts

sc5_mount:
 ldx #3
@slot:
 lda sc5_glive,x
 beq @use
 dex
 bpl @slot
 ldx sc5_n
 inc sc5_clock,x
 rts
@use:
 lda #1
 sta sc5_glive,x
 inc sc5_gun_count
 lda sc5_rec
 sta sc5_gid,x
 tay
 txa
 clc
 adc #1
 sta sc5_gun_for_id,y
 lda sc5_y,y
 clc
 adc #32
 sta sc5_gy,x
 lda sc5_kind,y
 tay
 lda sc5_gy,x
 clc
 adc sc5_gun_dy-5,y
 sta sc5_gy,x
 lda #0
 sta sc5_gmode,x
 sta sc5_gstep,x
 lda #5
 sta sc5_gclock,x
 lda #48
 sta sc5_ghp,x
 rts

sc5_guns_tick:
 ldx #3
@each:
 lda sc5_glive,x
 bne @installed
 jmp @next
@installed:
 stx sc5_n
 ldy sc5_gid,x
 jsr sc5_screen
 bcc @outside
 jsr sc5_gun_left
 dec sc5_gclock,x
 bne @next
 lda sc5_gmode,x
 cmp #2
 beq @rest
 bcs @fire
 lda #5
 sta sc5_gclock,x
 lda sc5_gstep,x
 cmp #3
 bcc @extend
 lda sc5_steps,y
 clc
 adc #2
 cmp sc5_gstep,x
 beq @deployed
@extend:
 inc sc5_gstep,x
 lda sc5_kind,y
 and #1
 beq @down
 lda sc5_gy,x
 sec
 sbc #8
 jmp @y
@down:
 lda sc5_gstep,x
 cmp #4
 bcc @next
 lda sc5_gy,x
 clc
 adc #8
@y:
 sta sc5_gy,x
 jmp @next
@deployed:
 lda #2
 sta sc5_gmode,x
 lda #24
 bne @set
@rest:
 inc sc5_gmode,x
 lda #32
 bne @set
@fire:
 jsr sc5_fan
 ldx sc5_n
 lda #2
 sta sc5_gmode,x
 lda s5_gun_rest
@set:
 sta sc5_gclock,x
 jmp @next
@outside:
 lda sc5_sign
 beq @next
 lda #0
 sta sc5_glive,x
 ldy sc5_gid,x
 sta sc5_gun_for_id,y
 dec sc5_gun_count
@next:
 dex
 bmi @done
 jmp @each
@done:
 jmp sc5_target_list

sc5_gun_left:
 pha
 lda sc5_kind,y
 tay
 pla
 clc
 adc sc5_gun_dx-5,y
 sta sc5_leftpx
 ldy sc5_gid,x
 rts

sc5_fan:
 lda sc5_leftpx
 clc
 adc #16
 sta fire_x
 lda sc5_gy,x
 clc
 adc #16
 sta fire_y
 lda #0
 sta sc5_sx
 sta sc5_sy
 lda shipy
 sec
 sbc fire_y
 bcs @y
 inc sc5_sy
 eor #$ff
 clc
 adc #1
@y:
 and #$f0
 sta sc5_angle
 lda shipx
 sec
 sbc fire_x
 bcs @x
 inc sc5_sx
 eor #$ff
 clc
 adc #1
@x:
 lsr a
 lsr a
 lsr a
 lsr a
 ora sc5_angle
 tay
 lda aim_angle,y
 ldy sc5_sx
 beq @right
 eor #$ff
 clc
 adc #129
@right:
 ldy sc5_sy
 beq @quadrant
 eor #$ff
 clc
 adc #1
@quadrant:
 lsr a
 lsr a
 lsr a
 lsr a
 sta sc5_sector_id
 lda #2
 sta sc5_shots
@three:
 jsr bolt_slot
 bcc @done
 lda #2
 sta bolt_active,x
 ldy sc5_shots
 lda sc5_sector_id
 clc
 adc sc5_fan_offset,y
 and #15
 tay
 lda sc5_fan_vyl,y
 sta bolt_dy,x
 lda sc5_fan_vyh,y
 sta bolt_dy_hi,x
 lda sc5_fan_vxl,y
 sta bolt_dx,x
 lda sc5_fan_vxh,y
 sta bolt_dx_hi,x
 dec sc5_shots
 bpl @three
@done:
 rts
sc5_fan_offset:
 db $ff,1,0

sc5_guns_draw:
 lda sc5_gun_count
 beq @done
 ldx #3
@loop:
 lda oam_full
 bne @done
 lda sc5_glive,x
 beq @next
 stx sc5_n
 ldy sc5_gid,x
 jsr sc5_screen
 bcc @next
 jsr sc5_gun_left
 clc
 adc #16
 bcs @next
 sta obj_x
 lda sc5_gy,x
 clc
 adc #16
 sta obj_y
 lda sc5_gmode,x
 cmp #2
 bcc @growing
 sec
 sbc #2
 clc
 adc #4
 adc sc5_steps,y
 jmp @shape
@growing:
 lda sc5_gstep,x
@shape:
 clc
 adc sc5_gun_seq_start,y
 tay
 lda sc5_gun_seq,y
 tay
 lda sc5_guns_lo,y
 sta shape_ptr
 lda sc5_guns_hi,y
 sta shape_ptr+1
 jsr draw_shape_ptr
 ldx sc5_n
@next:
 dex
 bpl @loop
@done:
 rts

; Collision and streaming read the same frame and map-relative anchor. The CPU
; never reads PPU memory and the NMI never changes the cartridge's PRG bank.
sc5_column:
 lda sc5_active_count
 beq @done
 ldx #7
@each:
 lda sc5_live,x
 beq @next
 ldy sc5_id,x
 jsr sc5_inside
 bcc @next
 stx sc5_n
 sty sc5_rec
 jsr sc5_ptr
 ldy sc5_rec
 lda sc5_native_row,y
 sta sc5_top
 lda sc5_height,y
 sta sc5_limit
 lda sc5_dx
 sta sc5_at
@copy:
 ldy sc5_at
 lda (shape_ptr),y
 ldy sc5_top
 sta column,y
 inc sc5_top
 ldy sc5_rec
 lda sc5_at
 clc
 adc sc5_width,y
 sta sc5_at
 dec sc5_limit
 bne @copy
 ldx sc5_n
@next:
 dex
 bpl @each
@done:
 rts

sc5_inside:
 lda world
 sec
 sbc sc5_left,y
 sta sc5_dx
 lda world_hi
 sbc sc5_left_hi,y
 bne @no
 lda sc5_dx
 cmp sc5_width,y
 bcs @no
 sec
 rts
@no:
 clc
 rts
sc5_ptr:
 lda sc5_frame,x
 clc
 adc s5_base_frame,y
 tay
 lda s5_frames_lo,y
 sta shape_ptr
 lda s5_frames_hi,y
 sta shape_ptr+1
 rts

sc5_wall:
 stx sc5_row
 lda sc5_active_count
 ora sc5_gun_count
 bne @has_objects
 jmp @original
@has_objects:
 ldy world
 lda world_hi
 beq @first
 cmp #1
 beq @second_page
 jmp @original
@second_page:
 lda sc5_at_column_1+256,y
 sta sc5_second_id
 lda sc5_at_column_0+256,y
 jmp @test
@first:
 lda sc5_at_column_1,y
 sta sc5_second_id
 lda sc5_at_column_0,y
@test:
 bne @has_column
 jmp @original
@has_column:
 sec
 sbc #1
 tay
 sty sc5_rec
 lda sc5_gun_for_id,y
 beq @base
 tax
 dex
 lda world
 sec
 sbc sc5_left,y
 pha
 lda sc5_kind,y
 cmp #7
 pla
 bcs @offset
 sec
 sbc #1
@offset:
 sec
 sbc #1
 cmp #2
 bcs @base
 lda sc5_gy,x
 lsr a
 lsr a
 lsr a
 sta sc5_top
 lda sc5_row
 clc
 adc #4
 sec
 sbc sc5_top
 cmp #4
 bcs @base
 cmp sc5_gstep,x
 bcc @yes
 beq @yes
@base:
 lda sc5_slot_for_id,y
 beq @other
 tax
 dex
 lda sc5_row
 sec
 sbc sc5_native_row,y
 bcc @other
 cmp sc5_height,y
 bcs @other
 clc
 adc sc5_stride,y
 sta sc5_at
 lda world
 sec
 sbc sc5_left,y
 sta sc5_dx
 jsr sc5_ptr
 ldy sc5_at
 lda (shape_ptr),y
 ldy sc5_dx
 and bit_masks,y
 beq @no
@yes:
 sec
 rts
@other:
 lda sc5_second_id
 beq @original
 ldx #0
 stx sc5_second_id
 jmp @test
@original:
 lda mo_original
 bne @yes
@no:
 clc
 rts

; Publish only changed cells. Each frame becomes visible to the NMI when its
; entire delta is ready. Full queues leave the previous frame for the next tick.
sc5_publish:
 ldy sc5_id,x
 sty sc5_rec
 lda rock_tail
 sec
 sbc rock_head
 sec
 sbc #1
 cmp sc5_stride,y
 bcs @capacity
 jmp @done
@capacity:
 jsr sc5_ptr
 ldy sc5_rec
 lda sc5_shown,x
 clc
 adc s5_base_frame,y
 tay
 lda s5_frames_lo,y
 sta seq_ptr
 lda s5_frames_hi,y
 sta seq_ptr+1
 ldy sc5_rec
 lda sc5_left,y
 clc
 adc field_bias
 and #63
 sta sc5_col
 lda sc5_native_row,y
 clc
 adc #4
 sta sc5_row
 lda #0
 sta sc5_at
 sta sc5_j
 lda rock_head
 sta sc5_pending_head
@row:
 lda #0
 sta sc5_i
@cell:
 ldy sc5_at
 lda (shape_ptr),y
 cmp (seq_ptr),y
 beq @next
 ldx sc5_pending_head
 inx
 sta sc5_queue_value,x
 lda sc5_col
 clc
 adc sc5_i
 and #63
 sta sc5_x
 and #32
 lsr a
 lsr a
 lsr a
 ora #$20
 sta rock_hi,x
 lda sc5_row
 lsr a
 lsr a
 lsr a
 ora rock_hi,x
 sta rock_hi,x
 lda sc5_row
 asl a
 asl a
 asl a
 asl a
 asl a
 sta rock_lo,x
 lda sc5_x
 and #31
 ora rock_lo,x
 sta rock_lo,x
 stx sc5_pending_head
@next:
 inc sc5_at
 inc sc5_i
 ldy sc5_rec
 lda sc5_i
 cmp sc5_width,y
 bcc @cell
 inc sc5_row
 inc sc5_j
 lda sc5_j
 cmp sc5_height,y
 bcc @row
 lda sc5_pending_head
 sta rock_head
 ldx sc5_n
 lda sc5_frame,x
 sta sc5_shown,x
@done:
 rts

; Each live target contributes one vulnerable rectangle. The original probes
; accept a weak mouth even when the surrounding 5x5 wall is indestructible.
sc5_target_list:
 lda #0
 sta sc5_target_count
 ldx #7
@body:
 lda sc5_live,x
 bne @occupied
 jmp @next
@occupied:
 lda sc5_hp,x
 bne @healthy
 jmp @next
@healthy:
 ldy sc5_id,x
 jsr sc5_screen
 bcs @on_screen
 jmp @next
@on_screen:
 sta sc5_leftpx
 lda sc5_y,y
 clc
 adc #32
 sta sc5_top
 lda sc5_kind,y
 cmp #5
 bcs @mount
 lda sc5_frame,x
 cmp #6
 bne @next
 lda sc5_kind,y
 and #1
 beq @right
 lda sc5_leftpx
 sec
 sbc #8
 bcc @next
 jmp @bud
@right:
 lda sc5_leftpx
 clc
 adc #32
 bcs @next
@bud:
 sta sc5_leftpx
 lda sc5_top
 clc
 adc #17
 sta sc5_top
 lda #16
 sta sc5_dy
 lda #16
 bne @add
@mount:
 cmp #7
 bcs @short
 lda sc5_leftpx
 cmp #200
 bcs @next
 lda sc5_kind,y
 cmp #6
 bne @normal
 lda sc5_top
 clc
 adc #18
 sta sc5_top
 lda #8
 bne @wide
@short:
 lda sc5_leftpx
 cmp #232
 bcs @next
@normal:
 lda sc5_top
 sec
 sbc #8
 sta sc5_top
 lda #16
@wide:
 sta sc5_dy
 lda #32
@add:
 stx sc5_n
 jsr sc5_add_target
 ldx sc5_n
@next:
 dex
 bmi @guns
 jmp @body
@guns:
 ldx #3
@gun:
 lda sc5_glive,x
 beq @other
 lda sc5_gmode,x
 cmp #3
 bne @other
 ldy sc5_gid,x
 jsr sc5_screen
 bcc @other
 jsr sc5_gun_left
 lda sc5_gy,x
 sec
 sbc #2
 sta sc5_top
 lda #34
 sta sc5_dy
 stx sc5_n
 txa
 ora #$80
 tax
 lda #32
 jsr sc5_add_target
 ldx sc5_n
@other:
 dex
 bpl @gun
 rts

; A=width, X=object index (bit 7 denotes the independent moving turret).
sc5_add_target:
 ldy sc5_target_count
 sec
 sbc #1
 clc
 adc sc5_leftpx
 bcc @r
 lda #255
@r:
 sta sc5_tx2,y
 lda sc5_leftpx
 sta sc5_tx,y
 lda sc5_top
 sta sc5_ty,y
 clc
 adc sc5_dy
 sec
 sbc #1
 sta sc5_ty2,y
 txa
 sta sc5_target,y
 inc sc5_target_count
 rts

; Select the first contact along the actual projectile, then apply damage once.
sc5_hit:
 lda #255
 sta sc5_winner
 sta sc5_best
 ldx sc5_target_count
@next:
 dex
 bmi @finish
 lda win_lo
 cmp sc5_tx2,x
 bcc @left
 bne @next
@left:
 lda win_hi
 cmp sc5_tx,x
 bcc @next
 lda win_lo+1
 cmp sc5_ty2,x
 bcc @vertical
 bne @next
@vertical:
 cmp sc5_ty,x
 bcs @low
 lda sc5_ty,x
@low:
 sta sc5_low_row
 lda win_hi+1
 cmp sc5_low_row
 bcc @next
 cmp sc5_ty2,x
 bcc @high
 lda sc5_ty2,x
@high:
 sta sc5_upper
 lda profile
 bmi @beam
@scan:
 lda sc5_low_row
 sec
 sbc win_lo+1
 tay
 lda sc5_row_right,y
 cmp sc5_tx,x
 bcc @below
 lda sc5_row_left,y
 jsr sc5_candidate
@below:
 inc sc5_low_row
 lda sc5_upper
 cmp sc5_low_row
 bcs @scan
 jmp @next
@beam:
 lda win_lo
 jsr sc5_candidate
 jmp @next
@finish:
 ldx sc5_winner
 bpl @apply
 jmp @miss
@apply:
 lda sc5_best
 sta beam_sample
 sta fx_x
 lda sc5_contact_y
 sta fx_y
 ldy slot
 lda shot_kind,y
 cmp #3
 beq @laser
 lda #5
 bne @damage
@laser:
 lda #3
@damage:
 sta sc5_shots
 ldy sc5_target,x
 bmi @gun
 lda sc5_hp,y
 sec
 sbc sc5_shots
 beq @dead_base
 bcc @dead_base
 sta sc5_hp,y
 jmp sc5_dented
@dead_base:
 lda #0
 sta sc5_hp,y
 sty sc5_n
 lda sc5_id,y
 tay
 lda sc5_kind,y
 cmp #5
 lda #0
 bcc @removed
 lda #2
@removed:
 ldy sc5_n
 sta sc5_frame,y
 jmp sc5_destroy
@gun:
 tya
 and #3
 tay
 lda sc5_ghp,y
 sec
 sbc sc5_shots
 beq @dead_gun
 bcc @dead_gun
 sta sc5_ghp,y
 jmp sc5_dented
@dead_gun:
 lda #0
 sta sc5_glive,y
 sty sc5_n
 lda sc5_gid,y
 tay
 lda #0
 sta sc5_gun_for_id,y
 dec sc5_gun_count
 jmp sc5_destroy
@miss:
 clc
 rts

sc5_candidate:
 cmp sc5_tx2,x
 bcc @left
 bne @done
@left:
 cmp sc5_tx,x
 bcs @contact
 lda sc5_tx,x
@contact:
 cmp sc5_best
 bcc @first
 bne @done
@first:
 sta sc5_best
 stx sc5_winner
 lda sc5_low_row
 sta sc5_contact_y
@done:
 rts
sc5_dented:
 inc fx_request+SND_04
 sec
 rts
sc5_destroy:
 lda #$ff
 sta sc5_ty,x
 lda #3
 jsr blast_spawn
 inc fx_request+SND_08
 ldy #10
@score:
 jsr score_ten
 dey
 bne @score
 sec
 rts
