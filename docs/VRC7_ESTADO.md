# Linha VRC7 (branch vrc7-n8): estado e como continuar

Desde 16/12/2026 o projeto segue a ROM VRC7 do Codex (mapper 85, EverDrive N8 original), no lugar da linha MMC5 do `main`. As escolhas da branch de nave, música e mapper valem no lugar das decisões de 28/10. Os checkpoints continuam a numeração do projeto.

## Checkpoints desta linha

| Checkpoint | Commit | ROM (sha256) | O que mudou |
|---|---|---|---|
| Base do Codex | `ec2e922` | `504dbf6e…` | Última ROM do Codex, recompilada aqui idêntica byte a byte |
| CP0027 | `e52ec50` | `23b10a58…` | Salamander e Nemesis 3 em Chapters e no Stage Select, lançamento imediato |
| CP0028 | `f730dae` | `6fb5cc53…` | `lat_film_get` passa a devolver N e Z do byte lido. Todas as imagens de filme do Salamander e do Nemesis 3 travavam o jogo escrevendo na PPU sem parar |
| CP0029 | `7e8b9ea` | `6fb5cc53…` (mesma ROM) | Correção do vendor versionada, teste rápido no ares_sf e este documento |
| CP0030 | `2cd5e65` | `41cd23a8…` | Silicon Forge também dentro do Salamander e do Nemesis 3, pelo Konami Code |
| CP0031 | `ca99d2c` | `ff2afe19…` | Trocas de CHR por faixa dentro do apagamento horizontal: somem as linhas pontilhadas nos campos do Nemesis 3 e nos filmes do Salamander e do Nemesis 3 |
| CP0032 | `42d46fc` | `f8de786e…` | Passos da nave calculados por eixo (duas rampas de 32 entradas no lugar de quatro tabelas de 128): o banco 36 passa de 12 para 452 bytes livres, com o movimento idêntico |
| CP0033 | `44fd1dd` | `80fa5c69…` | Campo 1 do Salamander no padrão Gradius II: rocha com luz rosa-clara no meio de cada célula, corpo salmão e borda vermelho-escura, rachaduras do MSX mantidas (aprovado pelo dono; detalhes em `docs/vrc7/arte-sal.md`) |
| CP0034 | `5c9e52c` | `ccc182c5…` | Fases 2 e 4 do Nemesis: as naves que seguem a altura da nave ficam na rampa azul 20/22/02, a formação antes do Big Core, os cinco canhões do vulcão e os tiros vão para as rampas P1 e P0 do Gradius II (aprovado pelo dono; detalhes em `docs/vrc7/arte-n1n2.md`) |
| CP0035 | `e3f63f4` | `44bffe35…` | Fases 3, 5, 7 e 8 do Nemesis: inimigos do MSX no padrão Gradius II (aprovado pelo dono) |
| CP0036 | `3703235` | `893cbe46…` | Nemesis 2: inimigos do MSX dos sete planetas e do mundo natal no azul de três tons do Gradius II (aprovado pelo dono) |
| CP0037 | `8efe87a` | `f4918650…` | Campo 3 do Salamander: luz nas dobras das paredes de carne e contorno vermelho (aprovado pelo dono) |
| CP0038 | `8ae9c40` | `cc2a98c2…` | Campo 1 do Nemesis 3: sóis laranja com redemoinhos vermelhos, luz no centro e coroa de chamas (aprovado pelo dono). A faixa 10 passa a começar numa página com tile 0 vazio em todos os campos: some a linha pontilhada logo acima do painel, que existia no campo 6 desde a CP0030 |
| CP0039 | `7f2a703` | `43954d01…` | Formações do primeiro Nemesis tiradas do MSX nas fases 1 e 2: filas de 6 na altura e no ritmo do MSX, andarilhos e saltadores da fase 1, entradas 8 px à direita como no MSX (detalhes e tabela MSX x cartucho em `docs/vrc7/n1-formacoes.md`). Canhões, escotilhas, lançadores, o par e a fila da fase 1 e os prêmios do bônus esperam espaço de CHR. Na fase 1 com tiro, os quadros perdidos sobem de 18,4% para 25,2%, todos no trecho que agora tem os grupos do MSX |
| CP0040 | `ebf3ec3` | `ecfb6e54…` | Partituras FM guardadas como fichas por banco (73 414 para 47 962 bytes), banco 3 com 376 bytes livres, rabo do banco 42 em $DAA0 (517 livres para o Silicon Forge), 25 269 bytes de dados livres. As 50 músicas fazem as mesmas escritas de som, tique a tique, que na CP0039 (conferido também pelo coordenador em 400 tiques); detalhes em `docs/vrc7/espaco.md` |
| CP0041 | `5e4b78a` | `2fbe906f…` | Tela única com o painel do Gradius II nos quatro capítulos (vidas e medidor na linha 224, 1P e HI SCORE na 232). No Salamander e no Nemesis 3 o chão continua até a linha 207 como enfeite, rolado por um segundo corte; os campos verticais mostram o mapa até a 207 (aprovado pelo dono; detalhes e pendências em `docs/vrc7/tela.md`) |
| CP0042 | `c9fc6b4` | `e0356c4e…` | Inimigos nativos do Nemesis 3 (48 desenhos dos campos 1, 3 e 5 a 10) nas três cores do Gradius II, a mesma regra dos inimigos do Nemesis (aprovado pelo dono; detalhes em `docs/vrc7/arte-n3.md`). Os redesenhos dos campos 2 a 11 do Nemesis 3 ficam desligados: nenhum ganhou da CP0031 no mesmo quadro |
| CP0043 | `4db66f7` | `9317162c…` | Páginas de CHR 29 e 65 livres: os jogos de sprites das fases 5 e 7 guardam os sprites próprios numa página só. Fases idênticas na imagem e no som; duas imagens aproximadas do Nemesis 3 mudam menos de 0,03% (detalhes em `docs/vrc7/espaco.md`) |
| CP0044 | `e0f547d` | `d7bf0151…` | Painel do Salamander e do Nemesis 3 nas linhas 224 e 232 como no Nemesis; nos campos verticais do Salamander os inimigos vão até a borda da tela (aprovado pelo dono); placar do Salamander com os pontos do MSX (100 por inimigo para quem atirou, 500 por cápsula, 10 000 por chefe, 50 000 pelo núcleo do campo 7), conferidos pela auditoria contra o MSX |
| CP0045 | `73a911e` | `b2eb03d6…` | Banco 33 vira LATIS_ARMS_BANK, 8 KiB de código para as armas do Salamander (ROM igual byte a byte até aqui); nos campos verticais do Salamander também os tiros, as partes de chefe e os itens escondidos vão até a borda (aprovado); vida extra do MSX a cada 100 000 pontos (aprovado); canhões do campo 2 do Salamander com o desenho do MSX no lugar do lixo azul que o dono viu (o erro vinha da base do Codex; os do campo 1 ainda pedem 2 pares de CHR) |

## Como compilar fora do Windows

O build (`Jogo/src/build.py`) lê arquivos privados que o `.gitignore` deixa fora do repo público. Na sessão de 22/12 eles vieram destas fontes:

| Caminho no projeto | Origem |
|---|---|
| `config/corpus.json` | Drive, pasta sincronizada `01/NemesisLegacy/config` |
| `BaseMSX/ROMs`, `BaseNES/ROMs` | As 7 ROMs do corpus, pelo sha256 (pacotes privados antigos, pasta `private_sources`) |
| `BaseNES/Audio/Original/nes-gradius-cda334d473ae84fb/comandos/cmd-XX.apu.gz` | Drive, mesma pasta. São os 18 registros que `field_effects.sounds` usa como prova |
| `BaseMSX/ReverseEngineering/<id>/ranges.json` | Drive, mesma pasta (4 arquivos, um por jogo de MSX) |
| `Jogo/referencia/V5/...`, `Jogo/referencia/Audio/Konami Game Collection Vol 3.rom`, `Jogo/referencia/silicon_forge_logo.png` | Drive, `NemesisLegacy/Jogo/referencia` |
| `vendor/msx-*` | Os commits fixados em `config/dependencies.lock.json`, obtidos com `git fetch` do commit (o proxy daqui bloqueia o codeload) |
| `vendor/nes-gradius/games/gradius/src/render/nespalette.js` | Drive, `NemesisLegacy/vendor/nes-gradius` |
| ROM de cada jogo de MSX dentro de `vendor/msx-<jogo>/` com o nome do Makefile, e `vendor/NEMESIS2_DISAM/nemesis2.rom` | Cópia das ROMs do corpus, como faz `tools/msx.py` |
| asm6f | Fonte público `github.com/freem/asm6f` (1.6 + f003, a mesma versão do `asm6f_64.exe`), compilado com gcc. O build usa a variável `ASM6F` fora do Windows. O Wine não roda neste ambiente |

Depois disso:

1. `python tools/vendor_patches.py` aplica a correção local do `graficos.py` (o build se recusa a rodar sem ela).
2. `python tools/extrair_assets_rom.py` refaz `BaseMSX/AssetsROM` e `BaseNES/AssetsROM` a partir das ROMs. Na primeira vez, rode antes `python tools/asset_nes_boss_layers.py nes-salamander-a606c6c4c6d81b72`, porque a etapa das ondas de fogo do Life Force lê esse índice antes de ele ser gerado. A verificação final do extrator pede arquivos de `Comparacao/`, que o build não usa.
3. `ASM6F=<asm6f> python -B -X utf8 Jogo/src/build.py`. Com `NL_KEEP_TEMP=<pasta>` o build guarda os `.inc` gerados e a listagem do asm6f.

Python 3.13 com numpy 2.2.6, Pillow 11.3.0, py65 1.2.0 e z80dis 1.0.6 gera a mesma ROM que o Python 3.12 portátil do Windows.

## Teste rápido no ares_sf

`python tools/ares_smoke.py ROM PASTA` abre o Silicon Forge pelo Konami Code, liga a invencibilidade, entra em cada uma das 46 salas pelo Stage Select e voa 2400 quadros atirando. Ele marca tela congelada, escrita descontrolada na PPU e volta ao título. Na ROM do CP0028, as 46 salas passaram.

O ares_sf deve ser compilado com `CORES="fc;md"`: a versão de 19/12 chama `ares_sf_md_reset` e não linka só com o núcleo do Famicom.

## Arte aprovada em 22/12 (CP0033 e CP0034)

O dono aprova cada parte por uma imagem limpa de ANTES e DEPOIS no mesmo quadro do jogo (`/home/claude/qa/aprovar.py` no ambiente de trabalho; as imagens ficam fora do git porque mostram arte dos cartuchos). Folhas com recortes e galerias foram recusadas por excesso de informação.

Conferência da CP0034 no ares_sf: campo 1 do Salamander idêntico à ROM aprovada; Nemesis 2 (fase 1) idêntico à CP0030; Nemesis 3 (campo 1) idêntico à CP0032 a menos da borda do corte do painel; fases 2 e 4 do Nemesis idênticas à CP0030 nos quadros 300, 1200 e 2399, antes de os sprites mudados aparecerem. `g2_terrain.py` (restilo de cenário do Nemesis e do Nemesis 2) entrou desligado: nenhuma sala listada, porque as tentativas por bloco perderam para a CP0031.

## Espaço no banco 36 (CP0032)

As tabelas `lat_dx_lo/hi` e `lat_dy_lo/hi` (4 x 128 bytes, índice velocidade x 16 + bits do controle) vinham dos vetores do MSX multiplicados por 4 + velocidade. Esses vetores são separáveis: o passo horizontal só depende dos bits direita e esquerda, e o vertical só de baixo e cima, com o mesmo valor na diagonal. `lat_move_pilot` agora lê uma rampa de 32 entradas por eixo (`lat_mx_lo/hi`, índice velocidade x 4 + os dois bits do eixo), e os dois eixos usam a mesma rampa. O build confere as 8 velocidades x 16 combinações do controle contra os vetores do MSX e para se alguma diferir. A velocidade nunca passa de 7: o Salamander para em 7, o Silicon Forge usa `speed & 7` e o teto do Nemesis 3 (`gofer_gear_caps`) é 7.

Prova no ares_sf: nos campos 1 e 3 do Salamander e no campo 1 do Nemesis 3, quadros 300, 1200 e 2399 idênticos à CP0031, com uma exceção de 8 pixels na linha 169 do campo 3 (a borda do corte do painel, que dependia de poucos ciclos). Os quadros perdidos não mudam: 268 no campo 3 nas duas ROMs, e a DMA de sprites cai nos mesmos quadros. O teste rápido passou nos 7 campos do Salamander e em 3 do Nemesis 3.

## Linhas pontilhadas nos campos e nos filmes (CP0031)

Causa: a interrupção de cada faixa trocava as quatro páginas de CHR do fundo ($A000, $A010, $B000, $B010) já dentro da primeira linha da faixa. Essa linha saía em parte com as páginas da faixa anterior, e o lixo formava as linhas pontilhadas que atravessavam a tela. No Nemesis 3 havia ainda um segundo atraso: `gofer_wr_vblank` enviava o texto do painel antes de ligar o contador, então quando havia texto pendente todas as faixas atrasavam.

Correção:

- O contador liga sempre no mesmo instante do vblank. O texto do painel vai depois.
- Cada interrupção de faixa vem duas linhas antes da faixa. A rotina espera um tempo fixo e faz as quatro escritas de CHR em pares `lda`/`ldy` seguidos de `sta`/`sty`, dentro do apagamento horizontal anterior à faixa. Isso vale para os campos (`gofer_wr_raster`) e para os filmes (`lat_film_raster`, com os atrasos de `latis_story.film_cues`).
- O rodapé do painel mantém a linha de antes: o latch da décima faixa passa a 238.
- No Nemesis 3, `gofer_wr_vblank` grava, uma vez por quadro, a página do baralho da faixa (campo ou arena) nas quatro leituras da rotina, que roda da WRAM. Assim há uma cópia só das escritas, e o código cabe no banco 35, que termina em $DFDC, 4 bytes antes do rabo de dados.

Prova, com o log de E/S do ares_sf (`ARES_FC_IOLOG`), contando só as escritas que mudam a página:

| Onde | CP0030 | CP0031 |
|---|---|---|
| Campo 3 do Nemesis 3, quadros 400 a 1200 | 11,0% no apagamento (pontos 249 a 324), 64,2% no meio da linha | 96,2% no apagamento, 3,4% nos dois tiles da borda direita, 0,3% nos dois primeiros tiles da linha seguinte |
| Abertura do Nemesis 3, 2400 quadros | 5,0% no apagamento, 90,5% no meio da linha | 58,9% no apagamento, 28,1% nos dois primeiros tiles da linha seguinte, 12,9% no meio da linha |

Nas capturas dos mesmos quadros, as linhas pontilhadas somem no campo e na abertura. O que fica no campo 3 é arte do MSX: os trilhos azuis existem no original. Nos filmes ainda sobram escritas fora do apagamento; nas 24 imagens da abertura conferidas elas caem em linhas pretas, mas o acerto fino do tempo dos filmes continua pendente. O teste rápido passou nas 7 salas do Salamander e nas 11 do Nemesis 3. As capturas ficam fora do git porque mostram arte dos cartuchos.

## Silicon Forge no Salamander e no Nemesis 3 (CP0030)

`lat_forge_keys` (banco 36) confere o Konami Code no laço `lat_frame`. `late_forge_open` (banco 3, compartilhado) guarda a sala em `forge_late_room` ($07FA), refaz o mapa do kernel de voo como `start.asm` ($E000 = $C0, $8010 = 4), carrega a sala 0 sem mostrá-la e abre a COMMAND MENU. `forge_resume`, `forge_back` e `forge_retry` voltam para a sala guardada pelo `forge_launch_room`, sem zerar o inventário. STAGE SELECT, CHAPTERS e TITLE apagam `forge_late_room`. O PRG está no limite: com o rabo do banco 42 em $D8A0, sobram poucos bytes em todo o cartucho.

## Decisão de 22/12: padrão Gradius II em tudo

O dono confirmou que a direção de arte de 28/10 vale também nesta linha: redesenhar no estilo do *Gradius II* do Famicom tudo o que hoje é arte do MSX convertida direto (boa parte do *Nemesis 2*, o *Salamander* e o *Nemesis 3*) e usar o mesmo painel, placar e altura de campo nos quatro capítulos. A nave, a música e o mapper continuam os do Codex.

Decisão de 22/12 à tarde (opção C, sobre a montagem `salamander_opcoes_tela.png`): no Salamander (mapas de 168 linhas) e no Nemesis 3 (176 linhas), a tela fica igual à do Nemesis, campo de 208 linhas e painel embaixo, sem faixa preta. As linhas que faltam continuam o teto e o chão só como enfeite; a área onde a nave voa continua a do MSX.

O que isso exige, medido no CP0031:

- Espaço de código: o banco 36 (kernel do Salamander e do Nemesis 3) tinha 12 bytes livres (452 desde a CP0032), e o armazenamento de dados não tem nenhum trecho livre de 16 bytes.
- Um segundo corte de tela: o enfeite precisa rolar junto com o campo (rolagem X própria) e o painel não, então são dois cortes por quadro (fim do campo e começo do painel).
- Placar: o Salamander e o Nemesis 3 portados só contam vidas (`lat_lives`); não existe pontuação. O placar pede a regra de pontos do MSX, tirada do desmonte.

Compressibilidade dos dados do PRG no CP0031 (zlib nível 9 sobre os bytes finais, teto do que um descompressor 6502 consegue):

| Dados | Bytes | zlib |
|---|---|---|
| Arranjos KGC (música FM) | 41 412 | 30% |
| Música dos capítulos | 32 002 | 39% |
| Imagens de cinema do Nemesis e do Nemesis 2 | 36 616 | 38% |
| Briefings | 12 352 | 41% |
| Filmes do Salamander | 9 511 | 33% |
| Grades dos campos do Nemesis 3 | 22 427 | 71% |

As imagens de cinema, os briefings e os filmes são lidos uma vez por exibição, então são os primeiros candidatos a compressão.

Experimento da opção C no Salamander (branch `vrc7/tela-c`, não integrada): três constantes (`lat_field_rows` 26, latch do corte 27, 25 linhas até o pé da janela) já põem o medidor na posição do Nemesis e mostram mais 5 linhas do mapa, sem gastar bytes. Nos campos horizontais essas linhas ficam fora do mapa e saem pretas; o enfeite precisa de um segundo corte com rolagem X própria, que pede código no banco 36. No campo 1, as amostras a mais elevam os quadros sem DMA de sprites (quadro perdido) de 182 para 215 em 1 297. Medição à parte: a CP0031 já perde 14% dos quadros nesse campo, o que vale investigar.

No banco 36, o código frio (início do capítulo, preparo de objetos, exibição de filmes) soma uns 940 bytes, e as tabelas de direção `lat_dx`/`lat_dy` ocupam 512. Para tirar código dali é preciso um banco com espaço mapeado na hora certa, e o código movido não pode trocar `$9000` enquanto roda nessa janela.

Os rascunhos de arte Gradius II da tarde de 22/12 (`vrc7/arte-sal`) foram reprovados na comparação. Eles tingem cada bloco de 16x16 com uma rampa só e perdem os materiais menores: no campo 4, os dutos azuis e as luzes vermelhas viraram verde. O redesenho precisa manter mais de um material por bloco.

Medição da ROM do CP0030:

| Item | Valor |
|---|---|
| PRG | 512 KiB, máximo do VRC7. Sobram 377 bytes no fim dos bancos. O zlib reduz o PRG a 274 553 bytes, então há redundância nos dados |
| CHR | 256 KiB, máximo do VRC7. 16 384 tiles, 11 889 diferentes, 637 em branco, nenhuma página de 1 KiB repetida |

Ordem de trabalho:

1. Inventário de todos os gráficos do cartucho por capítulo, com a origem de cada um (NES ou MSX convertido) e a lista do que precisa de redesenho.
2. Espaço: compressão dos dados de cenário no PRG e reaproveitamento dos tiles repetidos no CHR, sem mudar o que aparece na tela, provado pelas auditorias do build e pelo teste rápido.
3. Painel, placar e altura de campo únicos nos quatro capítulos, com o painel do *Gradius II*.
4. Redesenho por capítulo no guia de estilo do *Gradius II* (paletas de sprite 20/22/02, 20/27/16, 20/12/16; três tons por objeto; contorno escuro colorido; sem antisserrilhado). Os lotes já feitos na linha MMC5 (pacote de estado de 29/10) servem de base para o *Nemesis 3* e para os objetos de NES.

## O que falta, em ordem

1. **Formações do primeiro Nemesis.** O LEIA-ME do Codex registra que faltam formações inimigas e encontros intermediários. É preciso comparar a tabela de ondas do MSX, fase a fase, com o que o cartucho já monta.
2. **Espaço no cartucho.** Pré-requisito do painel único e do redesenho: o PRG não tem mais nenhum fragmento livre de 16 bytes (tirar o rabo de 32 bytes do banco 35 já esgota o armazenamento).
3. **Painel, placar e altura de campo únicos**, incluindo a faixa preta embaixo do campo do Salamander.
4. **Redesenho no padrão Gradius II.** Em 22/12 as frentes em paralelo pararam no limite semanal de uso antes de entregar. Ficaram rascunhos não verificados nas branches `vrc7/arte-n1n2` (`g2_terrain.py`, restilo de terreno do Nemesis e do Nemesis 2) e `vrc7/arte-sal` (`latis_style.py`, tinta Gradius II dos campos do Salamander, com o voto de um padrão por caractere do MSX para não gastar tiles).
5. **Teste no N8 físico:** taxa de quadros, áudio do VRC7 e save. Só o dono pode fazer. Na CP0031 a espera fixa de cada faixa custa uns 410 ciclos por quadro no Nemesis 3; vale observar se alguma cena carregada passou a perder quadro.
