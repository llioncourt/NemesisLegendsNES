# Arte do Nemesis 3 no padrão Gradius II (agente arte-n3)

Frente do *Nemesis 3* (salas 35 a 45, os onze campos do MSX, chefes, inimigos e as imagens da abertura e dos finais) no padrão do *Gradius II* do Famicom, decidido pelo dono em 22/12. As naves dos jogadores (*Life Force* dos EUA) ficam como estão.

## O que entrou

| Item | Situação | Onde |
|---|---|---|
| Linhas pontilhadas na abertura e nos campos | Corrigido, CP0031 | `latis_film.asm`, `latis_story.py`, `gofer.asm` |
| Linha pontilhada logo acima do painel | Corrigido, CP0038 | `gofer_fields.py` |
| Campo 1 (sóis) no padrão Gradius II | Aprovado pelo dono, CP0038 | `gofer_style.py` |
| Inimigos nativos (aves do campo 1 e os outros 47 desenhos da tabela de inimigos) | Pronto, aguardando o dono | `gofer_style.py`, `gofer_actors.py`, `gofer_audit.py` |
| Campos 2 a 10 | Testados e desligados: não ganharam da CP0031 | `gofer_style.FIELD` (sem entrar em `STYLED`) |
| Campo 11, chefes, abertura, finais, outros inimigos | Não feito | ver "O que falta" |

### Linhas pontilhadas (CP0031)

O log de E/S do ares_sf mostrou a causa: cada interrupção do VRC7 trocava as páginas de CHR da faixa seguinte cerca de uma linha e meia depois da fronteira (abertura: faixas em 40, 64, 88... e escritas em 41:121-216, 65:...; campo 3: faixas em 16, 32... e escritas em 17:166-264). A primeira linha de cada faixa saía com as páginas da faixa anterior. A interrupção agora vem duas linhas antes, as quatro escritas de CHR ficam juntas em 16 ciclos (`lat_film_chr` com A e Y) e caem no apagamento horizontal da linha anterior à faixa. O painel do campo continua no mesmo ponto (a última faixa ganha duas linhas a mais antes do rodapé). O coordenador fechou a versão que coube no banco 35 e mediu: no campo 3, 96,2% das trocas de página caem no apagamento (antes 11%).

### Linha acima do painel (CP0038)

As linhas 22 e 23 da tabela de nomes ficam no tile 0 (o desenhador de colunas para na linha 21), e a primeira linha delas sai antes do corte do painel com as páginas da faixa 10. Quando o tile 0 da primeira página da faixa 10 não é vazio, aparece uma linha pontilhada logo acima do painel; já acontecia no campo 6 na CP0030. `compile_courses` agora põe no primeiro registro da faixa 10 uma página cujo tile 0 é vazio, em todos os campos. Se as quatro páginas da faixa não têm esse tile, a faixa é refeita em três páginas atrás de uma que tem.

### Campo 1 (CP0038, aprovado)

`gofer_style.field_background` redesenha um campo a partir da imagem de caracteres do MSX, sem mover nenhum pixel: cada cor do MSX vira um material numa rampa de três tons do *Gradius II*, as massas ganham contorno escuro colorido, as estrelas soltas viram as estrelas do *Gradius II* (20 e 22) e as três paletas de fundo são escolhidas para que cada bloco de 16x16 mantenha os materiais que mostra. Cada caractere do MSX recebe um único desenho por paleta e por estado de luz, votado entre as cópias, e os desenhos mais raros se fundem até caber no orçamento de tiles (90% da conversão direta); fundir que mexe no contorno custa oito vezes mais do que trocar um tom.

Os sóis seguem as tintas da fase 1 do *Gradius II* (37/27/16): corpo laranja (27) com os redemoinhos vermelhos (16), realce claro (37) pontilhado no centro com luz de cima à esquerda (decidido por caractere, para não criar tiles novos), e a coroa de chamas quente perto do corpo, laranja e com pontas vermelhas.

### Inimigos nativos (pronto, aguardando o dono)

São os 48 desenhos que `gofer_actors.actor_frames` monta da tabela de inimigos do MSX (campos 1, 3, 5 a 10). No MSX cada desenho é uma ou duas camadas de sprite de 16x16, de uma cor cada; a CP0031 mantinha as camadas, cada uma numa cor só. Agora as camadas de cada pose se juntam num sprite só de três tons: contorno escuro colorido, buracos pequenos fechados como detalhe escuro, a camada mais clara do MSX e o centro da massa como luz. A pose usa uma das quatro paletas de sprite do capítulo, que já são as do *Gradius II* (20/22/02, 20/27/16, 20/12/26, 38/18/08), pela regra de classe do guia de estilo: azul, ciano, branco, cinza e verde vão para 20/22/02, vermelho e amarelo para 20/27/16, magenta para 20/12/26. A silhueta é a do MSX. É a mesma regra dos inimigos do *Nemesis* e do *Nemesis 2* que o dono aprovou.

A auditoria `gofer_audit.verify_actors` conferia cada camada do MSX como sprite de uma cor, comparando com a conversão direta de propósito. Agora ela redesenha cada pose a partir do cartucho e confere pixel a pixel contra `gofer_style` aplicado às camadas do MSX, e confere que a silhueta é a união das camadas (mais os buracos fechados desenhados no tom escuro).

## Como foi provado

- Imagens de aprovação (privadas, fora do git), feitas com `/home/claude/qa/aprovar.py` no mesmo quadro do jogo no ares_sf:
  - `/home/claude/evidencia/arte-n3/APROVAR_nemesis3_campo1.png`: campo 1, ANTES CP0034 e DEPOIS no quadro 825, as duas ROMs sem controle (OAM idêntica byte a byte, painel idêntico). Aprovada (CP0038).
  - `/home/claude/evidencia/arte-n3/APROVAR_nemesis3_inimigos_campo1.png`: aves do campo 1, ANTES CP0039 no quadro 722 e DEPOIS no quadro 720 (a ROM nova está dois quadros atrás nesse ponto; posições, poses e cenário idênticos).
- Folhas de trabalho com o original do MSX: `folha_campo1_msx_cp0031_novo.png` (MSX, CP0031 e novo no mesmo recorte do mapa) e `folha_inimigos_msx_cp0031_novo.png` (os 48 desenhos: camadas do MSX, CP0031 e novo).
- Build com todas as auditorias passando a cada passo. As auditorias dos campos (`gofer_audit.verify`) releem o CHR físico de cada faixa contra o que o build codificou, então valem para o desenho novo sem mudança.
- Quadros perdidos no campo 1 (tiro e ziguezague, quadros 1240 a 3562, `lag.py`): 119 na CP0039, 118 na versão com os inimigos novos.
- Teste rápido (`tools/ares_smoke.py`) nas salas 3:0 a 3:10 com a ROM `9096d586…` (commit 7c49402): as onze salas passaram, sem tela congelada, sem volta ao título e sem escrita descontrolada na PPU (`/home/claude/evidencia/arte-n3/smoke/`). Folha contra a CP0030 no quadro 1200: `/home/claude/evidencia/arte-n3/smoke_CP0030_vs_arte-n3.png` (somem as linhas pontilhadas dos campos 3, 5, 7, 8 e 11; os inimigos nativos aparecem nos três tons nos campos 3, 8 e 9).

## Campos 2 a 10: por que ficaram desligados

O motor aplicado com ajustes por campo deu imagens com contorno e três tons, mas nenhuma ganhou da CP0031 no mesmo quadro do jogo: campo 2 (a rede vermelha escureceu e surgiram blocos rosa nas folhas), 3 (ficou mais escuro e perdeu os brilhos dos olhos dos redemoinhos), 5 (sumiu o vermelho das barras), 6 (ganho pequeno, só pontas rosadas na grama), 7 (a rocha branca ficou suja de vermelho), 8 (manchas roxas onde o organismo encosta nos tubos), 9 (só troca o tom do verde) e 10 (metal cinza chapado). As imagens ficaram em `/home/claude/evidencia/arte-n3/descartados/` com o nome `NAO_LEVAR_campoN.png`. Os ajustes tentados continuam em `gofer_style.FIELD`, fora de `STYLED`, e os commits que os ligavam estão na branch `vrc7/arte-n3-campos-2a10`. Ligar um campo é pôr o número em `STYLED`.

Nos campos de terreno o motor genérico só acrescenta contorno à arte do MSX. Para ganhar da CP0031 falta luz de verdade em cada massa: bisel com luz de cima à esquerda nas placas do campo 10, realce no topo de cada folha no campo 2, e as tintas de cada fase do *Gradius II* escolhidas a mão por material.

## O que falta

- **Campo 11.** `gofer_final.bind_final_art` refaz a arena final com as paletas e os atributos do campo 11 e procura os padrões no CHR. Com o campo 11 redesenhado, os padrões da arena não existem e a alocação falha (`RC-764 final arena CHR`). A arena precisa passar pelo mesmo desenho do campo.
- **Chefes.** `gofer_art.battle_program` monta cada chefe da imagem do MSX por aproximação em páginas de CHR já existentes (`NativePictures`). O redesenho cabe antes dessa etapa, mas a auditoria `verify_battles` refaz a conversão direta do MSX para comparar e terá de conferir a regra nova.
- **Abertura e finais.** `gofer_story.opening_pictures` e `gofer_epilogue` também usam `NativePictures`; a auditoria `verify_narrative` compara com a conversão direta.
- **Outros inimigos.** Os que não passam por `actor_frames` (portadores de cápsula, andarilhos, torretas e tiros do capítulo) continuam com a arte da CP0031.

## Efeitos colaterais medidos

- CHR: o campo 1 usa 137 tiles (153 na conversão direta). Os inimigos novos usam 4 a 18 padrões por campo.
- As imagens montadas por aproximação (chefes, finais, abertura) mudam um pouco porque o CHR livre muda: no total de pixels trocados contra a conversão direta, chefes +277, finais -742, abertura +27 (menos de 1%).

## Conflitos prováveis com outras frentes

- Painel (agente tela): as linhas 22 e 23, a faixa 10 e o corte do rodapé (`gofer_wr_raster`, `gofer_fields.compile_courses`).
- Quem mexer em `gofer_actors.install_actors` ou em `gofer_audit.verify_actors`: as duas foram reescritas na parte dos desenhos.
