; RC-758 field state belongs to the $A000 kernel. 12 actor slots as at p01:65E1.
lat_kind=$6800
lat_ax=$6810
lat_ay=$6820
lat_age=$6830
lat_hp=$6840
lat_face=$6850
lat_phase=$6860
lat_anchor=$6870
lat_fx=$6880
lat_fy=$6882
lat_safe=$6884
lat_pspeed=lat_inventory+2
lat_pweapon=lat_inventory+4
lat_pshield=lat_inventory+6
lat_owner=$6890
lat_motion=$68a0
lat_pilot=$68a1
lat_actor=$68a2
lat_cursor=$68a3
lat_cross=$68a4
lat_entry=$68a5
lat_edge=$68a6
lat_list=$68a7
lat_flags_in=$68a8
lat_sel=$68a9
lat_alt=$68aa
lat_wave_type=$68ab
lat_wave_wait=$68ac
lat_wave_y=$68ad
lat_wave_turn=$68ae
lat_last_x=$68af
lat_last_y=$68b0
lat_boss_id=$68b1
lat_boss_life=$68b2
lat_boss_x=$68b3
lat_boss_y=$68b4
lat_boss_age=$68b5
lat_boss_burst=$68b6
lat_bulletx=$68c0
lat_bullety=$68c8
lat_bullet_live=$68d0
lat_bullet_dx=$68d8
lat_bullet_dy=$68e0
lat_spawnptr=$68e8
lat_select=$68f0
lat_fused=$68f1
lat_fuse_clock=$68f2
lat_rank=$68f3
lat_planets=lat_inventory+8
lat_prophecy=lat_inventory+9
lat_pips=$68f6
lat_shot_timer=$68f8
lat_sector_wait=$6900
lat_zone=$6910
lat_boss_frame=$6911
lat_variant=$6912
lat_first_frame=$6913

lat_init_objects:
 lda #0
 ldx #11
@slots:
 sta lat_kind,x
 sta lat_sector_wait,x
 dex
 bpl @slots
 ldx #7
@bolts:
 sta lat_bullet_live,x
 dex
 bpl @bolts
 ldx #5
@pointers:
 sta lat_spawnptr,x
 dex
 bpl @pointers
 sta lat_boss_id
 sta lat_boss_burst
 sta lat_wave_wait
 sta lat_wave_turn
 sta lat_motion
 sta lat_select
 sta lat_pad
 sta lat_pad+1
 sta lat_fused
 sta lat_fuse_clock
 sta lat_pips
 sta lat_pips+1
 sta lat_shot_timer
 sta lat_shot_timer+1
 sta lat_fx
 sta lat_fx+1
 sta lat_fy
 sta lat_fy+1
 sta lat_hidden_item
 jsr lat_pilot_inventory
 lda #96
 sta lat_safe
 sta lat_safe+1
 lda #0
 sta lat_rank
 rts

lat_music_init:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
 lda #0
 sta fm_active
lat_audio:
 lda paused
 ora music_off
 bne @effects
 ldx lat_stage
 lda lat_scroll+1
 cmp lat_track_hi-1,x
 bcc @first
 bne @second
 lda lat_scroll
 cmp lat_track_lo-1,x
 bcc @first
@second:
 lda lat_track_1-1,x
 jmp @play
@first:
 lda lat_track_0-1,x
@play:
 ldx #END_CODE_BANK
 stx $9000
 jsr fm_score_step
@effects:
 lda #FX_BANK
 sta $9000
 jmp fx_preview

lat_pilots:
 ldx two_players
@next:
 stx lat_pilot
 lda lat_lives,x
 beq @done_one
 lda lat_safe,x
 beq @motion
 dec lat_safe,x
@motion:
 jsr lat_move_pilot
 ldx lat_pilot
 lda lat_safe,x
 bne @fire
 lda lat_shipx,x
 sta obj_x
 lda lat_shipy,x
 sta obj_y
 jsr lat_wall
 lda lat_solid
 beq @fire
 jsr lat_hit_pilot
@fire:
 ldx lat_pilot
 jsr lat_fire
@done_one:
 ldx lat_pilot
 dex
 bpl @next
 rts

lat_move_pilot:
 lda lat_pspeed,x
 asl a
 asl a
 sta lat_scratch               ; speed*4: one ramp entry per speed and pad pair
 lda lat_pad,x
 and #3                        ; right, left
 ora lat_scratch
 tay
 clc
 lda lat_fx,x
 adc lat_mx_lo,y
 sta lat_fx,x
 lda lat_shipx,x
 adc lat_mx_hi,y
 cmp #8
 bcs @right
 lda #8
@right:
 cmp lat_right_limit
 bcc @move_x
 lda lat_right_limit
@move_x:
 sta lat_shipx,x
 lda lat_pad,x
 lsr a
 lsr a
 and #3                        ; down, up
 ora lat_scratch
 tay
 clc
 lda lat_fy,x
 adc lat_my_lo,y
 sta lat_fy,x
 lda lat_shipy,x
 adc lat_my_hi,y
 cmp #$e0                    ; negative movement over the top screen edge
 bcs @top
 cmp lat_top_limit
 bcs @bottom
@top:
 lda lat_top_limit
@bottom:
 cmp lat_bottom_limit
 bcc @move_y
 lda lat_bottom_limit
@move_y:
 sta lat_shipy,x
 rts

lat_wall:
 lda lat_arena_reg
 beq @terrain
 lda lat_boss_id
 cmp #16
 bne @air
 lda #4
 jmp gofer_auxiliary
@air:
 lda #0
 sta lat_solid
 rts
@terrain:
 lda obj_x
 lsr a
 lsr a
 lsr a
 clc
 adc lat_x
 sta lat_gx
 lda lat_x+1
 adc #0
 sta lat_gx+1
 lda obj_y
 lsr a
 lsr a
 lsr a
 clc
 adc lat_y
 sta lat_gy
 lda lat_y+1
 adc #0
 sta lat_gy+1
 jmp lat_sample

lat_hit_pilot:
 ldx lat_pilot
 lda forge_invincible
 ora lat_safe,x
 bne @done
 lda lat_pshield,x
 beq @lost
 dec lat_pshield,x
 lda #30
 bne @grace
@lost:
 inc fx_request+SND_0E
 dec lat_lives,x
 lda #0
 sta lat_pspeed,x
 sta lat_pweapon,x
 sta lat_main,x                  ; the MSX new ship's gauge (lat_arms_reset)
 sta lat_fused
 lda #64
 sta lat_shipx,x
 lda #80
 sta lat_shipy,x
 lda #120
@grace:
 sta lat_safe,x
 jsr lat_panel_build
 lda lat_lives
 bne @done
 lda two_players
 beq @over
 lda lat_lives+1
 bne @done
@over:
 lda #END_CODE_BANK
 sta $9000
 jsr forge_quiet
 jsr blank_field
 jmp $e000
@done:
 rts

lat_fire:
 lda gofer_on
 bne @done
 lda lat_shot_timer,x
 beq @ready
 dec lat_shot_timer,x
 rts
@ready:
 lda lat_pad,x
 and #$40                        ; B fires; A activates the gauge box
 beq @done
 ldy #0
@available:
 lda lat_shotlive,y
 beq @launch
 iny
 cpy #16
 bcc @available
 rts
@launch:
 lda #1
 sta lat_shotlive,y
 txa
 sta lat_owner,y
 lda lat_shipx,x
 sta lat_shotx,y
 lda lat_shipy,x
 sta lat_shoty,y
 lda axis
 beq @nose
 lda lat_shoty,y
 sec
 sbc #8
 bcc @erase
 sta lat_shoty,y
 jmp @delay
@nose:
 lda lat_shotx,y
 clc
 adc #12
 bcs @erase
 sta lat_shotx,y
@delay:
 lda #7
 sta lat_shot_timer,x
 inc fx_request+SND_01
 rts
@erase:
 lda #0
 sta lat_shotlive,y
@done:
 rts

lat_projectiles:
 ldx #15
@loop:
 stx lat_cursor
 lda lat_shotlive,x
 beq @next
 lda axis
 beq @right
 lda lat_shoty,x
 sec
 sbc #6
 bcc @remove
 sta lat_shoty,x
 jmp @check
@right:
 lda lat_shotx,x
 clc
 adc #6
 bcs @remove
 sta lat_shotx,x
@check:
 lda lat_shotx,x
 sta obj_x
 lda lat_shoty,x
 sta obj_y
 jsr lat_wall
 lda lat_solid
 bne @remove
 jsr lat_shot_impact
 bcc @next
@remove:
 ldx lat_cursor
 lda #0
 sta lat_shotlive,x
@next:
 ldx lat_cursor
 dex
 bpl @loop
 rts

lat_ship_pose:
 ; A is the Life Force posture, X the original NES pilot.
 cpx #0
 beq @axis
 clc
 adc #POSES_PER_PLAYER
@axis:
 ldy axis
 beq @draw
 clc
 adc #POSES_PER_PLAYER*2
@draw:
 jmp lat_pose

lat_draw_pilots:
 ldx two_players
@pilot:
 stx lat_pilot
 lda lat_fused
 beq @single_ship
 cpx #0
 bne @next
 lda lat_shipx
 sta obj_x
 lda lat_shipy
 sta obj_y
 lda lat_pad
 ldy axis
 beq @horiz
 and #3
 jmp @steer
@horiz:
 lsr a
 lsr a
 and #3
@steer:
 cmp #3
 bcc @joined
 lda #0
@joined:
 ldx #64
 jsr lat_art_pose
 jmp @next
@single_ship:
 lda lat_lives,x
 beq @next
 lda lat_safe,x
 and #4
 bne @next
 lda lat_shipx,x
 sta obj_x
 lda lat_shipy,x
 sta obj_y
 lda lat_anim
 lsr a
 and #1
 sta pose
 lda lat_pad,x
 ldy axis
 beq @vertical_keys
 and #3
 beq @body
 cmp #2
 jmp @bank
@vertical_keys:
 and #12
 beq @body
 cmp #8
@bank:
 lda #2
 bcs @save_pose
 lda #3
@save_pose:
 sta pose
@body:
 lda two_players
 bne @pose
 ldx player
@pose:
 jsr lat_pilot_shape
@next:
 ldx lat_pilot
 dex
 bmi @weapons
 jmp @pilot
@weapons:
 lda gofer_on
 bne @complete
 ldx #15
@shots:
 stx lat_cursor
 lda lat_shotlive,x
 beq @advance
 lda lat_shotx,x
 sta obj_x
 lda lat_shoty,x
 sta obj_y
 lda lat_owner,x
 tax
 lda #15
 jsr lat_ship_pose
@advance:
 ldx lat_cursor
 dex
 bpl @shots
@complete:
 rts

lat_field_events:
 ; Main, turret and detour lists have independent cursors. The two exits
 ; bearing the same incoming column in a downshaft must both be visited.
 lda lat_action
 bmi @detour
 lda lat_scroll
 sta lat_last_x
 lda lat_scroll+1
 sta lat_last_y
 ldx #0
 jsr lat_list_events
 ldx #1
 jsr lat_list_events
 lda lat_scroll
 and #7
 bne @sector
 lda lat_scroll+1
 bne @sector
 ldx lat_stage
 lda lat_scroll
 cmp lat_early_limit-1,x
 bcs @sector
 lda lat_group
 bne @sector
 lda lat_early_kind-1,x
 beq @sector
 sta lat_wave_type
 inc lat_wave_turn
 jsr lat_wave_cross
 sta lat_wave_y
 lda #LAT_GROUP_COUNT
 sta lat_group
 lda #1
 sta lat_wave_wait
@sector:
 lda lat_scroll+1
 asl a
 asl a
 asl a
 sta lat_scratch
 lda lat_scroll
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 ora lat_scratch
 tay
 lda lat_hdr+38
 sta $9000
 lda lat_hdr+39
 sta lat_ptr
 lda lat_hdr+40
 sta lat_ptr+1
 lda (lat_ptr),y
 sta lat_zone
 rts
@detour:
 lda lat_counter
 sta lat_last_x
 lda #0
 sta lat_last_y
 ldx #2
 jmp lat_list_events

lat_list_events:
 stx lat_list
 lda lat_list_header,x
 tay
 lda lat_hdr,y
 sta $9000
 iny
 txa
 asl a
 tax
 lda lat_hdr,y
 clc
 adc lat_spawnptr,x
 sta lat_ptr
 iny
 lda lat_hdr,y
 adc lat_spawnptr+1,x
 sta lat_ptr+1
 ldy #1
 lda (lat_ptr),y
 cmp #255
 beq @done
 and #3
 cmp lat_last_y
 bne @done
 dey
 lda (lat_ptr),y
 cmp lat_last_x
 bne @done
 ldy #2
 lda (lat_ptr),y
 sta lat_flags_in
 ldx lat_list
 beq @gun
 and #63
 sta lat_entry
 iny
 lda (lat_ptr),y
 sta lat_cross
 lda #4
 bne @offset
@gun:
 and #31
 asl a
 asl a
 asl a
 sta lat_cross
 lda #1
 sta lat_entry
 lda #3
@offset:
 sta lat_scratch
 txa
 asl a
 tay
 lda lat_scratch
 clc
 adc lat_spawnptr,y
 sta lat_spawnptr,y
 bcc @spawn
 lda lat_spawnptr+1,y
 adc #0
 sta lat_spawnptr+1,y
@spawn:
 jsr lat_spawn_edge
 ldx lat_list
 jmp lat_list_events
@done:
 rts
lat_list_header:
 db 41,44,47

lat_wave_cross:
 lda lat_wave_turn
 and #1
 sta lat_alt
 lda lat_wave_type
 cmp #10
 beq @ten
 cmp #11
 beq @eleven
 lda #$30
 ldx lat_alt
 beq @done
 lda #$70
 rts
@eleven:
 lda #$20
 ldx lat_alt
 beq @done
 lda #$80
 rts
@ten:
 ldx axis
 lda lat_alt
 beq @even
 lda lat_early_odd,x
 rts
@even:
 lda lat_early_even,x
@done:
 rts

lat_spawn_edge:
 ldx #0
@free:
 lda lat_kind,x
 beq @found
 inx
 cpx #12
 bcc @free
 sec
 rts
@found:
 lda lat_entry
 sta lat_kind,x
 tay
 lda lat_actor_life,y
 sta lat_hp,x
 lda lat_flags_in
 sta lat_face,x
 lda #0
 sta lat_age,x
 sta lat_phase,x
 lda lat_cross
 sta lat_anchor,x
 lda lat_motion
 cmp #4
 beq @left
 cmp #3
 beq @bottom
 cmp #2
 beq @top
 lda axis
 bne @top
 lda #248
 sta lat_ax,x
 lda lat_cross
 sta lat_ay,x
 clc
 rts
@left:
 lda #0
 sta lat_ax,x
 lda lat_cross
 sta lat_ay,x
 clc
 rts
@bottom:
 lda #160
 bne @vert
@top:
 lda #0
@vert:
 sta lat_ay,x
 lda lat_cross
 sta lat_ax,x
 clc
 rts

 include "latis_encounters.asm"
