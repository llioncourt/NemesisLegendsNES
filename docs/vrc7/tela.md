# Tela única e painel do Gradius II (agente `tela`, 22/12/2026)

Branch `vrc7/tela`, sobre a `vrc7-n8` em `f751272` (CP0039 e notas do Salamander). ROM: sha256 `60a44b1643a4cd32a72c77bd3a78fc54a5e448ab0439de3e15389c819f55b213`. Objetivo: a mesma tela nos quatro capítulos, com o campo até a linha 207 e o painel do *Gradius II* do Famicom embaixo, mantendo as regras de cada capítulo.

## O que mudou

### Painel (os quatro capítulos)

- A quarta página de padrões do fundo durante o voo passa a ser o banco de CHR `$1A` do *Gradius II* (Famicom), copiado byte a byte da ROM original e conferido por sha256 (`hud.py`, `g2_panel`). Ali estão os algarismos (`$C0-$C9`), as letras (`$CA-$E3`), o ícone de vidas (`$E4`) e as células do medidor (`$E5-$FF`). As cores são as da paleta 0 do fundo do *Gradius II* em jogo, `0F 20 22 22` (preto, branco, azul claro).
- A paleta 3 do fundo, a do painel, fica `0F 20 27 22` (`hud.PANEL_PALETTE`). No *Gradius II* as cores 2 e 3 são o mesmo azul claro e só o ícone de vidas usa a cor 2; aqui esses pixels do ícone passam para a cor 3, e o painel sai igual ao original. A cor 2 fica livre para os pontos laranja das estrelas dos campos redesenhados (`latis_style`), que usam a paleta do painel. Os campos redesenhados (`latis_style`, `gofer_style`, `g2_fields`) passaram a pegar a paleta 3 de `hud.panel_palette()`, como os outros; antes pegavam a paleta do HUD dos EUA (`0F 12 30 27`), e o painel do *Gradius II* sairia nas cores erradas ali. Nos campos 1 e 3 do *Salamander* as estrelas ficam com as mesmas cores na tela: o branco 30 vira o branco 20 (iguais) e o laranja 27 continua; não há estrela azul nesses campos.
- Linha 224 (fileira 28): ícone e vidas com dois algarismos (`▲03`), como no *Gradius II*, e o medidor com os seis rótulos dele: SPEED, MISSILE, DOUBLE, LASER, OPTION e `?`.
- Linha 232 (fileira 29): a linha de placar do *Gradius II*: `1P 0000000  HI SCORE 0000000`.
- O item marcado pisca como no *Gradius II*: oito quadros com o rótulo e oito com a caixa acesa (`$FE $FF $FF $FF`). Medido no original: a fileira do medidor troca a cada 8 quadros (`evidencia/tela/g2/run2/meter_rows.txt`). Item já esgotado aparece como a caixa vazia do *Gradius II* (`$FB $FC $FC $FD`), como no original.
- PAUSE usa as letras do *Gradius II* em pares de sprites 8x16 sobre letras que o painel nunca mostra (A-B, K-L, M-N, U-V, W-X). Uma página serve a qualquer item marcado; as duas páginas de pausa que sobravam saíram do CHR.

Escolha de posição: no *Gradius II* a linha de placar fica em cima e as vidas com o medidor embaixo. Aqui o medidor ficou na linha 224 e o placar na 232, como pedia a especificação da opção C, e as vidas ficaram ao lado do medidor, como no *Gradius II*. A troca de ordem das duas fileiras mantém o medidor longe da borda de baixo, que muitas TVs cortam.

### Nemesis e Nemesis 2 (kernel de voo)

O campo continua nas fileiras 4 a 25 (linhas 32 a 207). Só o conteúdo e a aparência das duas fileiras do painel mudaram (`hud_layout.asm`, `hud.asm`). `build_meter` usa os números de tile do banco do *Gradius II* direto, sem a tabela de tradução antiga, e um passo de piscar redesenha só as células do medidor.

### Salamander e Nemesis 3 (kernel RC-758, banco 36)

- A janela do mapa continua com as fileiras do MSX (21 no *Salamander*, 22 no *Nemesis 3*) a partir da linha 0. Nos campos verticais do *Salamander* (2, 3 e 6) a janela tem 26 fileiras do próprio mapa e vai até a linha 207.
- Embaixo da janela, até a linha 207, o chão continua: cada coluna desenhada também escreve, na página B, as suas duas últimas fileiras alternadas, nas paletas delas (`lat_floor_column`). Onde o campo não tem chão, ali fica vazio. Não há amostra extra do mapa: as células vão pela mesma fila do campo, e o NMI escreve a fila com espelhamento vertical (`$2400` chega à página B). A primeira tela é carregada coluna por coluna para ganhar o mesmo chão.
- Dois cortes de tela: o primeiro, no fim da janela, mostra a página B com a rolagem X do campo (o chão continuado); o segundo mostra o painel (fileiras 6 e 7 da página B nas linhas 224 e 232). No *Salamander* o segundo corte cai no apagamento horizontal da linha 215 e a faixa de 208 a 223 é a fileira 5 da página B, com a célula vazia do campo. No *Nemesis 3*, em que a célula vazia muda de faixa para faixa, o chão usa as fileiras 0 a 3 e o segundo corte cai na linha 207, direto nas fileiras 4 a 7. As interrupções chegam duas linhas antes e esperam o apagamento, como as trocas de CHR por faixa do CP0031. Os valores por tipo de tela estão em `lat_window_table`.
- Embaixo de uma sala de chefe (arena na página B), a faixa abaixo da janela usa uma página de padrões toda em branco, trocada no apagamento do primeiro corte, para o chão do campo não aparecer com os padrões da arena. O painel também usa páginas em branco abaixo da página do painel.
- *Salamander*: vidas do primeiro piloto e o medidor do *Gradius II* parado (no port, a cápsula só aumenta a velocidade, regra que não mudou). As vidas se atualizam quando uma nave é perdida.
- *Nemesis 3*: o sistema de equipamentos é o mesmo. As oito casas viram três células do *Gradius II* cada: casa aberta é a moldura vazia do *Gradius II*, casa cheia ou travada é a moldura com a gravata-borboleta da barra do MSX (desenhada em tinta escura na caixa, como os rótulos do *Gradius II*), casa marcada é a caixa acesa. O nome da casa marcada (`EMPTY`, `SPEED UP #1`, `NAPALM HOWK`...) fica na linha 232 com as letras do *Gradius II*. Os 36 nomes seguem a tabela `p14:646C` (nomes do desmonte em `vendor/msx-nemesis3/src/nemesis3_p14.asm`); o build confere que cada nome tem uma letra para cada traço da placa original. O `#` e a gravata saem de código (`gofer_gear.py`, `n3_panel_page`), numa página nova do CHR. As telas das oficinas secretas, que mostram os mesmos nomes, passam a usar as mesmas letras.
- *Nemesis*, campo 6 (o céu): a paleta 3 do fundo era a das estrelas, então o painel desse campo saía nas cores delas (já no CP0030). As estrelas só usam a paleta 0; a paleta 3 agora é a do painel, como em todos os outros campos do voo.

## Como foi provado

- Build: todas as auditorias passam. `hud_audit.py` relê a página do painel em todos os conjuntos de CHR do voo, as tabelas de células e a linha de placar, as duas fileiras que o NMI envia e a entrada do piscar. `scene_audit.py` confere a página da pausa e as letras do *Gradius II*. `gofer_audit.py` confere a página do painel do *Nemesis 3* e lê de volta o texto dos 36 nomes.
- Cortes de tela, pelo log de E/S do ares_sf (`evidencia/tela/scripts/splits.py`), em todos os quadros medidos a escrita final de cada corte cai no apagamento horizontal (pontos 272 a 319): *Salamander* campo 5, linhas 167 e 215 (1 038 quadros); *Salamander* campo 2 (vertical), linhas 207 e 215 (1 008); *Nemesis 3* campo 2, linhas 175 e 207 (1 022).
- Teste rápido no ares_sf, sem tela congelada nem escrita descontrolada, nos campos medidos abaixo e nos quatro campos do *Nemesis* e do *Nemesis 2* com o painel novo.
- Quadros perdidos, pelo `qa/lag.py` (quadros sem DMA de sprites do quadro 700 ao fim do log; 1 200 quadros por sala, mesmo roteiro do `ares_smoke`). Sobre a CP0039, com a ROM desta branch:

| Sala | CP0039 | Depois |
|---|---|---|
| Nemesis campo 1 | 294 de 1 269 | 294 |
| Nemesis 2 campo 1 | 432 de 1 283 | 433 |
| Salamander campo 1 | 180 de 1 297 | 193 |
| Salamander campo 3 (vertical) | 222 de 1 317 | 226 |
| Nemesis 3 campo 2 | 161 de 1 321 | 181 |

Os outros campos medidos com o mesmo código antes do rebase, sobre a CP0031:

| Sala | CP0031 | Depois |
|---|---|---|
| Salamander campo 2 (vertical) | 243 de 1 307 | 243 |
| Salamander campo 4 | 196 de 1 327 | 222 |
| Salamander campo 5 | 229 de 1 337 | 232 |
| Nemesis 3 campo 5 | 246 de 1 351 | 255 |

No *Salamander* e no *Nemesis 3* o custo é o chão escrito a cada coluna nova e as duas esperas de apagamento horizontal por quadro (segundo corte): de 0 a 26 quadros a mais em cerca de 1 300 (até 2%). No kernel de voo (*Nemesis* e *Nemesis 2*) quadro sem DMA é o próprio ritmo de 45 atualizações por segundo (um a cada três quadros); as contagens ficam iguais dentro da cadência. Medido antes, sobre a CP0031: Nemesis campo 2, 522 e 523; Nemesis 2 campo 5, 452 e 462 (a diferença começa num deslocamento da cadência no quadro 1 026).

Evidência visual (fora do git, em `/home/claude/evidencia/tela/`):

- `APROVAR_tela_painel_g2.png`: a imagem de aprovação, CP0039 e depois no quadro 1 199 de um campo de cada capítulo (`scripts/aprovar_linhas.py`, o `qa/aprovar.py` com uma linha por capítulo). Capturas e logs de E/S em `cp39/` e `v11/`.
- `painel_gradius2_referencia.png`: o painel do *Gradius II* original ao lado dos quatro capítulos.
- `salamander_nemesis3_antes_depois.png`: CP0031 e depois, nos mesmos quadros, em cinco campos.
- `nemesis_antes_depois.png`: CP0030 e depois nos campos do *Nemesis* e do *Nemesis 2*.
- `g2/`: capturas do *Gradius II* original, incluindo a sequência do piscar.

## Espaço

| Banco | Livres agora (sobre a CP0039) | Efeito desta branch (medido sobre a CP0032) |
|---|---|---|
| 36 (kernel do Salamander e do Nemesis 3) | 19 no fim, 18 no vão antes de `$A0CA` | 452 livres viraram 19 |
| 35 (Nemesis 3), até o rabo em `$DFE0` | 27 | 4 viraram 27 |
| 34 (auxiliar do Nemesis 3; linha de placar do Salamander) | 37 | 65 viraram 37 |
| 41 (atores do voo, `build_meter`), até o rabo em `$DF40` | 204 (a CP0039 liberou espaço ali) | 40 bytes a mais livres |
| Janela `$A000` do voo (`hud.asm`) | 96 (a CP0039 liberou espaço ali) | 5 bytes a mais livres |
| Rotina de raster na WRAM do Nemesis 3 (`$7400`) | 248 de 256 usados | 256 viraram 248 |
| CHR | | 2 páginas de pausa a menos; 1 página do painel do Nemesis 3 e 1 página em branco a mais |

O banco 36 ficou apertado. Código frio que pode sair dali se for preciso: `lat_window` e `lat_window_table` (50 bytes) e `lat_meter` (só no início do campo).

## O que ficou faltando

- Placar do *Salamander* e do *Nemesis 3*: esses ports não contam pontos. A linha de placar do *Salamander* mostra zeros; no *Nemesis 3* a linha 232 mostra o nome da casa marcada. A regra de pontos do MSX ainda precisa sair do desmonte.
- Vidas do segundo piloto no *Salamander* com dois jogadores: o painel mostra só as do primeiro. Falta decidir onde ficam (o *Gradius II* não tem dois jogadores ao mesmo tempo).
- A casa marcada do *Nemesis 3* fica acesa, sem piscar.
- Durante uma sala de chefe a faixa abaixo da janela fica preta (páginas em branco). Não vi uma sala de chefe no emulador nesta sessão: o teste mais longo (campo 5 do *Salamander*, 5 200 quadros) não chegou ao chefe.
- O chão continuado não se refaz quando o campo rola para baixo ou para cima num campo horizontal (descida do campo 1 do *Salamander*): ele fica como estava até a próxima coluna.
- Onde as duas últimas fileiras do campo são uma estrutura e não um chão (trilhos do campo 5 do *Nemesis 3*), a repetição mostra a estrutura de novo embaixo.
- Regra de quando objetos somem: no *Salamander*, `lat_draw_actors` não desenha atores com y a partir de 168, a linha onde termina a janela do MSX. Nos campos verticais, com a janela de 26 fileiras, um inimigo que desce some na linha 168 com o mapa ainda visível até a 207. Não mudei a regra; fica para decisão do dono.
- O final do primeiro *Nemesis* (`flight_ending.py`) e as fontes dos menus ainda usam o medidor e os algarismos do *Gradius* dos EUA. Não fazem parte do painel do voo.
