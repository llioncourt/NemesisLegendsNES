; MSX difficulty E111 for fields 1-4 and the values their producers take from
; it (n1_formations.rank_rules lists the native instructions). It lives in
; the stage 6 bank, which first_rank maps for it.
;
; p00:$41A3 sets E111 = stage - 1 at a game start or after a life is lost,
; p01:$6FD0 adds one per stage cleared, the bonus warps of p01:$6FB9 add
; nothing, and p01:$70CA adds one per missile, Option and shield, up to 15.
; s5_bonus_rank holds the gear of a cold start plus every power-up taken
; since (flight.asm @raise_rank) and n1_base the stage less the bonus
; detours (s2_reset), so this is the native value on every update.
n1_detour=$7d50               ; bonus fields visited since the cold start
n1_base=$7d51                 ; field number less n1_detour
n1_reload=$7d52               ; period latched when a rush or the five guns start
s2_rain_gap=$7d53             ; p03:$AB94 latched when the rock shower starts
n1_walk_gap=$7d54
n1_jump_gap=$7d55
n1_mix_gap=$7d56
n1_rush_gap=$7d57
n1_rush_shot=$7d58
n1_rush_range=$7d59
n1_rush_time=$7d5a            ; two bytes
n1_s4_gap=$7d5c
n1_node_gap=$7d5d
n1_moai_gap=$7d5e
n1_mul=$7d5f
n1_lo=$7dd9
n1_hi=$7dda
n1_fire=$7ddb                 ; twelve planted-walker shot clocks (p03:$AAFC)

n1_rank:
 lda shield
 cmp #1
 lda options
 adc missile_level
 cmp s5_bonus_rank
 bcs @gear
 lda s5_bonus_rank
@gear:
 clc
 adc n1_base
 cmp #N1_RANK_CAP+1
 bcc @rank
 lda #N1_RANK_CAP
@rank:
 sta s5_rank
 tay
 lda n1_shoot,y                ; p01:$6B84 first-shot clock
 sta s5_shoot_gap
 lda n1_bursts,y               ; p03:$A490 members of a type 4 row
 sta s5_burst_size
 lda n1_time_lo,y              ; p02:$83DA rush length
 sta n1_rush_time
 lda n1_time_hi,y
 sta n1_rush_time+1
 tya
 asl a
 sta n1_lo                     ; twice E111
 sec
 lda #N1_CURVE                 ; p03:$A49C
 sbc n1_lo
 sta s5_curve_gap
 lda #N1_MOAI                  ; p01:$60BA
 sbc n1_lo
 sta n1_moai_gap
 lda #N1_RUSH_GAP              ; p02:$83E8
 sbc n1_lo
 sta n1_rush_gap
 lda #N1_RUSH_SHOT             ; p02:$868C
 sbc n1_lo
 sta n1_rush_shot
 lda #N1_S4_GAP                ; p02:$8CF9
 sbc n1_lo
 sta n1_s4_gap
 asl n1_lo                     ; four times E111
 sec
 lda #N1_WALK                  ; p03:$A618
 sbc n1_lo
 sta n1_walk_gap
 lda #N1_JUMP                  ; p03:$A653
 sbc n1_lo
 sta n1_jump_gap
 lda #N1_MIX                   ; p03:$A684
 sbc n1_lo
 sta n1_mix_gap
 lda #N1_RANGE                 ; p02:$858A
 sbc n1_lo
 sta n1_rush_range
 lda #N1_NODE                  ; p02:$8E80
 sbc n1_lo
 sta n1_node_gap
 rts
