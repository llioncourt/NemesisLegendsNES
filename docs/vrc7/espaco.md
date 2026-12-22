# Espaço no cartucho (agente espaco)

Frente que libera espaço no cartucho sem mudar o que o jogo mostra ou faz, para que as outras frentes (painel único, redesenho no padrão *Gradius II*, formações do primeiro *Nemesis*) tenham onde trabalhar. Branch `vrc7/espaco`, sobre a `vrc7-n8` (CP0039).

## Resultado

Medido no build, campo `prg_space` de `Jogo/build/verificacao.json` (novo, ver abaixo), e no fim de cada banco da ROM.

| Onde | CP0039 | vrc7/espaco | Meta |
|---|---|---|---|
| Dados (janelas de dados e rabos reservados em bancos de código) | 474 bytes no banco 34 e sobras de poucos bytes | 25 269 bytes | 24 KiB (24 576) |
| Banco 3 (residente em $8000), livre no fim | 9 | 376 | 256 |
| Banco 42 (Silicon Forge), código livre antes do rabo | 5 | 517 | 512 |
| Banco 4 (kernel de voo em $A000) | 91 | 91 (não mexido, ver abaixo) | 256 |
| Banco 36 (kernel do Salamander e do Nemesis 3) | 452 | 452 (trabalho do coordenador, CP0032) | 512 |
| CHR, páginas de 1 KiB livres | 0 | 2 (29 e 65, CP0043) | 16 |

Os dados livres ficam em três blocos grandes (bancos 32 e 33 inteiros, 5 760 bytes do banco 34 antes do código auxiliar do Nemesis 3) e no rabo do banco 31. O banco 33 depois virou banco de código (`LATIS_ARMS_BANK`, seção no fim).

## O que mudou

### Música FM em tokens por banco

As 106 vozes dos arranjos SCC+ (eventos de 4 bytes: duração, nota, instrumento e volume, ruído) e as 187 vozes do Nemesis 2 e do Salamander (eventos de 2 bytes: duração e nota) passam a morar em bancos de partitura. Cada banco começa com uma tabela de eventos:

- `$C000+t` duração, `$C100+t` nota e, nos bancos SCC+, `$C200+t` instrumento e volume e `$C300+t` ruído, para os tokens `t` de 1 a 254 (os 254 eventos mais usados das vozes daquele banco);
- `$C000` guarda o passo de um evento literal (1 + largura), `$C0FF` é 0 (o token `$FF` não tem duração) e `$C100` é `$80` nos bancos de quatro páginas e 0 nos de duas.

Na voz, cada byte é um token (1 a 254), `$FF` seguido de um evento literal (evento fora da tabela) ou `$00` seguido da palavra de controle de sempre (fim ou volta ao laço, chamada de frase em `$4000-$5FFF`, retorno `$0100`). As frases continuam como eram (uma por voz, um nível de chamada), agora fatoradas com custo de 1 byte por token. As vozes enchem um banco na ordem até 5 KiB e o resto da janela fica para os outros dados.

`fm_read_event` (banco 3) lê a tabela em vez do evento inteiro na voz. O caminho do token ficou mais curto que o antigo: o escape sai da própria tabela, o tipo do banco vem de `bit $C100` e o avanço é um `inc`. As partituras ocupavam 73 414 bytes e agora ocupam 47 962.

Arquivos: `Jogo/src/score_phrases.py` (`store_scores`, `read_lane`, `decode_lane` com tabela), `kgc_native.py`, `chapter_music.py`, `briefing_load.asm`, e os leitores das auditorias (`revision_audit.py`, `sequel_audit.py`) e do exportador de MP3 (`render_n8.py`).

### Tabela do triângulo

O período do triângulo para a nota `n` é o período do pulso para a nota `n+12` (mesma fórmula, metade da frequência do relógio). Uma tabela de pulso de 140 notas serve as duas, e `triangle_lo`/`triangle_hi` viram `pulse_lo+12`/`pulse_hi+12`. O build confere a igualdade das 128 notas. Libera 232 bytes no banco 3.

### Tabelas de um banco só fora do banco 3

Cinco tabelas do banco 3 eram lidas só por código de um banco trocável, e passam para esse banco: velocidades do canhão da fase 7 (`stage7.asm`, banco 56), máscaras do braço da fase 6 (`stage6.asm`, banco 55), paleta do final e colunas das deixas do Nemesis 2 (`ending.asm` e `sequel.asm`, banco 40) e topo da nave por sala (`ship_motion.asm`, banco 46). Os rabos dos bancos 40, 55 e 56 começam depois do código que cresceu. As auditorias das fases 4, 6 e 7 leem as tabelas no banco novo.

### Rabo do banco 42

O rabo de dados do banco 42 começa em `$DAA0` em vez de `$D8A0`: o código do Silicon Forge tem 517 bytes livres depois de `story_free_42`.

### Relatório de espaço

`verificacao.json` ganhou `prg_space`: bytes livres de cada janela de dados e de cada rabo, o intervalo entre o fim do código e o rabo de cada banco, e o trecho de `$FF` no fim de cada banco.

## Como foi provado

- Todas as auditorias do build passam (elas releem do cartucho cada voz de música e comparam com o original, nota a nota).
- Música, tique a tique: `tools/music_trace.py` executa a rotina `fm_score_step` do próprio cartucho num 6502 (py65) com as janelas do VRC7 e grava cada escrita na APU (`$4000-$4017`), na porta de som do VRC7 (`$9010/$9030`) e em `$E000`, com valor, por tique do sequenciador. As 50 músicas FM, 8 000 tiques cada, dão exatamente as mesmas escritas na CP0039 e na `vrc7/espaco`. Ciclos: 196,1 milhões na CP0039 e 191,7 milhões na `vrc7/espaco` somando as 50 músicas; o pior tique cresce em duas músicas (17 e 29 ciclos, eventos literais) e diminui ou fica igual nas outras.
- Quadros: `tools/ares_same.py` roda as entradas do `ares_smoke.py` nas duas ROMs, grava o hash de cada quadro e o áudio, e compara. Com entradas por quadro de vídeo, as diferenças são de tempo: linhas de lixo de raster em quadros pretos de transição, e quadro perdido em outro instante (na sala 0:0 a base perde o quadro 1917 e a nova não; daí em diante as entradas do robô caem em outro tique e o voo diverge). No modo `--ticks` a entrada segue as atualizações do próprio jogo (quadro com DMA de sprites) e a comparação é entre as imagens publicadas, com os quadros perdidos contados.
- Áudio: as amostras diferem pouco (fase), porque as escritas acontecem alguns ciclos antes ou depois; a sequência de escritas do VRC7 (valores e ordem) do registro de E/S do ares_sf é idêntica em todas as salas comparadas.

Resultado contra a CP0039 (2 400 quadros de voo por sala, `--ticks` nas três primeiras):

| Sala | Atualizações comparadas | Diferentes | Quadros perdidos (CP0039 / nova) | O que difere |
|---|---|---|---|---|
| 0:0 Nemesis, fase 1 | 1 990 | 4 | 409 / 410 | fase da explosão (a animação conta quadros de vídeo e os quadros perdidos caem 1 ou 2 quadros adiante) |
| 1:0 Nemesis 2, planeta 1 | 1 715 | 11 | 685 / 685 | idem |
| 2:0 Salamander, campo 1 | 2 293 | 3 | 107 / 107 | uma linha de raster |
| 3:0 Nemesis 3, campo 1 | (o kernel do Nemesis 3 escreve a OAM por `$2004`, sem DMA, então a comparação é quadro a quadro) | 21 quadros | | linha de lixo em quadros pretos de transição |

Teste rápido (`ares_smoke`) passa nas quatro salas. Evidência (privada): `/home/claude/evidencia/espaco/` (`musica_por_tique_CP0039_vs_espaco.txt`, `s6_ticks/`, `s6_frames/`, recortes `ticks_*.png` e `n3_frames_*.png`).

## O que ficou faltando

- Banco 4: o coordenador pediu para não mexer enquanto o agente das formações reescreve o banco.
- Banco 36: está com o coordenador (CP0032 tirou as tabelas de movimento da nave).
- CHR: ver a seção seguinte. A meta de 16 páginas não foi atingida.

## CHR

### Medição (build da `vrc7/espaco` sobre a CP0039)

O CHR tem 16 384 células de 8x8 e 11 885 padrões diferentes (634 células em branco). Mapa das páginas por quem as cria (linha do `build.py` ou módulo):

| Páginas | Conteúdo |
|---|---|
| 0-23 | Apresentação da V5 |
| 24-31, 64-71, 72-75 | Jogos de sprites das fases 5, 7 e 8 do Nemesis |
| 32-39 | Folhas da nave (horizontal 32-35, vertical 36-39) |
| 40-63 | Efeitos de chefe, pilotos ampliados, folhas do Nemesis 2, chefe do planeta 7 |
| 76-138 | Cenários do Nemesis e do Nemesis 2 (63 páginas) |
| 139-166 | Céus dos planetas, núcleos e nave-mãe do Nemesis 2 |
| 167-211 | Dissolução da fortaleza nas fases 7 e 8 (45 páginas, 8 passos por fase) |
| 212-216, 242, 250-252, 253-255 | Final do Nemesis, fonte do menu, pausa, campos extras, chefe da fábrica |
| 217-241 | Briefings do Nemesis 2 (25 páginas) |
| 243-249 | Big Core |

O atlas das histórias (cinema do Nemesis 2, Salamander e Nemesis 3, `cinema.PatternPages`) começa com 4 714 células livres espalhadas e recebe mais 940 células não usadas dos cenários. Consumo, na ordem do build: cinema do Nemesis 2 1 598; atores do Salamander 342; campos do Salamander ~574; arenas 417; filmes do Salamander 591; fontes das legendas do Nemesis 3 334; atores 116; equipamento 79; campos do Nemesis 3 1 504; arte final 6; legendas 27; estrelas 12; cartas de chefe 54. Termina com 0 células livres. As imagens da abertura, do epílogo e as cartas de chefe do Nemesis 3 (`gofer_tiles.NativePictures`) são aproximações que escolhem, no CHR inteiro, o tile mais parecido com cada tile do MSX e só alocam tiles exatos com o que sobra (hoje 0 a 54): qualquer mudança de arte em qualquer capítulo muda essas imagens.

Repetição: 699 alocações do atlas repetem um padrão que já existia (cinema do Nemesis 2 451, campos do Nemesis 3 78, atores do Salamander 73, legendas 63). No conteúdo fixo há 3 785 cópias: cenários 791, briefings 369, folhas de objeto do Nemesis 2 292, Big Core 191, fase 7 180, nave-mãe 179, pausa 174 (três cópias do painel com PAUSE em lugares diferentes), núcleos 172.

Experimentos com o alocador do atlas (repetindo as 65 alocações do cinema fora do build): busca com feixe de 128 em vez de 32 ganha 46 células; reservar antes um baralho comum com os padrões repetidos entre cenas piora (de 3 116 para 2 904 a 3 030 células livres).

### O que foi feito (branch `vrc7/espaco-chr`)

Os jogos de sprites das fases 5, 7 e 8 são cópias da folha da nave: a primeira e a quarta página já eram mapeadas para as páginas 32 e 35, e as células próprias da fase iam para os livres das páginas 33 (10 pares) e 34 (21 pares). `pack_actors` ganhou `prefer=`: o segundo jogo da fase 5 (19 pares próprios mais 2 carregados) e o primeiro da fase 7 (14 pares) passam a usar só a terceira página, e a segunda fica igual à 33. O build mapeia essas páginas para a 33 (mesmo caminho de `obj_page_map` das bordas), deixa as páginas físicas 29 e 65 vazias e fora do atlas e as lista em `chr_free_pages` do `verificacao.json`. Os outros jogos não cabem numa página só (fase 5 primeiro jogo 31 pares, fase 7 segundo 25, fase 8 22) e as janelas do Nemesis 2 já estão concentradas.

Prova: auditorias do build passam; nas salas 0:4 e 0:6 (fases 5 e 7), os 3 210 e 3 230 quadros do smoke são idênticos à ROM anterior, imagem e áudio. Efeito colateral: duas imagens aproximadas do Nemesis 3 perdem tiles que pegavam emprestado dessas páginas. Sobre a CP0041: carta de chefe 1, de 890 para 900 índices de pixel diferentes do original do MSX; imagem 14 da história, de 858 para 861 (cada imagem tem uns 45 000 pixels). Fora isso, o CHR só muda nas páginas 29, 30, 65 e 66, e os dados de PRG só nas tabelas de sprites das fases 5 e 7 e no mapa de páginas. Por isso a mudança está numa branch separada, para decisão.

### Medição dos passos estruturais (sobre a CP0043)

Na CP0043 o atlas termina com 2 células livres; as imagens aproximadas do Nemesis 3 ficam com o que sobra (cartas de chefe 72, abertura 30, epílogo 7). Uma página inteira para as formações só sai sem mexer nessas imagens quando o conteúdo fixo encolhe pelo menos 64 células: cada página reservada tira 64 células do atlas.

| Passo | Ganho medido | Risco | Situação |
|---|---|---|---|
| Briefings reaproveitando a folha de outra cena | 15 células (a cena 5 cabe inteira na folha da cena 6; a cena 7 divide 50 dos 52 padrões com a cena 4, mas leva os carimbos da carta de navegação e não cabe nos 7 livres da página 228). Menos de 1 página | baixo | não feito: não paga o refatoramento |
| Página comum de terreno (cenários do Nemesis e do Nemesis 2, 63 páginas) | Nenhum par de páginas de cenário tem 20 tiles iguais na mesma posição; as 791 cópias estão em índices diferentes. Juntar exige renumerar os tiles de cada sala, e o código usa índices fixos (colisão, blocos quebráveis, pares de explosão em `FIRST_PAIR`, moais) | alto | não feito |
| Dissolução da fortaleza (45 páginas) | 0 células: cada passo precisa do tile mascarado no mesmo índice do mapa da tela; as células fora da tela já estão emprestadas ao atlas. Compactar só renumerando o mapa a cada passo (8 por fase), com ~700 escritas na tela por passo | alto | não feito |
| Big Core (páginas 243 a 249) | Melhor candidato achado: as variantes de dano (243, 247, 248, 249) são cópias inteiras da página 0 com 5 a 7 tiles diferentes. Se a página que troca com o dano guardar só os tiles da barreira, e os tiles fixos forem para os livres das páginas 244 e 245, o atlas ganha ~169 células (~2 páginas inteiras depois da reserva), sem código novo de quadro | médio: mexe no arranjo do arena (`arena_patterns`, `unused_arena_cells`), no casco de colisão e nas auditorias de combate e do painel | proposto |

As imagens aproximadas do Nemesis 3 dependem de todo o CHR; ficar iguais enquanto a arte muda exigiria páginas próprias, decisão do dono.

Prova da CP0043 (páginas 29 e 65), além das salas 0:4 e 0:6: as 12 salas do Nemesis e as salas 0 e 1 do Nemesis 2 deram todos os quadros idênticos à base CP0041, imagem e áudio (a comparação das outras 32 salas foi interrompida para liberar a máquina).

## Banco de código `LATIS_ARMS_BANK` (branch `vrc7/espaco-arms`, sobre a CP0044)

Pedido do coordenador para as armas do Salamander do MSX: um banco inteiro de 8 KiB de código, mapeado em `$C000` pelo kernel tardio como o banco do placar.

- O banco 33 (vaga 28 do `BankData`) é `LATIS_ARMS_BANK`. `BankData.add` e `BankData.fresh` pulam essa vaga: quando a próxima janela nova seria a dele, abrem a do banco 34. Os dados passam a ter 29 janelas (bancos 5 a 32 e 34), além dos rabos.
- O código vai em `Jogo/src/latis_arms.asm`, montado em `$C000` na última seção de `flight.asm` (entre os rótulos `latis_arms` e `latis_arms_end`). O build tira esses bytes do fim da montagem e os grava no banco 33. O kernel tardio chama com `lda #LATIS_ARMS_BANK`, `sta $9000` e `jsr`.
- Constante `LATIS_ARMS_BANK = 33` em `assets.inc`, gerada pelo `build.py` (`ARMS_PAGE`, `LATIS_ARMS_BANK`).
- Limite: o build para com `LATIS_ARMS_BANK code outgrew its window` se `latis_arms_end` passar de `$E000`, e com `Data in LATIS_ARMS_BANK` se algum dado cair na vaga.
- Relatório: `prg_space.latis_arms` em `verificacao.json` dá banco, janela, bytes usados e livres. As janelas de dados do relatório deixam de listar o banco 33.

| Onde | CP0044 | `vrc7/espaco-arms` |
|---|---|---|
| Janelas de dados | 30 (bancos 5 a 34) | 29 (bancos 5 a 32 e 34) |
| Dados livres (janelas e rabos) | 25 872 bytes | 17 680 bytes (banco 31 3 692, banco 32 8 192, banco 34 5 760 e 36 em sobras de 1 a 3 bytes de outras janelas e rabos) |
| Banco 33 | janela de dados vazia | `LATIS_ARMS_BANK`, 8 192 bytes livres para código |

Não foi preciso juntar dados: desde a música em tokens (CP0040) o armazenamento já não abria os bancos 32 e 33, que estavam inteiros em `$FF` na CP0044. Por isso a ROM saiu igual byte a byte à da CP0044 (sha256 `d7bf015181f5b5065181149fa9d399268c253b2118191a496b5c3add896cd69f`), e a imagem e o som são os mesmos em qualquer sala sem precisar rodar o emulador. Todas as auditorias do build passam, e o `verificacao.json` só muda em `prg_space`.

Testes do limite, montando o `flight.asm` do build com outro `latis_arms.asm` e passando pela mesma conferência do `build.py`: com 19 bytes de código, eles caem em `$C000` do banco 33 e o resto da montagem fica igual; com 8 192 bytes passa; com 8 193 o build para. O `BankData`, enchido ao acaso até esgotar (5 sementes), nunca devolve o banco 33.
