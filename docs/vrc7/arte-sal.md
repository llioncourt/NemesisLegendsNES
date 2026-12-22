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
| 3 | No padrão Gradius II, aguardando o dono | paredes 16/26/36, correntes 12/2C/20, encontro das duas 12/26/2C | 65 → 65 | 2 481 → 2 481 bytes |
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

## O que falta

- Campos 2 a 7: o rascunho de 22/12 de manhã (uma rampa por bloco) foi reprovado; cada um volta pelo mesmo regulamento, um por vez.
- Inimigos (`latis_art.actor_tables`), chefes desenhados com arte do MSX (`latis_art.arenas`; os chefes 1, 2 e 7 já usam arte de NES do *Gradius II* e do *Life Force*) e as imagens dos finais (`latis_story`).
