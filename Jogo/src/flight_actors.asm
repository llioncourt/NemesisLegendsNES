; Switched at $C000. Only ground_wall (resident) may switch away and return.
ground_slot=$78e
actor_anim=$798
actor_timer=$7a4
actor_vfrac=$7b0
actor_yfrac=$7bc
big_wait=$7c8
big_left=$7c9
big_dy=$7ca
big_damage=$7ce

field_ground_spawn:
 sta temp
 lda carrier_cursor
 and #15
 tay
 inc carrier_cursor
 lda carrier_schedule,y
 sta carrier_next
 ldx #11
@free:
 lda enemy,x
 beq @use
 dex
 bpl @free
 rts
@use:
 lda temp
 sta enemy,x
 lda #244
 sta enemy_x,x
 jmp ground_spawn

ground_spawn:
 stx ground_slot
 lda #0
 sta enemy_squad,x
 sta enemy_origin,x
 lda carrier_next
 sta enemy_drop,x
 lda #0
 sta enemy_phase,x
 sta actor_anim,x
 sta actor_yfrac,x
 sta actor_vfrac,x
 lda #$fe
 sta enemy_vx,x
 lda #$fa                  ; MSX p03:$A941, -6.0 pixels/tick
 sta enemy_vy,x
 lda #176
 sta enemy_y,x
 lda ticks
 and #31
 clc
 adc #45                   ; MSX p03:$AAE6, 45..76 walking ticks
 sta actor_timer,x
 lda enemy,x
 cmp #5
 bne @done
 jsr ground_fit
@done:
 rts

ground_step:
 stx ground_slot
 lda enemy,x
 cmp #6
 bne @walker
 inc actor_anim,x
 jmp jump_step
@walker:
 lda enemy_phase,x
 bne @plant
 inc actor_anim,x
 dec actor_timer,x
 bne @walk
 inc enemy_phase,x
 lda #0
 sta actor_anim,x
 jsr ground_face_ship
 lda #90                   ; p03:$AA17, plant before aiming
 sta actor_timer,x
 jmp ground_fit
@plant:
 lda boss
 ora s2_storm
 bne @stand
 dec enemy_x,x             ; planted feet move with the terrain
 bne @stand
 jmp actor_leave
@stand:
 lda actor_timer,x
 cmp #45
 bne @wait
 lda shipy
 cmp enemy_y,x
 lda enemy_origin,x
 beq @floor_shot
 bcc @wait
 bcs @fire
@floor_shot:
 bcs @wait
@fire:
 lda enemy_x,x
 sta fire_x
 lda enemy_y,x
 sta fire_y
 lda #2
 jsr fire_typed
 ldx ground_slot
@wait:
 dec actor_timer,x
 bne ground_fit
 lda #0
 sta enemy_phase,x
 lda #45
 sta actor_timer,x
 jsr ground_face_ship
@walk:
 jsr ground_move_x
 lda enemy,x
 beq ground_done
ground_fit:
 lda enemy_origin,x
 beq @floor
 jmp stage4_ceiling_fit
@floor:
 lda enemy_y,x
 clc
 adc #7
 sta target_y
 lda enemy_x,x
 jsr ground_wall
 bcs @up
 lda target_y
 clc
 adc #8
 sta target_y
 lda enemy_x,x
 jsr ground_wall
 bcs ground_done
 lda enemy_y,x
 cmp #188
 bcs ground_done
 clc
 adc #8
 sta enemy_y,x
 rts
@up:
 lda enemy_y,x
 cmp #48
 bcc ground_done
 sec
 sbc #8
 sta enemy_y,x
ground_done:
 rts

actor_leave:
 lda #0
 sta enemy,x
 rts

ground_face_ship:
 lda shipx
 cmp enemy_x,x
 lda #$fe
 bcc @direction
 lda #2
@direction:
 sta enemy_vx,x
 rts

jump_step:
 jsr ground_move_x
 lda enemy,x
 beq ground_done
 lda actor_yfrac,x
 clc
 adc actor_vfrac,x
 sta actor_yfrac,x
 lda enemy_y,x
 adc enemy_vy,x
 sta enemy_y,x
 lda actor_vfrac,x
 clc
 adc #$60                  ; MSX p03:$A93B, +0.375 px/tick squared
 sta actor_vfrac,x
 bcc @fall
 inc enemy_vy,x
@fall:
 lda enemy_vy,x
 bmi ground_done
 lda enemy_y,x
 cmp #120
 bcc ground_done
 cmp #204
 bcs actor_leave
 clc
 adc #8
 sta target_y
 lda enemy_x,x
 jsr ground_wall
 bcc ground_done
 lda #$fa
 sta enemy_vy,x
 lda #0
 sta actor_vfrac,x
 sta actor_yfrac,x
 jmp ground_face_ship

ground_move_x:
 lda enemy_vx,x
 bmi @left
 clc
 adc enemy_x,x
 bcc @write
 jmp actor_leave
@left:
 clc
 adc enemy_x,x
 bcs @write
 jmp actor_leave
@write:
 sta enemy_x,x
 rts

big_start:
 lda #0
 sta column_flag
 sta laser_on
 sta boss_hits
 sta big_damage
 sta blend_valid
 sta big_left
 sta play_scroll_y
 sta group_left
 sta capsule
 ldx #11
@clear:
 sta enemy,x
 dex
 bpl @clear
 jsr bolts_clear
 lda #$80                  ; preserve the SCC+ arrangement throughout the encounter
 sta $e000
 lda big_pages
 sta bg_page
 sta bg_tail_base
 lda #1
 sta boss
 lda big_entry+5
 sta boss_x
 lda big_entry+3
 clc
 adc #32
 sta boss_y
 lda big_duration
 sta boss_clock
 lda big_duration+1
 sta beam_clock
 ldx #0
@pal:
 lda big_palette,x
 sta scene_palette,x
 inx
 cpx #16
 bne @pal
 jmp live_enter

big_camera:
 jmp arena_moved

big_step:
 lda big_destroyed
 beq @alive
 lda big_tail
 ora blast_age+12
 ora big_final_frame
 ora big_display_age
 bne @waiting
 inc advance
@waiting:
 rts
@alive:
 lda boss_x
 cmp big_stop
 beq @attack
 lda ticks
 and #7
 bne @done
 lda boss_x
 sec
 sbc #8
 sta boss_x
 jmp big_camera
@attack:
 lda boss_clock
 bne @dec
 dec beam_clock
@dec:
 dec boss_clock
 lda boss_clock
 ora beam_clock
 beq @finish
 lda big_left
 bne @move
 lda shipy
 sec
 sbc #24
 cmp boss_y
 lda #$f8
 bcc @direction
 lda #8
@direction:
 sta big_dy
 lda big_steps
 sta big_left
 lda big_cadence
 sta big_wait
 jmp big_volley
@move:
 dec big_wait
 bne @done
 lda big_cadence
 sta big_wait
 dec big_left
 beq @done
 lda boss_y
 clc
 adc big_dy
 sta boss_y
 cmp #48                   ; MSX p01:$7E63 and $7E68 plus the field offset
 bcs @lower
 lda #8
 bne @reverse
@lower:
 cmp #152
 bcc @camera
 lda #$f8
@reverse:
 sta big_dy
@camera:
 jmp big_camera
@finish:
 jmp big_explode
@done:
 rts

big_volley:
 ldy #3
@muzzle:
 lda boss_x
 clc
 adc big_muzzle_x,y
 sta fire_x
 lda boss_y
 clc
 adc big_muzzle_y,y
 sta fire_y
 jsr bolt_slot
 bcc @next
 lda #2
 sta bolt_active,x
 lda #0
 sta bolt_dx,x
 sta bolt_dy,x
 sta bolt_dy_hi,x
 lda #$fa
 sta bolt_dx_hi,x
@next:
 dey
 bpl @muzzle
 rts

big_hit:
 ldx slot
 lda shot_y,x
 sta target_y
 lda shot_x,x
 jsr big_wall
 bcc @miss
 ldx slot
 lda shot_y,x
 sec
 sbc boss_y
 sec
 sbc #25
 cmp #14
 bcs @hull
 lda shot_x,x
 sec
 sbc boss_x
 bcc @miss
 cmp #54
 bcs @hull
 ldy big_damage
 cmp big_target,y
 bcc @hit
 cmp big_target_end,y
 bcs @hit
 inc fx_request+SND_04
 inc boss_hits
 lda boss_hits
 cmp #24
 bcc @barrier
 jsr big_explode
 jmp @hit
@barrier:
 cmp big_next_hp,y
 bne @hit
 inc fx_request+SND_08
 iny
 sty big_damage
 lda big_pages,y
 sta bg_page
 sta bg_tail_base
@hit:
 sec
 rts
@hull:
 inc fx_request+SND_05
 sec
 rts
@miss:
 clc
 rts
big_target:
 db 4,12,20,40
big_target_end:
 db 12,20,24,54
big_next_hp:
 db 6,12,18,24

big_explode:
 jsr bolts_clear
 lda #1
 sta big_destroyed
 sta big_final_frame
 lda #75
 sta big_tail
 rts

big_wall:
 ldy big_destroyed
 bne @air
 sec
 sbc boss_x
 bcc @air
 cmp #96
 bcs @air
 sta hull_x
 lda target_y
 sec
 sbc boss_y
 bcc @air
 cmp #64
 bcs @air
 tay
 jsr big_scanline
 lda hull_x
 and #7
 tax
 lda hull_x
 lsr a
 lsr a
 lsr a
 tay
 lda (hull_ptr),y
 and bit_masks,x
 beq @air
 sec
 rts
@air:
 clc
 rts

big_scanline:
 ldx big_damage
 lda big_hull_form_lo,x
 sta hull_ptr
 lda big_hull_form_hi,x
 sta hull_ptr+1
 lda (hull_ptr),y
 tax
 lda big_hull_ink_lo,x
 sta hull_ptr
 lda big_hull_ink_hi,x
 sta hull_ptr+1
 rts
