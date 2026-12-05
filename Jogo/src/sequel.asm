; The first planet of Nemesis 2 starts at internal stage 1, from p00:$5AD9.
mount_phase_offset=$6afe
mount_cursor=$768
mount_actor=$769
mount_x_gap=$76a
mount_y_gap=$76b
mount_side_bit=$76c
mount_shot_tick=$76d
mount_limit=$76e

sequel_music:
 ; p01:$7CC9 sends $F1 on the boundary. The SCC driver clears the
 ; pending transition only after p04:$6B1C has counted two 96-tick steps.
 lda fade_tick
 bne @fade
 lda fm_active
 beq @locate
 lda death
 ora boss
 beq @locate
 jmp @current
@locate:
 ldx room
 ldy sequel_cue_start-SECOND_ROOM,x
@cue:
 lda distance_hi
 cmp sequel_cue_hi,y
 bcc @track
 bne @next
 lda distance
 cmp sequel_cue_lo,y
 bcc @track
 bne @next
 iny
 lda sequel_cue_track,y
 ldx fm_active
 beq @direct
 cmp fm_song
 beq @current
 sta campaign_goal
 lda #SECOND_FADE_PERIOD
 sta fade_tick
@fade:
 dec fade_tick
 bne @current
 inc fade_level
 lda fade_level
 cmp #SECOND_FADE_STEPS
 bcs @commit
 lda #SECOND_FADE_PERIOD
 sta fade_tick
 jsr sequel_reduce
@current:
 lda fm_song
 jmp fm_score_step
@commit:
 lda #0
 sta fade_level
 lda campaign_goal
 jmp fm_score_step
@next:
 iny
 bne @cue
@track:
 lda sequel_cue_track,y
@direct:
 jmp fm_score_step

sequel_gun_step:
 lda room
 cmp #P6_ROOM
 beq @native_gun
 cmp #27
 bne @standard
@native_gun:
 ldy #10
 jmp cr_bridge
@standard:
 stx mount_actor
 lda boss
 bne @aim
 dec enemy_x,x
 bne @aim
 sta enemy,x
 rts
@aim:
 dec enemy_vy,x
 lda enemy_vy,x
 and #3
 beq @direction_tick
 rts
@direction_tick:
 lda shipx
 sec
 sbc enemy_x,x
 bcs @right
 eor #$ff
 clc
 adc #1
 ldy #1
 bne @side
@right:
 ldy #0
@side:
 sty mount_side_bit
 sta mount_x_gap
 lda shipy
 sec
 sbc enemy_y,x
 bcs @vertical
 eor #$ff
 clc
 adc #1
@vertical:
 sta mount_y_gap
 lsr a
 cmp mount_x_gap
 bcs @up
 lda mount_x_gap
 lsr a
 cmp mount_y_gap
 bcs @horiz
 lda #1
 bne @direction
@horiz:
 lda #0
@direction:
 ldy mount_side_bit
 beq @pose
 eor #$ff
 clc
 adc #5
 jmp @pose
@up:
 lda #2
@pose:
 clc
 adc enemy_origin,x
 sta enemy_phase,x
 lda enemy_vy,x
 bne @return
 lda mount_shot_tick
 cmp ticks
 beq @delay
 lda shipy
 cmp enemy_y,x
 lda enemy_origin,x
 beq @ground
 bcc @delay
 bcs @fire
@ground:
 bcs @delay
@fire:
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 jsr fire_aimed
 lda ticks
 sta mount_shot_tick
 ldx mount_actor
 inc enemy_vx,x
 lda enemy_vx,x
 and #3
 bne @ordinary_wait
 lda #MOUNT_DELAY*2
 bne @reload
@ordinary_wait:
 lda #MOUNT_DELAY
@reload:
 ldy shield
 beq @arm
 sec
 sbc #4
@arm:
 sta enemy_vy,x
@delay:
 lda enemy_vy,x
 bne @return
 inc enemy_vy,x
@return:
 rts
