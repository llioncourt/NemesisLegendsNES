; Nemesis p03:$A567, p00:$5E65/$5FA5. Squads own four independent
; live/kill counters. An escaping member retires only its live count.
squad_live=$6e00
squad_kills=$6e04
squad_number=$6e08
spawn_squad=$6e0c
carrier_cursor=$6e0d
enemy_squad=$6e10
enemy_drop=$6e20
drop_kind=$6e30
drop_x=$6e40
drop_y=$6e50
drop_delay=$6e60
drop_index=$6e80
drop_oam=$6e81

clear_carriers:
 lda #0
 ldx #11
@clear:
 sta enemy_squad,x
 sta enemy_drop,x
 sta squad_live,x         ; the three contiguous 4-byte squad arrays
 dex
 bpl @clear
 sta spawn_squad
 sta carrier_cursor
 rts

begin_squad:
 ldy #3
@find:
 lda squad_live,y
 beq @reserve
 dey
 bpl @find
 clc
 rts
@reserve:
 inc group_id
 bne @tag
 inc group_id
@tag:
 lda group_id
 sta squad_number,y
 lda #6
 sta squad_live,y
 sta squad_kills,y
 iny
 sty spawn_squad
 sec
 rts

release_fighter:
 ldy enemy_squad,x
 beq @remove
 dey
 lda squad_live,y
 sec
 sbc #1
 sta squad_live,y
@remove:
 lda #0
 sta enemy_squad,x
 sta enemy_drop,x
 sta enemy,x
 rts

award_enemy:
 jsr blast_actor
 lda enemy_squad,x
 beq @individual
 tay
 dey
 lda squad_kills,y
 sec
 sbc #1
 sta squad_kills,y
 bne release_fighter
 lda squad_number,y
 and #7
 beq @blue
 lda #1
 bne @create
@blue:
 lda #2
 bne @create
@individual:
 lda enemy_drop,x
 beq release_fighter
@create:
 pha
 lda capsule
 bne @allocate
 ldy #11
 lda #0
@empty:
 sta drop_kind,y
 dey
 bpl @empty
@allocate:
 ldy #11
@find:
 lda drop_kind,y
 beq @install
 dey
 bpl @find
 pla
 jmp release_fighter
@install:
 pla
 sta drop_kind,y
 lda enemy_x,x
 sta drop_x,y
 lda enemy_y,x
 sta drop_y,y
 lda #16
 sta drop_delay,y
 inc capsule
 jmp release_fighter

step_drops:
 lda capsule
 bne @slots
 rts
@slots:
 ldx #11
@next:
 lda drop_kind,x
 bne @present
 jmp @skip
@present:
 ; Types $12/$13 dispatch to p02:$9251: both stay attached to the
 ; background and move only when the camera scrolls, including the explosion.
 lda boss
 bne @wait
 lda drop_x,x
 beq @discard
 dec drop_x,x
@wait:
 lda drop_delay,x
 beq @touch
 dec drop_delay,x
 bne @later
 lda drop_x,x
 and #$f8
 sta drop_x,x
 lda drop_y,x
 and #$f8
 ldy room
 cpy #SECOND_ROOM
 bcs @grid
 ora #4
@grid:
 sta drop_y,x
 jmp @touch
@discard:
 jmp @retire
@later:
 jmp @skip
@touch:
 lda death
 beq @within_163
 jmp @skip
@within_163:
 lda shipx
 sec
 sbc drop_x,x
 clc
 adc #8
 cmp #17
 bcc @within_170
 jmp @skip
@within_170:
 lda shipy
 sec
 sbc drop_y,x
 clc
 adc #8
 cmp #17
 bcc @within_177
 jmp @skip
@within_177:
 lda drop_kind,x
 cmp #3
 bcc @ordinary
 sta p2_effect
 lda #15
 sta p2_seconds
 lda #60
 sta p2_ticks_left
 inc fx_request+SND_0D
 stx drop_index
 ldy #30
@bonus:
 jsr score_ten
 dey
 bne @bonus
 ldx drop_index
 jmp @retire
@ordinary:
 cmp #2
 beq @bomb
 inc fx_request+SND_0D
 stx drop_index
 ldy #5                   ; p01:$7580, five ordinary score units
@points:
 jsr score_ten
 dey
 bne @points
 ldx drop_index
 inc power_meter
 lda power_meter
 cmp #7
 bcc @retire
 lda #1
 sta power_meter
 bne @retire
@bomb:
 inc fx_request+SND_0B
 txa
 pha
 ldx #11
@wipe:
 lda enemy,x
 beq @advance
 ; The MSX blue capsule visits native types $01..$0F ($75A5).
 ; Fifth-field oscillators, organic shots and both late formations survive.
 ldy room
 cpy #P6_ROOM+3
 bne @ordinary_enemy
 ; These five stronghold slots represent the MSX character-object pool,
 ; its armoured wall and concealed capsules. A screen bomb leaves them live.
 cmp #49
 bcc @ordinary_enemy
 cmp #54
 bcc @advance
@ordinary_enemy:
 cmp #22                   ; terminal character objects are native $11 and survive a blue capsule
 beq @advance
 cmp #12
 bcc @award
 cmp #17
 bcc @advance
@award:
 stx actor_i
 jsr award_enemy
 jsr score_ten
 ldx actor_i
@advance:
 dex
 bpl @wipe
 pla
 tax
@retire:
 lda drop_kind,x
 cmp #3
 bcc @clear
 lda #0
 sta p2_item_live
@clear:
 lda #0
 sta drop_kind,x
 dec capsule
@skip:
 dex
 bmi @done
 jmp @next
@done:
 rts
