; Stage 4 shares the eight encounter slots with stage 3. They never coexist.
s4_mode=$7150                ; 0 field, 1 fixed battery, 2 mobile formation
s4_seen=$7151
s4_sector=$7152
s4_walk_left=$7153
s4_walk_clock=$7154
s4_ground_left=$7155
s4_ground_clock=$7156
s4_carrier=$7157
s4_row_hit=$7158
s4_first=$7159
s4_last=$715a
s4_width=$715b
s4_height=$715c

s4_tick:
 lda #0
 sta s2_shot_latch
 sta s3_emitted
 lda s4_mode
 cmp #2
 bne @field
 jsr s4_rush
 jmp s4_sector_tick             ; p03:$A336 allows sector producers during boss type 5
@field:
 lda distance_hi
 cmp #>S4_STOP
 bne @normal
 lda fine
 bne @normal
 lda distance
 cmp #<S4_NODES
 bne @stop
 lda s4_mode
 bne @normal
 jsr s4_start_nodes
 jmp @waves
@stop:
 cmp #<S4_STOP
 bne @normal
 lda s4_seen
 bne @normal
 inc s4_seen
 inc s2_storm
 lda #2
 sta s4_mode
 lda #<S4_DURATION
 sta s3_time
 lda #>S4_DURATION
 sta s3_time+1
 lda n1_s4_gap                  ; p02:$8CF9 latched at the start
 sta s3_period
 sta n1_reload
 rts
@normal:
 lda s4_mode
 beq @waves
 jsr s4_nodes_tick
@waves:
s4_sector_tick:
 lda lava_on
 bne @done
 jsr field_open_groups
 lda s3_emitted
 beq @sector
 jsr s3_occupancy
 clc
 adc s3_members
 cmp #S3_MAX_GROUP+1
 bcs @done
@sector:
 ; p03:$A38D: 16 masks per MSX stage, one per 32 columns, stages 1-8 in order.
 lda distance_hi
 lsr a
 lda distance
 ror a
 lsr a
 lsr a
 lsr a
 lsr a
 and #15
 sta s4_sector
 lda room
 asl a
 asl a
 asl a
 asl a
 ora s4_sector
 tay
 lda sectors,y
 sta s4_sector
 and #3
 beq @ground
 jsr fourth_fliers
@ground:
 lda s4_sector
 and #4
 beq @jump
 jsr s4_walkers
@jump:
 lda s4_sector
 and #$28
 beq @done
 jmp s4_ground_wave
@done:
 rts

; Fields 1 and 2. p00:$420E holds the producers for E129 = $40 updates after
; the field starts; then the same tandas and sector producers as stage 4,
; with the per-update shot latch (E112) and tanda-entry flag (E124) cleared.
n1_field_tick:
 lda #0
 sta s2_shot_latch
 sta s3_emitted
 lda n1_delay
 beq s4_sector_tick
 dec n1_delay
 rts

s4_walkers:
 lda s4_walk_left
 bne @tick
 lda #S4_WALK_COUNT
 sta s4_walk_left
 lda #1
 sta s4_walk_clock
 rts
@tick:
 dec s4_walk_clock
 bne @done
 lda n1_walk_gap
 ldy room
 cpy #7
 bne @interval
 lda s8_walk_interval
@interval:
 sta s4_walk_clock
 dec s4_walk_left
 ldy s4_walk_left
 lda s4_walk_y,y
 sta s2_y
 lda #0
 sta s2_x
 lda #1
 sta s4_carrier
 lda #5
 jmp fourth_ground
@done:
 rts

s4_ground_wave:
 lda s4_ground_left
 bne @tick
 ldy #S4_JUMP_COUNT
 lda s4_sector
 and #$20
 beq @prime
 ldy #S4_MIX_COUNT
@prime:
 sty s4_ground_left
 lda #1
 sta s4_ground_clock
 rts
@tick:
 dec s4_ground_clock
 bne @done
 dec s4_ground_left
 lda #0
 sta s2_x
 sta s4_carrier
 lda s4_sector
 and #$20
 bne @mixed
 lda n1_jump_gap
 sta s4_ground_clock
 inc s4_carrier
 lda #S4_JUMP_Y
 sta s2_y
 lda s4_ground_left
 and #3
 bne @right
 beq @jumper
@mixed:
 lda n1_mix_gap
 sta s4_ground_clock
 lda s4_ground_left
 cmp #4
 bcc @mixed_jump
 ldy #184
 lda shipy
 cmp #S4_MIX_LEVEL
 bcc @walker
 ldy #48
@walker:
 sty s2_y
 lda #5
 jmp fourth_ground
@mixed_jump:
 lda #184
 sta s2_y
 lda s4_ground_left
 and #1
 beq @jumper
@right:
 lda #S4_JUMP_X
 sta s2_x
@jumper:
 lda #6
 jmp fourth_ground
@done:
 rts

s4_start_nodes:
 lda #1
 sta s4_mode
 lda n1_node_gap                ; p02:$8E80 latched at the start
 sta s3_period
 sta n1_reload
 ldx #S4_NODE_COUNT-1
@install:
 lda s4_node_x,x
 sec
 sbc #1                    ; the camera advances one pixel on this same tick
 sta s3_body_x,x
 lda s4_node_y,x
 sta s3_body_y,x
 lda #S4_NODE_HP
 sta s3_life,x
 txa
 clc
 adc #14
 sta s3_gun_state,x
 dex
 bpl @install
 rts

s4_nodes_tick:
 dec s3_period
 ldx #0
@each:
 stx s3_n
 lda s3_life,x
 beq @next
 lda s3_body_x,x
 bne @move
 sta s3_life,x
 beq @next
@move:
 dec s3_body_x,x
 lda s3_period
 bne @next
 lda s3_body_x,x
 cmp #S4_NODE_MIN_X
 bcc @next
 sec
 sbc #S4_MUZZLE
 clc
 adc #8                      ; convert native sprite origin to bolt centre
 sta fire_x
 lda s4_muzzle_y,x
 sta fire_y
 jsr bolt_slot
 bcc @next
 lda #S4_BOLT_VX
 sta bolt_dx_hi,x
 lda #0
 sta bolt_dx,x
 sta bolt_dy,x
 sta bolt_dy_hi,x
 ; Bank-independent movement; the renderer selects the cartridge missile pose.
 ldy s3_n
 lda #5
 cpy #3
 bcc @bolt
 lda #6
@bolt:
 sta bolt_active,x
@next:
 ldx s3_n
 inx
 cpx #S4_NODE_COUNT
 bcc @each
 lda s3_period
 bne @active
 lda n1_reload
 sta s3_period
@active:
 ldx #S4_NODE_COUNT-1
 lda #0
@alive:
 ora s3_life,x
 dex
 bpl @alive
 beq @clear
 jmp s4_cockpit
@clear:
 sta s4_mode
 rts

s4_rush:
 lda s3_time
 ora s3_time+1
 beq @advance
 lda s3_time
 bne @low
 dec s3_time+1
@low:
 dec s3_time
 lda s3_time
 ora s3_time+1
 beq @advance
 dec s3_period
 bne @advance
 lda n1_reload
 sta s3_period
 ldx #0
@free:
 lda s3_life,x
 beq @launch
 inx
 cpx #S4_SLOTS
 bne @free
 beq @advance
@launch:
 lda #S4_SHIP_HP
 sta s3_life,x
 lda #S4_SHIP_X
 sta s3_body_x,x
 lda #S4_SHIP_Y
 sta s3_body_y,x
 lda #0
 sta s3_state,x
@advance:
 lda #0
 sta s3_count
 ldx #S4_SLOTS-1
@slot:
 stx s3_n
 lda s3_life,x
 beq @next
 jsr s4_move
 lda s3_life,x
 beq @next
 lda video_frame
 and #4
 beq @closed
 lda #1
@closed:
 clc
 adc #12
 sta s3_gun_state,x
 inc s3_count
@next:
 ldx s3_n
 dex
 bpl @slot
 lda s3_count
 beq @drain
 jmp s4_cockpit
@drain:
 lda s3_time
 ora s3_time+1
 bne @done
 ldx #11
@blast:
 lda blast_kind,x             ; native $E800 contains the background-hull blasts
 cmp #3
 bne @other
 lda blast_age,x
 bne @done
@other:
 dex
 bpl @blast
 lda #0
 sta s4_mode
 sta s2_storm
@done:
 rts

s4_move:
 ldy s3_state,x
 cpy #10
 beq @aim
 bcs @exit
 lda s3_body_y,x
 clc
 adc s4_dy,y
 sta s3_body_y,x
 lda s3_body_x,x
 clc
 adc s4_dx,y
 sta s3_body_x,x
 pha
 lda s4_axis,y
 beq @horizontal
 pla
 lda s3_body_y,x
 jmp @compare
@horizontal:
 pla
@compare:
 cmp s4_threshold,y
 bne @done
@next:
 inc s3_state,x
@done:
 rts
@aim:
 ; Source compares pilot sprite top against the 32x24 hull origin.
 lda shipy
 sec
 sbc #8
 sec
 sbc s3_body_y,x
 php
 clc
 adc #8
 cmp #17
 bcc @aligned
 plp
 lda #2
 bcs @steer
 lda #$fe
@steer:
 clc
 adc s3_body_y,x
 sta s3_body_y,x
 sec
 sbc #$50
 cmp #$58
 bcc @done
 bcs @next
@aligned:
 plp
 jmp @next
@exit:
 dec s3_body_x,x
 dec s3_body_x,x
 lda s3_body_x,x
 cmp #$f0
 bcc @done
 lda #0
 sta s3_life,x
 rts

fourth_actor_shape:
 ldy s2_pose,x
 lda room
 cmp #3
 beq @fourth
 jmp s3_draw_shape
@fourth:
 lda enemy,x
 cmp #10
 bne s4_shape
 tya
 clc
 adc #4
 tay
s4_shape:
 lda oam_full
 bne @done
 lda s4_shapes_lo,y
 sta shape_ptr
 lda s4_shapes_hi,y
 sta shape_ptr+1
 jmp draw_shape_ptr
@done:
 rts

s4_draw_objects:
 lda s4_mode
 beq @done
 lda boss
 ora flow_state
 ora secret_run
 bne @done
 lda video_frame
 and #7
 sta s3_i
 lda #S4_SLOTS
 sta s3_count
@slot:
 ldx s3_i
 lda s3_life,x
 beq @next
 lda s3_body_x,x
 sta obj_x
 lda s3_body_y,x
 sta obj_y
 ldy s4_mode
 cpy #2
 bne @pose
 jsr stage4_smooth
@pose:
 ldy s3_gun_state,x
 jsr s4_shape
@next:
 inc s3_i
 lda s3_i
 and #7
 sta s3_i
 dec s3_count
 bne @slot
@done:
 rts

s4_cockpit:
 lda forge_invincible
 ora grace
 ora death
 bne @done
 lda shipx
 sec
 sbc #3
 sta ray_left
 sta win_lo
 clc
 adc #6
 sta ray_right
 sta win_hi
 lda shipy
 sec
 sbc #2
 sta ray_y
 sta win_lo+1
 clc
 adc #4
 sta win_hi+1
 jsr s4_bounds
 bcc @done
@row:
 jsr s4_row
 bcs @hit
 inc ray_y
 lda win_hi+1
 cmp ray_y
 bcs @row
@done:
 rts
@hit:
 jmp harm

s4_bounds:
 ldy #32
 lda #24
 ldx s4_mode
 cpx #1
 bne @size
 ldy #16
 lda #16
@size:
 sty s4_width
 sta s4_height
 ldx #S4_SLOTS-1
@slot:
 lda s3_life,x
 beq @next
 lda win_hi
 cmp s3_body_x,x
 bcc @next
 lda win_lo
 sec
 sbc s3_body_x,x
 bcc @vertical
 cmp s4_width
 bcs @next
@vertical:
 lda win_hi+1
 cmp s3_body_y,x
 bcc @next
 lda win_lo+1
 sec
 sbc s3_body_y,x
 bcc @yes
 cmp s4_height
 bcc @yes
@next:
 dex
 bpl @slot
 clc
 rts
@yes:
 sec
 rts

; Intersect an inclusive horizontal segment with the actual hardware silhouette.
; All clipping precedes coordinate addition, even for hulls entering at X=248.
s4_row:
 lda #0
 sta s4_row_hit
 lda #255
 sta ray_x
 ldx #S4_SLOTS-1
@slot:
 lda s3_life,x
 beq @next
 lda ray_y
 sec
 sbc s3_body_y,x
 bcc @next
 cmp s4_height
 bcs @next
 asl a
 ldy s4_mode
 cpy #1
 beq @stride
 asl a
@stride:
 sta s3_dy
 lda ray_right
 sec
 sbc s3_body_x,x
 bcc @next
 cmp s4_width
 bcc @right
 lda s4_width
 sec
 sbc #1
@right:
 sta s4_last
 lda ray_left
 sec
 sbc s3_body_x,x
 bcs @left
 lda #0
@left:
 sta s4_first
 cmp s4_last
 beq @mask
 bcs @next
@mask:
 lda s3_gun_state,x
 sec
 sbc #12
 tay
 lda s4_masks_lo,y
 sta shape_ptr
 lda s4_masks_hi,y
 sta shape_ptr+1
 jsr s4_first_ink
 bcc @next
 clc
 adc s3_body_x,x
 cmp ray_x
 bcc @set
 bne @next
@set:
 sta ray_x
 inc s4_row_hit
 cmp ray_left
 beq @hit
@next:
 dex
 bpl @slot
 lda s4_row_hit
 beq @miss
@hit:
 sec
 rts
@miss:
 clc
 rts

s4_first_ink:
 lda s4_first
 lsr a
 lsr a
 lsr a
 ora s3_dy
 tay
 lda (shape_ptr),y
 pha
 lda s4_first
 and #7
 tay
 pla
 and s4_from_bit,y
 beq @byte
 ldy #0
@bit:
 lsr a
 bcs @found
 iny
 bne @bit
@found:
 tya
 sta s3_dx
 lda s4_first
 and #$f8
 ora s3_dx
 cmp s4_last
 beq @yes
 bcs @miss
@yes:
 sec
 rts
@byte:
 lda s4_first
 and #$f8
 clc
 adc #8
 sta s4_first
 cmp s4_last
 beq s4_first_ink
 bcc s4_first_ink
@miss:
 clc
 rts

s4_from_bit:
 db $ff,$fe,$fc,$f8,$f0,$e0,$c0,$80

s4_ink:
 lda s3_probe_x
 sec
 sbc s3_body_x,x
 bcc @clear
 sta s3_dx
 lda s3_probe_y
 sec
 sbc s3_body_y,x
 bcc @clear
 ldy s4_mode
 cpy #1
 beq @node
 cmp #24
 bcs @clear
 asl a
 ldy s3_dx
 cpy #32
 bcs @clear
 bcc @offset
@node:
 cmp #16
 bcs @clear
 ldy s3_dx
 cpy #16
 bcs @clear
@offset:
 asl a
 sta s3_dy
 lda s3_dx
 lsr a
 lsr a
 lsr a
 ora s3_dy
 pha
 lda s3_gun_state,x
 sec
 sbc #12
 tay
 lda s4_masks_lo,y
 sta shape_ptr
 lda s4_masks_hi,y
 sta shape_ptr+1
 pla
 tay
 lda (shape_ptr),y
 pha
 lda s3_dx
 and #7
 tay
 pla
 and s3_bits,y
 beq @clear
 sec
 rts
@clear:
 clc
 rts

s4_hit:
 lda s4_mode
 beq @miss
 ldx slot
 lda shot_x,x
 sta s3_probe_x
 lda shot_y,x
 sta s3_probe_y
 ldx #S4_SLOTS-1
@slot:
 lda s3_life,x
 beq @next
 jsr s4_ink
 bcs @hit
@next:
 dex
 bpl @slot
@miss:
 clc
 rts
@hit:
 ldy slot
 lda shot_kind,y
 cmp #3
 beq @laser
 lda #1
 ldy s4_mode
 cpy #1
 beq @damage
 lda #S4_NORMAL_DAMAGE
 bne @damage
@laser:
 ldy s4_mode
 cpy #1
 beq @kill                   ; p01:$72AE falls straight through to enemy death
 lda #S4_LASER_DAMAGE
@damage:
 sta s3_tmp
 lda s3_life,x
 sec
 sbc s3_tmp
 beq @kill
 bcc @kill
 sta s3_life,x
 inc fx_request+SND_04
 sec
 rts
@kill:
 lda #0
 sta s3_life,x
 lda #8
 ldy s4_mode
 cpy #1
 beq @centre
 asl a
@centre:
 sta s3_tmp
 clc
 adc s3_body_x,x
 bcc @x
 lda #254
@x:
 sta fx_x
 lda s3_body_y,x
 clc
 adc s3_tmp
 sta fx_y
 lda #3
 jsr blast_spawn
 inc fx_request+SND_08
 ldy #1
 lda s4_mode
 cmp #1
 beq @award
 ldy #10                    ; p01:$7773 BCD $10 ordinary score units
@award:
 jsr score_ten
 dey
 bne @award
 sec
 rts
