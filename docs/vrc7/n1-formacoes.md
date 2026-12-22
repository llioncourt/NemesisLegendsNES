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

O MSX calcula a dificuldade `d` no começo de cada fase (fase menos um, mais quatro por volta) e a sobe a cada míssil, Option e escudo. Até o CP0039 o cartucho VRC7 fixava 5 nas fases 1 a 4. Agora segue a regra do MSX: ver [Dificuldade](#dificuldade).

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

## O que mudou (depois)

As salas 0 e 1 deixaram o gerador antigo (`legacy_wave`) e passaram a chamar os mesmos produtores do MSX que as fases 4 a 8 já usavam (`s4_sector_tick`, `field_open_groups`, `s3_member`), com a tabela de setores do MSX indexada pela sala. Detalhe:

| Item | Antes (CP0031) | Depois | MSX |
|---|---|---|---|
| Atraso no começo das salas 0 e 1 | nenhum | 64 atualizações (`n1_field_tick`) | 64 quadros, `p00:$420E` |
| Primeira tanda das salas 0 e 1 | distância 32 | distância 40 | $28 |
| Alturas das tandas nas salas 0 e 1 | Y 176 e 32 | Y 192 e 48 | $98 e $08, mais 40 |
| X de entrada das tandas | 240 (desenho 8 pixels à esquerda) | origem nativa 240, desenho em 248 | $F0, canto esquerdo |
| Curva do tipo 2 | `turning_step`, limiares em Y+24, alinhamento com a nave 16 pixels fora | `s7_turner` (a das fases 7 e 8) em todas as salas | `p03:$A8B2` |
| Espera por vaga antes de cada tanda | não havia nas salas 0 e 1 | menos de 7 objetos vivos | `p03:$A506` |
| Produtores de setor depois de cada membro de tanda | sem espera nas salas 0 e 1 | esperam enquanto vivos + restantes passam de 11 | `p03:$A348` |
| Sala 0, bit 2 | um andarilho pela direita, no chão, a cada 8 colunas | 8 pela esquerda (X 8), teto e chão na ordem da tabela `p03:$A640`, um a cada 92 atualizações | $70-4d, d = 5 |
| Sala 0, bit 3 | um saltador pela direita a cada 8 colunas | 4 na linha $8F, três pela direita e o último pela esquerda, um a cada 76 atualizações | $60-4d |
| Sala 0, bits 0 e 1 (par e fila) | não existiam | continuam desligados na tabela da sala 0, por falta de CHR | setores $60 a $17F |
| X do par, da fila e dos andarilhos | 8 pixels à esquerda, exceto na sala 7 | 8 pixels à direita do canto do MSX em todas as salas | canto esquerdo do sprite |

O código antigo saiu: `legacy_wave`, `turning_step`, o gerador de seis naves de `update_enemies`, `spawn_ground`, `field_ground_spawn` e as tabelas `legacy_sectors`, `stone_sectors` e `s4_sectors`. O fim de código dos bancos passou de $BFFE para $BFA4 no banco 4, de $DF2F para $DE9C no 41, de $DFFA para $DEA7 no 43 e de $D3FE para $D3D8 no 45: cerca de 630 bytes livres.

### Como foi provado

- Build: todas as auditorias passam, inclusive as das fases 4, 5, 7 e 8, que agora conferem a leitura `lda sectors,y` indexada pela sala.
- `Jogo/src/n1_formations_audit.py` (no build, em `verificacao.json`, chave `n1_formations_audit`) relê do cartucho pronto a tabela de setores das oito fases e a compara com a do MSX (a fase 1 sem os bits 0 e 1), e confere nas instruções: a chamada das salas 0 e 1, o atraso de 64, a dificuldade 5, as alturas `s7_open_y`, o limite $80, a grade de 8, os 6 membros, a espera por menos de 7 vivos, o X $F0 com desenho em +8, a curva `s7_turner` em todas as salas, o +8 do par, da fila e dos andarilhos, e as contagens, linhas, lados e esperas dos andarilhos e saltadores.
- `tools/n1_ares_formacoes.py` voa as salas no ares_sf com o mesmo roteiro e os mesmos comandos do `tools/ares_smoke.py` e grava cada entrada de inimigo (quadro, distância, tipo, X, Y). `tools/n1_resumo_entradas.py` resume por produtor.

### Entradas medidas no ares_sf (sala 0, nave parada e sem tiro)

Com `--quieto` a nave fica parada e não atira, então nenhuma entrada se perde num tiro na borda. ROM do CP0031 contra a ROM deste branch, 7 000 quadros, `tools/n1_resumo_entradas.py`:

| Produtor | CP0031 | Depois | MSX, com d = 5 |
|---|---|---|---|
| Tandas | 12, de 32 a 120, Y 176 e 32, X 236 | 11, de 40 a 120, 6 cada, Y 192 e 48 alternando a partir de baixo, X 244 (248 menos o primeiro passo) | 11, de $28 a $78, $98 e $08 alternando a partir de baixo |
| Andarilhos (bit 2) | pela direita, X 244, Y 184, um a cada 64 a 96 atualizações | pela esquerda, X 10 (8 mais o primeiro passo), Y 184, 184, 48, 184, 48, 48, um a cada 92 atualizações | pela esquerda, $90, $90, $08, $90, $08, $08, $90, $08, a cada $70-4d = 92 |
| Saltadores (bit 3) | pela direita, X 244, um a cada 64 a 96 atualizações | 238 (240 menos o primeiro passo), 238, 238, depois 2 pela esquerda, um a cada 76 atualizações, e o grupo seguinte na atualização seguinte | três por $F0 e o último por $00, a cada $60-4d = 76 |

Com tiro, as mesmas entradas aparecem, mas o gravador perde as que pegam a vaga de um membro abatido na própria borda direita. No CP0031 a tanda de cima entrava em Y 32 e, na gravação com tiro, nenhum membro dela foi abatido na entrada; agora entra em Y 48, a altura do MSX, e a nave, quando está no alto, abate membros já na borda.

### Quadros perdidos (`qa/lag.py`, quadros sem DMA de sprites durante o voo com tiro)

| Sala | Quadros de voo | CP0031 | Depois |
|---|---|---|---|
| 0 | 7 000 | 1 285 (18,4%) | 1 765 (25,2%) |
| 1 | 4 000 | 1 269 (31,7%) | 1 331 (33,3%) |
| 2 | 2 400 | 874 (36,4%) | 847 (35,3%) |
| 3 | 2 400 | 599 (25,0%) | 530 (22,1%) |
| 4 | 2 400 | 637 (26,5%) | 679 (28,3%) |
| 6 | 2 400 | 877 (36,5%) | 896 (37,3%) |
| 7 | 2 400 | 443 (18,5%) | 443 (18,5%) |

Na sala 0, a diferença está toda nas distâncias $100 a $15F, onde o CP0031 tinha um andarilho ou um saltador por vez (0% a 14% de quadros perdidos) e agora há os grupos do MSX vivos ao mesmo tempo que a nave atira (33%, a mesma taxa que essa sala e as outras já têm nos trechos cheios, como $060 a $07F e $0C0 a $0FF). Com a nave parada e sem tiro, as duas ROMs perdem 0 quadros nesses trechos: o custo vem dos testes de tiro contra mais inimigos, não dos produtores. A sala 7, cujo código não mudou, dá o mesmo número nas duas ROMs.

### Evidência

Em `/home/claude/evidencia/n1-formacoes/` (fora do git):

- `sala0_quieto.png`, `sala0_tiro.png`, `sala1_tiro.png`, `salas2a7.png`: antes e depois nos mesmos quadros (`qa/lado_a_lado.py`).
- `base_cp30_cp31.png`: o gravador com a ROM do CP0031 reproduz pixel a pixel as capturas do `ares_smoke` do CP0030 nas salas 2 a 7 (mesmo roteiro, mesmos comandos).
- `antes/`, `depois/`, `antes_quieto/`, `depois_quieto/`: quadros, `cCsSS_spawns.tsv` (cada entrada), `cCsSS_distance.tsv` e o log de E/S de cada sala. `depois/n1_v2.nes` é a ROM final; as salas 2 a 7 foram gravadas com `n1_v1.nes`, que só difere na rotina das salas 0 e 1.

### Integração

A branch foi rebaseada sobre a `vrc7-n8` no CP0034 (`91404f1`, arte Gradius II das fases 2 e 4). Com isso o build passa com todas as auditorias e gera a ROM `31375e7a9b4567514e1bd42e0f17ad7745829d95d74480120d99b60464789043`. `tools/ares_smoke.py` nas salas 0:0 a 0:11 com essa ROM: as 12 passam (nenhuma tela congelada, nenhuma volta ao título, nenhuma escrita descontrolada na PPU). Contra as capturas do CP0030 (`smoke_cp0030_final.png`), as salas 7 a 11 saem idênticas nos três quadros; as salas 0 a 6 mudam de 0,4% a 5,5% dos pixels, pelas formações, pelo X +8 e, nas salas 1 e 3, também pela arte do CP0034.

## Dificuldade

Decisão do dono (22/12): nas fases 1 a 4, a regra do MSX (fase menos um, mais um por míssil, por Option e por escudo, com os limites do desmonte) no lugar do 5 fixo.

### A regra no desmonte

A dificuldade do MSX é a célula `E111`. Todas as instruções abaixo são conferidas byte a byte por `n1_formations.rank_rules` antes de o build usar qualquer valor.

- Onde é calculada: `p00:$41A3` (`dificultad_de_la_fase`) faz `E111 = min(4 x volta + fase - 1, 15)` nas fases 1 a 8 (da 9 em diante copia `E066`, as fases jogadas). Só `arranca_la_fase` (`$416A`) a chama, e só no começo da partida e depois de perder uma vida (`monta_la_fase_que_toque`, `$4129`; quem morre numa fase bônus recomeça na fase seguinte da rota, tabela `$418F`).
- Quando muda depois disso: `p01:$6FD0` (`pasa_a_la_fase_siguiente`) soma 1 ao vencer uma fase; passada a oitava, volta à fase 1, tira 4 (com piso 0) e soma uma volta. `p01:$6FB9` (`salta_a_la_fase`), o salto para dentro e para fora das fases bônus, recomeça por `$4100` sem somar nada e sem recalcular. Como a rota de verdade é 1, 2, 9, 3, 10, 4, 11, 5, 6, 7, 12, 8, cada fase bônus visitada deixa as fases seguintes um ponto abaixo da rota sem bônus. `p01:$70CA` (`sube_la_dificultad`) soma 1 a cada míssil (`$A0A9`), Option (`$A0C8`) e escudo (`$A0D5`; o `C=2` de `$A0D3` é sobrescrito pelo `C=1` de `$70CA`, então também é um ponto).
- Teto: `$70CA` só grava o novo valor se ele for menor que 16, então o máximo é 15; o começo de fase também topa em 15.
- No cartucho a campanha segue para o *Nemesis 2* depois da fase 8, então só existe a primeira volta: `E111 = min(fase - 1 - fases bônus visitadas + mísseis, Options e escudos pegos, 15)`, contado desde o último começo frio (partida, escolha de fase ou vida perdida).

| Caminho, sem pegar nada | Fase 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Sem fase bônus | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| Com a fase 9 (depois da 2) | 0 | 1 | 1 | 2 | 3 | 4 | 5 | 6 |
| Com a 9 e a 10 | 0 | 1 | 1 | 1 | 2 | 3 | 4 | 5 |
| Com a 9, a 10 e a 11 | 0 | 1 | 1 | 1 | 1 | 2 | 3 | 4 |
| Com as quatro | 0 | 1 | 1 | 1 | 1 | 2 | 3 | 3 |
| CP0039 (antes) | 5 | 5 | 5 | 5 | 4 | 5 | 6 | 7 |

### Como o cartucho faz agora

- `s2_reset` (toda entrada de sala) conta as fases bônus: zera `n1_detour` num começo frio e soma 1 a cada entrada morna nas salas 8 a 11; grava `n1_base = sala - n1_detour`.
- `n1_rank` (`Jogo/src/n1_rank.asm`, banco 55), chamado por `first_rank` no `step_world` antes de qualquer produtor das salas 0 a 3, grava `s5_rank = min(n1_base + max(equipamento, s5_bonus_rank), 15)`, a mesma fórmula que o Codex já usava nas salas 4 a 7 (`s5_tick`, `s6_rank_init`), que agora também partem de `n1_base` em vez da sala. `s5_bonus_rank` é o equipamento no começo frio mais cada míssil, Option e escudo pegos (`flight.asm`, `@raise_rank`).
- No mesmo passo saem todos os valores que os produtores das salas 0 a 3 tiram de `E111`. Os que o MSX fixa no começo de um evento (a chuva, a investida da fase 3, a formação e os canhões da fase 4) são copiados uma vez para `s2_rain_gap` e `n1_reload`, como o MSX copia para `E975`, `E157` e `E1B5`.
- A velocidade dos tiros mirados é calculada por `n1_velocity` (`Jogo/src/n1_speed.asm`, banco 41) a partir das 64 amostras de seno de `p01:$6853`, só quando a dificuldade muda. As salas 5 a 7 usam a mesma rotina (antes copiavam tabelas prontas das dificuldades 5 a 15, que saíram: o banco 55 ganhou 563 bytes livres). A sala 4 (fase 5) continua com a tabela fixa de dificuldade 5, como antes.

| O que depende de `E111` nas fases 1 a 4 | MSX | Antes (CP0039) | Depois |
|---|---|---|---|
| Espera até o primeiro tiro de cada nave | `p01:$6B84`, tabela `$6B97[d]` mais 0 a 7 | `$6B97[5]` = 64 | `$6B97[E111]` |
| Tamanho da fila (tipo 4) | `p03:$A490`, tabela `$A4AA[d]` | 5 | `$A4AA[E111]` |
| Espera do par e da fila | `p03:$A49C`, `$70 - 2d` | 102 | `$70 - 2 x E111` |
| Andarilhos, saltadores, mistos | `p03:$A618`, `$A653`, `$A684`: `$70`, `$60`, `$50` menos `4d` | 92, 76, 60 | menos `4 x E111` |
| Tiros do andarilho plantado | `p03:$AAF0`: a cada `$3C - 2d` quadros, nos 90 quadros plantado | um tiro, 45 quadros depois de plantar | a cada `$3C - 2 x E111` |
| Chuva de pedras (fase 2) | `p03:$AB94`: `$14 - d`, fixado no começo | 15 | `$14 - E111`, fixado |
| Velocidade da pedra crescida | `p03:$AD1E`: `$40 + d` | `$45` | `$40 + E111` |
| Recarga do moai | `p01:$60BA`: `$40 - 2d` | 64 (como `d = 0`) | `$40 - 2 x E111` |
| Velocidade do anel do moai (tipo `$0E`) | `p01:$6C57`: `$60 + 2d`, sem teto | `$5A` (a do tiro comum) | `$60 + 2 x E111` |
| Investida da fase 3: duração, intervalo, margem, tiro | `p02:$83DA`, `$83E8`, `$858A`, `$868C` | 750, 50, 76, 24 | `(E111 + $14) x $1E`, `$3C - 2 x E111`, `$60 - 4 x E111`, `$22 - 2 x E111` |
| Formação da fase 4 | `p02:$8CF9`: `$48 - 2d`, fixado | 62 | `$48 - 2 x E111` |
| Os cinco canhões da fase 4 | `p02:$8E80`: `$5C - 4d`, fixado | 72 | `$5C - 4 x E111` |
| Velocidade do tiro mirado | `p01:$661C`: `min($50 + 2d, $60)` | `$5A` | `min($50 + 2 x E111, $60)` |
| Big Core: quadros por passo | `p01:$7E34`: 5, 4 a partir de `d = 4`, 3 a partir de `d = 10` | 5 | por `E111` |
| Big Core: velocidade dos quatro tiros | `p01:$7DD8`: `$FA00 - $20 x (d + 1)` | `$FA00` | por `E111` |
| A nave que volta (tipo 2) atira | `p03:$A8B2`: de `d = 8` em diante | nunca (`d = 5`) | de `E111 = 8` em diante |

Valores por dificuldade (todos relidos do cartucho pronto pela auditoria):

| E111 | Primeiro tiro | Fila | Par e fila | Andarilhos | Saltadores | Mistos | Andarilho plantado | Chuva | Moai | Investida | Peças | Formação 4 | Canhões 4 | Tiro mirado | Anel | Pedra | Passo do Big Core | Tiro do Big Core (pixels por quadro) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 128 | 3 | 112 | 112 | 96 | 80 | 60 | 20 | 64 | 600 | 60 | 72 | 92 | $50 | $60 | $40 | 5 | -6,125 |
| 1 | 112 | 3 | 110 | 108 | 92 | 76 | 58 | 19 | 62 | 630 | 58 | 70 | 88 | $52 | $62 | $41 | 5 | -6,250 |
| 2 | 104 | 3 | 108 | 104 | 88 | 72 | 56 | 18 | 60 | 660 | 56 | 68 | 84 | $54 | $64 | $42 | 5 | -6,375 |
| 3 | 96 | 4 | 106 | 100 | 84 | 68 | 54 | 17 | 58 | 690 | 54 | 66 | 80 | $56 | $66 | $43 | 5 | -6,500 |
| 4 | 72 | 4 | 104 | 96 | 80 | 64 | 52 | 16 | 56 | 720 | 52 | 64 | 76 | $58 | $68 | $44 | 4 | -6,625 |
| 5 | 64 | 5 | 102 | 92 | 76 | 60 | 50 | 15 | 54 | 750 | 50 | 62 | 72 | $5A | $6A | $45 | 4 | -6,750 |
| 6 | 56 | 5 | 100 | 88 | 72 | 56 | 48 | 14 | 52 | 780 | 48 | 60 | 68 | $5C | $6C | $46 | 4 | -6,875 |
| 7 | 48 | 6 | 98 | 84 | 68 | 52 | 46 | 13 | 50 | 810 | 46 | 58 | 64 | $5E | $6E | $47 | 4 | -7,000 |
| 8 | 40 | 6 | 96 | 80 | 64 | 48 | 44 | 12 | 48 | 840 | 44 | 56 | 60 | $60 | $70 | $48 | 4 | -7,125 |
| 9 | 36 | 6 | 94 | 76 | 60 | 44 | 42 | 11 | 46 | 870 | 42 | 54 | 56 | $60 | $72 | $49 | 4 | -7,250 |
| 10 | 32 | 7 | 92 | 72 | 56 | 40 | 40 | 10 | 44 | 900 | 40 | 52 | 52 | $60 | $74 | $4A | 3 | -7,375 |
| 11 | 28 | 7 | 90 | 68 | 52 | 36 | 38 | 9 | 42 | 930 | 38 | 50 | 48 | $60 | $76 | $4B | 3 | -7,500 |
| 12 | 26 | 7 | 88 | 64 | 48 | 32 | 36 | 8 | 40 | 960 | 36 | 48 | 44 | $60 | $78 | $4C | 3 | -7,625 |
| 13 | 24 | 8 | 86 | 60 | 44 | 28 | 34 | 7 | 38 | 990 | 34 | 46 | 40 | $60 | $7A | $4D | 3 | -7,750 |
| 14 | 20 | 8 | 84 | 56 | 40 | 24 | 32 | 6 | 36 | 1020 | 32 | 44 | 36 | $60 | $7C | $4E | 3 | -7,875 |
| 15 | 16 | 8 | 82 | 52 | 36 | 20 | 30 | 5 | 34 | 1050 | 30 | 42 | 32 | $60 | $7E | $4F | 3 | -8,000 |

### Como foi provado

- `Jogo/src/n1_rank_audit.py` (no build, chave `n1_rank_audit` de `verificacao.json`) executa as rotinas direto da ROM pronta com `Jogo/src/n1_cpu.py`, um interpretador de 6502 que mapeia os bancos do VRC7, e compara os resultados com os valores do MSX: `n1_rank` em 3 456 combinações de escudo, Options, míssil, pontos ganhos e base de sala (a dificuldade e as 13 células que saem dela); `s2_reset` em 128 rotas (8 salas de partida e as 16 escolhas de fase bônus), contra o modelo de rota do MSX, e o recomeço frio depois de uma fase bônus; `n1_velocity` nas 16 dificuldades contra `seno x velocidade x 8 / 256` de `p01:$6731`, e que não reescreve nada sem mudança de dificuldade; `bolt_component`, que dá a tabela por dificuldade às salas 0 a 3 e 5 a 7 e a fixa às outras; o anel do moai (16 dificuldades, 4 ângulos, 4 sinais), a pedra (16 x 64), o relógio do andarilho, o passo e o tiro do Big Core; e as instruções de cada produtor, que leem o valor e não mais uma constante. As tabelas `$6B97`, `$A4AA`, o seno `$6853` e as durações da investida são comparadas com o MSX.
- As auditorias que dependiam da dificuldade 5 passaram a conferir a leitura do valor: `scene_audit` (chuva e primeiro tiro da fase 2), `stage4_audit` (formação e canhões, com a simulação dos canhões repetida nas 16 dificuldades e a de referência na dificuldade 3, a da fase 4 sem bônus e sem nada pego), `stage6_audit` (a chamada de `sixth_velocity`) e `n1_formations_audit` (as esperas dos andarilhos e saltadores, e que `s2_reset` não fixa mais a dificuldade).
- Pior caso de `n1_rank`: 196 ciclos por atualização.
- Espaço: banco 4 com 36 bytes a mais em uso (sobram 55), banco 41 com 151 (sobram 13 antes do rabo de dados), banco 45 com 23 (sobram 25), banco 53 com 1. No banco 55 saíram as tabelas de velocidade da fase 6 (563 bytes) e entrou `n1_rank` (209): sobram 361.

### Quadros perdidos com a regra (antes da otimização da colisão)

Com o gravador no modo de tiro e sem pegar nada, a dificuldade de cada sala vale a sala (0 na fase 1). Na sala 0 a carga cai em relação ao CP0039, porque a dificuldade 0 solta menos tiros e espaça mais os grupos que a dificuldade 5. Os números estão na tabela da seção seguinte, coluna "Com a regra".

### O que fica diferente do MSX

- O erro de pontaria de `p01:$667E` (da dificuldade 7 em diante o MSX desvia o tiro com o registro R do Z80) não existe em nenhuma sala do cartucho, nem nas fases 5 a 8. Ficou de fora.
- A sala 4 (fase 5) continua com a velocidade fixa da dificuldade 5 no tiro mirado e nos tiros dos brotos, como antes; o Big Core dessa sala usa a dificuldade da última atualização antes do chefe.
- Coisas que no MSX saem do registro R e não da dificuldade continuam fixas: os passos de cada movimento do Big Core (8 a 11 no MSX, 11 no cartucho) e o tempo de caminhada do andarilho (45 a 76 no MSX, 45 no cartucho).

## Teste de colisão dos tiros

Decisão do dono (22/12): otimizar a colisão para que a fase 1 com tiro não perca mais quadros que o CP0038 (18,4%) e as salas 1 a 7 não piorem, com comportamento idêntico.

### Onde estava o custo

`tools/n1_colisao.py capturar` gravou 1 000 estados da memória da sala 0 no ares_sf (voo com tiro, um a cada 7 quadros). `n1_colisao.py comparar` roda `move_shots` (o passo de tiros, colisões e cabine de cada atualização) de duas ROMs a partir de cada estado com o interpretador de 6502 de `Jogo/src/n1_cpu.py`. Na ROM com a regra de dificuldade, o passo custa em média 9 719 ciclos por atualização (p90 11 973, máximo 16 666), um terço do quadro, quase sempre com 8 ou 9 tiros vivos. A maior parte vem de `shoot_actors`, que para cada tiro chama `actor_test` em todo inimigo vivo (3 163 ciclos no laço, 2 186 em `actor_test`, 1 174 em `local_interval`), e da cabine, que faz o mesmo uma vez por atualização.

### O que mudou

- `near_bounds` alarga a janela do tiro pela caixa de 16 x 16 do inimigo: `local_interval`, o primeiro teste de `actor_test`, só aceita um centro entre `win_lo - 7` e `win_hi + 8` (presos à tela). `shoot_actors` compara o centro de cada inimigo com esses limites e só chama `actor_test` dentro deles. A ordem da varredura, as chamadas de `actor_test` que podem acertar, a escolha do alvo mais próximo e as chamadas de `kill_actor` são as mesmas.
- A cabine monta a janela da nave uma vez por atualização (`pilot_window`, os mesmos valores que `actor_touches_pilot` montava a cada inimigo) e usa o mesmo filtro.
- Resultado no interpretador, nos mesmos 1 000 estados: média de 9 719 para 6 125 ciclos (p90 de 11 973 para 7 019, máximo de 16 666 para 8 451). Banco 43: 137 bytes a mais em uso, sobram 208.

### Prova de que o comportamento não mudou

- `Jogo/src/n1_collision_audit.py` (no build, chave `n1_collision_audit`) executa `near_bounds` e `local_interval` da ROM pronta e exige que `local_interval` aceite um centro exatamente quando ele está dentro dos limites: 115 422 combinações de janela e centro, com todas as bordas de tela. E confere que as duas varreduras testam os limites antes de chamar `actor_test`.
- `tools/n1_colisao.py comparar`, ROM com a regra contra a ROM final: nos 1 000 estados, a memória depois de `move_shots` é igual byte a byte, fora as células de rascunho da colisão (página zero $90 a $D2, a pilha, `near_lo`/`near_hi` e o Y que `blast_spawn` guarda).
- `tools/n1_acertos.py` voa a sala com a entrada escolhida pelo número da atualização do jogo (`ticks`), e não pelo quadro: assim uma ROM que perde menos quadros recebe exatamente a mesma entrada em cada atualização. A lógica roda a uma atualização a cada dois quadros, e o gravador guarda o estado de cada atualização (placar, as 12 vagas de inimigo com tipo, X e Y, os 9 tiros, as 10 balas inimigas e a nave) e cada acerto (mudança de placar ou de vaga). Resultado, ROM com a regra contra a ROM final:

| Sala | Atualizações comparadas | Estados diferentes | Acertos registrados | Iguais | Quadros para as mesmas atualizações (antes, depois) |
|---|---|---|---|---|---|
| 0 | 5 123 (a fase 1 inteira, até a saída depois do Big Core) | 0 | 249 | sim | 14 683, 13 189 (6 000 atualizações) |
| 1 | 3 001 | 0 | 235 | sim | 8 039, 7 782 |
| 3 | 3 001 | 0 | 277 | sim | 8 415, 7 581 |

Os registros estão em `/home/claude/evidencia/n1-formacoes/acertos/` (`antes_A` com a ROM da regra, `depois` com a final): `cCsSS_acertos.tsv` (atualização e acerto) e `cCsSS_estados.tsv` (o estado de cada atualização). Na sala 0, depois da atualização 5 123 o jogo sai para a viagem até a fase 2, onde o ritmo de uma atualização a cada dois quadros não vale e o gravador às vezes pega o estado no meio de uma atualização: ali 120 estados diferem só na posição dos tiros, e os acertos continuam iguais.

### Quadros perdidos (`qa/lag.py`, quadros sem DMA de sprites durante o voo com tiro)

Mesmo gravador e mesmos comandos de antes (`tools/n1_ares_formacoes.py`, modo de tiro, sem pegar nada):

| Sala | Quadros de voo | CP0038 | Com a regra | Final |
|---|---|---|---|---|
| 0 | 7 000 | 1 285 (18,4%) | 1 549 (22,1%) | 436 (6,2%) |
| 1 | 4 000 | 1 269 (31,7%) | 1 365 (34,1%) | 1 199 (30,0%) |
| 2 | 2 400 | 874 (36,4%) | 839 (35,0%) | 796 (33,2%) |
| 3 | 2 400 | 599 (25,0%) | 534 (22,2%) | 390 (16,2%) |
| 4 | 2 400 | 637 (26,5%) | 679 (28,3%) | 483 (20,1%) |
| 5 | 2 400 | 635 (26,5%) | 639 (26,6%) | 185 (7,7%) |
| 6 | 2 400 | 877 (36,5%) | 896 (37,3%) | 812 (33,8%) |
| 7 | 2 400 | 443 (18,5%) | 445 (18,5%) | 129 (5,4%) |

Todas as salas do primeiro *Nemesis* perdem menos quadros que no CP0038. Como a ROM final perde menos quadros, no mesmo número de quadros ela anda mais no mapa que as outras; a comparação de comportamento é a da tabela anterior, por atualização.

### Integração da regra de dificuldade e da colisão

Sobre a `vrc7-n8` no CP0039 (`637bf1c`). A ROM só com a regra de dificuldade (`0bf3047`) é `eb6d209568f12fe7068445bd5eee7885a3b8054c8591d3d6a3929ad4a6a68b51`; a final, com a colisão, é `d71ee9ff5931e4eb3764d29ce88cd3950198c1ba07bcf22eea6b9563e37eaa6f`. O build passa com todas as auditorias. `tools/ares_smoke.py` nas salas 0:0 a 0:11 com a ROM final: as 12 passam (nenhuma tela congelada, nenhuma volta ao título, nenhuma escrita descontrolada). Não há mudança de arte: o que muda é o ritmo e a dificuldade, então não há imagem de antes e depois.

## O que não foi feito

- Tudo o que pede desenho novo nas salas sem CHR livre (tabela acima): o par e a fila da fase 1, os canhões das fases 1 a 4 e 9 a 12, as escotilhas das fases 1, 2 e 4, os cinco lançadores da fase 1 e os prêmios das fases bônus. A conta de pares por sala foi passada ao agente de espaço.
- O atraso de 64 atualizações no começo da fase vale nas salas 0, 1 e 7; nas salas 2 a 6 os produtores começam na primeira coluna.
- A dificuldade das fases 1 a 4 ficou fixa em 5 até o CP0039. O dono escolheu a regra do MSX, que entrou depois: ver [Dificuldade](#dificuldade).
- No MSX, explosões e cápsulas ocupam as mesmas 12 vagas dos inimigos e contam na espera por vaga das tandas; no cartucho elas têm tabelas próprias, então as tandas acham vaga um pouco mais cedo.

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
