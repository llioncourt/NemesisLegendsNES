# Arte do Nemesis e do Nemesis 2 no padrão Gradius II (agente arte-n1n2, 22/12/2026)

Decisão do dono em 22/12: no Nemesis e no Nemesis 2, tudo o que era arte do MSX convertida direto passa para o padrão do *Gradius II* do Famicom. O que já vinha de cartucho de NES (*Gradius II*, *Gradius* e *Life Force* americanos) fica como está.

## O que mudou

### Sprites do MSX (feito)

`Jogo/src/g2_sprites.py` redesenha cada sprite e cada objeto de caracteres do MSX antes de ele ser empacotado, com o método do kit de direção de arte de outubro (`convert_msx.py`), medido em 565 quadros do *Gradius II*:

- a silhueta e o tamanho de cada quadro do MSX ficam pixel a pixel (o canal alfa volta igual, então máscaras de colisão e auditorias de silhueta leem os mesmos pixels);
- uma rampa do *Gradius II* por objeto: tinta quente contra tinta fria (branco e cinza neutros) escolhe P1 20/27/16 ou P0 20/22/02, as duas paletas de sprite que o *Gradius II* usa em 72 % das naves e que já são as duas primeiras paletas de sprite de todo voo deste cartucho; os orgânicos magenta usam a rampa de carne 36/24/04 onde a paleta do voo a tem;
- tons: o escuro é um contorno colorido em volta de toda a massa e o detalhe interno do MSX (buracos pequenos, tinta mais escura); o médio é o corpo; o claro fica no centro de cada massa e na tinta mais clara do MSX; traços de 1 pixel ficam no médio; as proporções seguem as das naves do *Gradius II* (46 % escuro, 23 % claro);
- os quadros de um mesmo objeto podem dividir uma rampa (grupos), e as variantes de cor de um mesmo desenho (por exemplo o espiral vermelho escuro, vermelho e vermelho claro da fase 5) se separam pelo peso de claro e escuro, que segue o brilho da tinta do MSX;
- cada peça 8x16 que o empacotador guardava uma vez (ou uma vez a menos de espelhamento) é redesenhada uma vez só, pela maioria de suas cópias, e uma peça que duas fases dividem fica com um desenho só. Por isso nenhuma fase usa mais padrões de sprite do que a conversão direta.

Onde entra:

| Capítulo | Fase (sala) | Objetos do MSX redesenhados | Arquivo |
|---|---|---|---|
| Nemesis | 2 (sala 1) | três poses das naves que perseguem a altura do jogador | `stone_field.py` |
| Nemesis | 3 (sala 2) | dois sprites do enxame e as duas naves móveis de 32x32 | `moai_waves.py` |
| Nemesis | 4 (sala 3) | naves que perseguem a altura, formação antes do Big Core, cinco canhões, dois projéteis | `stage4.py` |
| Nemesis | 5 (sala 4) | naves que perseguem a altura, garras, tiro mirado, espiral (três cores), inimigo de três peças, formas separadas, canhões de caveira que sobem | `stage5.py` (`fifth_art`) |
| Nemesis | 7 (sala 6) | cérebro, filhotes, sprite do gerador, as duas escotilhas de 32x32 | `stage7.py` |
| Nemesis | 8 (sala 7) | filhotes | `stage8.py` |
| Nemesis 2 | planeta 1 (sala 12) | inimigos do MSX do planeta (a fila do seeker inclusive) | `planet_one.py`, `build.py` |
| Nemesis 2 | planeta 2 (sala 14) | órbita, deriva, tiro e as duas figuras de poder | `planet_two.py` |
| Nemesis 2 | planeta 3 (salas 16 e 18) | laço, porta, talo, filhotes | `planet_three.py` |
| Nemesis 2 | planeta 4 (sala 19) | seeker, órbita, rochas, labaredas, filhotes, drones do chefe | `planet_four.py` |
| Nemesis 2 | planeta 5 (sala 21) | órbita, laço, voador, esporos e estilhaços (quatro cores cada) | `planet_five.py` |
| Nemesis 2 | planeta 6 (sala 23) | os três tipos de inimigo do MSX da fase | `planet_six.py` |
| Nemesis 2 | planeta 7 (sala 26) | órbita, seeker, cargas, bloco, recompensa, portas, trava, escotilhas, tiro, naves da escotilha | `planet_seven.py` |
| Nemesis 2 | mundo natal (sala 27) | tiros do núcleo nas seis cores | `homeworld.py` |

As fases 2 e 4 entraram na CP0034 com aprovação do dono e continuam byte a byte iguais (chamadas com `shade=False`, sem o peso por variante, que veio depois).

### Auditorias

- `scene_audit.py`: a fase 2 exigia o verde do TMS na paleta de sprite 3. Agora confere a regra nova: as naves que perseguem a altura usam a paleta 0 e ela é 20/22/02.
- `stage5_audit.py`, `stage7_audit.py`, `stage8_audit.py`: refazem a arte do MSX por conta própria e comparam cor por cor com a ROM. Continuam refazendo do cartucho do MSX, mas comparam depois de aplicar o mesmo redesenho do build (`fifth_art` e `restyle_art` com a mesma paleta).
- As auditorias de silhueta e colisão (fases 2, 3, 4, 5, 7, 8 e Nemesis 2) não mudaram: os pixels opacos são os mesmos.

### Cenário (preparado, desligado)

`Jogo/src/g2_fields.py` aplica aos campos do Nemesis o mesmo método aprovado no campo 1 do Salamander (`latis_style.background_art`): cada cor do MSX vai para o seu lugar na rampa de três tons do material, a borda de cada massa leva o escuro do material, vários materiais dividem uma paleta, as estrelas ficam na paleta do painel e cada caractere do MSX ganha um padrão só. `assets.first_nemesis` usa esse caminho para os campos listados em `FIELDS`, e `stage4_audit.py` acompanha a mesma regra.

`FIELDS` está vazio. As configurações prontas estão em `TRIAL`:

- campos 1 e 4 (rocha vulcânica e floresta): rocha 36/26/16 com luz clara onde o MSX clareia, árvores 2A/1A com borda 0A, e uma paleta mista onde rocha e árvore se encontram. Comparado à CP0031, o campo 1 passa de 245 para 154 registros de coluna diferentes, mas de 78 para 85 padrões de fundo (o campo 4, de 73 para 79). Com esses padrões a mais, sobram menos células livres nos campos de voo, que o build empresta ao Nemesis 3 (`latis_fields.field_spares`), e as legendas do RC-764 deixam de caber: o build para em `RC-764 caption glyph allocation`. Para ligar o campo 1 é preciso devolver ao Nemesis 3 4 pares 8x16 vazios (8 células) em outro lugar; o campo 4, mais 3 pares. Medido: sem a luz clara (36) e sem a borda das árvores o campo 1 cabe em 78 padrões, mas o resultado fica perto demais da CP0031 para valer a troca.
- campos 2, 5, 7 e 8: rascunhos (pedras, ossos, cristal, canos do forte). O campo 2 cai de 29 para 26 padrões, o 5 de 58 para 52, o 8 fica em 129, o 7 sobe de 186 para 188. Não passaram por build nem por aprovação.

O rascunho anterior (`g2_terrain.py`, uma rampa por bloco de 16x16) saiu do repositório: tingia cada bloco com uma rampa só e apagava os materiais menores, o mesmo defeito reprovado no Salamander.

## Inventário sala por sala

Salas na numeração do build (`rooms`): 0 a 11 são os 12 mapas do Nemesis, 12 a 27 os 16 do Nemesis 2. "Feito" quer dizer redesenhado no padrão Gradius II nesta branch.

| Sala | Campo | Cenário do MSX (onde o build converte) | Sprites e objetos do MSX | Estado |
|---|---|---|---|---|
| 0 | Nemesis 1 | rocha e floresta, `assets.first_nemesis` > `encode_background` | nenhum (inimigos de Gradius II e Gradius) | cenário pronto em `g2_fields.TRIAL[1]`, desligado por falta de CHR |
| 1 | Nemesis 2 | pedras e colunas vermelhas, idem | 3 naves que seguem a altura, `stone_field.tracker_frames` | sprites feitos (CP0034); cenário rascunho |
| 2 | Nemesis 3 (moais) | ilhas, `moai_art.moai_field` (moais já são de Gradius II) | enxame e naves móveis, `moai_waves.source_art` | sprites feitos |
| 3 | Nemesis 4 | rocha e plantas, `encode_background` | naves, formação, canhões, tiros, `stage4.source_art` | sprites feitos (CP0034); cenário pronto em `TRIAL[4]`, desligado |
| 4 | Nemesis 5 | ossos, `encode_background`; instalações, `stage5.compile_background` | `stage5.flying_art` e `guns_art` | sprites feitos; cenário e instalações faltam |
| 5 | Nemesis 6 | céu (estrelas) | nenhum (tentáculos de Gradius) | nada a fazer |
| 6 | Nemesis 7 | cristal e treliça, `encode_background` | cérebro, filhotes, escotilhas, `stage7.artwork` | sprites feitos; cenário rascunho |
| 7 | Nemesis 8 | fortaleza, `encode_background`; painéis, `flight_finale.compile_fortress` | filhotes, `stage8.source` | sprites feitos; cenário e painéis faltam |
| 8 a 11 | bônus | pedras e blocos coloridos, `encode_background` | nenhum | faltam |
| 12 | Nemesis 2, planeta 1 | `sequel.sequel_world` e `planet_colors.field_pages` | `planet_one.drawings`; núcleo do chefe em `sequel_core.py` | sprites feitos; cenário e chefe faltam |
| 13, 15, 17, 20, 22 | interior do chefe | `sequel_world` > `encode_background` | nenhum próprio | cenário falta |
| 14 | planeta 2 | `planet_two.terrain` (`field_pages`) | `planet_two.wave_art`; nave-mãe em `planet_two_boss.py` | sprites feitos; cenário e chefe faltam |
| 16, 18 | planeta 3 e retorno | `planet_three.compile_ruins` (`field_pages`) | `planet_three.compile_ruins` | sprites feitos; cenário falta |
| 19 | planeta 4 | `planet_four.compile_factory` (`field_pages`) | `planet_four.compile_factory` (drones inclusive); chefe em `factory_boss_art` | sprites feitos; cenário e chefe faltam |
| 21 | planeta 5 | `planet_five.compile_fifth_planet` (`field_pages`) | idem | sprites feitos; cenário falta |
| 23 a 25 | planeta 6 e retornos | `planet_six.compile_crystals` (`field_pages`) | `planet_six.compile_crystals` | sprites feitos; cenário falta |
| 26 | planeta 7 | `planet_seven.compile_seven` (`field_pages`) | `planet_seven.actor_art`; casco da fortaleza | sprites feitos; cenário e casco faltam |
| 27 | mundo natal | `homeworld.compile_homeworld` (`field_pages`) | `homeworld.compile_homeworld` | sprites feitos; cenário falta |

## Como foi provado

- Build completo com todas as auditorias passando na branch `vrc7/arte-n1n2`.
- Contagem de padrões de sprite antes e depois por fase (pares 8x16 diferentes, sem juntar espelhos): 2 (24 e 24), 3 (30 e 30), 4 (48 e 48), 5 (107 e 107), 7 (73 e 73), 8 (54 e 54). No Nemesis 2 o build passa sem estourar nenhuma folha de sprite (cada empacotador para se faltar par).
- Fases 2 e 4: as três páginas de CHR de cada fase são idênticas às da CP0034.
- Imagens de aprovação (ANTES na CP0031, DEPOIS nesta branch, mesmo quadro do ares_sf): `APROVAR_parte2_nemesis_fases3_5.png` (fase 5 quadro 1080, fase 3 quadro 1110) e `APROVAR_parte3_nemesis2_planeta1.png` (planeta 1, quadros 4350 e 4110). A parte 1 (fases 2 e 4) foi aprovada e entrou como CP0034.
- `tools/ares_smoke.py` nas 22 salas mexidas (Nemesis 1, 2, 3, 4, 6, 7 e as 16 do Nemesis 2), ROM 893cbe46: todas passam (sem tela congelada, sem volta ao título, sem escrita descontrolada na PPU). Dos 66 quadros (300, 1200 e 2399 de cada sala), 63 são idênticos pixel a pixel aos da CP0030; os outros 3 (planetas 4, 5 e 6 do Nemesis 2, quadro 2399) diferem só nos inimigos do MSX redesenhados (126 a 141 pixels). O jogo roda igual. Caminhos em `/home/claude/evidencia/arte-n1n2/` (privado).
- `NL_G2_GALLERY=pasta` no ambiente do build grava, para cada conjunto redesenhado, uma folha com o original do MSX, a conversão direta e o redesenho.

## O que ficou faltando

- Cenário do Nemesis e do Nemesis 2 (salas 0 a 27): só o campo 1 e o 4 têm configuração aprovável, e falta espaço de CHR para ligá-los. O cenário do Nemesis 2 passa por `planet_colors.field_pages` e pelos módulos de cada planeta, e ainda não tem configuração.
- Objetos de fundo do MSX desenhados durante o voo: as instalações da fase 5 (`stage5.compile_background`), os painéis do forte da fase 8 (`flight_finale.compile_fortress`) e as células destrutíveis da fase 7.
- Chefes do MSX no Nemesis 2: o núcleo do primeiro planeta (`sequel_core.py`), a nave-mãe (`planet_two_boss.py`), o chefe da fábrica (`planet_four.factory_boss_art`) e o casco da fortaleza do planeta 7 (`planet_seven.py`).
