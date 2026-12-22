# Arte do Salamander no padrão Gradius II (agente arte-sal)

Frente do redesenho do *Salamander* (salas 28 a 34, os sete campos do MSX) no padrão do *Gradius II* do Famicom, decidido pelo dono em 22/12. A nave dos dois jogadores (Vic Viper e Lord British de *Life Force* dos EUA) fica como está.

## Como funciona

O build continua desenhando cada campo com os caracteres do cartucho do MSX, nas mesmas posições. O módulo `Jogo/src/latis_style.py` só troca a tinta, campo a campo:

- Cada material tem a sua rampa de três tons (claro, médio, escuro). Vários materiais podem dividir uma paleta de atributo, como nas fases do *Gradius II*, para que dutos, lâmpadas e respiros pequenos não percam a cor.
- A luz fica no meio de cada massa e a borda da massa leva o escuro do próprio material, não o preto.
- Onde o MSX faz um pontilhado de duas cores (o "dither"), o *Gradius II* desenha faixas sólidas: o pixel do par vira claro só onde a cor clara domina a vizinhança.
- As rachaduras pretas do desenho do MSX ficam onde dão textura.
- Cada caractere do MSX recebe um único desenho, votado entre todas as suas aparições, para que a borda não dependa de um vizinho que muda pelo mapa.
- As estrelas continuam na paleta do painel (pontos azuis, brancos e laranja).

`latis_style.FIELDS` tem uma entrada por campo aprovado: a cor NES de cada cor do MSX, o escuro da borda de cada material, quais materiais levam borda, as três paletas e o peso de cada cor na escolha da paleta de cada bloco de 16x16. Campo que não está na tabela continua com a conversão direta das cores do MSX (a da CP0031), byte a byte: `latis_fields.background` só desvia para o módulo novo quando o campo está listado. O regulamento é um só: um campo entra na tabela quando fica melhor que a CP0031 em todos os recortes da folha de comparação.

## Campos

| Campo | Situação | Paletas (claro, médio, escuro) | Tiles (CP0031 → agora) | Dados de PRG |
|---|---|---|---|---|
| 1 | No padrão Gradius II, aprovado (CP0033) | rocha 36/26/16, bolhas 20/2C/12, tijolos 38/26/16 | 46 → 34 | 2 032 → 2 024 bytes |
| 3 | No padrão Gradius II, aprovado (CP0037) | paredes 16/26/36, correntes 12/2C/20, encontro das duas 12/26/2C | 65 → 65 | 2 481 → 2 481 bytes |
| 2, 4, 5, 6, 7 | Ainda na conversão direta (CP0031) | | | |

### Campo 1

A rocha orgânica tinha o corpo salmão chapado (o pontilhado vermelho e vermelho-claro do MSX virava uma cor só) com brilhos amarelos soltos. Agora cada célula tem a luz rosa-clara no meio (36), onde o MSX pontilhava a cor clara, sobre o corpo salmão (26), com sombra e borda vermelhas (16). As rachaduras pretas do MSX continuam, então a textura da rocha fica. Os tijolos amarelos usam 38/26/16 e as paredes de bolhas azuis continuam com o topo branco, o ciano e o corpo azul sólido da CP0031, que já eram do jeito do *Gradius II*.

### Campo 3

As paredes de carne tinham o corpo salmão e as estrias vermelhas da conversão direta, chapadas. Agora a crista de cada dobra, entre duas estrias, ganha a luz rosa-clara (36), e cada parede tem contorno vermelho (16) desenhado só sobre pixels pintados (uma reentrância preta na borda continua preta). As correntes azuis ficam com branco, ciano e azul. Onde uma corrente encosta numa parede, o bloco de 16x16 usa uma terceira paleta (azul, salmão, ciano) e é escolhido pela pior cor do bloco, para que nem a parede vire branca nem um elo vire salmão. Os slots seguem a ordem da CP0031 (16 e 26 nos slots 1 e 2), e os tiles sem crista nem contorno continuam iguais aos da CP0031 no CHR. A CP0031 também desenhava o vermelho 8 do MSX como salmão (26), e assim ficou, para não criar manchas escuras na parede.

## Como pedir aprovação

Uma imagem limpa por campo, feita com `/home/claude/qa/aprovar.py`: ANTES (ROM da base, sem a mudança) e DEPOIS no mesmo quadro do jogo no ares_sf. Como a perda de quadros muda um pouco entre ROMs diferentes, os quadros 1200 a 1500 da sala são gravados nas duas ROMs e o quadro escolhido é o de mais parede entre os que têm o mapa na mesma posição (máscara do cenário igual em até 4 pixels). Imagem do campo 3: `/home/claude/evidencia/arte-sal/aprovar/APROVAR_salamander_campo3.png` (quadro 1316).

## Como foi provado

- Folha de cada campo (privada, fora do git): `/home/claude/evidencia/arte-sal/campos/campoN.png`, com quatro recortes do tamanho da tela, cada um com CP0031, a versão nova e o original do MSX lado a lado, desenhados pelo mesmo caminho do build (o mapa inteiro do campo como o build o codifica, sem compilar). Ampliações 4x em `z1_zoom_*.png`.
- No emulador: `tools/ares_smoke.py` na sala do campo, quadros 300, 1200 e 2399 contra as capturas da CP0030 (`campoN_emulador.png` e a ampliação `campoN_emulador_zoom.png`).
- Todas as auditorias do build passam. A auditoria do Salamander relê os padrões, as paletas e os atributos de cada campo da ROM pronta e compara com o que o build gerou; ela não precisou mudar.
- `tools/ares_smoke.py` nas salas 2:0 a 2:6 com a ROM do commit do campo 3 (sha256 23c43d04e023f1993c963b26b5c215a0f57e4c688c538f6bdb656305d5a3d77d): as sete passam, sem tela congelada, sem escrita descontrolada na PPU e sem volta ao título.
- As mudanças são só de dados (padrões, paletas e atributos dos campos 1 e 3, com o mesmo número de blocos e faixas); nenhum código de quadro mudou.

## Inventário da arte do Salamander e onde o build a converte

| Gráfico | Construtor | Origem hoje | Situação |
|---|---|---|---|
| Fundos dos campos 1 a 7 (salas 28 a 34) | `latis_fields.background` → `latis_style.background_art` | caracteres do MSX | campos 1 e 3 no padrão Gradius II; 2, 4, 5, 6 e 7 na conversão direta |
| Inimigos de cada campo | `latis_art.actor_tables` (`actor_shapes`, `pair_art`) | sprites e matrizes de caracteres do MSX, cor mais próxima nas paletas do *Life Force* | sem mudança (ver abaixo) |
| Nave combinada dos dois jogadores (tipo 64) | `latis_art.fusion_shapes` | camadas de sprite do MSX | fica como está (nave dos jogadores) |
| Tiros, explosões, cápsulas | `lat_ship_pose` | arte do *Life Force* (NES) | já é arte de NES |
| Chefes 1, 2 e 7 | `latis_art.boss_image` | arte de NES do *Gradius II* e do *Life Force* | já é arte de NES |
| Chefes 3, 4, 5, 6, 8, 9 e 10 | `latis_art.boss_image` → `arenas` | arte do MSX, cor mais próxima | sem mudança |
| Radar, cartelas, finais e THE END | `latis_story.story_screens` → `film_cart` | telas do MSX, cor mais próxima | sem mudança |
| Ordens de operação e abertura | `latis_cards.Orders` (montadas em `cinema.py`) | texto na fonte do MSX | sem mudança |

## Inimigos: o que foi tentado e por que não entrou

Com o método aprovado para os inimigos do *Nemesis* (`g2_sprites`, CP0034), cada par 8x16 dos inimigos do Salamander foi redesenhado no mesmo slot de CHR que a conversão direta lhe dava (o voto da maioria das cópias de cada par), para não mudar a alocação do cartucho. O build quebra mais adiante, no *Nemesis 3*: `('RC-764 field CHR', 5, 10, 21, 67)` ou `('RC-764 caption glyph allocation', 17, 26, 77)`. O *Nemesis 3* é alocado depois e reaproveita, por conteúdo, tiles que hoje existem nos pares dos inimigos do Salamander; trocar o desenho desses pares obriga o *Nemesis 3* a usar slots novos, e os 67 a 93 slots livres que sobram estão espalhados. Protegendo os pares de uma cor só, o build passa e as sete salas passam no `ares_smoke`, mas só uns 40 de 210 pedaços mudam, o que não vale levar ao dono. O patch ficou fora do git, em `/home/claude/evidencia/arte-sal/inimigos_g2_inplace.patch`.

Segunda tentativa, sobre a CP0039: gravar os pares novos só depois da última alocação de CHR do build (`finish_enemies`), com as alocações seguintes vigiadas, para que nenhuma delas visse o desenho novo. Os 210 pedaços mudam e as alocações passam, mas a auditoria das batalhas do *Nemesis 3* (`gofer_audit.verify_battles`, chefe 6) acusa 3 pixels diferentes do esperado. O motivo: `gofer_tiles.NativePictures` monta as imagens do *Nemesis 3* com o tile existente mais parecido de qualquer slot ocupado do CHR (cópia aproximada, com erro medido), e alguns desses tiles são pares dos inimigos do Salamander. Qualquer troca de desenho nesses slots muda imagens do *Nemesis 3*. Patch em `/home/claude/evidencia/arte-sal/inimigos_g2_deferred.patch`. Para os inimigos (e provavelmente os chefes e as imagens dos finais, que também alocam CHR antes do *Nemesis 3*) é preciso uma destas saídas: liberar CHR para o *Nemesis 3* não depender dos tiles do Salamander, ou o `NativePictures` registrar os slots que usa, para o redesenho poupar esses slots. As duas mexem na área do *Nemesis 3* e precisam de combinação com a frente dele.

## Canhões dos campos 1 e 2 (tipo 1)

Os "blocos azuis" que o dono viu no campo 2 (blocos lilás e brancos de 16x16, encostados nos cachos laranja) são os canhões do MSX: o tipo 1, que a primeira lista de eventos do campo põe nas rochas (29 no campo 2, 15 no campo 1, nenhum nos outros) e que atira no jogador. O inimigo existe no original, mas o desenho estava errado desde a base do Codex: a ficha do tipo (p01:6C5D) aponta o desenho 0, que o MSX nunca mostra, e o build o lia com os caracteres do campo. No campo 2 isso dava a textura das rochas azuis do MSX em lilás e branco (lixo). As páginas de CHR não tinham nada a ver: a página 16 e os pares $9B/$9D são os mesmos da CP0034 à CP0043.

No MSX, a rotina de partida do canhão (p02:8077) tira o desenho da tabela de p02:81AE: uma linha por lado e cor (bits 5 e 6 do byte do evento; o bit 6 é o canhão vermelho, que deixa cápsula, como já fazia o `lat_shot_impact`), uma coluna por campo, mais a mira (0 a 2) que segue o jogador a cada 4 quadros (p02:80AC).

O que mudou:

- `latis_art.gun_shapes` desenha as quatro poses (dois lados, duas cores) com a mira para baixo, onde o jogador costuma estar no campo vertical.
- O canhão vermelho usa os pares do verde com a paleta laranja, e os lados saem por espelhamento: dois pares, como o desenho velho. O verde vira cinza e branco e o vermelho vira laranja e branco, porque as paletas de sprite do *Life Force* não têm verde. Ao contrário (o verde nos pares do vermelho), o verde ficava azul-petróleo escuro, quase invisível no preto.
- Os dois pares continuam alocados no lugar do desenho velho e são regravados com o canhão logo depois (`gun_placeholder`). Assim o resto do CHR não se move: só mudam 4 tiles (página 16, slots 26 a 29). Sem isso, as imagens aproximadas do *Nemesis 3*, que pegam tiles de qualquer lugar do CHR, mudavam, e numa das tentativas a alocação das legendas do *Nemesis 3* quebrou.
- `lat_draw_actors` escolhe a pose do tipo 1 pelo byte do evento (`lat_face` >> 5), no lugar da idade: 12 bytes no banco 36, que fica com 7 livres na base da CP0043.

O campo 1 ficou de fora (`GUN_FIELDS`): lá o desenho velho do canhão é igual à primeira pose da célula que cresce (tipo 3, os mesmos pares), então o canhão precisa de dois pares novos numa janela de OBJ que está cheia. Hoje os canhões do campo 1 aparecem como essa célula vermelha.

Prova (ROM sha256 `0239c4f6b0241b9805911f8849d2b46c5b0a4acd876fba1198f3c5de07f82921`): o build passa com todas as auditorias. O CHR difere da CP0043 só nos 4 tiles do canhão, e a única mudança no relatório do build fora do espaço de PRG é a cena 0 e a cena 29 da abertura do *Nemesis 3*, mais perto do MSX (1263 → 1261 e 478 → 467 pixels diferentes). Também:

- `ares_smoke` passa nas salas 2:0 a 2:6.
- O campo 1 fica idêntico à CP0043 nos quadros 300, 1200 e 2399.
- No campo 2, com a mesma entrada, quadros perdidos de 209 para 207 em 2 400.
- Imagem de aprovação: `/home/claude/evidencia/arte-sal/aprovar/APROVAR_salamander_campo2_canhoes.png` (quadro 1130). O desenho do MSX ao lado do NES está em `/home/claude/evidencia/arte-sal/azul/canhoes_msx_x_nes.png`.

## Campos 2, 4, 5, 6 e 7

- **2** (cadeias de bolhas e cachos laranja): o contorno vermelho nos cachos é a única melhora que não piora nada; as bolhas da CP0031 (azul, ciano e branco) já seguem o *Gradius II*, e os anéis verdes dos casulos ficam escuros com as paletas novas. Não levado.
- **4** e **7** (bases verdes): a CP0031 já tem três tons por material (verde, verde-claro, branco), vários materiais na tela e frestas pretas entre os painéis, como a fortaleza do *Gradius II*. Um contorno escuro colorido custaria um dos três tons. A rampa verde-limão do rascunho foi reprovada.
- **5** (caverna azul): as listras onduladas do MSX já são faixas sólidas na CP0031; o contorno escuro custaria o azul médio ou o verde dos casulos.
- **6** (canos azuis): a CP0031 perdeu o branco dos reflexos; trocar o ciano pelo branco deixaria os canos no metal do *Gradius II* (branco, lilás, azul), mas tira o ciano que é a cara do campo no MSX. Fica para o dono decidir.

## O que falta

- Canhões do campo 1: precisam de dois pares de CHR na janela de OBJ do campo 1 (por exemplo de uma das páginas que a CP0043 liberou).
- Mira dos canhões: no MSX o cano segue o jogador (três posições); no port o cano fica parado para baixo (campo 2).
- Inimigos, chefes 3, 4, 5, 6, 8, 9 e 10 e imagens dos finais: dependem de CHR (acima).
- Campos 2, 4, 5, 6 e 7: ver a análise acima.
