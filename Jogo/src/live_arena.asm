; The leftmost or rightmost tile column is still on screen as the boss
; approaches. Each area's cartridge display lists leave that edge untouched.
live_index=$7110
live_prepared=$7111
live_copy_tail=$7112
live_variant=$7113
live_rom_bank=$7114
live_stage_draw:
 lda room
 cmp #3
 bne @previous
 jsr s4_draw_objects
 jmp live_maybe_prepare
@previous:
 lda room
 cmp #2
 bne live_maybe_prepare
 lda s2_storm
 beq live_maybe_prepare
 jsr s3_draw_fleet
live_maybe_prepare:
 lda flow_state
 ora boss
 bne @done
 ldx room
 lda live_stage_slot,x
 bmi @done
 tax
 lda distance_hi
 cmp live_prep_hi,x
 bne @done
 lda distance
 cmp live_prep_lo,x
 bne @done
 lda live_pending
 bne @done
 ldy live_prepared
 cpy #LIVE_BATCHES-1
 bcs @done
 lda #<arena_commands
 sta arena_list
 lda #>arena_commands
 sta arena_list+1
 jsr live_read_chunk
 lda #1
 sta live_pending
@done:
 rts

; X selects the arena, Y the list. Four adjacent five-byte tables give
; the address and byte length independently of its physical PRG bank.
live_read_chunk:
 lda live_dir_ptr_lo_lo,x
 sta arena_art
 lda live_dir_ptr_lo_hi,x
 sta arena_art+1
 lda live_bank_slot,x
 clc
 adc #FIRST_LIVE_BANK
 sta live_rom_bank
 lda (arena_art),y
 sta arena_src
 jsr live_next_table
 sta arena_src+1
 jsr live_next_table
 sta live_copy_tail
 jsr live_next_table
 tax
 jmp live_copy
live_next_table:
 tya
 clc
 adc #LIVE_BATCHES
 tay
 lda (arena_art),y
 rts

live_show:
 ldx room
 lda live_stage_slot,x
 sta live_variant
 ldx #31
@ink:
 lda scene_palette,x
 sta upload_palette,x
 dex
 bpl @ink
 lda live_prepared
 sta live_index
@batch:
 lda #<forge_nt_copy
 sta arena_list
 lda #>forge_nt_copy
 sta arena_list+1
 ldx live_variant
 ldy live_index
 jsr live_read_chunk
 lda #<forge_nt_copy
 ldy #>forge_nt_copy
 ldx live_index
 cpx #LIVE_BATCHES-1
 bne @request
 lda #<live_commit
 ldy #>live_commit
@request:
 sta live_ptr
 sty live_ptr+1
 lda #$80
 sta live_pending
@wait:
 lda live_pending
 bne @wait
 jsr live_music
 inc live_index
 lda live_index
 cmp #LIVE_BATCHES
 bcc @batch
live_finished:
 lda video_frame
 sta last_video
 lda #1
 sta ready
 sta room_loaded
 rts

live_vblank:
 lda #$a0
 sta $2000
 jsr live_execute
 lda #0
 sta live_pending
 rts
live_execute:
 jmp (live_ptr)

live_commit:
 jsr forge_nt_copy
 jsr write_scene_palette
 lda boss
 cmp #5
 beq @sequel
 lda bg_page
 sta visible_chr
 clc
 adc #1
 sta visible_chr+1
 adc #1
 sta visible_chr+2
 lda #COMMON_HUD
 sta visible_chr+3
 jmp @pages
@sequel:
 lda core_frame
 asl a
 asl a
 tax
 lda core_chr_pages,x
 sta visible_chr
 lda core_chr_pages+1,x
 sta visible_chr+1
 lda core_chr_pages+2,x
 sta visible_chr+2
 lda core_chr_pages+3,x
 sta visible_chr+3
@pages:
 lda visible_chr
 sta $a000
 lda visible_chr+1
 sta $a010
 lda visible_chr+2
 sta $b000
 lda visible_chr+3
 sta $b010
live_burst_page:
 lda #BOSS_FX_PAGE
 sta $d010
 lda boss
 cmp #5
 beq live_open_oam
live_first_hull:
 jsr arena_commands
 lda #0
 sta arena_dirty
live_open_oam:
 lda #0
 sta $2003
 lda object_page
 sta $4014
 lda #0
 sta visible_scroll
 sta visible_y
 sta visible_nt
 sta $f000
 sta hud_split_armed
 rts
