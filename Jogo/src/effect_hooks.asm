; Cross-bank calls. Cartridge RAM is enabled throughout native flight.
fx_request=$7000             ; one pending flag per sound
fx_owner=$7080               ; zero or sound index + 1 per APU lane
fx_left=$7084
fx_sound_l=$7088
fx_sound_h=$708c
music_shadow=$7020
blast_age=$7030              ; remaining display frames, zero means free
blast_kind=$7040
blast_x=$7050
blast_y=$7060
blast_next=$7070
fx_x=$7071
fx_y=$7072
fx_save_x=$7073
fx_save_y=$7074
big_destroyed=$7075
big_tail=$7076
big_hull_gone=$7077
big_final_frame=$7091
big_draw_age=$7092
big_display_age=$7093
live_pending=$ed
live_ptr=$ee
arena_dirty=$e1              ; internal flags guard the cartridge-RAM display list
arena_request=$e2
fx_lane=$7079
fx_command=$707a
fx_table_index=$707b
fx_cursor=$707c
fx_read_cursor=$707d
fx_reg=$707e
fx_format_pos=$707f
fx_pose_base=$7090
fx_stream=$d3
fx_format=$d5

; A = script 0/1/2, fx_x/fx_y = screen center. A kill can arrive from any
; bank. Slot 12 is reserved for the boss even on a screen-clearing pickup.
blast_spawn:
 stx fx_save_x
 sty fx_save_y
 tay
 cpy #2
 bne @enemy
 ldx #12
 inc fx_request+SND_AC
 jmp @install
@enemy:
 ldx blast_next
 inc blast_next
 lda blast_next
 cmp #12
 bcc @install
 lda #0
 sta blast_next
@install:
 tya
 sta blast_kind,x
 lda blast_duration,y
 sta blast_age,x
 lda fx_x
 sta blast_x,x
 lda fx_y
 sta blast_y,x
 ldy fx_save_y
 ldx fx_save_x
 rts
blast_duration:
 db BLAST_LENGTH_0,BLAST_LENGTH_1,BLAST_LENGTH_2,BLAST_LENGTH_3

blast_actor:
 lda enemy_x,x
 sta fx_x
 lda enemy_y,x
 sta fx_y
 lda enemy,x
 cmp #5
 bcs @mounted
 inc fx_request+SND_06
 lda #0
 jmp blast_spawn
@mounted:
 inc fx_request+SND_08
 lda #1
 jmp blast_spawn

blast_impact:
 stx fx_save_x
 ldx slot
 lda shot_x,x
 sta fx_x
 lda shot_y,x
 sta fx_y
 ldx fx_save_x
 lda #1
 jmp blast_spawn

blast_core:
 lda boss_x
 clc
 adc #48
 bcc @onscreen
 lda #255
@onscreen:
 sta fx_x
 lda boss_y
 clc
 adc #32
 sta fx_y
 lda #2
 jmp blast_spawn

arena_moved:
 lda #1
 sta arena_request
 rts
arena_still:
 lda #0
 sta ppu_scroll
 sta ppu_nt
 sta play_scroll_y
 rts
fx_room_reset:
 lda #0
 sta big_final_frame
 sta big_draw_age
 sta big_display_age
 sta live_prepared
 sta live_pending
 ldx #15
 lda #0
@channels:
 sta fx_owner,x
 dex
 bpl @channels
 ldx #$7f
 lda #0
@clear:
 sta fx_request,x
 dex
 bpl @clear
 lda #$30
 sta music_shadow
 sta music_shadow+4
 sta music_shadow+12
 sta $4000
 sta $4004
 sta $400c
 lda #$80
 sta music_shadow+8
 sta $4008
 lda #$7f
 sta music_shadow+1
 sta music_shadow+5
 lda #0
 ldx room
 cpx #SECOND_ROOM
 bcc @field
 lda #BLAST_POSES
@field:
 sta fx_pose_base
 rts
