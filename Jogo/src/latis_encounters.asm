; Tables live with the cart art. Stage initialization caches only the OAM
; directory, leaving every pose and original movement table independently banked.
lat_first=$6a00
lat_nposes=$6a50
lat_pose_lo=$6b00
lat_pose_hi=$7100
lat_arena_head=$6d00
lat_part_x=$6960
lat_part_yl=$6968
lat_part_yh=$6970
lat_part_w=$6978
lat_part_h=$6980
lat_part_hp=$6988
lat_arena_line=$690f+224
lat_arena_cursor=$6990
lat_arena_view=$6991
lat_arena_reg=$6992
lat_arena_mode=$6993
lat_arena_pending=$6994
lat_arena_low=$6995
lat_arena_high=$6996
lat_arena_parts=$6997
lat_arena_top=$6998
lat_arena_cam=$6999
lat_arena_b=$699a
lat_arena_p=$699b
lat_chip=$699d
lat_fuse_count=$699e
lat_wave_tick=$699f
lat_ai_wait=$69a0
lat_boss_clock=$69b0
lat_level_flags=lat_inventory+10
lat_cue=$69b2
lat_prize_timer=$69b3

lat_load_art:
 ldx #65
 lda #0
@empty:
 sta lat_nposes,x
 dex
 bpl @empty
 sta lat_arena_mode
 sta lat_arena_pending
 sta lat_arena_reg
 sta lat_arena_cam
 sta lat_wave_tick
 sta lat_boss_frame
 sta lat_zone
 sta lat_prize_timer
 ldx lat_stage
 lda lat_art_bank-1,x
 sta lat_chip
 sta $9000
 lda lat_art_lo-1,x
 sta lat_ptr
 lda lat_art_hi-1,x
 sta lat_ptr+1
lat_shape_read:
 ldy #0
 lda (lat_ptr),y
 beq @empty_set
 sta lat_scratch
 iny
@entry:
 lda (lat_ptr),y
 tax
 iny
 lda (lat_ptr),y
 sta lat_first,x
 iny
 lda (lat_ptr),y
 sta lat_nposes,x
 iny
 dec lat_scratch
 bne @entry
 lda (lat_ptr),y
 sta lat_scratch
 iny
 ldx #0
@frames:
 lda (lat_ptr),y
 sta lat_pose_lo,x
 iny
 lda (lat_ptr),y
 sta lat_pose_hi,x
 iny
 inx
 dec lat_scratch
 bne @frames
@empty_set:
 rts

lat_art_pose:
 ; X = RC-758 entity type, A = frame in this type's scene-specific repertoire.
 ldy lat_nposes,x
 beq @skip
@wrap:
 cmp lat_nposes,x
 bcc @pick
 sec
 sbc lat_nposes,x
 jmp @wrap
@pick:
 clc
 adc lat_first,x
 tax
 lda lat_pose_lo,x
 sta shape_ptr
 lda lat_pose_hi,x
 sta shape_ptr+1
 lda lat_chip
 sta $9000
 ldy #0
 lda (shape_ptr),y
 beq @skip
 lda oam_full
 bne @skip
 jmp lat_pose_parts
@skip:
 rts

lat_actors:
 jsr lat_formations
 ldx #11
@actor:
 stx lat_actor
 lda lat_kind,x
 beq @next
 cmp #$80
 bcs @special
 inc lat_age,x
 jsr lat_enemy_step
 ldx lat_actor
 lda lat_kind,x
 beq @next
 jsr lat_touch
 jmp @next
@special:
 inc lat_age,x
 cmp #$81
 beq @item
 lda lat_age,x
 cmp #14
 bcc @next
 lda #0
 sta lat_kind,x
 jmp @next
@item:
 jsr lat_drift
 jsr lat_collect
@next:
 ldx lat_actor
 dex
 bpl @actor
 jsr lat_bolts
 jsr lat_join
 jmp lat_arena_stream

lat_formations:
 lda lat_action
 cmp #5
 bcc @early
 bmi @early
 rts
@early:
 lda lat_group
 beq @sectors
 dec lat_wave_wait
 bne @sectors
 lda lat_wave_type
 sta lat_entry
 lda lat_wave_y
 sta lat_cross
 lda #0
 sta lat_flags_in
 jsr lat_spawn_edge
 bcs @retry
 dec lat_group
 lda #6
 ldx lat_wave_type
 cpx #10
 bne @eleven
 lda #4
 bne @reset
@eleven:
 cpx #11
 bne @reset
 lda #8
 bne @reset
@retry:
 lda #1
@reset:
 sta lat_wave_wait
@sectors:
 lda lat_zone
 lsr a
 lsr a
 lsr a
 lsr a
 jsr lat_sector
 lda lat_rank
 cmp #10
 bcc @done
 lda lat_zone
 and #15
 jmp lat_sector
@done:
 rts

lat_sector:
 tax
 beq @done
 lda lat_sector_wait,x
 beq @due
 dec lat_sector_wait,x
 rts
@due:
 stx lat_sel
 lda lat_sector_delay,x
 sta lat_sector_wait,x
 ldy lat_stage
 txa
 clc
 adc lat_sector_offset-1,y
 tay
 lda lat_sectors_flat,y
 sta lat_entry
 lda #0
 sta lat_flags_in
 inc lat_wave_tick
 lda lat_wave_tick
 and #7
 tay
 lda lat_wave_ports,y
 sta lat_cross
 lda lat_sel
 cmp #4
 bne @create
 lda #$30
 sta lat_cross
@create:
 jmp lat_spawn_edge
@done:
 rts

lat_enemy_step:
 lda lat_kind,x
 cmp #10
 beq @early
 cmp #11
 bne @field
@early:
 jmp lat_early_motion
@field:
 cmp #3
 beq lat_growing
 cmp #1
 beq lat_gun_tick
 cmp #$1c
 beq lat_gun_tick
 cmp #$1f
 beq lat_gun_tick
 cmp #$24
 beq lat_gun_tick
 cmp #12
 beq lat_drift
 cmp #$1b
 beq lat_drift
 cmp #$20
 beq lat_drift
 lda lat_age,x
 and #3
 bne @forward
 lda lat_kind,x
 cmp #9
 beq @target
 cmp #8
 beq @target
 cmp #$11
 bne @forward
@target:
 lda lat_ay,x
 cmp lat_shipy
 beq @forward
 bcc @lower
 dec lat_ay,x
 jmp @forward
@lower:
 inc lat_ay,x
@forward:
 lda axis
 bne lat_fly_down
 jmp lat_fly_left

lat_growing:
 lda lat_age,x
 lsr a
 lsr a
 sta lat_phase,x
 jmp lat_drift
lat_gun_tick:
 lda lat_age,x
 and #63
 bne lat_drift
 jsr lat_enemy_fire
 ldx lat_actor
lat_drift:
 lda lat_motion
 beq @done
 cmp #2
 beq @up
 cmp #3
 beq @down
 cmp #4
 beq @left
 lda lat_ax,x
 sec
 sbc #8
 bcc lat_remove
 sta lat_ax,x
 rts
@up:
 lda lat_ay,x
 clc
 adc #8
 cmp lat_out_limit
 bcs lat_remove
 sta lat_ay,x
 rts
@down:
 lda lat_ay,x
 sec
 sbc #8
 bcc lat_remove
 sta lat_ay,x
 rts
@left:
 lda lat_ax,x
 clc
 adc #8
 bcs lat_remove
 sta lat_ax,x
@done:
 rts

lat_fly_left:
 lda lat_ax,x
 sec
 sbc #2
 bcc lat_remove
 sta lat_ax,x
 rts
lat_fly_down:
 lda lat_ay,x
 clc
 adc #2
 cmp lat_out_limit
 bcs lat_remove
 sta lat_ay,x
 rts
lat_remove:
 lda #0
 sta lat_kind,x
 rts

lat_early_motion:
 ; p12:A8C6 turns the opening line across the screen at X=$98/$9C or Y=$64.
 lda lat_kind,x
 cmp #11
 beq @across
 lda lat_phase,x
 bne @bend
 lda axis
 beq @horizontal
 lda lat_ay,x
 cmp #100
 bcc lat_fly_down
 jmp @turn
@horizontal:
 lda lat_ax,x
 cmp #156
 bcs lat_fly_left
@turn:
 inc lat_phase,x
 lda #8
 sta lat_ai_wait,x
@bend:
 lda lat_phase,x
 cmp #1
 bne @across
 dec lat_ai_wait,x
 bne @step
 inc lat_phase,x
@step:
 lda lat_anchor,x
 cmp #80
 bcc @positive
 lda #248
 bne @move
@positive:
 lda #8
@move:
 ldy axis
 beq @y
 clc
 adc lat_ax,x
 sta lat_ax,x
 rts
@y:
 clc
 adc lat_ay,x
 sta lat_ay,x
 rts
@across:
 jmp lat_fly_left

lat_enemy_fire:
 ldy #7
@slot:
 lda lat_bullet_live,y
 beq @shoot
 dey
 bpl @slot
 rts
@shoot:
 lda #1
 sta lat_bullet_live,y
 lda lat_ax,x
 clc
 adc #4
 sta lat_bulletx,y
 cmp lat_shipx
 lda #1
 bcc @dx
 lda #255
@dx:
 sta lat_bullet_dx,y
 lda lat_ay,x
 clc
 adc #4
 sta lat_bullety,y
 cmp lat_shipy
 lda #1
 bcc @dy
 lda #255
@dy:
 sta lat_bullet_dy,y
 rts

lat_bolts:
 ldx #7
@loop:
 stx lat_actor
 lda lat_bullet_live,x
 beq @next
 lda lat_bulletx,x
 clc
 adc lat_bullet_dx,x
 sta lat_bulletx,x
 beq @remove
 lda lat_bullety,x
 clc
 adc lat_bullet_dy,x
 sta lat_bullety,x
 cmp lat_draw_limit              ; the window's bottom (168, or 208 in vertical fields)
 bcs @remove
 ldy two_players
@pilot:
 lda lat_shipx,y
 sec
 sbc lat_bulletx,x
 clc
 adc #3
 cmp #7
 bcs @other
 lda lat_shipy,y
 sec
 sbc lat_bullety,x
 clc
 adc #3
 cmp #7
 bcs @other
 sty lat_pilot
 jsr lat_hit_pilot
 ldx lat_actor
@remove:
 lda #0
 sta lat_bullet_live,x
 beq @next
@other:
 dey
 bpl @pilot
@next:
 ldx lat_actor
 dex
 bpl @loop
 rts

lat_shot_impact:
 lda lat_boss_id
 beq @actors
 jsr lat_part_hit
 bcs @hit
@actors:
 ldx #11
@scan:
 lda lat_kind,x
 beq @next
 bmi @next
 tay
 lda obj_x
 sec
 sbc lat_ax,x
 bcc @next
 cmp lat_actor_width,y
 bcs @next
 lda obj_y
 sec
 sbc lat_ay,x
 bcc @next
 cmp lat_actor_height,y
 bcs @next
 lda lat_hp,x
 cmp #255
 beq @hit
 dec lat_hp,x
 bne @hit
 lda #0
 sta lat_age,x
 lda #$80
 sta lat_kind,x
 inc fx_request+SND_03
 lda lat_face,x
 and #$c0
 beq @score
 lda #$81
 sta lat_kind,x
@score:
 ldy lat_cursor                  ; the pilot of the shot
 lda lat_owner,y
 tay
 ldx #LAT_KILL
 jsr lat_gain
@hit:
 sec
 rts
@next:
 dex
 bpl @scan
 clc
 rts

lat_touch:
 ldy two_players
@pilot:
 sty lat_pilot
 lda lat_lives,y
 beq @next
 lda lat_shipx,y
 sec
 sbc lat_ax,x
 bcc @next
 sta lat_scratch
 lda lat_kind,x
 tax
 lda lat_scratch
 cmp lat_actor_width,x
 ldx lat_actor
 bcs @next
 lda lat_shipy,y
 sec
 sbc lat_ay,x
 bcc @next
 sta lat_scratch
 lda lat_kind,x
 tax
 lda lat_scratch
 cmp lat_actor_height,x
 ldx lat_actor
 bcs @next
 jsr lat_hit_pilot
 ldx lat_actor
@next:
 ldy lat_pilot
 dey
 bpl @pilot
 rts

lat_collect:
 ldy two_players
@pilot:
 lda lat_shipx,y
 sec
 sbc lat_ax,x
 clc
 adc #6
 cmp #16
 bcs @next
 lda lat_shipy,y
 sec
 sbc lat_ay,x
 clc
 adc #6
 cmp #16
 bcs @next
 lda lat_box,y                   ; p02:97EB: the next box, 1-7
 clc
 adc #1
 cmp #8
 bcc @box
 lda #1
@box:
 sta lat_box,y
@clear:
 inc fx_request+SND_07
 lda #0
 sta lat_kind,x
 ldx #LAT_CAPSULE
 jmp lat_gain
@next:
 dey
 bpl @pilot
 rts

lat_draw_actors:
 ldx #11
@loop:
 stx lat_actor
 lda lat_kind,x
 beq @next
 lda lat_ax,x
 sta obj_x
 lda lat_ay,x
 cmp lat_draw_limit
 bcs @next
 sta obj_y
 lda lat_kind,x
 bmi @effect
 tay
 lda lat_age,x
 lsr a
 lsr a
 lsr a
 cpy #3
 bne @gun
 lda lat_phase,x
@gun:
 ; Type 1, the gun of the first event list: one pose per side and colour,
 ; picked by bits 5 and 6 of its event byte (p02:8077, latis_art.gun_shapes).
 cpy #1
 bne @dispatch
 lda lat_face,x
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
@dispatch:
 sty lat_sel
 ldx lat_sel
 jsr lat_art_pose
 jmp @next
@effect:
 cmp #$81
 beq @prize
 lda lat_age,x
 lsr a
 lsr a
 cmp #3
 bcc @burst
 lda #2
@burst:
 clc
 adc #12
 ldx #0
 jsr lat_ship_pose
 jmp @next
@prize:
 lda #16
 ldx #0
 jsr lat_ship_pose
@next:
 ldx lat_actor
 dex
 bpl @loop
 ldx #7
@bolt:
 stx lat_actor
 lda lat_bullet_live,x
 beq @skip
 lda lat_bulletx,x
 sta obj_x
 lda lat_bullety,x
 sta obj_y
 lda #15
 ldx #0
 jsr lat_ship_pose
@skip:
 ldx lat_actor
 dex
 bpl @bolt
 jmp lat_boss_effect

lat_join:
 lda two_players
 beq @done
 lda lat_lives
 beq @done
 lda lat_lives+1
 beq @done
 lda lat_fused
 bne @attached
 inc lat_fuse_clock
 lda lat_fuse_clock
 cmp #6
 bcc @done
 lda #0
 sta lat_fuse_clock
 ldx axis
 lda lat_shipx
 sec
 sbc lat_shipx+1
 bcs @x
 eor #255
 adc #1
@x:
 cmp lat_dock_w,x
 bcs @done
 lda lat_shipy
 sec
 sbc lat_shipy+1
 bcs @y
 eor #255
 adc #1
@y:
 cmp lat_dock_h,x
 bcs @done
 lda #1
 sta lat_fused
 lda #48
 sta lat_fuse_count
@attached:
 lda lat_shipx
 sta lat_shipx+1
 lda lat_shipy
 sta lat_shipy+1
 lda lat_anim
 and #63
 bne @done
 dec lat_fuse_count
 bne @done
 lda #0
 sta lat_fused
 lda lat_shipx
 sec
 sbc #18
 sta lat_shipx+1
@done:
 rts
lat_dock_w:
 db 16,8
lat_dock_h:
 db 8,16
 include "latis_boss.asm"
