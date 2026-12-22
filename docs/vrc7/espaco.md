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
| CHR, páginas de 1 KiB livres | 0 | ver "CHR" | 16 |

Os dados livres ficam em três blocos grandes (bancos 32 e 33 inteiros, 5 760 bytes do banco 34 antes do código auxiliar do Nemesis 3) e no rabo do banco 31.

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
- CHR: ver a seção seguinte.
