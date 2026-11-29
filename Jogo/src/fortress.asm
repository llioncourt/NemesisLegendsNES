; Stage seven. The two background cells, 16 velocities, muzzle positions and
; 600/90-tick timers are compiled from MSX p02:$872C..$87F2.
gun_damage=$574
gun_patch=$575
gun_ending=$576
gun_rng=$577
bg_tail_base=$713a
bg_page=$578

init_gun:
 lda #3
 sta boss
 lda #0
 sta gun_damage
 sta gun_ending
 lda #1
 sta gun_patch
 lda gun_duration
 sta boss_clock
 lda gun_duration+1
 sta beam_clock
 lda #$a7
 sta gun_rng
 rts

gun_hit:
 ldx slot
 lda gun_ending
 bne @no
 lda shot_x,x
 sec
 sbc gun_position
 clc
 adc #8
 cmp #16
 bcs @no
 lda shot_y,x
 sec
 sbc gun_position+1
 clc
 adc #8
 cmp #16
 bcs @no
 lda #S7_GUN_POWER
 ldy shot_kind,x
 cpy #3
 bne @power
 lda #S7_GUN_LASER
@power:
 clc
 adc gun_damage
 cmp gun_hp
 bcc @store
 lda gun_hp
@store:
 sta gun_damage
 sec
 rts
@no:
 clc
 rts

gun_step:
 lda gun_ending
 beq @fight
 dec gun_ending
 bne @done
 lda blast_age+12
 beq @dissolve
 inc gun_ending
 rts
@dissolve:
 jmp start_dissolve
@fight:
 lda gun_damage
 cmp gun_hp
 bcc @timer
 ldx #10
@award:
 txa
 pha
 jsr score_ten
 pla
 tax
 dex
 bne @award
 lda gun_position
 sta fx_x
 lda gun_position+1
 sta fx_y
 lda #2
 jsr blast_spawn
 lda #2                  ; destroyed tiles $5F,$60
 bne @close
@timer:
 lda boss_clock
 bne @tick
 dec beam_clock
@tick:
 dec boss_clock
 lda boss_clock
 ora beam_clock
 bne @volley
 lda #3                  ; retracted tiles $40,$41
@close:
 sta gun_patch
 lda gun_delay
 sta gun_ending
@done:
 rts
@volley:
 lda ticks
 and #1
 bne @done
 lda #SEVENTH_BANK
 sta $9000
 jmp s7_cannon_shot

paint_gun:
 lda gun_patch
 beq @done
 sec
 sbc #1
 asl a
 tax
 lda #0
 sta gun_patch
 lda #$a4
 sta $2000
 bit $2002
 lda gun_ppu
 sta $2006
 lda gun_ppu+1
 sta $2006
 lda gun_tiles,x
 sta $2007
 lda gun_tiles+1,x
 sta $2007
@done:
 rts

start_dissolve:
 lda #4
 sta boss
 lda #0
 sta boss_clock
 ldx room
 cpx #7
 beq @warp
 cpx #6
 bne @bolts
@warp:
 ; Start the outgoing warp on the first dissolve frame. The patterns erode
 ; while the warp stars enter, after the gun's last explosion has completed.
 lda #1
 sta advance
@bolts:
 jmp bolts_clear

dissolve_step:
 lda boss_clock
 lsr a
 lsr a
 cmp #8
 bcc @phase
 lda #1
 sta advance
 rts
@phase:
 ldx room
 cpx #7
 bne @first
 clc
 adc #8
@first:
 tax
 lda dissolve_chr,x
 sta bg_page
 sta bg_tail_base
 inc boss_clock
 rts
