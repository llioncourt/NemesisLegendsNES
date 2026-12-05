; NES/Famicom VRC7a. $8000 is immutable game data, $a000 is resident code,
; $c000 is the switchable stream window, $e000 is the V5 fixed bank.
fixed_far_copy=$fb29
 base $8000
 include "assets.inc"
 include "volcano.asm"
 include "briefing_load.asm"
 include "forge_video.asm"
 include "rocks.asm"
 include "flow_resident.asm"
live_publish:
 lda #$a0
 sta $2000
live_shadow_list:
 jsr arena_commands
 inc live_prepared
 lda #0
 sta live_pending
 rts
 include "factory_video.asm"
 include "ruins_bridge.asm"
 include "cinema_bridge.asm"
 pad $a000,$ff
 jmp game_boot
live_copy:
 lda live_rom_bank
 sta $9000
 ldy #0
 cpx #0
 beq @tail
@page:
 lda (arena_src),y
 sta (arena_list),y
 iny
 bne @page
 inc arena_src+1
 inc arena_list+1
 dex
 bne @page
@tail:
 cpy live_copy_tail
 beq @done
 lda (arena_src),y
 sta (arena_list),y
 iny
 bne @tail
@done:
 lda #THIRD_BANK
 sta $9000
 rts

stage4_bolt_draw:
 ldy #THIRD_BANK
 sty $9000
 clc
 adc #14                   ; bolt types 5 and 6 select stage 4 poses 19 and 20
 tay
 jmp s4_shape

stage4_smooth:
 lda #85
 jsr smooth_anchor
 lda #THIRD_BANK
 sta $9000
 rts

 pad $a047,$ff
 jmp game_nmi
actor_pose:
 lda enemy,x
 cmp #2
 bne @ground
 ldy actor_anim,x
 lda flyer_pose,y             ; three poses, three actor ticks per pose
 rts
@ground:
 lda actor_anim,x
 lsr a
 lsr a
 and #3
 ldy enemy,x
 cpy #5
 beq @walker
 clc
 adc #FLIGHT_ENEMY+9
 rts
@walker:
 tay
 lda walk_cycle,y
 ldy enemy_vx,x
 bmi @left
 clc
 adc #3
@left:
 rts
flyer_pose:
 db FLIGHT_ENEMY,FLIGHT_ENEMY,FLIGHT_ENEMY,FLIGHT_ENEMY+1,FLIGHT_ENEMY+1,FLIGHT_ENEMY+1,FLIGHT_ENEMY+2,FLIGHT_ENEMY+2,FLIGHT_ENEMY+2
option_pose:
 db FLIGHT_ENEMY+16,FLIGHT_ENEMY+17,FLIGHT_ENEMY+25,FLIGHT_ENEMY+17
 db FLIGHT_ENEMY+26,FLIGHT_ENEMY+27,FLIGHT_ENEMY+28,FLIGHT_ENEMY+27
walk_cycle:
 db FLIGHT_ENEMY+3,FLIGHT_ENEMY+4,FLIGHT_ENEMY+5,FLIGHT_ENEMY+4

stage4_bolt_wall:
 ; The MSX probes the leading character at the native origin of the projectile.
 lda bolt_y,x
 sec
 sbc #4
 sta target_y
 lda bolt_x,x
 sec
 sbc #8
 bcc @outside
 stx bolt_angle
 jsr field_wall
 ldx bolt_angle
 rts
@outside:
 sec
 rts

spawn_ground:
 ldy #ACTOR_BANK
 sty $9000
 jsr field_ground_spawn
 ldy #COMBAT_BANK
 sty $9000
 rts

 pad $a0ca,$ff
 jmp hud_irq

; Bytes owned by the campaign after leaving the title.
ready=$10
room=$11
player=$12
two_players=$13
pad1=$14
pad2=$15
old1=$16
old2=$17
held=$18
pressed=$19
shipx=$1a
shipy=$1b
axis=$1c
pose=$1d
ticks=$1e
paused=$1f
cam=$20
cam_hi=$21
fine=$22
world=$23
world_hi=$24
record_ptr=$25
seq_ptr=$27
ppu_nt=$29
ppu_scroll=$2a
column_flag=$2b
write_x=$2c
oam_pos=$2d
oam_full=$2e
shape_ptr=$2f
obj_x=$31
obj_y=$32
piece_count=$33
piece_y=$34
piece_x=$35
part_index=$36
temp=$37
slot=$38
ammo_delay=$39
grace=$3a
death=$3b
group_left=$3c
group_wait=$3d
group_id=$3e
boss=$3f
boss_x=$40
boss_y=$41
boss_hits=$42
boss_clock=$43
advance=$44
laser_x=$45
laser_on=$46
scorelo=$47
scorehi=$48
setting=$49
saved_slot=$4a
room_reached=$4b
speed=$4c
capsule=$4d
weapon=$50
group_y=$51
hit_y=$52
sfx_timer=$53
shield=$54
power_meter=$55
beam_clock=$56
bounce_dir=$57
stream_attr=$58
target_x=$59
target_y=$5a
look=$5b
look_hi=$5c
hud_dirty=$5d
ship_status=$5e
sequence_bank=$5f
music_ptr=$60
audio_scratch=$62
track_id=$64
music_bank=$65
wave_clock=$66
room_mode=$67
save_sum=$68
secret_step=$69
shipx_frac=$6a
shipy_frac=$6b
room_loaded=$6c
hud_pending=$6d
hud_tmp=$6e
hud_row=$400
hud_stats=$6ed0
high_bcd=$6ef0
score_bcd=$422
; fixed arrays
life=$300
pilot_room=$302
pilot_cp=$304           ; low two bytes followed by high two
shots=$440              ; Nine slots, as in MSX p02:$9D29
shot_x=$449
shot_y=$452
shot_kind=$45b
shot_owner=$464
shot_age=$46d
trail_x=$480
trail_y=$4a0
option_x=$4c0
option_y=$4c2
missile_level=$6f
options=$70
trail_index=$71
mount=$72
fire_x=$73
fire_y=$74
shot_type=$75
shot_count=$76
score_award=$77
distance=$78
distance_hi=$79
secret_kind=$7a
secret_x=$7b
secret_y=$7c
secret_run=$7d
secret_wait=$7e
next_room=$7f
music_override=$87
last_secret_type=$308
secret_visits=$30a
enemy=$320              ; 12 slots, zero means inactive
enemy_x=$32c
enemy_y=$338
enemy_phase=$344
enemy_vx=$350
enemy_vy=$35c
enemy_origin=$368
column=$380             ; 22 tiles + 3 collision bytes + 6 attributes
sound_left=$3a0
sound_pos=$3a3
sound_pos_hi=$3a6
sound_end=$3a9
video_frame=$784
last_video=$785
pace_mode=$786             ; 0 = 1/2, 1 = 3/4, 2 = 1/1 (world ticks / refresh)
pace_phase=$787
action_edges=$788
single_fire=$789
audio_notes=$790           ; last pitch or rest for the three APU and five FM voices
music_off=$78a
audio_due=$78b
menu_parent=$78c
visible_scroll=$7e3
visible_y=$7e4
visible_nt=$7e5
hud_split_armed=$7f5
shown_menu=$7f6
visible_chr=$7e6
state_sram=$6000

game_boot:
 lda #0
 ldx #0
@clear:
 sta $0000,x
 sta $0200,x
 sta $0300,x
 sta $0400,x
 sta $0500,x
 sta $0600,x
 sta $0700,x
 inx
 bne @clear
 sty setting
 sta high_bcd
 sta high_bcd+1
 sta high_bcd+2
 lda #3
 sta life
 sta life+1
 lda #$ff
 sta saved_slot
 lda #END_CODE_BANK
 sta $9000
 jsr load_save
 jsr forge_load_settings
 lda setting
 bne @continue
 lda #0
 sta room
 sta room_reached
 sta cam
 sta cam_hi
@continue:
 lda room
 sta pilot_room
 lda cam
 sta pilot_cp
 lda cam_hi
 sta pilot_cp+2
 jsr controllers          ; consume the button that confirmed the V5 title
 jsr enter_room
 lda #0
 sta room_loaded
frame_loop:
 lda ready
 bne frame_loop
 lda video_frame
 cmp last_video
 beq frame_loop
 tax
 sec
 sbc last_video
 sta audio_due
 stx last_video
 jsr controllers
 jsr check_menu_input
 bcs frame_loop
 lda ending_mode
 cmp #7
 bcs @unpaused
 lda pressed
 and #$10
 beq @unpaused
 lda paused
 eor #1
 sta paused
 jsr pause_switch
@unpaused:
 lda paused
 beq @running
 jsr pause_refresh
 jmp @present
@running:
@audio:
 lda music_off
 bne @effects
 jsr music_step
@effects:
 lda ending_mode
 cmp #8
 bcs @audio_count
 lda #FX_BANK
 sta $9000
 jsr field_audio
@audio_count:
 dec audio_due
 bne @audio
@clock:
 lda pressed
 and #$c0
 ora action_edges
 sta action_edges
 lda ending_mode
 bne @simulate
 ldx pace_mode
 lda pace_phase
 clc
 adc pace_quarters,x
 cmp #4
 bcs @advance_clock
 sta pace_phase
 jmp @ordinary
@advance_clock:
 sbc #4
 sta pace_phase
@simulate:
 lda action_edges
 ora pressed
 sta pressed
 lda #0
 sta action_edges
 lda ending_mode
 bne @logic
 lda pace_mode
 cmp #2
 beq @logic
 lda #ACTOR_BANK
 sta $9000
 jsr save_motion
@logic:
 inc ticks
 jsr step_world
 lda menu_mode
 beq @field_updates
 jmp frame_loop
@field_updates:
 jsr fort_refresh
 lda death
 bne @draw
 lda advance
 beq @draw
 jsr transition
@draw:
 lda room_loaded
 beq @ordinary
 lda #0
 sta room_loaded
 jmp frame_loop
@ordinary:
 lda ending_mode
 bne @draw_native
 lda blend_valid
 beq @draw_native
 lda pace_mode
 cmp #2
 beq @draw_native
 lda pace_phase
 clc
 adc #2
 cmp #4
 bcs @draw_native
 ; The middle sample of a 30 Hz step appears on the first refresh,
 ; its endpoint on the second. The same table carries the 45 Hz phases.
 asl a
 asl a
 asl a
 asl a
 asl a
 sta blend_phase
 lda #ACTOR_BANK
 sta $9000
 lda #1
 sta blend_on
@draw_native:
 jsr flow_refresh
 jsr draw_all
 lda #0
 sta blend_on
@present:

 lda #1
 sta ready
 jmp frame_loop

pace_quarters:
 db 2,3,4

menu_chapter_load:
 jsr enter_room
 sec
 rts

check_menu_input:
 lda cin_preview
 beq @game
 jmp theater_poll
@game:
 lda menu_mode
 bne @dispatch
 lda ending_mode
 bne @skip
 lda pressed
 beq @skip
@dispatch:
 lda #FORGE_BANK
 sta $9000
 jmp menu_input
@skip:
 clc
 rts

controllers:
 lda pad1
 sta old1
 lda pad2
 sta old2
 lda #1
 sta $4016
 lda #0
 sta $4016
 sta pad1
 sta pad2
 ldx #8
@read:
 lda $4016
 lsr a
 rol pad1
 lda $4017
 lsr a
 rol pad2
 dex
 bne @read
 lda old2
 eor #$ff
 and pad2
 and #$10
 beq @pilot
 lda #1
 sta two_players
@pilot:
 ldx player
 lda pad1,x
 sta held
 lda old1,x
 eor #$ff
 and held
 sta pressed
 rts

enter_room:
 jsr blank_field
 sta flow_state
 sta flow_dirty
 sta palette_pending
warm_room:
 lda #0
 sta packed_valid
 jsr p4_room_test
 beq @outbound
 cmp #P3_ROOM
 beq @outbound
 cmp #P2_ROOM
 beq @outbound
 cmp #SECOND_ROOM
 bne @map_ready
@outbound:
 lda cam
 ora cam_hi
 bne @map_ready
 inc cam                     ; p01:$692C starts with incoming column $0020
@map_ready:
 jsr rock_reset
 jsr fifth_reset
 lda #0
 sta column_flag
 sta p2_anim_pending
 sta cin_auto
 sta fine
 sta axis
 sta boss
 sta laser_on
 sta boss_hits
 sta capsule
 sta group_left
 sta group_wait
 sta group_id
 sta advance
 sta death
 sta paused
 sta ending_mode
 sta action_edges
 sta pace_phase
 sta blend_valid
 sta blend_on
 sta shown_menu
 sta fm_active
 sta fade_tick
 sta fade_level
 sta play_scroll_y
 sta ticks
 sta wave_clock
 sta secret_kind
 sta secret_run
 sta secret_wait
 sta mo_pending
 sta arena_dirty
 sta arena_request
 lda #2
 sta object_page
 lda #ACTOR_BANK
 sta $9000
 jsr s2_reset
 jsr fx_room_reset
 lda room
 cmp #2
 bne @actors_cleared
 lda #ACTOR_BANK
 sta $9000
 jsr moai_clear
@actors_cleared:
 lda #COMBAT_BANK
 sta $9000
 jsr clear_carriers
 jsr native_distance
 jsr arms_clear
 jsr fort_clear
 jsr lava_clear
 jsr bolts_clear
 ldx room
 jsr campaign_exit
 sta next_room
 cpx #SECOND_ROOM
 bcc @room_cursor
 lda mount_start-SECOND_ROOM,x
 sta mount_cursor
@room_cursor:
 lda #$ff
 sta track_id
 sta campaign_song
 sta music_override
 ldx #7
@quiet_notes:
 sta audio_notes,x        ; A = $ff, rest until the score writes a note
 dex
 bpl @quiet_notes
 ldx #11
@forget:
 lda #0
 sta enemy,x
 dex
 bpl @forget
 lda flow_state
 bne @room_graphics
 sta shipx_frac
 sta shipy_frac
 ldx #8
@shots:
 sta shots,x
 dex
 bpl @shots
 lda entry_x
 sta shipx
 lda entry_y
 sta shipy
 jsr home_place_bridge
 lda #90
 sta grace
 ; All active followers start at the new entry coordinate, including on respawn.
 lda options
 ldx #0
 stx options
 stx trail_index
 jsr set_options
 lda #$c0
 sta $e000
@room_graphics:
 ldx room
 lda field_biases,x
 sta field_bias
 lda room_sequence_bank,x
 sta sequence_bank
 lda room_chr,x
 sta bg_page
 lda room_tail,x
 sta bg_tail_base
 clc
 adc #2
 sta field_upper_page
 lda room_field_last,x
 sta field_last_page
 lda bg_page
 ldy flow_state
 bne @objects
 sta $a000
 lda bg_tail_base
 clc
 adc #1
 sta $a010
 adc #1
 sta $b000
 lda #COMMON_HUD
 sta $b010
 jsr planet_chr_vblank
@objects:
 ldx axis
 lda ship_axis_page,x
 ldx room
 cpx #4
 bne @default_objects
 lda #S5_OBJECTS
@default_objects:
 cpx #6
 bne @chapter
 lda #S7_OBJECTS
@chapter:
 cpx #7
 bne @later_objects
 lda #S8_OBJECTS
@later_objects:
 cpx #SECOND_ROOM
 bcc @sprite_set
 lda sequel_sprite_page
 cpx #P2_ROOM
 bne @sprite_set
 lda #P2_OBJ
@sprite_set:
 sta flow_obj_page
 ldy flow_state
 bne @palette
 jsr flow_set_obj
 bit $2002
 lda #$20
 sta $2006
 lda #0
 sta $2006
 ldy #8
 ldx #0
@clear:
 sta $2007
 inx
 bne @clear
 dey
 bne @clear
@palette:
 lda #FLOW_BANK
 sta $9000
 lda room
 asl a
 asl a
 asl a
 asl a
 tax
 ldy #0
@bg_pal:
 lda room
 cmp #16
 bcc @low_pal
 lda room_palettes+256,x
 jmp @write_pal
@low_pal:
 lda room_palettes,x
@write_pal:
 sta scene_palette,y
 inx
 iny
 cpy #16
 bne @bg_pal
 lda axis
 asl a
 asl a
 asl a
 asl a
 tax
 ldy #0
@obj_pal:
 lda room
 cmp #SECOND_ROOM
 bcc @first_palette
 lda sequel_palette,x
 jmp @write_obj_color
@first_palette:
 lda sprite_palettes,x
@write_obj_color:
 sta scene_palette+16,y
 inx
 iny
 cpy #16
 bne @obj_pal
 lda room
 cmp #1
 beq @green
 cmp #4
 beq @green
 cmp #3
 bne @terrain_begin
@green:
 lda #S2_TRACKER_INK
 sta scene_palette+30
@terrain_begin:
 lda flow_state
 beq @cold
 rts
@cold:
 lda cam
 sta world
 lda cam_hi
 sta world_hi
 lda #64
 sta look
@preload:
 jsr prepare_column
 jsr upload_column
 inc world
 bne @next_col
 inc world_hi
@next_col:
 dec look
 bne @preload
 lda #$20
 sta $2000
 lda #$23
 sta $2006
 lda #$f8
 sta $2006
 lda #$ff
 ldx #8
@hud_attr:
 sta $2007
 dex
 bne @hud_attr
 lda #1
 sta hud_dirty
 lda #0
 sta column_flag
 jsr scroll_regs
 jsr draw_all
 jsr preload_meter
 jsr cold_palette
 lda #15
 sta $4015
 lda #$7f
 sta $4001
 sta $4005
 lda #$40
 sta $4017
 bit $2002
 lda video_frame
 sta last_video
 lda #1
 sta room_loaded
 sta ready
 lda ppu_nt
 ora #$a0
 sta $2000
 cli
 rts

; Compute the address of one globally deduplicated 32-byte column.
; Input world/world_hi. Output carry set for a blank beyond the room boundary.
read_column:
 ldx room
 lda world_hi
 cmp room_width_hi,x
 bcc @valid
 bne @empty
 lda world
 cmp room_width_lo,x
 bcs @empty
@valid:
 lda sequence_bank
 bpl @plain
 lda #P2_BOSS_BANK
 sta $9000
 jmp packed_column
@plain:
 sta $9000
 lda world
 asl a
 sta seq_ptr
 lda world_hi
 rol a
 sta seq_ptr+1
 clc
 lda seq_ptr
 adc room_sequence_lo,x
 sta seq_ptr
 lda seq_ptr+1
 adc room_sequence_hi,x
 sta seq_ptr+1
 ldy #0
 lda (seq_ptr),y
 tax
 iny
 lda (seq_ptr),y
 sta $9000
 txa
 asl a
 asl a
 asl a
 asl a
 asl a
 sta record_ptr
 txa
 lsr a
 lsr a
 lsr a
 ora #$c0
 sta record_ptr+1
 clc
 rts
@empty:
 sec
 rts

prepare_column:
 jsr rock_new_column
 lda world
 clc
 adc field_bias
 and #$3f
 sta write_x
 jsr read_column
 ldy #31
 bcs @blank
@copy:
 lda (record_ptr),y
 sta column,y
 dey
 bpl @copy
 ldx room
 cpx #4
 bne @fort
 lda #FIFTH_SCENE
 sta $9000
 jmp sc5_column
@fort:
 jmp fort_overlay
@blank:
 lda #0
@zero:
 sta column,y
 dey
 bpl @zero
 rts

; Vblank cost is bounded. 22 nametable bytes and, once per four columns,
; six attribute bytes. No PRG bank changes take place in the interrupt.
upload_column:
 lda #$24                ; forced blank while preloading
 bne upload_mode
upload_live_column:
 lda #$a4                ; keep NMI enabled throughout a live upload
upload_mode:
 sta $2000
 lda write_x
 and #32
 lsr a
 lsr a
 lsr a
 ora #$20
 sta $2006
 lda write_x
 and #31
 ora #$80               ; playfield begins on tile row 4
 sta $2006
 ldx #0
@tiles:
 lda column,x
 sta $2007
 inx
 cpx #22
 bne @tiles
 lda write_x
 and #3
 bne @done
 lda write_x
 and #31
 lsr a
 lsr a
 ora #$c8
 sta stream_attr
 ldx #0
@attr:
 lda write_x
 and #32
 lsr a
 lsr a
 lsr a
 ora #$23
 sta $2006
 lda stream_attr
 sta $2006
 lda column+25,x
 sta $2007
 clc
 lda stream_attr
 adc #8
 sta stream_attr
 inx
 cpx #6
 bne @attr
@done:
 rts

scroll_regs:
 lda boss
 cmp #1
 beq @arena
 cmp #5
 bne @field
@arena:
 jmp arena_still
@field:
 lda cam
 clc
 adc field_bias
 tax
 asl a
 asl a
 asl a
 ora fine
 sta ppu_scroll
 txa
 and #32
 lsr a
 lsr a
 lsr a
 lsr a
 lsr a
 sta ppu_nt
 rts

game_nmi:
 pha
 txa
 pha
 tya
 pha
 bit $2002
 bmi @vblank
 jmp game_rti
@vblank:
 inc video_frame
 lda shown_menu
 beq @scene
 jsr forge_vblank
 jmp game_rti
@scene:
 lda ending_mode
 cmp #2
 bcc @field
 jsr ending_nmi
 jmp game_rti
@field:
 jsr arm_hud
 bit $2002
 lda live_pending
 beq @standard
 bmi @closing
 lda ready
 bne @prepared
 jmp @scroll_only
@prepared:
 lda column_flag
 bne @standard
 jsr live_publish
 jmp @oam
@closing:
 jsr live_vblank
 jmp @scroll_only
@standard:
 lda ready
 bne @prepared_field
 jmp @scroll_only
@prepared_field:
 lda palette_pending
 beq @live
 jsr write_scene_palette
 jsr flow_set_obj
 jmp @oam
@live:
 lda flow_dirty
 beq @objects
 jsr flow_erase_vblank
 jmp @oam
@objects:
 lda arena_dirty
 beq @regular
 lda p4_family
 bne @arena
 lda boss
 cmp #1
 beq @arena
 cmp #5
 bne @regular
@arena:
 lda #$a0
 sta $2000
 jsr arena_commands
 lda #0
 sta arena_dirty
 jmp @oam
@regular:
 jsr planet_chr_vblank
 lda p2_anim_pending
 beq @field_updates
 jsr p2_pattern_list
 lda column_flag
 beq @stone_updates
 jsr p2_fast_column
 lda #0
 sta column_flag
 jmp @stone_oam
@stone_updates:
 lda rock_head
 cmp rock_tail
 beq @stone_meter
 jsr rock_paint
 jmp @stone_oam
@stone_meter:
 jsr paint_meter
@stone_oam:
 lda #0
 sta $2003
 lda object_page
 sta $4014
 jmp @scroll_only
@field_updates:
 lda column_flag
 bne @column
 lda rock_head
 cmp rock_tail
 beq @overlay
 jsr rock_paint
 jmp @stats
@overlay:
 lda hud_pending
 bne @stats
 jsr moai_paint
@stats:
 jsr paint_meter
 jmp @oam
@column:
 jsr upload_live_column
 lda #0
 sta column_flag
@oam:
 lda #0
 sta $2003
 lda object_page
 sta $4014
 jsr big_presented
 jsr paint_gun
@scroll_only:
 bit $2002
 lda visible_nt
 ora #$a0
 sta $2000
 lda visible_scroll
 sta $2005
 lda visible_y
 sta $2005
 lda #$1e
 sta $2001
 lda #0
 sta ready
game_rti:
 pla
 tay
 pla
 tax
 pla
 rti

step_world:
 lda ending_mode
 beq @field
 lda #END_CODE_BANK
 sta $9000
 jmp ending_step
@field:
 lda flow_state
 beq @campaign
 jsr move_ship
 jsr position_options
 jsr weapons
 jmp move_shots
@campaign:
 lda secret_run
 beq @active
 jmp run_secret
@active:
 jsr cin_interior_bridge
 bcc @manual
 jmp @scroll
@manual:
 lda death
 beq @alive
 dec death
 bne @outside
 jmp lose_life
@alive:
 lda grace
 beq @move
 dec grace
@move:
 jsr move_ship
 jsr position_options
 jsr weapons
 jsr terrain_contact
@outside:
 jsr secret_contact
 lda secret_run
 beq @objects
 rts
@objects:
 jsr p4_room_test
 bne @old_objects
 ldy #0
 jsr p4_gate
 jmp @enemies
@old_objects:
 cmp #P3_ROOM
 beq @ruins
 cmp #P3_CAVE
 bne @older
@ruins:
 lda #P3_BANK
 sta $9000
 jsr p3_tick
 jmp @enemies
@older:
 cmp #P2_ROOM
 beq @planet
 cmp #SECOND_ROOM
 bne @first_cart
@planet:
 jsr planet_tick
 jmp @enemies
@first_cart:
 cmp #7
 bne @seventh
 jsr eighth_tick
 jmp @enemies
@seventh:
 cmp #6
 bne @sixth
 lda boss
 bne @enemies
 jsr seventh_tick
 jmp @enemies
@sixth:
 cmp #5
 bne @fifth
 lda boss
 bne @enemies
 jsr sixth_tick
 jmp @enemies
@fifth:
 cmp #4
 bne @fourth
 lda boss
 bne @enemies
 jsr fifth_tick
 jmp @enemies
@fourth:
 cmp #3
 bne @prior
 lda boss
 bne @waves
 jsr fourth_tick
 jmp @enemies
@prior:
 cmp #2
 bne @waves
 lda boss
 bne @waves
 lda #ACTOR_BANK
 sta $9000
 jsr third_field_tick
@waves:
 lda room
 cmp #1
 bne @enemies
 lda boss
 bne @enemies
 lda #ACTOR_BANK
 sta $9000
 jsr s2_tick
@enemies:
 jsr update_enemies
 jsr arms_step
 jsr lava_step
 jsr move_shots
 jsr fort_step
 jsr bolts_step
 lda boss
 beq @scroll
 jmp update_boss
@scroll:
 lda s2_storm
 bne @registers
 inc fine
 lda fine
 and #7
 sta fine
 bne @registers
 inc cam
 bne @edge
 inc cam_hi
@edge:
 jsr native_distance
 jsr queue_leading_column
 jsr secret_column
 jsr secret_contact
 jsr secret_drift
 lda secret_run
 bne @registers
 lda cin_auto
 bne @end_column
 jsr start_wave
 jsr fort_column
 jsr lava_column
@end_column:
 ldx room
 lda distance_hi
 cmp end_hi,x
 bne @registers
 lda distance
 cmp end_lo,x
 bne @registers
 jsr encounter_end
@registers:
 jsr scroll_regs
 rts

move_ship:
 lda #FLOW_BANK
 sta $9000
 jmp flow_move_ship

terrain_contact:
 lda shipy
 sta target_y
 lda grace
 ora death
 bne @done
 lda shipx
 and #7
 cmp #4
 bcs @second
 lda shipx
 jsr test_wall
 bcs @hit
@second:
 lda shipx
 clc
 adc #8
 jsr test_wall
 bcc @done
@hit:
 jsr harm
@done:
 rts
test_wall:
 ldy boss
 cpy #7
 bne @existing
 ldy p4_phase
 cpy #3
 bcc @normal
 ldy room
 cpy #P6_ROOM+3
 bne @factory_wall
 sta p7_px
 ldy #11
 jmp cr_bridge
@factory_wall:
 ldy #2
 jmp p4_bgate
@existing:
 cpy #1
 bne @sequel
 sta arena_probe_x
 lda #ACTOR_BANK
 sta $9000
 lda arena_probe_x
 jsr big_wall
 bcs @boss_contact
 lda room
 cmp #4
 beq @rocks
 clc
 rts
@rocks:
 lda arena_probe_x
 jmp field_wall
@boss_contact:
 rts
@sequel:
 cpy #5
 bne @normal
 tay
 lda #END_CODE_BANK
 sta $9000
 tya
 jmp core_wall
@normal:
field_wall:
 ; One signed-free world column and one bit in its 22-row collision mask.
 clc
 adc fine
 ror a                   ; include the carry when x + fine crosses 255
 lsr a
 lsr a
 clc
 adc cam
 sta world
 lda cam_hi
 adc #0
 sta world_hi
 lda p4_family
 beq @catalog
 ; Both factory-family fields maintain pixel collisions in the visible ring.
 lda target_y
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 cmp #22
 bcc @live_mask
 clc
 rts
@live_mask:
 tax
 and #7
 tay
 lda bit_masks,y
 sta temp
 jmp @ruin_wall
@catalog:
 jsr read_column
 bcc @continue_1314
 jmp @empty
@continue_1314:
 lda target_y
 sec
 sbc #32
 lsr a
 lsr a
 lsr a
 cmp #22
 bcc @continue_1322
 jmp @empty
@continue_1322:
 tax
 and #7
 tay
 lda bit_masks,y
 sta temp
 txa
 lsr a
 lsr a
 lsr a
 clc
 adc #22
 tay
 lda (record_ptr),y
 and temp
 sta mo_original
 ldy room
 cpy #P3_ROOM
 beq @ruin_wall
 cpy #P3_CAVE
 bne @old_wall
@ruin_wall:
 lda #P3_SCENE
 sta $9000
 jmp p3_wall
@old_wall:
 cpy #P2_ROOM
 bne @planet_one
 ldy #31
 lda (record_ptr),y
 sta p2_break_index
 lda #PLANET_SCENE
 sta $9000
 jmp p2_wall
@planet_one:
 cpy #SECOND_ROOM
 bne @earlier_wall
 lda #PLANET_SCENE
 sta $9000
 jmp np_wall
@earlier_wall:
 cpy #7
 bne @seventh_wall
 lda #EIGHTH_BANK
 sta $9000
 jmp s8_wall
@seventh_wall:
 cpy #6
 bne @fifth_wall
 ldy #31
 lda (record_ptr),y
 sta s7_frag_index
 lda #SEVENTH_BANK
 sta $9000
 jmp s7_wall
@fifth_wall:
 cpy #4
 bne @third_wall
 lda #FIFTH_SCENE
 sta $9000
 jmp sc5_wall
@third_wall:
 cpy #2
 bne @original
 ldy mo_dead_count
 beq @original
 lda #ACTOR_BANK
 sta $9000
 jmp moai_wall
@original:
 lda mo_original
 beq @empty
 ldy room
 cpy #1
 bne @solid
 jmp rock_solid
@solid:
 sec
 rts
@empty:
 clc
 rts
bit_masks:
 db 1,2,4,8,16,32,64,128

; MSX p02:$9BFB. Each newly acquired follower starts at its leader,
; with eight copies of that position in its own queue.
set_options:
 ldy #1
 sty $9000
 jsr set_options_banked
 ldy #FORGE_BANK
 sty $9000
 rts

position_options:
 lda room
 cmp #P2_ROOM
 bne option_trail_motion
 lda p2_effect
 cmp #3
 bne option_trail_motion
 lda #PLANET_SCENE
 sta $9000
 jmp p2_orbit_options
option_trail_motion:
 jmp option_trail_fixed

weapons:
 lda pressed
 and #$40
 bne @launch
 lda held
 and #$40
 bne @repeat
 lda #0
 sta ammo_delay
 jmp @power
@repeat:
 lda single_fire
 bne @power
 inc ammo_delay
 lda ammo_delay
 cmp #15
 bcc @power
@launch:
 lda #0
 sta ammo_delay
 sta mount
@emitter:
 ldy mount
 beq @player
 lda option_x-1,y
 sta fire_x
 lda option_y-1,y
 jmp @position
@player:
 lda shipx
 sta fire_x
 lda shipy
@position:
 sta fire_y
 lda weapon
 cmp #4
 beq @beam
 lda #1
 jsr launch_shot
 lda weapon
 cmp #3
 bne @missile
 lda #2
 jsr launch_shot
 jmp @missile
@beam:
 lda #3
 jsr launch_shot
@missile:
 lda missile_level
 beq @again
 lda #4
 jsr launch_shot
@again:
 inc mount
 lda options
 cmp mount
 bcs @emitter
@power:
 lda pressed
 and #$80
 bne @activate
 rts
@activate:
 lda power_meter
 bne @selected
 rts
@selected:
 cmp #1
 bne @missiles
 lda speed
 cmp #7
 bcc @continue_1559
 jmp @done
@continue_1559:
 inc speed
 jmp @spent
@missiles:
 cmp #2
 bne @options
 lda missile_level
 cmp #2
 bcs @done
 inc missile_level
 jmp @spent
@options:
 cmp #5
 bne @shield
 lda options
 cmp #2
 bcs @done
 adc #1
 jsr set_options
 jmp @spent
@shield:
 cmp #6
 bne @equip
 lda shield
 bne @done
 lda #10
 sta shield
 jmp @spent
@equip:
 cmp #4
 bne @double
 lda laser_level
 cmp #2
 bcs @done
 inc laser_level
 lda #4
 bne @set_primary
@double:
 cmp weapon
 beq @done
 ldx #0
 stx laser_level
@set_primary:
 sta weapon
@spent:
 jsr p4_room_test
 beq @rank_planet
 cmp #P3_ROOM
 beq @rank_planet
 cmp #P2_ROOM
 beq @rank_planet
 cmp #SECOND_ROOM
 bne @first_meter
@rank_planet:
 jsr planet_upgrade
 jmp @chime
@first_meter:
 lda power_meter
 cmp #2
 beq @raise_rank
 cmp #5
 beq @raise_rank
 cmp #6
 bne @chime
@raise_rank:
 lda s5_bonus_rank
 cmp #15
 bcs @chime
 inc s5_bonus_rank
@chime:
 inc fx_request+SND_0E
 lda #0
 sta power_meter
 inc hud_dirty
@done:
 rts

launch_shot:
 tax
 lda #COMBAT_BANK
 sta $9000
 txa
 jmp combat_launch

move_shots:
 lda #COMBAT_BANK
 sta $9000
 jmp combat_move

combat_scenery:
 ldy flow_state
 bne combat_open
 jsr field_wall
 bcc combat_return
 ldy room
 cpy #P2_ROOM
 beq @breakable
 cpy #6
 beq @breakable
 cpy #1
 bne combat_solid
@breakable:
 jsr rock_break
 bcs combat_open
combat_solid:
 sec
 bcs combat_return
combat_open:
 clc
 bcc combat_return
combat_wall:
 ldy flow_state
 bne combat_open
 jsr test_wall
combat_return:
 lda #COMBAT_BANK
 sta $9000
 ldx slot
 rts

combat_special:
 jsr shot_hits_actor
 jmp combat_return

boss_row_probe:
 lda big_destroyed
 bne @empty
 lda ray_y
 sec
 sbc boss_y
 bcc @empty
 ldx boss
 cpx #1
 bne @sequel
 cmp #64
 bcs @empty
 tay
 lda #ACTOR_BANK
 sta $9000
 jsr big_scanline
 jmp @bounds
@sequel:
 ldx room
 cpx #P2_ROOM
 bcc @short
 cmp #128
 jmp @height
@short:
 cmp #80
@height:
 bcs @empty
 tay
 lda #END_CODE_BANK
 sta $9000
 jsr core_scanline
@bounds:
 lda ray_right
 sec
 sbc boss_x
 bcc @empty
 cmp #96
 bcc @right
 lda #95
@right:
 sta ray_end
 lda ray_left
 sec
 sbc boss_x
 bcs @left
 lda #0
@left:
 tax
@sample:
 cpx ray_end
 beq @test
 bcs @empty
@test:
 txa
 lsr a
 lsr a
 lsr a
 tay
 lda (hull_ptr),y
 beq @skip_byte
 sta ray_bits
 txa
 and #7
 tay
 lda ray_bits
 and bit_masks,y
 bne @found
 inx
 bne @sample
@skip_byte:
 txa
 ora #7
 tax
 inx
 bne @sample
@found:
 txa
 clc
 adc boss_x
 sta ray_x
 sec
 jmp combat_return
@empty:
 clc
 jmp combat_return

shot_hits_actor:
 lda boss
 cmp #1
 bne @second
 lda #ACTOR_BANK
 sta $9000
 jmp big_hit
@second:
 cmp #5
 bne @regular
 lda #END_CODE_BANK
 sta $9000
 jmp core_hit
@regular:
 lda room
 cmp #6
 bne @fifth
 lda s7_hatch_hp
 beq @field_objects
 lda #SEVENTH_BANK
 sta $9000
 jsr s7_hatch_hit
 bcs @boss_hit
 bcc @field_objects
@fifth:
 cmp #4
 bne @fourth
 lda #FIFTH_SCENE
 sta $9000
 jmp sc5_hit
@fourth:
 cmp #3
 bne @prior
 lda boss
 bne @field_objects
 jsr fourth_hit
 bcs @boss_hit
 bcc @field_objects
@prior:
 cmp #2
 bne @field_objects
 lda boss
 bne @field_objects
 lda #ACTOR_BANK
 sta $9000
 jsr third_field_hit
 bcs @boss_hit
@field_objects:
 jsr fort_hit
 bcs @boss_hit
 lda boss
 cmp #3
 bne @check_arms
 jsr gun_hit
 bcs @boss_hit
@check_arms:
 lda arm_sequence_on
 beq @ordinary
 jsr arms_shot
 bcs @boss_hit
@ordinary:
 clc
 rts
@boss_hit:
 sec
 rts

harm:
 lda forge_invincible
 ora grace
 ora death
 bne @done
 lda shield
 beq @die
 dec shield
 inc fx_request+SND_05
 lda #45
 sta grace
 rts
@die:
 inc fx_request+SND_F7
 lda #30                 ; $88 for 8 ticks, $89/$8A for 11 each
 sta death
@done:
 rts

lose_life:
 jsr home_loss_bridge
 ldx player
 dec life,x
 lda room
 sta pilot_room,x
 ldy room
 lda cam_hi
 cmp checkpoint_hi,y
 bcc @from_start
 bne @from_midpoint
 lda cam
 cmp checkpoint_lo,y
 bcc @from_start
@from_midpoint:
 lda checkpoint_hi,y
 sta pilot_cp+2,x
 lda checkpoint_lo,y
 jmp @save_checkpoint
@from_start:
 lda #0
 sta pilot_cp+2,x
@save_checkpoint:
 sta pilot_cp,x
 lda two_players
 beq @own
 txa
 eor #1
 tay
 lda life,y
 beq @own
 sty player
@own:
 ldx player
 lda life,x
 bne @restart
 jsr blank_field
 jmp $e000
@restart:
 lda pilot_room,x
 sta room
 lda pilot_cp,x
 sta cam
 lda pilot_cp+2,x
 sta cam_hi
 lda #0
 sta speed
 sta options
 sta missile_level
 sta weapon
 sta laser_level
 sta shield
 sta power_meter
 jsr enter_room
 rts

start_wave:
 jsr p4_room_test
 beq @ruins
 cmp #P3_ROOM
 beq @ruins
 cmp #P3_CAVE
 bne @old
@ruins:
 lda #P3_BANK
 sta $9000
 jmp p3_edge
@old:
 cmp #P2_ROOM
 beq @native_planet
 cmp #SECOND_ROOM
 bcc @original
 bne @later_planet
@native_planet:
 jmp planet_column_event
@later_planet:
 lda #P3_BANK
 sta $9000
 jmp sequel_column
@original:
 lda #COMBAT_BANK
 sta $9000
 jmp legacy_wave

; A terrain lookup maps PRG data over the actor program. Restore its bank
; from resident code before returning. LDA, STA and LDX preserve carry.
ground_wall:
 jsr test_wall
 lda #ACTOR_BANK
 sta $9000
 ldx ground_slot
 rts

update_enemies:
 lda group_left
 beq @actors
 dec group_wait
 bne @actors
 ldx #11
@free:
 lda enemy,x
 beq @spawn
 dex
 bpl @free
 lda #1
 sta group_wait
 bne @actors
@spawn:
 lda #2
 sta enemy,x
 lda #0
 sta actor_anim,x
 lda #240
 sta enemy_x,x
 lda group_y
 sta enemy_y,x
 lda #$fc
 sta enemy_vx,x
 lda #0
 sta enemy_vy,x
 sta enemy_phase,x
 sta enemy_drop,x
 lda spawn_squad
 sta enemy_squad,x
 dec group_left
 lda #4
 sta group_wait
@actors:
 ldx #11
@next:
 lda enemy,x
 beq @skip
 cmp #2
 bne @ground
 inc actor_anim,x
 lda actor_anim,x
 cmp #9
 bcc @turning
 lda #0
 sta actor_anim,x
@turning:
 jsr turning_fighter
 jmp @skip
@ground:
 cmp #7
 bne @ordinary_ground
 lda #END_CODE_BANK
 sta $9000
 jsr sequel_gun_step
 jmp @skip
@ordinary_ground:
 cmp #23
 bcc @prior_enemy
 jsr planet_actor
 jmp @skip
@prior_enemy:
 lda #ACTOR_BANK
 sta $9000
 jsr s2_or_ground
@skip:
 dex
 bpl @next
 lda #COMBAT_BANK
 sta $9000
 jmp step_drops

; p03:$A8A9/$A8B2. Fixed-point velocities in these states are whole pixels.
turning_fighter:
 lda room
 cmp #7
 beq @turner
 cmp #6
 bne @common
@turner:
 lda #SEVENTH_BANK
 sta $9000
 jmp s7_turner
@common:
 lda #COMBAT_BANK
 sta $9000
 jmp turning_step

 include "stage5_bridges.asm"
 include "stage7_bridges.asm"
encounter_end:
 lda room
 cmp #SECOND_ROOM
 bcc @first
 lda #END_CODE_BANK
 sta $9000
 jmp sequel_encounter
@first:
 ; The Big Core encounter for the volcanic stage, including its timed retreat.
 lda room
 cmp #5                 ; p01:$6D43 shared final encounter of stages one through five
 bcc start_big_core
 jmp encounter_other
start_big_core:
 lda #ACTOR_BANK
 sta $9000
 jmp big_start
encounter_other:
 cmp #7
 bne @gun
 lda fort_state
 cmp #3
 bcc @special
 rts
@gun:
 cmp #5
 beq @keep_scrolling
 cmp #6
 bne @other
 jmp init_gun
@other:
 cmp #8
 bcc @special
 lda #1
 sta advance              ; original bonus-room return in exit_normal
 rts
@special:
 lda #2
 sta boss
@keep_scrolling:
 rts

update_boss:
 lda boss
 cmp #5
 bne @first
 lda #END_CODE_BANK
 sta $9000
 jmp core_step
@first:
 lda boss
 cmp #3
 bne @wipe
 jmp gun_step
@wipe:
 cmp #4
 bne @ordinary
 jmp dissolve_step
@ordinary:
 cmp #1
 bne @done
 lda #ACTOR_BANK
 sta $9000
 jmp big_step
@done:
 rts

transition:
 jmp flow_begin

draw_all:
 lda ending_mode
 cmp #8
 bcc @playing
 rts
@playing:
 cmp #2
 bcc @field
 jmp ending_draw
@field:
 lda arena_request
 beq @stable_arena
 lda #FX_BANK
 sta $9000
 jsr arena_prepare
@stable_arena:
 jsr prepare_meter
 lda #0
 sta oam_pos
 sta oam_full
 lda shipx
 sta obj_x
 lda shipy
 sta obj_y
 ldx #0
 lda #0
 jsr smooth_anchor
 lda death
 beq @flight
 cmp #23
 bcs @boom0
 cmp #12
 bcs @boom1
 lda #14
 bne @player
@boom1:
 lda #13
 bne @player
@boom0:
 lda #12
 bne @player
@flight:
 lda ticks
 and #2
 lsr a
 sta pose
 lda held
 and #$0c
 cmp #8
 bne @down
 lda #2
 sta pose
@down:
 cmp #4
 bne @status
 lda #3
 sta pose
@status:
 lda shield
 beq @returned
 lda ticks
 and #1
 beq @normal
 lda pose
 clc
 adc #8
 jmp @player
@returned:
 lda grace
 beq @normal
 lda ticks
 and #2
 beq @normal
 lda pose
 clc
 adc #4
 jmp @player
@normal:
 lda pose
@player:
 jsr pilot_shape
 lda #FX_BANK
 sta $9000
 jsr field_draw_blasts
 ldx #8
@shots:
 lda shots,x
 beq @next_shot
 stx look
 lda shot_x,x
 sta obj_x
 lda shot_y,x
 sta obj_y
 lda #1
 jsr smooth_anchor
 lda shot_kind,x
 cmp #4
 beq @missile
 cmp #3
 beq @restore_shot
 cmp #2
 beq @double
 lda #15
 jsr pilot_shape
 jmp @restore_shot
@missile:
 lda ticks
 lsr a
 and #1
 clc
 adc #CAPSULE_POSE+5
 jsr draw_shape
 jmp @restore_shot
@double:
 lda #CAPSULE_POSE+7
 jsr draw_shape
@restore_shot:
 ldx look
@next_shot:
 dex
 bpl @shots
 ldx options
 beq @boss
@option:
 dex
 stx look
 lda option_x,x
 sta obj_x
 lda option_y,x
 sta obj_y
 lda #10
 jsr smooth_anchor
 lda video_frame
 lsr a
 lsr a
 sec
 sbc look
 clc
 adc #3
 and #3
 ldy player
 beq @satellite
 ora #4
@satellite:
 tay
 lda option_pose,y
 jsr draw_shape
 ldx look
 bne @option
@boss:
 jsr seventh_hatch_draw
 jsr fifth_guns
 jsr third_draw_fleet
 jsr arms_draw
 jsr lava_draw
 jsr bolts_draw
 ldx #11
@actor:
 lda enemy,x
 beq @next
 stx look
 lda enemy_x,x
 sta obj_x
 lda enemy_y,x
 sta obj_y
 lda #12
 jsr smooth_anchor
 lda #ACTOR_BANK
 sta $9000
 jsr draw_field_actor
 ldx look
@next:
 dex
 bpl @actor
 lda #ACTOR_BANK
 sta $9000
 jsr draw_drops
 jsr combat_draw
 jsr flow_draw
 lda oam_full
 bne @done
 ldx oam_pos
 lda #$ff
@hide_slot:
 sta $0200,x
 inx
 inx
 inx
 inx
 bne @hide_slot
@done:
 rts

smooth_anchor:
 ldy blend_on
 beq @native
 ; The effects pass selects another $C000 bank before the first enemy.
 ; A and X carry the object range and slot into the interpolation routine.
 ldy #ACTOR_BANK
 sty $9000
 jmp mix_anchor
@native:
 rts

pilot_shape:
 ldx player
 beq @axis
 clc
 adc #POSES_PER_PLAYER
@axis:
 ldx axis
 beq draw_shape
 clc
 adc #POSES_PER_PLAYER*2
draw_shape:
 tax
 lda oam_full
 beq @available
 rts
@available:
 lda shape_lo,x
 sta shape_ptr
 lda shape_hi,x
 sta shape_ptr+1
draw_shape_ptr:
 ldy #0
 lda (shape_ptr),y
 sta piece_count
 iny
@piece:
 sty part_index
 lda (shape_ptr),y
 bmi @up
 clc
 adc obj_y
 bcs @skip
 bcc @y
@up:
 clc
 adc obj_y
 bcc @skip
@y:
 beq @skip
 cmp #240
 bcs @skip
 ldx ending_mode
 cpx #2
 bcs @visible
 cmp #209                  ; an 8x16 piece at y=208 ends just above row 28
 bcs @skip
@visible:
 sec
 sbc #1
 sta piece_y
 iny
 iny
 iny
 lda (shape_ptr),y
 bmi @left
 clc
 adc obj_x
 bcs @skip
 bcc @x
@left:
 clc
 adc obj_x
 bcc @skip
@x:
 sta piece_x
 ldx oam_pos
 lda piece_y
 sta $0200,x
 ldy part_index
 iny
 lda (shape_ptr),y
 sta $0201,x
 iny
 lda (shape_ptr),y
 sta $0202,x
 lda piece_x
 sta $0203,x
 txa
 clc
 adc #4
 sta oam_pos
 bne @skip
 inc oam_full
 rts
@skip:
 lda part_index
 clc
 adc #4
 tay
 dec piece_count
 bne @piece
@done:
 rts

save_progress:
 ldx saved_slot
 bmi @first
 lda state_sram+1,x
 clc
 adc #1
 tay
 txa
 eor #4
 tax
 jmp @write
@first:
 ldx #0
 ldy #0
@write:
 lda #0
 sta state_sram,x
 tya
 sta state_sram+1,x
 lda room
 sta state_sram+2,x
 eor state_sram+1,x
 eor #$b6
 sta state_sram+3,x
 jsr cin_store_slot
 lda #$4e
 sta state_sram,x
 stx saved_slot
 rts

cin_store_slot:
 ldy player
 lda p7_ret,y
 sta state_sram+$30,x
 eor state_sram+3,x
 eor #$a7
 sta state_sram+$31,x
 lda home_rank,y
 ora #$a0
 sta state_sram+$38,x
 lda home_fraction,y
 sta state_sram+$39,x
 eor state_sram+$38,x
 eor state_sram+3,x
 eor #$56
 sta state_sram+$3a,x
 lda cin_trophy
 sta state_sram+$20,x
 eor cin_trophy+1
 eor cin_award
 eor state_sram+3,x
 eor #$69
 sta state_sram+$23,x
 lda cin_trophy+1
 sta state_sram+$21,x
 lda cin_award
 sta state_sram+$22,x
 rts

combat_draw:
 lda #2
 sta $9000
 jsr banked_combat_draw
 lda #ACTOR_BANK
 sta $9000
 rts

moai_paint:
 lda mo_pending
 beq @done
 lda #$a0
 sta $2000
 ldx #0
@cell:
 lda mo_hi,x
 sta $2006
 lda mo_lo,x
 sta $2006
 lda mo_tile,x
 sta $2007
 inx
 cpx #4
 bcc @cell
 lda #0
 sta mo_pending
@done:
 rts

unlock_second:
 lda #$5d
 sta state_sram+9
 lda #$a2
 sta state_sram+8
 rts

 include "beam_art.inc"
 include "secrets.asm"
 include "ordnance.asm"
 include "arms.asm"
 include "fortress.asm"
 include "stage8_bridges.asm"
 include "planet_bridges.asm"
 include "ending_nmi.asm"
 include "music.asm"
 include "hud.asm"

 pad $c000,$ff
 include "ending.asm"
 include "briefing.asm"
 include "chapter_music.asm"
 include "campaign_audio.asm"
 include "sequel.asm"
 include "sequel_core.asm"
 include "chapter_menu.asm"
 include "briefing_tables.inc"
 pad $e000,$ff
 base $c000
 include "flight_actors.asm"
 include "stage4_actors.asm"
 include "moai_logic.asm"
 include "motion.asm"
 include "draw_drops.asm"
 include "hud_layout.asm"
 include "stone_field.asm"
 include "actor_tables.inc"
 pad $e000,$ff
 base $c000
 include "forge.asm"
 include "theater.asm"
 include "forge_tables.inc"
 include "scene.asm"
story_free_42:
 pad $e000,$ff
 base $c000
 include "combat.asm"
 include "first_wave.asm"
 include "capsules.asm"
 include "combat_tables.inc"
story_free_43:
 pad $e000,$ff
 base $c000
 include "field_fx.asm"
 include "arena.asm"
 include "field_tables.inc"
 pad $e000,$ff
 base $c000
 include "moai_waves.asm"
 include "live_arena.asm"
 include "moai_waves.inc"
 include "stage4.asm"
 include "stage4.inc"
story_free_45:
 pad $e000,$ff
 base $c000
 include "flow.asm"
 include "ship_motion.asm"
 include "flow_tables.inc"
 include "cinema.asm"
 include "cinema_tables.inc"
story_free_46:
 pad $e000,$ff
 include "live_blocks.inc"
 base $c000
 include "stage5.asm"
 include "stage5.inc"
story_free_53:
 pad $e000,$ff
 base $c000
 include "stage5_scene.asm"
 include "stage5_scene.inc"
story_free_54:
 pad $e000,$ff
 base $c000
 include "stage6.asm"
 include "stage6_sky.asm"
 include "stage6.inc"
 include "organic_field.asm"
 include "p5_cells.inc"
story_free_55:
 pad $e000,$ff
 base $c000
 include "stage7.asm"
 include "stage7.inc"
 include "planet_five.asm"
 include "p5_actors.inc"
story_free_56:
 pad $e000,$ff
 base $c000
 include "stage8.asm"
 include "stage8_scene.asm"
 include "finale.asm"
 include "stage8.inc"
story_free_57:
 pad $e000,$ff
 base $c000
 include "planet.asm"
 include "planet_objects.asm"
 include "planet_two.asm"
 include "planet.inc"
 pad $e000,$ff
 base $c000
 include "planet_scene.asm"
 include "planet_scene.inc"
 include "planet_two_scene.asm"
story_free_59:
 pad $e000,$ff
 base $c000
 include "planet_two_boss.asm"
 include "planet_two_animation.asm"
 include "p2_boss.inc"
 include "packed_fields.asm"
story_free_60:
 pad $e000,$ff
 base $c000
 include "planet_three.asm"
 include "p3_wave.inc"
 pad $e000,$ff
 base $c000
 include "ruins.asm"
 include "p3_scene.inc"
 pad $e000,$ff
 base $fb82
 include "effect_hooks.asm"
 include "stage4_bridges.asm"
 pad $fcce,$ff
 base $fd46
 include "music_writes.asm"
 include "scene_bridge.asm"
 include "factory_bridge.asm"
 pad $fea7,$ff
 base $febf
 include "scene_video.asm"
 include "stage_bridges.asm"
 pad $fffA,$ff
 base $c100
 include "planet_four.asm"
 include "p4_data.inc"
 pad $de00,$ff
 base $c800
; Life Force alternates eight-pixel strips. Long beams use both physical
; refresh phases and reverse OAM order every two refreshes. Pilot and actor
; sprites have already received their OAM entries before the beams.
banked_combat_draw:
 lda video_frame
 and #7
 sta draw_slot
 lda #9
 sta draw_count
@slot:
 ldx draw_slot
 lda shots,x
 beq @next_slot
 lda shot_kind,x
 cmp #3
 bne @next_slot
 lda beam_width,x
 beq @next_slot
 sec
 sbc #1
 and #$f8
 sta strip_max
 lda #0
 sta beam_first
 lda #8
 ldy strip_max
 cpy #16
 bcc @stride
 lda video_frame
 and #1
 asl a
 asl a
 asl a
 sta beam_first
 lda #16
@stride:
 sta strip_step
 lda video_frame
 and #2
 beq @forward
 lda strip_max
 and #8
 cmp beam_first
 beq @last
 lda strip_step
 cmp #16
 bne @last
 lda strip_max
 sec
 sbc #8
 bcs @start
@last:
 lda strip_max
 jmp @start
@forward:
 lda beam_first
@start:
 sta strip_at
@cell:
 jsr draw_beam_cell
 lda oam_full
 bne @end
 lda video_frame
 and #2
 beq @ascend
 lda strip_at
 sec
 sbc strip_step
 bcc @next_slot
 bcs @start
@ascend:
 lda strip_at
 clc
 adc strip_step
 cmp strip_max
 bcc @start
 beq @start
@next_slot:
 inc draw_slot
 lda draw_slot
 cmp #9
 bcc @remaining
 lda #0
 sta draw_slot
@remaining:
 dec draw_count
 beq @end
 jmp @slot
@end:
 rts

draw_beam_cell:
 ldx draw_slot
 lda oam_full
 bne @done
 lda beam_width,x
 sec
 sbc strip_at
 cmp #9
 bcc @width
 lda #8
@width:
 sec
 sbc #1
 ldy player
 beq @tile
 ora #8
@tile:
 tay
 lda beam_tiles,y
 ldy oam_pos
 sta $0201,y
 lda shot_y,x
 sec
 sbc #9
 sta $0200,y
 lda shot_x,x
 clc
 adc strip_at
 sta $0203,y
 ldx player
 lda beam_attrs,x
 sta $0202,y
 tya
 clc
 adc #4
 sta oam_pos
 bne @done
 inc oam_full
@done:
 rts

 include "factory_boss.asm"
 include "p4_boss.inc"
 pad $e000,$ff
 base $e428
 include "factory_fixed.asm"
 pad $e484,$ff
 base $e4a4
p4_room_test:
 jmp field_family_test
packed_pull:
 sta $9000
@copy:
 lda (seq_ptr),y
 sta (record_ptr),y
 dey
 bpl @copy
 lda #P2_BOSS_BANK
 sta $9000
 rts
 pad $e4c0,$ff
 base $c000
 include "crystal.asm"
 include "cr_tables.inc"
cr_program_end:
 pad $e000,$ff
 base $c000
 include "stronghold.asm"
 include "p7_tables.inc"
p7_program_end:
 pad $e000,$ff
 base $c000
 include "homeworld.asm"
 include "vn_tables.inc"
vn_program_end:
 pad $e000,$ff

