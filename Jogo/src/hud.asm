; Flight keeps its field and HUD patterns resident. The IRQ only fixes the
; horizontal position of the bottom rows. The PPU advances vertically itself.
hud_irq:
 pha
 txa
 pha
 tsx
 lda $0103,x                ; stacked P: BRK shares the IRQ vector
 and #$10
 bne @done
 lda $4015                  ; a frame IRQ is acknowledged by this read
 bmi @dmc
 and #$40
 bne @done
 lda #0
 sta $f000
 lda hud_split_armed
 beq @done
 lda #0
 sta hud_split_armed
 lda #$a0
 sta $2000
 lda #0
 sta $2005
 sta $2005
 lda visible_chr+3
 cmp #P5_FIELD_PAGE
 beq @restore_common
 cmp #CR_FIELD_PAGE
 bne @done
@restore_common:
 lda #COMMON_HUD
 sta $b010
 jmp @done
@dmc:
 lda #0
 sta $4010                  ; flight audio uses pulse, triangle, noise and FM
@done:
 pla
 tax
 pla
 rti

arm_hud:
 ; Arm from the same NMI instruction on every field, before the variable work.
 lda #0
 sta $f000
 lda #27                  ; 229 prescaled lines from VBlank into row 26
 sta $e010
 lda #2
 sta $f000
 sta hud_split_armed
 lda ready
 beq @latched
 lda ppu_scroll
 sta visible_scroll
 lda play_scroll_y
 sta visible_y
 lda ppu_nt
 sta visible_nt
 lda boss
 cmp #5
 bne @terrain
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
 jmp @latched
@terrain:
 lda bg_page
 sta visible_chr
 lda bg_tail_base
 ldx boss
 cpx #1
 bne @background_base
 lda #BIG_BASE
@background_base:
 clc
 adc #1
 sta visible_chr+1
 adc #1
 sta visible_chr+2
 lda #COMMON_HUD
 sta visible_chr+3
 lda p4_family
 beq @latched
 jsr p4_video
@latched:
 lda visible_chr
 sta $a000
 lda visible_chr+1
 sta $a010
 lda visible_chr+2
 sta $b000
 lda visible_chr+3
 jsr pause_bg_page
 sta $b010
 lda visible_scroll
 ora visible_nt
 bne @done
 ldx visible_chr+3
 cpx #P5_FIELD_PAGE
 beq @done
 cpx #CR_FIELD_PAGE
 beq @done
 ; No split is needed on the opening frame or in a fixed-camera arena.
 lda #0
 sta $f000
 sta hud_split_armed
@done:
 rts

prepare_meter:
 ; build_meter decides: a dirty panel or a new blink phase of the selection.
 lda #ACTOR_BANK
 sta $9000
 jmp build_meter

preload_meter:
 ; draw_all has composed both rows. Upload them before enabling rendering
 ; or NMI, including on respawn, stage select and arena entry.
 bit $2002
 lda #$20
 sta $2000
 jsr meter_strip
 jsr meter_digits
 lda #0
 sta hud_pending
 rts

paint_meter:
 lda hud_pending
 beq @done
 cmp #2
 beq @stats
 lda #2
 sta hud_pending
 lda #$a0
 sta $2000
 jmp meter_strip
@stats:
 lda #0
 sta hud_pending
 lda #$a0
 sta $2000
 jmp meter_digits
@done:
 rts

meter_strip:
 lda #$23
 sta $2006
 lda #$82
 sta $2006
 ldx #0
@strip:
 lda hud_row,x
 sta $2007
 inx
 cpx #28
 bne @strip
 rts
meter_digits:
 lda #$23
 sta $2006
 lda #$a2
 sta $2006
 ldx #0
@digits:
 lda hud_stats,x
 sta $2007
 inx
 cpx #28
 bne @digits
 rts

score_ten:
 ; The NES 2A03 has no decimal mode. Carry base-100 by packed BCD byte.
 ldx #0
 lda score_bcd
 clc
 adc #$10
 cmp #$a0
 bcc @write
 lda #0
 sta score_bcd
@carry:
 inx
 lda score_bcd,x
 clc
 adc #1
 sta hud_tmp
 and #15
 cmp #10
 bcc @packed
 lda hud_tmp
 clc
 adc #6
 sta hud_tmp
@packed:
 lda hud_tmp
 cmp #$a0
 bcc @write
 lda #0
 sta score_bcd,x
 cpx #2
 bcc @carry
@write:
 sta score_bcd,x
 inc hud_dirty
 rts
