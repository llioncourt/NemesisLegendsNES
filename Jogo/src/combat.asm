; Flight-only workspace. The original pilot equipment is reset on death.
laser_level=$90
ink_ptr=$91
win_lo=$93                ; x, y (inclusive screen-space bounds)
win_hi=$95
local_lo=$97
local_hi=$99
actor_i=$9b
axis_center=$9c
offset_signed=$9d
mask_l=$9e
mask_r=$9f
mask_row=$a0
profile=$a1
prior_x=$a2
prior_y=$a3
bound_l=$a4
bound_r=$a5
beam_sample=$a6
sample_y=$a8
restore_x=$a9
restore_y=$aa
combat_lava_present=$ab
special_live=$ac
shot_exit=$ad
nearest=$ae
nearest_x=$af
beam_clip=$b0
hull_ptr=$b8
hull_x=$ba
beam_first=$b2
draw_slot=$b3
draw_count=$b4
strip_at=$b5
strip_max=$b6
strip_step=$b7
beam_width=$6d00
beam_phase=$6d09
beam_capacity=$6d12
near_lo=$7de7             ; x, y: the window widened by the 16x16 actor box
near_hi=$7de9

combat_launch:
 sta shot_type
 cmp #3
 bne @free
 ldx #8
@owner:
 lda shots,x
 beq @prev
 lda shot_kind,x
 cmp #3
 bne @prev
 lda shot_owner,x
 cmp mount
 beq @busy
@prev:
 dex
 bpl @owner
@free:
 ldx #8
@find:
 lda shots,x
 beq @place
 dex
 bpl @find
@busy:
 rts
@place:
 lda mount
 bne @silent_mount
 lda shot_type
 cmp #3
 beq @laser_sound
 inc fx_request+SND_01
 jmp @silent_mount
@laser_sound:
 inc fx_request+SND_02
@silent_mount:
 lda #1
 sta shots,x
 lda shot_type
 sta shot_kind,x
 lda mount
 sta shot_owner,x
 jsr muzzle_x
 sta shot_x,x
 lda fire_y
 ldy shot_type
 cpy #2
 bne @missile
 clc
 adc #5
@missile:
 cpy #4
 bne @position
 clc
 adc #10
@position:
 sta shot_y,x
 lda #0
 sta shot_age,x
 sta beam_width,x
 sta beam_phase,x
 ldy laser_level
 beq @done
 lda beam_maximum-1,y
 sta beam_capacity,x
@done:
 rts

muzzle_x:
 cmp #1                   ; A = owner: ship, first Option, second Option
 lda fire_x
 bcs @option
 clc
 adc #12
 rts
@option:
 clc
 adc #7
 rts

combat_move:
 ldx #11
 lda #0
@lava:
 ora lava_live,x
 dex
 bpl @lava
 sta combat_lava_present
 lda arm_live
 ora arm_live+1
 ora fort_state
 sta special_live
 lda flow_state
 bne @slots
 lda s4_mode
 bne @special
 lda room
 cmp #7
 bne @seventh_hatch
 lda s8_hatch_hp
 ora s8_hatch_hp+1
 bne @special
 lda room
@seventh_hatch:
 cmp #P6_ROOM
 bcs @special
 cmp #P5_ROOM
 beq @special
 cmp #P4_ROOM
 beq @special
 cmp #P3_ROOM
 beq @special
 cmp #P3_CAVE
 beq @special
 cmp #P2_ROOM
 beq @special
 cmp #SECOND_ROOM
 beq @special
 cmp #6
 bne @fifth_hatch
 lda s7_hatch_hp
 bne @special
 lda room
@fifth_hatch:
 cmp #4
 bne @third
 lda sc5_target_count
 bne @special
 lda room
@third:
 cmp #2
 beq @special
 lda boss
 cmp #1
 beq @special
 cmp #3
 beq @special
 cmp #5
 bne @slots
@special:
 inc special_live
@slots:
 ldx #8
@next:
 lda shots,x
 beq @skip
 stx slot
 lda shot_x,x
 sta prior_x
 lda shot_y,x
 sta prior_y
 inc shot_age,x
 lda #0
 sta shot_exit
 lda shot_kind,x
 cmp #3
 bne @bullet
 jsr move_beam
 jmp @retire
@bullet:
 jsr move_bullet
@retire:
 ldx slot
 lda shot_exit
 beq @skip
 lda #0
 sta shots,x
@skip:
 dex
 bpl @next
 lda grace
 ora death
 ora forge_invincible
 bne @done
 jsr pilot_window
 jsr near_bounds
 ldx #11
 lda combat_lava_present
 beq @pilot
 ldx #23
@pilot:
 cpx #12
 bcc @field_actor
 lda lava_live-12,x
 beq @previous
 ldy lava_x-12,x
 lda lava_y-12,x
 jmp @check_actor
@field_actor:
 lda enemy,x
 beq @previous
 cmp #P5_RAY
 beq @previous
 ldy enemy_x,x
 lda enemy_y,x
@check_actor:
 ; Only an actor whose box meets the cockpit can pass actor_test.
 cmp near_lo+1
 bcc @previous
 cmp near_hi+1
 beq @row_met
 bcs @previous
@row_met:
 cpy near_lo
 bcc @previous
 cpy near_hi
 beq @touch
 bcs @previous
@touch:
 jsr actor_test
 bcc @previous
 cpx #12
 bcc @harm
 lda #0
 sta lava_live-12,x
@harm:
 jmp harm
@previous:
 dex
 bpl @pilot
@done:
 rts

; Preserve the last visible part of a shot when it exits at x=255.
bullet_advance:
 clc
 adc prior_x
 bcc @write
 inc shot_exit
 lda #255
@write:
 sta shot_x,x
 rts

move_bullet:
 lda shot_kind,x
 cmp #4
 beq @missile
 sec
 sbc #1
 sta profile                ; 0 = straight, 1 = diagonal
 lda #8
 jsr bullet_advance
 lda profile
 beq @query
 lda prior_y
 sec
 sbc #4
 cmp #32
 bcs @set_y
 inc shot_exit
@set_y:
 sta shot_y,x
 jmp @query
@missile:
 lda #3
 jsr bullet_advance
 ldy room
 cpy #P5_ROOM
 bne @seeking_ground
 ldy #1
 bne @missile_profile
@seeking_ground:
 lda prior_y
 clc
 adc #4
 sta target_y
 lda shot_x,x
 jsr combat_wall
 bcs @ground
 lda prior_y
 clc
 adc missile_level
 adc #1
 cmp #208
 bcc @drop
 inc shot_exit
@drop:
 sta shot_y,x
 ldy missile_level
 iny                       ; profiles: climb, level, fall 1, fall 2, fall 3
 iny
 bne @missile_profile
@ground:
 lda prior_y
 sta target_y
 lda shot_x,x
 jsr combat_wall
 ldy #1
 bcc @missile_profile
 dec shot_y,x
 dec shot_y,x
 dey
@missile_profile:
 tya
 clc
 adc #2
 sta profile
 lda ticks
 and #2
 beq @query
 lda profile
 clc
 adc #5
 sta profile
@query:
 ldx profile
 ldy sweep_left,x
 lda prior_x
 jsr signed_offset
 sta win_lo
 ldy sweep_right,x
 lda prior_x
 jsr signed_offset
 sta win_hi
 ldy sweep_top,x
 lda prior_y
 jsr signed_offset
 sta win_lo+1
 ldy sweep_bottom,x
 lda prior_y
 jsr signed_offset
 sta win_hi+1
 lda win_lo+1
 clc
 adc win_hi+1
 ror a
 sta sample_y
 jsr special_path
 bcs @hit
 jsr stone_bullet_path
 bcs @hit
 jsr shoot_actors
 bcc @done
@hit:
 inc shot_exit
@done:
 rts

; A normal shot erases one native $44. Double rises one pixel per two
; pixels of travel. Sample the swept path up to the clamped right edge.
stone_bullet_path:
 lda room
 cmp #P2_ROOM
 beq @check_boss
 cmp #6
 beq @field
 cmp #1
 bne @miss
@check_boss:
 lda boss
 bne @miss
@field:
 lda flow_state
 bne @miss
 ldx slot
 lda shot_kind,x
 cmp #4
 bcs @miss
 lda prior_x
 sta stone_x
 lda prior_y
 sta stone_y
 lda #0
 sta stone_dx
@cell:
 lda stone_y
 sta target_y
 lda stone_x
 jsr rock_bullet_sample
 bcs @finish
@advance:
 lda stone_x
 cmp shot_x,x
 bcs @miss
 inc stone_x
 inc stone_dx
 lda shot_kind,x
 cmp #2
 bne @horizontal
 lda stone_dx
 and #1
 bne @horizontal
 dec stone_y
 lda stone_y
 and #7
 cmp #7
 beq @cell
@horizontal:
 lda stone_x
 clc
 adc fine
 and #7
 beq @cell
 jmp @advance
@miss:
 clc
@finish:
 rts

; A is a screen coordinate and Y a signed pixel offset. Edge arithmetic
; saturates, so enemies and shots on opposite edges can never touch.
signed_offset:
 sty offset_signed
 clc
 adc offset_signed
 ldy offset_signed
 bmi @negative
 bcc @done
 lda #255
 rts
@negative:
 bcs @done
 lda #0
@done:
 rts

move_beam:
 lda beam_phase,x
 bne @detached
 ldy shot_owner,x
 cpy options
 beq @follow
 bcc @follow
 lda #1                  ; Option removed while firing: release its live beam
 sta beam_phase,x
 bne @detached
@follow:
 cpy #0
 beq @pilot
 lda option_y-1,y
 sta shot_y,x
 lda option_x-1,y
 sta fire_x
 tya
 jmp @emitter
@pilot:
 lda shipy
 sta shot_y,x
 lda shipx
 sta fire_x
 lda #0
@emitter:
 jsr muzzle_x
 sta shot_x,x
 ; The original keeps remaining growth separate from the clipped length.
 ; A pilot against the right edge must release the beam on time as well.
 lda beam_capacity,x
 cmp beam_motion
 bcc @final_growth
 beq @final_growth
 sec
 sbc beam_motion
 sta beam_capacity,x
 lda beam_motion
 jmp @extend
@final_growth:
 inc beam_phase,x
@extend:
 clc
 adc beam_width,x
 sta beam_width,x
 jmp @bounds
@detached:
 lda shot_x,x
 clc
 adc beam_motion+1
 bcc @on_screen
 jmp @ended
@on_screen:
 sta shot_x,x
 lda beam_phase,x
 cmp #2
 bne @bounds
 lda beam_width,x
 sec
 sbc beam_motion+2
 beq @ended
 bcc @ended
 sta beam_width,x
@bounds:
 lda beam_width,x
 beq @ended
 sec
 sbc #1
 clc
 adc shot_x,x
 bcc @screen
 lda #0
 sec
 sbc shot_x,x
 sta beam_width,x
 lda #255
@screen:
 sta win_hi
 lda shot_x,x
 sta win_lo
 lda shot_y,x
 sta sample_y
 sta win_hi+1
 sec
 sbc #1
 sta win_lo+1
 lda #$ff
 sta profile
 lda #0
 sta beam_clip
 jsr beam_terrain
 jsr special_path
 bcc @wall
 lda beam_sample
 sta win_hi
 lda #1
 sta beam_clip
@wall:
 ldx slot
 lda beam_clip
 beq @actors
 lda #2
 sta beam_phase,x
 lda win_hi
 sec
 sbc win_lo
 sta beam_width,x
 beq @ended
 dec win_hi               ; last open pixel, excluding the obstruction
@actors:
 jsr beam_reflection
 jsr shoot_actors
 rts
@ended:
 inc shot_exit
 rts

; One collision bit per 8px world tile. The first point in each new tile
; is tested, including the partial tile at the muzzle. Boss hull/weak-point
; masks are handled by the original boss routines in special_path.
beam_terrain:
 lda boss
 cmp #5
 beq @done
 cmp #1
 bne @terrain
 lda room
 cmp #4
 bne @done
@terrain:
 lda win_lo
 sta beam_sample
@check:
 lda sample_y
 sta target_y
 lda beam_sample
 jsr combat_scenery
 bcs @blocked
 lda sample_y
 and #7
 bne @next_tile
 lda sample_y
 sec
 sbc #1
 sta target_y
 lda beam_sample
 jsr combat_scenery
 bcs @blocked
@next_tile:
 lda beam_sample
 clc
 adc fine
 and #7
 eor #7
 sec
 adc beam_sample           ; advance by 8 - ((x + fine) & 7)
 bcs @done
 cmp win_hi
 beq @next
 bcs @done
@next:
 sta beam_sample
 jmp @check
@blocked:
 lda #1
 sta beam_clip
 lda beam_sample
 sta win_hi
@done:
 rts

special_path:
 lda special_live
 bne @active
 clc
 rts
@active:
 jsr p4_room_test
 bne @older_room
 lda win_lo
 jmp @start
@older_room:
 cmp #P3_ROOM
 beq @planet
 cmp #P3_CAVE
 beq @planet
 cmp #P2_ROOM
 beq @planet
 cmp #SECOND_ROOM
 bne @legacy_special
@planet:
 lda boss
 bne @previous
 jmp combat_special
@legacy_special:
 cmp #7
 bne @sixth
 lda s8_hatch_hp
 ora s8_hatch_hp+1
 ora fort_health
 ora fort_health+1
 beq @miss
 jmp fifth_sweep
@sixth:
 cmp #5
 bne @fifth
 lda boss
 bne @previous
 jmp fifth_sweep
@fifth:
 cmp #4
 bne @previous
 lda boss
 bne @previous
 jmp fifth_sweep
@previous:
 lda s4_mode
 beq @other
 jsr fourth_bounds
 bcc @miss
 jmp boss_path
@other:
 lda win_lo
 ldy boss
 cpy #1
 beq @boss
 cpy #5
 bne @start
@boss:
 jmp boss_path
@start:
 sta beam_sample
 ldx slot
 lda shot_x,x
 sta restore_x
 lda shot_y,x
 sta restore_y
 lda sample_y
 sta shot_y,x
@probe:
 lda beam_sample
 sta shot_x,x
 jsr combat_special
 bcs @restore
 lda beam_sample
 cmp win_hi
 beq @restore_miss
 clc
 adc #4
 bcs @tip
 cmp win_hi
 bcc @again
@tip:
 lda win_hi
@again:
 sta beam_sample
 jmp @probe
@restore_miss:
 clc
@restore:
 lda restore_x
 sta shot_x,x
 lda restore_y
 sta shot_y,x
 rts
@miss:
 clc
 rts

; One damage event per ordinary enemy. Solid terrain clips the query before
; this pass. A finite bullet is consumed by the nearest intersecting target.
; The scan order and every actor_test call that can succeed are unchanged;
; actors whose 16x16 box misses the window are skipped before the call.
shoot_actors:
 lda #$ff
 sta nearest
 sta nearest_x
 jsr near_bounds
 ldx #11
 lda combat_lava_present
 beq @field
 ldx #23
@lava:
 lda lava_live-12,x
 beq @lava_next
 lda lava_y-12,x
 cmp near_lo+1
 bcc @lava_next
 cmp near_hi+1
 beq @lava_row
 bcs @lava_next
@lava_row:
 lda lava_x-12,x
 cmp near_lo
 bcc @lava_next
 cmp near_hi
 beq @lava_test
 bcs @lava_next
@lava_test:
 jsr @try
@lava_next:
 dex
 cpx #12
 bcs @lava
@field:
 lda enemy,x
 beq @next
 cmp #P5_RAY
 beq @next
 cmp #33
 beq @next
 lda enemy_y,x
 cmp near_lo+1
 bcc @next
 cmp near_hi+1
 beq @row
 bcs @next
@row:
 lda enemy_x,x
 cmp near_lo
 bcc @next
 cmp near_hi
 beq @test
 bcs @next
@test:
 jsr @try
@next:
 dex
 bpl @field
 ldx nearest
 bmi @miss
 jsr kill_actor
 sec
 rts
@miss:
 clc
 rts
@try:
 jsr actor_test
 bcc @done
 lda profile
 cmp #$ff
 bne @finite
 jmp kill_actor
@finite:
 lda actor_center_x
 cmp nearest_x
 bcc @closer
 bne @done
@closer:
 sta nearest_x
 stx nearest
@done:
 rts

; local_interval accepts a centre c on an axis exactly when
; win_lo-7 <= c <= win_hi+8, both clamped to the screen.
near_bounds:
 ldy #1
@axis:
 lda win_lo,y
 sec
 sbc #7
 bcs @low
 lda #0
@low:
 sta near_lo,y
 lda win_hi,y
 clc
 adc #8
 bcc @high
 lda #255
@high:
 sta near_hi,y
 dey
 bpl @axis
 rts
kill_actor:
 cpx #12
 bcc @field
 lda lava_x-12,x
 sta fx_x
 lda lava_y-12,x
 sta fx_y
 inc fx_request+SND_09
 lda #0
 jsr blast_spawn
 lda #0
 sta lava_live-12,x
 rts
@field:
 lda enemy,x
 cmp #38
 beq @armor
 cmp #44
 beq @multi_hit
 cmp #40
 bne @other_enemy
@multi_hit:
 dec n2_timer,x
 bne @armor
 jmp @kill
@other_enemy:
 cmp #22
 bne @chaser
 jmp eighth_block_hit
@chaser:
 cmp #19
 bne @regular
 ldy profile
 bmi @kill
 dec s7_chase_hp,x
 beq @kill
 rts
@regular:
 cmp #12
 beq @armor
 cmp #15
 bne @fragile
@armor:
 inc fx_request+SND_04
 rts
@fragile:
 cmp #16
 bne @usual
 stx actor_i
 jsr score_ten
 jsr score_ten
 jsr score_ten
 jsr score_ten
 ldx actor_i
 jmp @kill
@usual:
 cmp #11
 bne @kill
 rts
@kill:
 stx actor_i
 jsr award_enemy
 jsr score_ten
 ldx actor_i
 rts

; The cockpit overlaps the same enemy silhouette used for a weapon hit.
pilot_window:
 lda shipx
 sec
 sbc #3
 sta win_lo
 clc
 adc #6
 sta win_hi
 lda shipy
 sec
 sbc #2
 sta win_lo+1
 clc
 adc #4
 sta win_hi+1
 lda #$ff
 sta profile
 rts

actor_center_x=$d1
actor_center_y=$d2
actor_test:
 stx actor_i
 cpx #12
 bcc @regular_center
 lda lava_x-12,x
 sta actor_center_x
 lda lava_y-12,x
 jmp @center
@regular_center:
 lda enemy,x
 cmp #25
 bne @active_actor
 lda enemy_phase,x
 beq @hidden
 cmp #4
 bcc @solid
@hidden:
 clc
 rts
@active_actor:
 lda enemy,x
 cmp #14
 bne @growth
 lda enemy_phase,x
 bne @solid
 clc
 rts
@growth:
 ; MSX p03:$ACB0/$ACDA: both contact flags are zero until full growth.
 lda enemy,x
 cmp #8
 bne @solid
 lda s2_pose,x
 cmp #11
 bcs @solid
 clc
 rts
@solid:
 lda enemy_x,x
 sta actor_center_x
 lda enemy_y,x
@center:
 sta actor_center_y
 ldy #1
 jsr local_interval
 bcs @vertical
 rts
@vertical:
 lda actor_center_x
 ldy #0
 jsr local_interval
 bcs @horizontal
 rts
@horizontal:
 lda win_lo
 sta bound_l
 lda win_hi
 sta bound_r
 cpx #12
 bcc @regular_pose
 lda #23
 jmp @pose
@regular_pose:
 lda enemy,x
 cmp #23
 bcc @older_actor
 jsr planet_mask
 jmp @mask_ready
@older_actor:
 lda room
 cmp #7
 bne @seventh_mask
 lda enemy,x
 cmp #2
 beq @squad_mask
 cmp #5
 beq @ducker_mask
 jsr eighth_pose
 clc
 adc #S8_MASK_BASE
 jmp @pose
@squad_mask:
 jmp @upright
@ducker_mask:
 jmp @common
@seventh_mask:
 cmp #6
 bne @sixth_mask
 lda enemy,x
 cmp #2
 beq @upright
 jsr seventh_pose
 clc
 adc #S7_MASK_BASE
 jmp @pose
@sixth_mask:
 cmp #5
 bne @legacy_mask
 jsr sixth_pose
 clc
 adc #S6_MASK_BASE
 jmp @pose
@legacy_mask:
 lda enemy,x
 cmp #7
 bne @first
 lda enemy_phase,x
 clc
 adc #13
 bne @pose
@first:
 cmp #12
 bcc @old
 lda s2_pose,x
 clc
 adc #52-12
 jmp @pose
@old:
 cmp #9
 bcc @earlier
 lda s2_pose,x
 clc
 adc #36
 bne @pose
@earlier:
 cmp #3
 beq @stone_field
 cmp #4
 beq @stone_field
 cmp #8
 bne @common
@stone_field:
 lda s2_pose,x
 clc
 adc #24
 bne @pose
@common:
 cmp #5
 bne @upright
 lda enemy_origin,x
 beq @upright
 jsr actor_pose
 clc
 adc #46-FLIGHT_ENEMY-3
 jmp @pose
@upright:
 jsr actor_pose
 sec
 sbc #FLIGHT_ENEMY
@pose:
 tay
 lda ink_lo,y
 sta ink_ptr
 lda ink_hi,y
 sta ink_ptr+1
@mask_ready:
 lda local_lo+1
 sta mask_row
 jsr make_span
@row:
 lda profile
 bmi @ink
 lda actor_center_y
 sec
 sbc #8
 clc
 adc mask_row
 sec
 sbc win_lo+1
 ldx profile
 clc
 adc sweep_offset,x
 tax
 ldy sweep_row_left,x
 lda prior_x
 jsr signed_offset
 sta win_lo
 ldy sweep_row_right,x
 lda prior_x
 jsr signed_offset
 sta win_hi
 lda actor_center_x
 ldy #0
 jsr local_interval
 bcc @next
 jsr make_span
@ink:
 ldy mask_row
 lda (ink_ptr),y
 and mask_l
 bne @hit
 tya
 ora #16
 tay
 lda (ink_ptr),y
 and mask_r
 bne @hit
@next:
 inc mask_row
 lda local_hi+1
 cmp mask_row
 bcs @row
 clc
 jmp @restore
@hit:
 sec
@restore:
 lda bound_l
 sta win_lo
 lda bound_r
 sta win_hi
 ldx actor_i
 rts

; Intersect the inclusive screen interval with [center-8,center+7].
; Subtraction carry distinguishes an actual negative delta from a distant
; positive one. The same calculation works at either screen boundary.
local_interval:
 sta axis_center
 lda win_hi,y
 sec
 sbc axis_center
 bcs @right_pos
 cmp #$f8
 bcc @none
 bcs @right_add
@right_pos:
 cmp #8
 bcc @right_add
 lda #15
 bne @right
@right_add:
 clc
 adc #8
@right:
 sta local_hi,y
 lda win_lo,y
 sec
 sbc axis_center
 bcs @left_pos
 cmp #$f8
 bcs @left_add
 lda #0
 beq @left
@left_pos:
 cmp #8
 bcs @none
@left_add:
 clc
 adc #8
@left:
 sta local_lo,y
 sec
 rts
@none:
 clc
 rts

make_span:
 ldy local_lo
 ldx local_hi
 lda span_from_lo,y
 and span_to_lo,x
 sta mask_l
 lda span_from_hi,y
 and span_to_hi,x
 sta mask_r
 rts


; Tentacle records use an upper-left anchor. A core can be 32x32 while a
; link or tip fits 8x8. These are the same native poses used for drawing.
arm_qx=$bb
arm_qy=$bc
arm_qr=$bd
arm_qb=$be
arm_ax=$bf
arm_ay=$c0
arm_size=$c1
arm_min_x=$c2
arm_max_x=$c3
arm_test_y=$c4
arm_max_y=$c5
arm_node=$c6
arm_iteration=$c7

arm_ink_test:
 tax
 lda arm_pixels_lo,x
 sta ink_ptr
 lda arm_pixels_hi,x
 sta ink_ptr+1
 lda #8
 cpx #18
 bcc @size
 lda #32
@size:
 sta arm_size
 lda arm_qr
 sec
 sbc arm_ax
 bcc @miss
 cmp arm_size
 bcc @right
 lda arm_size
 sbc #1
@right:
 sta arm_max_x
 lda arm_qx
 sec
 sbc arm_ax
 bcs @left
 lda #0
@left:
 cmp arm_size
 bcs @miss
 sta arm_min_x
 lda arm_qb
 sec
 sbc arm_ay
 bcc @miss
 cmp arm_size
 bcc @bottom
 lda arm_size
 sbc #1
@bottom:
 sta arm_max_y
 lda arm_qy
 sec
 sbc arm_ay
 bcs @top
 lda #0
@top:
 cmp arm_size
 bcs @miss
 sta arm_test_y
@row:
 ldx arm_min_x
@pixel:
 txa
 lsr a
 lsr a
 lsr a
 sta offset_signed
 lda arm_test_y
 ldy arm_size
 cpy #8
 beq @column
 asl a
 asl a
@column:
 clc
 adc offset_signed
 tay
 txa
 and #7
 sta offset_signed
 txa
 pha
 ldx offset_signed
 lda (ink_ptr),y
 and bit_masks,x
 tax
 pla
 cpx #0
 bne @hit
 tax
 inx
 cpx arm_max_x
 bcc @pixel
 beq @pixel
 inc arm_test_y
 lda arm_max_y
 cmp arm_test_y
 bcs @row
@miss:
 clc
 rts
@hit:
 sec
 rts

arm_root_ink:
 ldx arm_body
 lda arm_cx,x
 sta arm_ax
 lda arm_cy,x
 sta arm_ay
 jsr arm_root_picture
 jmp arm_ink_test

arm_node_ink:
 ldy s6_node_valid,x
 bne @visible
 clc
 rts
@visible:
 pha
 lda node_x,x
 sta arm_ax
 lda node_y,x
 sta arm_ay
 pla
 jmp arm_ink_test

arm_cockpit:
 lda grace
 ora death
 ora forge_invincible
 bne @done
 lda shipx
 sec
 sbc #3
 sta arm_qx
 clc
 adc #6
 sta arm_qr
 lda shipy
 sec
 sbc #2
 sta arm_qy
 clc
 adc #4
 sta arm_qb
 jsr arm_root_ink
 bcs @hit
 ldy arm_work
 lda arm_limb,y
 beq @done
 lda limb_start,y
 sta arm_node
 lda limb_tip,y
 sta arm_end
@next:
 ldx arm_node
 cpx arm_end
 beq @tip
 ldy arm_work
 lda limb_start,y
 clc
 adc arm_weak
 cmp arm_node
 beq @weak
 lda #16
 bne @piece
@weak:
 lda #17
 bne @piece
@tip:
 lda node_angle,x
 lsr a
 lsr a
 and #15
@piece:
 jsr arm_node_ink
 bcs @hit
 lda arm_node
 cmp arm_end
 beq @done
 inc arm_node
 bne @next
@hit:
 jmp harm
@done:
 rts

arm_bullet:
 ldx slot
 lda shot_x,x
 sta arm_qx
 sta arm_qr
 lda shot_y,x
 sta arm_qy
 sta arm_qb
 lda #1
 sta arm_body
@core:
 ldx arm_body
 lda arm_live,x
 beq @next
 jsr arm_root_ink
 bcc @limbs
 ldx arm_body
 jsr arm_damage_root
 jmp @hit
@limbs:
 lda arm_body
 asl a
 sta arm_work
 lda #2
 sta arm_iteration
@limb:
 ldy arm_work
 lda arm_limb,y
 beq @other
 lda limb_start,y
 clc
 adc arm_weak
 tax
 lda #17
 jsr arm_node_ink
 bcc @other
 ldx arm_work
 jsr arm_damage_limb
 jmp @hit
@other:
 inc arm_work
 dec arm_iteration
 bne @limb
@next:
 dec arm_body
 bpl @core
 ldx slot
 clc
 rts
@hit:
 ldx slot
 sec
 rts

arm_weapon_power:
 ldy slot
 lda shot_kind,y
 cmp #3
 beq @laser
 lda #S6_HIT_POWER
 bne @store
@laser:
 lda #S6_LASER_POWER
@store:
 sta arm_low
 rts

arm_damage_root:
 jsr arm_weapon_power
 lda arm_hp,x
 sec
 sbc arm_low
 bcc @kill
 beq @kill
 sta arm_hp,x
 ldy #0
 cmp #S6_ROOT_MID+1
 bcs @state
 iny
 cmp #S6_ROOT_SMALL+1
 bcs @state
 iny
@state:
 tya
 sta s6_root_mode,x
 inc fx_request+SND_0D
 rts
@kill:
 stx arm_body
 lda #0
 sta arm_live,x
 lda arm_cx,x
 clc
 adc #16
 bcc @x
 lda #255
@x:
 sta fx_x
 lda arm_cy,x
 clc
 adc #16
 sta fx_y
 inc fx_request+SND_0E
 lda #3
 jsr blast_spawn
 ldy #5
@score:
 jsr score_ten
 dey
 bne @score
 lda arm_body
 asl a
 tax
 stx arm_work
 jsr arm_destroy_limb
 ldx arm_work
 inx
 jmp arm_destroy_limb

arm_damage_limb:
 jsr arm_weapon_power
 lda arm_integrity,x
 sec
 sbc arm_low
 bcc arm_destroy_limb
 beq arm_destroy_limb
 sta arm_integrity,x
 inc fx_request+SND_0D
 rts
arm_destroy_limb:
 lda arm_limb,x
 beq @done
 lda #0
 sta arm_limb,x
 lda limb_start,x
 clc
 adc arm_weak
 tax
 lda node_x,x
 sta fx_x
 lda node_y,x
 sta fx_y
 inc fx_request+SND_0E
 jsr score_ten
 lda #0
 jmp blast_spawn
@done:
 rts

 include "stage6_hits.asm"

ray_y=$c8
ray_x=$c9
ray_end=$ca
ray_bits=$cb
ray_left=$cc
ray_right=$cd
ray_best=$ce
ray_hit_y=$cf
ray_found=$d0

; The native row mask is addressed once per scanline. Holes in the hull
; stay open, and even a one-pixel barrier can stop the visible strip.
boss_path:
 lda #0
 sta ray_found
 lda #255
 sta ray_best
 lda win_lo+1
 sta ray_y
@row:
 ldx profile
 bmi @beam
 lda ray_y
 sec
 sbc win_lo+1
 clc
 adc sweep_offset,x
 tax
 ldy sweep_row_left,x
 lda prior_x
 jsr signed_offset
 sta ray_left
 ldy sweep_row_right,x
 lda prior_x
 jsr signed_offset
 jmp @right
@beam:
 lda win_lo
 sta ray_left
 lda win_hi
@right:
 sta ray_right
 lda s4_mode
 beq @core_row
 jsr fourth_row
 jmp @test
@core_row:
 jsr boss_row_probe
@test:
 bcc @next
 lda ray_x
 cmp ray_best
 bcc @first
 bne @next
@first:
 sta ray_best
 lda ray_y
 sta ray_hit_y
 lda #1
 sta ray_found
@next:
 inc ray_y
 lda win_hi+1
 cmp ray_y
 bcs @row
 lda ray_found
 beq @miss
 ldx slot
 lda shot_x,x
 pha
 lda shot_y,x
 pha
 lda ray_best
 sta beam_sample
 sta shot_x,x
 lda ray_hit_y
 sta shot_y,x
 jsr combat_special
 pla
 sta shot_y,x
 pla
 sta shot_x,x
 rts
@miss:
 clc
 rts

beam_reflection:
 lda room
 cmp #P5_ROOM
 bne @done
 lda p5_return
 beq @done
 jmp p5_reflect_bridge
@done:
 rts
