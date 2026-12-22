# Formações do primeiro Nemesis: MSX x cartucho VRC7

Agente `n1-formacoes`, 22/12/2026. Branch `vrc7/n1-formacoes`, a partir da `vrc7-n8` no CP0031.

## Método

Todas as tabelas do MSX saem do cartucho original (`msx-gradius-3210f8a0f2309dd4`) pelas instruções que as leem no desmonte completo (`vendor/msx-gradius/src`). O módulo `Jogo/src/n1_formations.py` confere os bytes de cada instrução antes de confiar na tabela, como fazem os outros módulos de fase do build. `tools/n1_formacoes.py` imprime as tabelas da seção final deste documento.

Os produtores de inimigos do MSX, todos chamados no quadro de jogo (`p00:$4532`):

| Produtor | Rotina | Fases |
|---|---|---|
| Tandas de seis | `p03:$A50E` (`corre_la_tanda`) | 1 a 8 |
| Seis produtores por setor de 32 colunas | `p03:$A359` (`bits_del_tramo`) | 1 a 8 |
| Paredes de pedras | `p03:$ABF3` | 2 e 8 |
| Chuva de pedras | `p03:$AB86` | 2 |
| Canhões (objeto tipo 1) | `p02:$90D1` | 1 a 5, 7 a 12 |
| Objetos de fundo: escotilhas e moais | `p01:$62D9` | 1 a 4, 7, 8 (a 5 tem as torretas do banco 3) |
| Roteiro do tipo $0D | `p03:$AF2C` | 7 |
| Roteiro do tipo $1B | `p03:$B8A1` | 5 |
| Prêmios das fases bônus | `p00:$5D81` | 9 a 12 |
| Os cinco lançadores | `p02:$8E77` | 1 e 4 |
| Erupção (objetos tipo $0F) | `p01:$70D6` | 1 e 4 |
| Máquina do fim de fase: chefes e encontros | `p01:$6CEF` | todas |

As tandas, os setores, as paredes e os roteiros só correm depois de um atraso de 64 quadros no começo de cada fase (`p00:$420E`, `0xE129`), e param durante a erupção, com a tela parada e da fase 9 em diante.

Coordenadas: no cartucho VRC7 a nave fica entre Y 43 e 205, e no MSX entre 3 e 165 (`p02:$9AD1`). Os objetos do MSX usam o canto superior esquerdo do sprite e os metassprites do NES usam o centro, então um objeto do MSX em (X, Y) fica no NES em (X+8, Y+40). É a conversão que as fases 7 e 8 do Codex já usam.

## Tabela MSX x cartucho, fase por fase (antes: CP0031)

Situação: **ok** (igual ao MSX), **parcial** (existe, com diferença de posição, quantidade, tempo ou comportamento), **falta** (não existe no cartucho).

### Fase 1 (sala 0)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | 6 do tipo 2, distâncias múltiplas de 8 até $78, alternando Y $98 e $08 (no NES 192 e 48), esperam menos de 7 objetos vivos, atraso inicial de 64 quadros | `legacy_wave`: 6 do tipo 2 nas mesmas distâncias, mas em Y 176 e 32 (16 pixels acima), X 8 pixels à esquerda, sem a espera por vaga e sem o atraso inicial; a curva `turning_step` alinha a nave 16 pixels fora | parcial |
| Setor bit 0, par do tipo 3 | setores $80, $100, $140 | não existe | falta |
| Setor bit 1, fila do tipo 4 | setores $60, $C0, $E0, $100, $120, $160 | não existe | falta |
| Setor bit 2, 8 do tipo 5 pela esquerda | setores $A0, $C0, $140, $160; teto e chão em rodízio (tabela `p03:$A640`), um a cada $70-4d quadros | `spawn_ground 5`: um andarilho pela direita, no chão, a cada 8 colunas | parcial |
| Setor bit 3, 4 do tipo 6 por baixo | setores $E0, $120, $160; três pela direita e o último pela esquerda, um a cada $60-4d quadros | `spawn_ground 6`: um saltador pela direita a cada 8 colunas | parcial |
| Canhões | 18 (teto e chão, três marcados) | não existe | falta |
| Escotilhas | 6 (4 no chão, 2 no teto) | não existe | falta |
| Cinco lançadores | na distância $165 | não existe | falta |
| Erupção | quando a rolagem para, 450 pedras | `lava_column` | ok |
| Alvo do desvio | $FC, Y $88 | portão da sala 0 | ok |
| Big Core | depois da erupção | `start_big_core` | ok |

### Fase 2 (sala 1)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | como na fase 1 | `legacy_wave`, com as mesmas diferenças da fase 1 | parcial |
| Setor bit 0, par do tipo 3 | setores $20 a $7F | `s2_curves` (Y +40), X 8 pixels à esquerda, sem a espera que o MSX faz depois de cada membro de tanda | parcial |
| Setor bit 1, fila do tipo 4 | setores $A0, $C0, $120 | `s2_trackers`, mesmas diferenças | parcial |
| Paredes | 6 de 5 pedras | `s2_tick`, auditoria da fase 2 | ok |
| Chuva de pedras | 900 quadros, uma a cada $14-d | `s2_rain` | ok |
| Canhões | 44 (15 marcados) | não existe | falta |
| Escotilhas | 4 (2 no chão, 2 no teto) | não existe | falta |
| Alvo do desvio e Big Core | $190 | portão e Big Core da sala 1 | ok |

### Fase 3 (sala 2)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | tipos 2 e $0A alternados | `field_open_groups`; o tipo 2 usa a curva antiga, com X 8 pixels à esquerda | parcial |
| Setor bit 4, bandada do tipo 9 | setores $20 a $7F | `s3_sector` | ok |
| Canhões | 14, todos marcados | não existe | falta |
| Moais | 44 | `moai_waves`, auditoria da fase 3 | ok |
| Naves de quatro pistas e Big Core | quando a rolagem para | `s3_rush` | ok |

### Fase 4 (sala 3)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | tipos 2 e $0A | `field_open_groups`; tipo 2 com a curva antiga | parcial |
| Setores, bits 0 a 3 e 5 | 13 setores | `s4_sector_tick`, auditoria da fase 4; o par, a fila e os andarilhos entram 8 pixels à esquerda (`s2_alloc` só soma 8 na sala 7) | parcial |
| Canhões | 11 | não existe | falta |
| Escotilhas | 4 | não existe | falta |
| Erupção, cinco lançadores, formação, Big Core | $128, $171, fim da rolagem | `lava_column`, `s4_start_nodes`, `s4_rush` | ok |

### Fase 5 (sala 4)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | tipos 2 e $0A | `field_open_groups`; tipo 2 com a curva antiga | parcial |
| Setores, bits 0 e 1 | setores $20 a $7F | `s4_sector_tick` com a tabela da fase 5, X 8 pixels à esquerda | parcial |
| Torretas (canhões e objetos do banco 3) | 14 canhões e 33 instalações | `s5_turrets`, auditoria da fase 5 | ok |
| Roteiro do tipo $1B | 18 | obstáculos de `s5_tick` | ok |
| Bandada longa, bandada dos grandes, Big Core | fim da rolagem | `s5_tick` | ok |

### Fase 6 (sala 5)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | tipos $0C e $0A | `s6_groups` | ok |
| Setor bit 0 | setores $20 a $7F | `sixth_curves` | ok |
| Canhões e escotilhas | nenhum | nenhum | ok |
| Núcleos com tentáculos | a partir de $A0 | auditoria da fase 6 | ok |

### Fase 7 (sala 6)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | tipo 2 | `field_open_groups` com `s7_open_y` e `s7_turner` | ok |
| Setores, bits 0 e 1 | setores $00 a $5F | `s4_sector_tick`, X 8 pixels à esquerda | parcial |
| Roteiro do tipo $0D, canhões, escotilhas | 42, 15, 2 | `s7_script` | ok |
| Alvo do desvio e canhão da fortaleza | $177 | auditoria da fase 7 | ok |

### Fase 8 (sala 7)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Tandas | tipo 2 até $40, atraso de 64 quadros | `field_open_groups`, `S8_STARTUP` | ok |
| Setores, bits 0 a 2 | 11 setores | `s4_sector_tick` | ok |
| Paredes | 17 de 3 pedras | `s8_rocks` | ok |
| Canhões e escotilhas | 31 e 2 | `s8_installations` | ok |
| Fortaleza final | $16E | auditoria da fase 8 | ok |

### Fases bônus 9 a 12 (salas 8 a 11)

| Produtor | MSX | Cartucho CP0031 | Situação |
|---|---|---|---|
| Canhões | 25, 23, 10 e 7 | não existe | falta |
| Prêmios (tipos $16 a $19) | 46, 40, 49 e 149 | não existe | falta |

### Diferença geral

O MSX calcula a dificuldade `d` no começo de cada fase (fase menos um, mais quatro por volta) e a sobe a cada míssil, Option e escudo. O cartucho VRC7 fixa 5 nas fases 1 a 4 e usa a regra do MSX nas fases 5 a 8. Não mexi nisso.

## O que falta e o que cada item pede

O PRG está cheio e o CHR também. Nas salas 0, 1, 3 e 8 a 11 não sobra nenhum par de tiles livre nas janelas de padrões mapeadas (fundo nas páginas da sala e sprites nas páginas comuns 32 a 35), medido na ROM do CP0031; a sala 2 tem 2 pares livres no fundo. Por isso os itens que pedem desenho novo nessas salas dependem de CHR. `tools/n1_chr_necessidade.py` desenha cada objeto a partir dos cartuchos originais, como as fases que já têm o mesmo objeto o desenham (canhão: torreta do *Gradius II* das fases 5, 7 e 8; escotilha, lançador e prêmio: caracteres do MSX da própria fase, como as fases 4 e 7), corta em pares de tiles 8x16 e tira os repetidos, contando os quatro espelhamentos do OAM:

| Sala (fase) | Item | Objetos no MSX | Pares 8x16 novos |
|---|---|---|---|
| 0 (1) | par do tipo 3 e fila do tipo 4 | 9 setores | 14 |
| 0 (1) | canhões | 18 | 5 |
| 0 (1) | escotilhas e filhotes | 6 | 11 |
| 0 (1) | cinco lançadores e seus mísseis | 5 | 14 |
| 1 (2) | canhões | 44 | 5 |
| 1 (2) | escotilhas e filhotes | 4 | 11 |
| 2 (3) | canhões | 14 | 5 |
| 3 (4) | canhões | 11 | 5 |
| 3 (4) | escotilhas e filhotes | 4 | 11 |
| 8 a 11 (9 a 12) | canhões | 25, 23, 10, 7 | 5 |
| 8 a 11 (9 a 12) | prêmios (caracteres $37 e $38, sprites $E0 a $FC) | 46, 40, 49, 149 | 13 |

Por sala: 44 pares (1 408 bytes) na sala 0, 16 nas salas 1 e 3, 5 na sala 2 e 18 em cada sala bônus. Os 5 pares do canhão são iguais em todas as salas, então um lugar numa página comum de sprites serve todas. O resto é por fase e cabe numa página de 1 KiB trocável por sala na janela de sprites, como as fases 5, 7 e 8 já fazem. A conta foi passada ao agente de espaço.

O código desses itens já tem modelo no cartucho: o par e a fila entram pelo motor comum de setores (`s4_sector_tick`), os canhões e as escotilhas pela lógica das fases 7 e 8 (`s7_script`, `s8_installations`), os lançadores por `s4_start_nodes` com uma tabela da sala 0. Os prêmios pedem um produtor por roteiro (`p00:$5D81`), o toque que revela o prêmio escondido (tipo $19), a cadeia de cápsulas que paga 1, 2, 5, 10, 20, 50 e 100 (tabela `p01:$7563`) e o prêmio que sobe flutuando (tipo $1A).

## Tabelas completas do MSX

Geradas por `python tools/n1_formacoes.py`.

Dificuldade usada nas contas abaixo: d (o MSX usa fase-1 + 4*volta, mais um por missil, option e escudo; o cartucho VRC7 fixa 5 nas fases 1 a 4). Atraso no começo de cada fase: 64 quadros.

Tandas (p03:$A50E): 6 do mesmo tipo, uma a cada 8 colunas antes da distância $80 ($40 na fase 8), entrando em X $F0; só começam com menos de 7 objetos vivos. Espera entre membros: tipo 2 4 quadros, tipo $C 16, outros 4 e 1 alternados. Alturas: $08 ou $98 (tipo $A: $40, $80; tipo $C: $06, $98).

| Bit | Produtor (p03) | Quantos | Onde entra | Espera |
|---|---|---|---|---|
| 0 | par do tipo 3 | 2 | X $F0, Y $30 e $60 | $70-2d, só com menos de 11 vivos |
| 1 | fila do tipo 4 | rampa[d] = [3, 3, 3, 4, 4, 5, 5, 6, 6, 6, 7, 7, 7, 8, 8, 8] | X $F0, Y $20, $80, $40, $70 em rodízio | 8 entre membros, $70-2d entre filas |
| 2 | tipo 5 pela esquerda | 8 | X $00, Y $08, $90, $08, $08, $90, $08, $90, $90 | $70-4d |
| 3 | tipo 6 por baixo | 4 | Y $8F, três por X $F0 e o último por X $00 | $60-4d |
| 4 | bandada do tipo 9 | 8 | X $F0, quatro por Y $88 e quatro por $18 | 7 entre membros, 60 entre bandadas |
| 5 | 4 do tipo 5 e 4 do tipo 6 | 8 | tipo 5 pela esquerda, Y $90 ou $08 do lado oposto à nave; tipo 6 Y $90 alternando os lados | $50-4d |

Marca dos produtores 2, 3 e 5 (p03:$A5C7, em rodízio): [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 1].


### Fase 1

- Tandas: tipos $02 e $02 alternados (byte $22).
- Setores: $60-$7F: $02 (reguero); $80-$9F: $01 (pareja); $A0-$BF: $04 (esquerda); $C0-$DF: $06 (reguero, esquerda); $E0-$FF: $0A (reguero, 4 de baixo); $100-$11F: $03 (pareja, reguero); $120-$13F: $0A (reguero, 4 de baixo); $140-$15F: $05 (pareja, esquerda); $160-$17F: $0E (reguero, esquerda, 4 de baixo).
- Canhões (tipo 1): 18, desenhos-base $09, $0F, $00, $1B: $8E Y$08; $90 Y$08; $92 Y$08; $AE Y$90; $B0 Y$90; $C0 Y$08; $C2 Y$08; $D2 Y$90; $D4 Y$90; $104 Y$90 marca 1; $106 Y$90 marca 1; $10A Y$08; $10C Y$08; $122 Y$90; $124 Y$90; $13A Y$08; $13C Y$08; $158 Y$90 marca 1.
- Objetos de fundo (escotilhas): 6: $B4 Y$80 tipo 1; $D8 Y$80 tipo 1; $110 Y$08 tipo 2; $128 Y$80 tipo 1; $140 Y$08 tipo 2; $15C Y$80 tipo 1.
- Encontros do fim da fase (p01:$6CEF): na distância $165 os cinco lançadores; quando a rolagem para, a erupção de 450 pedras; depois a rolagem vai até $1C0 e entra o Big Core.

### Fase 2

- Tandas: tipos $02 e $02 alternados (byte $22).
- Setores: $20-$3F: $01 (pareja); $40-$5F: $01 (pareja); $60-$7F: $01 (pareja); $A0-$BF: $02 (reguero); $C0-$DF: $02 (reguero); $120-$13F: $02 (reguero).
- Canhões (tipo 1): 44, desenhos-base $23, $09, $15, $1B: $84 Y$30; $85 Y$50; $86 Y$10; $86 Y$78; $89 Y$08; $8C Y$10; $8C Y$78; $8D Y$50; $8E Y$30; $A1 Y$98; $A3 Y$98; $A4 Y$18; $AC Y$70; $AE Y$50 marca 1; $AF Y$28; $B1 Y$08; $B3 Y$28; $B6 Y$50 marca 1; $C0 Y$38; $C2 Y$18 marca 1; $C8 Y$18; $C9 Y$88; $D2 Y$28; $D2 Y$88; $D4 Y$28; $EC Y$30 marca 2; $F2 Y$18 marca 1; $F2 Y$68; $FC Y$70 marca 1; $FE Y$18; $104 Y$30; $105 Y$50; $106 Y$10; $106 Y$78; $10E Y$30; $11A Y$98; $11E Y$18; $121 Y$98; $124 Y$18; $12C Y$70 marca 1; $12E Y$50 marca 1; $12F Y$28 marca 1; $131 Y$08 marca 1; $133 Y$28 marca 1.
- Objetos de fundo (escotilhas): 4: $B8 Y$70 tipo 2; $E4 Y$58 tipo 1; $11C Y$60 tipo 1; $138 Y$70 tipo 2.
- Paredes: 6 de 5 pedras, Y $0C, $2C, $4C, $6C, $8C: $144 X$C0; $14C X$C0; $170 X$C0; $178 X$C0; $180 X$C0; $188 X$C0.
- Chuva de pedras: 900 quadros, uma a cada $14-d, por 16 portas.
- Encontros do fim da fase (p01:$6CEF): quando a rolagem para, a chuva de pedras; depois a rolagem vai até $1DF e entra o Big Core.

### Fase 3

- Tandas: tipos $02 e $0A alternados (byte $2A).
- Setores: $20-$3F: $10 (bandada); $40-$5F: $10 (bandada); $60-$7F: $10 (bandada).
- Canhões (tipo 1): 14, desenhos-base $0F, $00, $15, $1B: $84 Y$50 marca 1; $94 Y$70 marca 1; $A0 Y$58 marca 1; $A2 Y$58 marca 1; $C6 Y$98 marca 1; $E2 Y$98 marca 1; $E6 Y$28 marca 1; $FE Y$48 marca 1; $114 Y$28 marca 1; $114 Y$40 marca 1; $142 Y$98 marca 1; $146 Y$28 marca 1; $15C Y$28 marca 1; $172 Y$50 marca 1.
- Objetos de fundo (moais): 44: $80 Y$20 tipo 3; $80 Y$80 tipo 3; $90 Y$40 tipo 3; $9E Y$68 tipo 5; $A4 Y$38 tipo 3; $A6 Y$00 tipo 5; $A8 Y$68 tipo 5; $B0 Y$00 tipo 5; $B4 Y$80 tipo 3; $BE Y$48 tipo 5; $C0 Y$18 tipo 3; $C6 Y$80 tipo 4; $CA Y$18 tipo 4; $CA Y$48 tipo 5; $E2 Y$40 tipo 5; $E2 Y$80 tipo 4; $E6 Y$10 tipo 4; $EE Y$40 tipo 5; $F0 Y$80 tipo 3; $F4 Y$10 tipo 3; $FE Y$28 tipo 6; $FE Y$40 tipo 5; $106 Y$98 tipo 6; $10A Y$40 tipo 5; $10C Y$10 tipo 3; $110 Y$98 tipo 6; $11E Y$48 tipo 5; $120 Y$18 tipo 3; $126 Y$80 tipo 4; $12A Y$18 tipo 4; $12A Y$48 tipo 5; $142 Y$40 tipo 5; $142 Y$80 tipo 4; $146 Y$10 tipo 4; $14E Y$40 tipo 5; $150 Y$80 tipo 3; $154 Y$10 tipo 3; $160 Y$38 tipo 4; $160 Y$68 tipo 5; $162 Y$00 tipo 5; $16A Y$38 tipo 3; $16A Y$68 tipo 5; $174 Y$80 tipo 3; $176 Y$00 tipo 5.
- Encontros do fim da fase (p01:$6CEF): quando a rolagem para, as naves de quatro pistas (rotina de chefe 1); depois a rolagem vai até $1AF e entra o Big Core (na segunda volta, outro chefe na distância $60).

### Fase 4

- Tandas: tipos $02 e $0A alternados (byte $2A).
- Setores: $00-$1F: $01 (pareja); $20-$3F: $01 (pareja); $40-$5F: $02 (reguero); $60-$7F: $02 (reguero); $80-$9F: $01 (pareja); $A0-$BF: $05 (pareja, esquerda); $C0-$DF: $06 (reguero, esquerda); $E0-$FF: $0E (reguero, esquerda, 4 de baixo); $100-$11F: $03 (pareja, reguero); $120-$13F: $05 (pareja, esquerda); $140-$15F: $0F (pareja, reguero, esquerda, 4 de baixo); $160-$17F: $06 (reguero, esquerda); $180-$19F: $20 (misturados).
- Canhões (tipo 1): 11, desenhos-base $00, $0F, $00, $1B: $96 Y$90; $98 Y$90; $9A Y$90; $A2 Y$08; $A4 Y$08; $B6 Y$90; $B8 Y$90; $D6 Y$08; $D8 Y$08; $FA Y$90; $FE Y$90.
- Objetos de fundo (escotilhas): 4: $A8 Y$08 tipo 2; $BC Y$80 tipo 1; $102 Y$80 tipo 1; $190 Y$08 tipo 2.
- Encontros do fim da fase (p01:$6CEF): na distância $128 a erupção de 180 pedras; na $171 os cinco lançadores; quando a rolagem para, a formação (rotina de chefe 5); depois a rolagem vai até $1C0 e entra o Big Core.

### Fase 5

- Tandas: tipos $02 e $0A alternados (byte $2A).
- Setores: $20-$3F: $01 (pareja); $40-$5F: $03 (pareja, reguero); $60-$7F: $03 (pareja, reguero).
- Canhões (tipo 1): 14, desenhos-base $3F, $3F, $39, $39: $A8 Y$90 marca 1; $AE Y$08 marca 1; $CE Y$08 marca 1; $D4 Y$90 marca 1; $E4 Y$08 marca 1; $E6 Y$08 marca 1; $EA Y$90 marca 1; $F4 Y$90 marca 1; $F6 Y$08 marca 1; $FC Y$90 marca 1; $10A Y$90 marca 1; $11C Y$08 marca 1; $152 Y$90 marca 1; $154 Y$90 marca 1.
- Objetos de fundo: bank 3 turrets (p03:$B49E).
- Roteiro da fase 5 (tipo $1B): 18 aparições.
- Encontros do fim da fase (p01:$6CEF): quando a rolagem para, a bandada longa (tipo $1D) e depois a dos grandes (tipo $1E); a rolagem vai até $1FF e entra o Big Core.

### Fase 6

- Tandas: tipos $0C e $0A alternados (byte $CA).
- Setores: $20-$3F: $01 (pareja); $40-$5F: $01 (pareja); $60-$7F: $01 (pareja).
- Encontros do fim da fase (p01:$6CEF): a partir da distância $A0, os núcleos com tentáculos.

### Fase 7

- Tandas: tipos $02 e $02 alternados (byte $22).
- Setores: $00-$1F: $01 (pareja); $20-$3F: $03 (pareja, reguero); $40-$5F: $02 (reguero).
- Canhões (tipo 1): 15, desenhos-base $09, $0F, $1B, $1B: $96 Y$80; $98 Y$80; $A0 Y$20; $B6 Y$80; $B8 Y$80; $F7 Y$20; $F9 Y$20; $14D Y$20; $14E Y$80 marca 1; $14F Y$20; $150 Y$80 marca 1; $15C Y$40 marca 1; $15C Y$60 marca 1; $15E Y$40 marca 1; $15E Y$60 marca 1.
- Objetos de fundo (escotilhas): 2: $86 Y$70 tipo 1; $11E Y$70 tipo 1.
- Roteiro da fase 7 (tipo $0D): 42 aparições.
- Encontros do fim da fase (p01:$6CEF): quando a rolagem para, o canhão da fortaleza.

### Fase 8

- Tandas: tipos $02 e $02 alternados (byte $22).
- Setores: $00-$1F: $01 (pareja); $20-$3F: $03 (pareja, reguero); $40-$5F: $02 (reguero); $60-$7F: $04 (esquerda); $80-$9F: $04 (esquerda); $A0-$BF: $04 (esquerda); $C0-$DF: $04 (esquerda); $E0-$FF: $04 (esquerda); $100-$11F: $04 (esquerda); $120-$13F: $04 (esquerda); $140-$15F: $06 (reguero, esquerda); $160-$17F: $02 (reguero).
- Canhões (tipo 1): 31, desenhos-base $09, $0F, $2D, $1B: $41 Y$18; $43 Y$18; $47 Y$78; $49 Y$78; $54 Y$28 marca 1; $56 Y$28; $5B Y$88; $5F Y$88; $75 Y$78; $77 Y$78; $7C Y$18; $7E Y$18; $9F Y$18; $9F Y$88 marca 1; $B5 Y$78; $B7 Y$78; $BC Y$18; $BE Y$18; $DB Y$68 marca 1; $DD Y$18 marca 2; $F5 Y$78; $F7 Y$78; $FD Y$18; $FF Y$18 marca 1; $10E Y$58 marca 1; $10E Y$68 marca 1; $110 Y$58 marca 1; $110 Y$68 marca 1; $141 Y$18; $150 Y$18 marca 1; $158 Y$18.
- Objetos de fundo (escotilhas): 2: $129 Y$18 tipo 2; $133 Y$18 tipo 2.
- Paredes: 17 de 3 pedras, Y $2C, $4C, $6C: $88 X$C0; $90 X$C0; $C8 X$C0; $D0 X$C0; $104 X$C0; $11C X$C0; $124 X$C0; $150 X$C0; $158 X$C0; $160 X$C0; $162 X$40; $168 X$C0; $16A X$40; $170 X$C0; $172 X$40; $178 X$C0; $17A X$40.
- Encontros do fim da fase (p01:$6CEF): na distância $16E, a fortaleza final.

### Fase 9

- Canhões (tipo 1): 25, desenhos-base $23, $09, $15, $1B: $23 Y$98; $24 Y$10 marca 1; $26 Y$10 marca 1; $29 Y$50 marca 1; $2C Y$10 marca 1; $2D Y$68 marca 1; $2F Y$30 marca 1; $2F Y$68 marca 1; $31 Y$48 marca 1; $38 Y$70 marca 1; $39 Y$28 marca 1; $3B Y$28 marca 1; $5D Y$80; $85 Y$88; $8D Y$88; $8F Y$88; $96 Y$98; $AF Y$88; $D8 Y$70 marca 1; $DD Y$28 marca 1; $E2 Y$28 marca 1; $F9 Y$98; $FB Y$08; $FB Y$98; $FD Y$08.
- Prêmios do bônus: 46 (20 do tipo $17, 1 do tipo $18, 25 do tipo $19).

### Fase 10

- Canhões (tipo 1): 23, desenhos-base $23, $09, $15, $1B: $24 Y$10 marca 1; $25 Y$78; $25 Y$90; $26 Y$10 marca 1; $2A Y$80; $2F Y$08 marca 1; $31 Y$08 marca 1; $35 Y$80; $39 Y$78; $39 Y$90; $3B Y$10 marca 1; $43 Y$80; $50 Y$28 marca 1; $53 Y$68 marca 1; $59 Y$80; $71 Y$88; $73 Y$88; $75 Y$98; $85 Y$68 marca 1; $85 Y$98; $8F Y$68 marca 1; $94 Y$90; $A7 Y$88.
- Prêmios do bônus: 40 (1 do tipo $16, 17 do tipo $17, 1 do tipo $18, 21 do tipo $19).

### Fase 11

- Canhões (tipo 1): 10, desenhos-base $23, $09, $15, $1B: $2A Y$30; $66 Y$70; $68 Y$70; $88 Y$98; $94 Y$70; $98 Y$30; $AB Y$68; $AF Y$28; $B1 Y$88; $BA Y$30.
- Prêmios do bônus: 49 (2 do tipo $16, 41 do tipo $17, 6 do tipo $19).

### Fase 12

- Canhões (tipo 1): 7, desenhos-base $23, $09, $15, $1B: $109 Y$18 marca 1; $10B Y$70 marca 1; $10D Y$10 marca 1; $111 Y$10 marca 1; $113 Y$70 marca 1; $115 Y$18 marca 1; $17D Y$98.
- Prêmios do bônus: 149 (7 do tipo $16, 21 do tipo $17, 121 do tipo $19).

Os cinco lançadores (p02:$8E77) entram na distância $165 na fase 1 e $171 na fase 4, nas posições (Y, X) [(76, 240), (84, 240), (94, 232), (104, 240), (112, 240)], um passo a cada $5C-4d quadros.
