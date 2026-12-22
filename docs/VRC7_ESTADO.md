# Linha VRC7 (branch vrc7-n8): estado e como continuar

Desde 16/12/2026 o projeto segue a ROM VRC7 do Codex (mapper 85, EverDrive N8 original), no lugar da linha MMC5 do `main`. As escolhas da branch de nave, música e mapper valem no lugar das decisões de 28/10. Os checkpoints continuam a numeração do projeto.

## Checkpoints desta linha

| Checkpoint | Commit | ROM (sha256) | O que mudou |
|---|---|---|---|
| Base do Codex | `ec2e922` | `504dbf6e…` | Última ROM do Codex, recompilada aqui idêntica byte a byte |
| CP0027 | `e52ec50` | `23b10a58…` | Salamander e Nemesis 3 em Chapters e no Stage Select, lançamento imediato |
| CP0028 | `f730dae` | `6fb5cc53…` | `lat_film_get` passa a devolver N e Z do byte lido. Todas as imagens de filme do Salamander e do Nemesis 3 travavam o jogo escrevendo na PPU sem parar |
| CP0029 | `7e8b9ea` | `6fb5cc53…` (mesma ROM) | Correção do vendor versionada, teste rápido no ares_sf e este documento |
| CP0030 | (este commit) | `41cd23a8…` | Silicon Forge também dentro do Salamander e do Nemesis 3, pelo Konami Code |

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

## Silicon Forge no Salamander e no Nemesis 3 (CP0030)

`lat_forge_keys` (banco 36) confere o Konami Code no laço `lat_frame`. `late_forge_open` (banco 3, compartilhado) guarda a sala em `forge_late_room` ($07FA), refaz o mapa do kernel de voo como `start.asm` ($E000 = $C0, $8010 = 4), carrega a sala 0 sem mostrá-la e abre a COMMAND MENU. `forge_resume`, `forge_back` e `forge_retry` voltam para a sala guardada pelo `forge_launch_room`, sem zerar o inventário. STAGE SELECT, CHAPTERS e TITLE apagam `forge_late_room`. O PRG está no limite: com o rabo do banco 42 em $D8A0, sobram poucos bytes em todo o cartucho.

## Decisão de 22/12: padrão Gradius II em tudo

O dono confirmou que a direção de arte de 28/10 vale também nesta linha: redesenhar no estilo do *Gradius II* do Famicom tudo o que hoje é arte do MSX convertida direto (boa parte do *Nemesis 2*, o *Salamander* e o *Nemesis 3*) e usar o mesmo painel, placar e altura de campo nos quatro capítulos. A nave, a música e o mapper continuam os do Codex.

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
2. **Linhas pontilhadas na abertura do Nemesis 3.** Linhas horizontais atravessam a tela fora das imagens. A imagem estática renderizada da ROM não tem essas linhas, então a suspeita é a troca de CHR por faixa (`lat_film_shutter` e as interrupções).
3. **Teste no N8 físico:** taxa de quadros, áudio do VRC7 e save. Só o dono pode fazer.
