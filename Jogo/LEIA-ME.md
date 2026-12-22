# Nemesis Legends

[ROM para o EverDrive N8 original e o puNES](build/Nemesis_Legends_VRC7_N8.nes) · [Verificação do cartucho](build/verificacao.json)

A compilação gera uma única ROM a partir da apresentação da V5. O cartucho usa o VRC7 (mapper 85), 512 KiB de programa, 256 KiB de gráficos e SRAM com bateria. O cabeçalho iNES 1.0 permite usar o mesmo arquivo no N8 original e no puNES.

## Naves

J1 pilota a Vic Viper e J2 pilota a Lord British de *Life Force* dos EUA. A regra vale para os quatro capítulos. O jogo escolhe o desenho pelo jogador, pela orientação do voo e pelo estado da nave. O prólogo de *Nemesis 2* consulta o jogador ativo para o esquema da nave e para a cena do hangar. O encerramento de *Nemesis 3* mostra o mesmo piloto nos voos e no monitor da cabine. A sequência internacional mantém o texto **Metalion** e o retrato de James Burton do MSX.

A compilação confere 116 imagens de voo, escudo, retorno, explosão e tiros contra o cartucho original. O relatório também registra as duas ampliações da nave nas cenas, os estados horizontais no banco do segundo capítulo e as 22 poses originais da nave combinada de *Salamander* do MSX. Em *Salamander*, os dois jogadores podem acoplar as naves durante o voo. A nave combinada usa três poses reconstruídas para cada orientação a partir das camadas de sprites do MSX.

[Naves dos dois jogadores](build/naves-life-force.png) · [Naves no esquema e no hangar](build/nemesis2-naves.png) · [Voo e primeiro chefe de Nemesis 2](build/nemesis2-voo.png)

## Controles

| Comando | Ação |
|---|---|
| Direcional | Pilotar |
| B | Atirar. Com **Auto On**, segurar repete o disparo |
| A | Ativar o item indicado no medidor |
| Start | Pausar ou continuar. A pausa congela a ação e a música, toca o efeito de *Gradius* dos EUA e faz **PAUSE** piscar no centro da tela |
| Start no controle 2 | Entrar no modo alternado. J2 assume depois da perda de uma vida de J1 |
| Select + Start durante o voo | Abrir a seleção de capítulos |
| ↑ ↑ ↓ ↓ ← → ← → B A durante o voo | Liberar e abrir o menu Silicon Forge, nos quatro capítulos |
| Select + B | Reabrir o Silicon Forge após o código, até reiniciar o cartucho. Em *Salamander* e *Nemesis 3*, use o código de novo |
| A durante o prólogo internacional | Avançar um quadro da história |
| Start durante uma sequência | Avançar até a próxima sequência |
| ↑ ou ↓, A para confirmar, B para sair | Navegar nos menus de capítulos e Silicon Forge |

No título da V5, **New Game** inicia o primeiro *Nemesis*. **Continue** recupera a entrada da última fase salva. A seleção normal libera *Nemesis 2* pela progressão. Para visitar diretamente o prólogo, abra **Silicon Forge**, escolha **Chapters** e depois **Nemesis 2**. **Salamander** e **Nemesis 3** também estão em **Chapters**: cada um começa no primeiro campo do capítulo, com as armas zeradas. Sem o código, eles ficam marcados **LOCKED** até a campanha chegar a eles. O menu pode ser aberto durante a pausa para que os inimigos permaneçam parados enquanto se digita o código.

## Silicon Forge

| Opção | Efeito durante a partida |
|---|---|
| Resume | Retoma o voo ou a pausa e recupera a posição da trilha da fase |
| Theater Mode | **Play All** encadeia as cenas da campanha disponíveis no cartucho, com as versões em inglês e japonês e os quatorze resultados de captura. **Start** pula a cena e **B** volta ao Theater. |
| Invincible | Impede dano à nave e ao escudo. Pode ser ligada ou desligada durante a partida |
| Have Upgrade | Ajusta Speed de 0 a 7, Missile de 0 a 2, Double desligado ou ligado, Laser de 0 a 2, Option de 0 a 2 e Shield de 0 a 10 impactos. Selecionar Double ou Laser troca a arma principal |
| Stage Select | Escolha Chapter (1 *Nemesis*, 2 *Nemesis 2*, 3 *Salamander*, 4 *Nemesis 3*) e Stage, depois confirme Launch. A partida vai para a fase na hora, com as armas atuais. *Salamander* tem os campos 1 a 7 e *Nemesis 3* os campos 1 a 11, na numeração dos cartuchos do MSX. Theater Mode também abre o catálogo de cenas |
| Sound Mode | Em Bank, BGM 1 reúne 16 partituras PSG de Nemesis. BGM 2 traz sete faixas de Nemesis 2 e 16 arranjos SCC+ de Nemesis para APU/VRC7. Effects reúne os 21 efeitos do MSX. Game Snd toca os 18 efeitos usados na partida, extraídos de Gradius dos EUA. Track seleciona o som pelo nome. Play e Stop controlam a audição. |
| Settings | Ajusta o ritmo para 30, 45 ou 60 atualizações por segundo, alterna a música e configura a repetição do tiro ao segurar B |
| Retry | Reinicia do checkpoint da fase atual e preserva as vidas |
| Chapters | Abre a seleção de capítulos: *Nemesis*, *Nemesis 2*, *Salamander* e *Nemesis 3* |
| Title | Volta à apresentação da V5 |

Em *Salamander* e *Nemesis 3*, o menu abre sobre o kernel dos dois primeiros capítulos, porque esses dois capítulos não guardam o estado do meio de um campo. Por isso **Resume**, **B** na primeira tela e **Retry** recomeçam o campo atual com as vidas e as armas que a nave tinha. Em *Salamander*, **Have Upgrade** ajusta Speed, Double ou Laser e Shield da nave do J1. Em *Nemesis 3*, as armas seguem o sistema próprio do capítulo, e **Have Upgrade** não tem efeito. ↑ e ↓ movem o cursor. ← e → ajustam o valor. A ou Start confirma, e B volta uma tela. Os ajustes de ritmo, música e tiro automático ficam na SRAM. A invencibilidade vale até ser desligada ou o cartucho ser reiniciado. [Tela do Silicon Forge reconstruída da ROM](build/silicon-forge.png)

## Fase 2 do primeiro Nemesis

Na primeira fase, a arena é preparada enquanto a última coluna ainda rola. O Big Core entra pela direita, com o cenário e o HUD visíveis. Tanto o último tiro quanto o fim do tempo iniciam cinco explosões no casco. Em seguida, a explosão do núcleo usa os seis quadros de *Gradius* do NES. Depois que o NES exibe o último quadro da explosão, o cenário sai pela esquerda. A nave atravessa um campo de estrelas sob controle do jogador, com os Options e o HUD visíveis. As primeiras 32 colunas do mapa seguinte entram pela direita. O P do menu e da pausa usa o desenho do HUD de *Gradius* dos EUA. [Pausa reconstruída do cartucho](build/pausa.png)

A segunda fase tem 481 colunas e 925 blocos do tipo `$44` no mapa do MSX. Um tiro comum ou duplo destrói um bloco. O laser atravessa esses blocos e para na parede sólida. O desenho e a colisão são removidos juntos durante o voo.

As naves de trajetória curva usam cinco poses de *Gradius* dos EUA. As naves que perseguem a altura do jogador usam três poses do MSX e o verde `$2B` da paleta do NES. As quatro poses das rochas vêm de *Gradius II* do Famicom. Os contatos da nave e dos tiros usam a silhueta de cada pose. [Inimigos da fase 2, uma sequência por linha](build/fase-2-inimigos.png)

As paredes nascem nas colunas 324, 332, 368, 376, 384 e 392. Cada uma tem cinco posições. As naves disparam na direção do jogador. As rochas mudam de forma a cada dez atualizações de jogo. Durante o crescimento, a nave e os tiros passam por elas. Na quarta forma, um único acerto destrói a rocha. É nessa forma que ela passa a avançar na direção em que o jogador estava. Na coluna 463, a rolagem para por 900 atualizações. A chuva sorteia entre 16 posições da ROM do MSX. A CPU do NES escolhe entre essas posições com uma sequência pseudoaleatória reproduzível. O intervalo entre as tentativas é de 20 atualizações menos a dificuldade do momento em que a chuva começa (15 com a dificuldade 5). A rolagem então avança até o Big Core na coluna 479.

## Laser, Option e acertos

O laser sai do canhão de cada emissor. Cresce 32 pixels por passo enquanto acompanha a nave ou o Option, até 64 pixels no nível 1 ou 120 no nível 2. Ao atingir o comprimento programado, segue em frente a 32 pixels por passo. Uma parede recorta o feixe. A colisão percorre a faixa visível e os segmentos usam a arte de *Life Force* dos EUA.

O Option usa a sequência da versão japonesa de *Gradius II*. A rotina original alterna os registros `04, 89, 8A, 89` a cada quatro atualizações de vídeo, com defasagem entre satélites e cores por piloto. No capítulo de *Nemesis*, cada satélite guarda as últimas oito posições de quem ele segue. Ao soltar o direcional, os dois mantêm a formação enquanto continuam pulsando. O primeiro nasce na nave, e o segundo começa junto ao primeiro, inclusive ao ativá-los em Have Upgrade. [Option de J1](build/option-gradius-ii-j1.png) · [Option de J2](build/option-gradius-ii-j2.png)

Os tiros testam o trajeto entre duas posições contra os pixels da pose ativa do inimigo. Os núcleos com tentáculos usam as coordenadas próprias de cada elo, ponta e núcleo. O Big Core e a nave-mãe do segundo capítulo consultam a silhueta do estado de dano atual. A auditoria relê essas máscaras do cartucho e as compara com a CHR que desenha cada forma. [Verificação de combate](build/verificacao.json)

## Áudio do primeiro capítulo

A trilha da campanha dá prioridade à edição SCC ou SCC+ sempre que existe um arranjo correspondente identificado. No primeiro capítulo, o jogo toca os arranjos de *Nemesis* do disco *Konami Game Collection Vol. 3* (1989). Esta edição fornece apenas música. O arquivo-fonte e seu hash estão em [referencia/Audio](referencia/Audio/fontes.json). O compilador lê as partituras, os instrumentos e os loops diretamente dos setores do disco. O VRC7 usa timbres FM nativos e a APU toca as partes do PSG. A abertura tem seis vozes. A troca para a fase e para o chefe segue o pedido pendente do cartucho original e os seis passos de 96 atualizações do driver.

[Exportar-Musica.cmd](Exportar-Musica.cmd) recria os quatro MP3 de *Beginning Of The History* em [Jogo/Audio](Audio/Beginning%20Of%20The%20History/). O programa confere a atividade musical a cada segundo do MP3 decodificado. O PSG original usa o comando melódico `$AC`. A versão dos EUA usa o comando NES `$93`. O terceiro MP3 reconstrói o arranjo de 1989 a partir da percussão, das notas e das tabelas de onda. O [MP3 do port NES + VRC7](Audio/Beginning%20Of%20The%20History/Beginning%20Of%20The%20History%20-%20Nemesis%20Legends%20NES%20VRC7.mp3) usa os eventos e as tabelas de afinação da ROM compilada para N8. Na ROM, a faixa está em **Silicon Forge → Sound Mode → BGM 2 → Track 8 → Play**. O arranjo usa os dois pulsos e o ruído da APU e quatro canais FM do VRC7. Para as cinco formas de onda SCC+ desta faixa, o projeto mediu os 15 presets do VRC7 nas notas, durações e volumes da partitura. A ROM usa `$0C` para a onda `$02`, `$03` para `$0B` e `$15`, e `$07` para `$0D` e `$23`. A [comparação de harmônicos e envelopes](src/fit_opening_patches.py) permite reproduzir a escolha. O exportador sintetiza os registradores com o relógio NTSC, preserva o loop de cada voz e aplica uma saída gradual ao fim do trecho. As dependências e os arquivos temporários de exportação ficam na árvore do projeto.

## Ritmo e inimigos

Os tiros, acertos, explosões, cápsulas e upgrades usam os comandos de som de *Gradius* dos EUA. Durante um efeito, a APU cede apenas os canais solicitados pelo comando. As vozes do VRC7 continuam acompanhando a música. O banco **Game Snd** usa o mesmo tocador da partida.

Os esquadrões, inimigos comuns, inimigos grandes e chefes têm sequências próprias de explosão. Cada quadro dura cinco atualizações de vídeo. Nas arenas do Big Core e da nave-mãe, os chefes se movem sobre o cenário fixo e usam a paleta original de *Gradius* para as explosões. [Quadros reconstruídos da ROM do N8](build/explosoes-gradius.png)

O medidor, os algarismos e as cores do HUD vêm do cartucho de *Gradius* dos EUA. Os 64 padrões do painel ficam disponíveis em todos os bancos de cenário usados durante o voo. As duas linhas do painel são carregadas na parte inferior antes do primeiro quadro. Durante a rolagem, a interrupção do VRC7 alinha o painel na horizontal. [Abertura reconstruída da ROM do N8](build/inicio-nemesis.png). No primeiro capítulo, cada esquadrão de seis tem sua própria contagem. Os portadores terrestres seguem a tabela de 16 entradas do MSX e podem coexistir várias cápsulas. Em Nemesis 2, a marca individual vem dos bits 6 e 7 de cada canhão na tabela da fase. A cápsula azul elimina os inimigos comuns em campo.

O controle é lido a cada quadro de vídeo atendido. A música conta as interrupções verticais e o voo tem um divisor próprio. Em **Pace 30**, por exemplo, um deslocamento de seis pixels aparece em dois passos visuais de três. Colisões e ataques usam a posição da lógica. O HUD, os bancos gráficos e a rolagem passam juntos para a tela na próxima interrupção com o quadro pronto. Em consoles de 50 Hz, as três cadências de jogo correspondem a 25, 37,5 e 50 atualizações por segundo. A referência do mostrador é NTSC. [Interrupção vertical do NES](https://www.nesdev.org/wiki/NMI)

O mesmo inimigo recebe primeiro o desenho confirmado em *Gradius II* do Famicom. Para os equivalentes restantes, o projeto consulta *Gradius* e *Life Force* dos EUA. Nesta revisão, o esquadrão giratório, os dois sentidos do andarilho, o saltador, o Big Core, os quatro tipos de moai e seus aros usam arte de *Gradius II*. As torretas de *Nemesis 2* também usam a versão de *Gradius II*. Os núcleos com tentáculos mantêm a contraparte identificada em *Gradius* dos EUA. [Comparação dos pixels nos cartuchos](build/inimigos-gradius-ii.png)

A terceira fase tem 432 colunas. Os grupos de seis alternam a trajetória e as formações de oito entram quatro por baixo e quatro por cima. Na coluna 415, a rolagem para para a emboscada das naves de quatro pistas. O Big Core entra na coluna 431. [Mapa reconstruído da ROM do N8](build/nemesis-fase-3.png)

Os 44 moais ocupam os pontos do MSX. Cada estátua abre a boca, dispara, recebe dano durante a rajada e ganha a forma destruída do Famicom quando perde seus 15 pontos de resistência. Tiros comuns tiram cinco pontos e o laser tira três por contato. Os destroços têm a colisão dos seus tiles. O Big Core usa um fundo nativo de 96 × 64 pixels, três barreiras visíveis, quatro saídas de tiro independentes e a rotina de deslocamento baseada no MSX.

A quarta fase tem 456 colunas. Os esquadrões de seis se alternam na abertura. Os 16 setores do MSX comandam os demais grupos, incluindo os andarilhos de *Gradius II* que entram pela esquerda e percorrem o teto ou o chão. Na coluna 369 aparecem cinco canhões destrutíveis, com dois desenhos de projétil. Na coluna 415, a rolagem para e as naves da formação percorrem a tela, procuram a altura do jogador e saem pela esquerda. As ondas terrestres continuam durante o encontro. A rolagem volta depois da última nave e da sua explosão. O Big Core entra na coluna 448. Após a batalha, o warp leva à fase 5 com a nave sob controle do jogador. [Mapa e sprites da fase 4 na ROM do N8](build/nemesis-fase-4.png)

## Ponto atingido na campanha

O primeiro *Nemesis* tem 4.923 colunas de cenário em 12 mapas internos, quatro desvios secretos com retorno, armamentos, Big Core, erupções, os dois núcleos com tentáculos, o canhão da sétima fase e a fortaleza final. A fuga, a explosão do planeta e o bônus levam ao prólogo internacional de *Nemesis 2*. As tandas de seis e os produtores por setor de 32 colunas seguem as tabelas do MSX em todas as fases, com as alturas de entrada e a curva das naves que voltam; nas fases 1, 2 e 8 também com o atraso de 64 atualizações do começo da fase. Na primeira fase, oito andarilhos entram pela esquerda, no teto e no chão, e os saltadores chegam de quatro em quatro. Ainda faltam, por falta de espaço de gráficos, o par e a fila de naves da primeira fase, os canhões das fases 1 a 4 e das fases bônus, as escotilhas das fases 1, 2 e 4, os cinco lançadores da primeira fase e os prêmios das fases bônus. [Formações: MSX x cartucho](../docs/vrc7/n1-formacoes.md)

A dificuldade segue a regra do MSX em todas as fases do primeiro *Nemesis*. Ao começar a partida, ao escolher a fase e depois de perder uma vida, ela vale a fase menos um. Sobe um ponto a cada fase vencida, mas não sobe na entrada nem na saída de uma fase bônus. Sobe também um ponto a cada míssil, Option e escudo pegos, até 15. Dela saem a velocidade dos tiros inimigos e dos anéis dos moais, o tempo até o primeiro tiro, o tamanho das filas, as esperas entre os grupos, a chuva de pedras, o ritmo dos canhões da quarta fase, o passo e os tiros do Big Core e, da dificuldade 8 em diante, os tiros das naves que voltam. [A regra no desmonte e a conferência no cartucho](../docs/vrc7/n1-formacoes.md#dificuldade)

O prólogo de *Nemesis 2* tem dez cenas na sequência internacional e treze na japonesa. A APU e o VRC7 reproduzem as oito vozes do arranjo. O prólogo leva à animação do piloto no hangar e à decolagem. A primeira fase ocupa 480 colunas, com 15 canhões posicionados pela tabela de aparições do MSX. O primeiro chefe usa dez desenhos de dano e seis pontos de disparo. Ao romper o núcleo, o jogador tem 300 quadros para entrar.

Nas três primeiras fases, entrar no chefe leva diretamente ao mapa interno 8. Ao passar pelo núcleo, a nave segue automaticamente até a câmara. A máquina se abre e mostra o resultado da captura. Derrotar o chefe em menos de 300 ticks de combate rende duas armas. De 300 a 899 rende uma e, a partir de 900, aparece **NOTHING**. A sequência respeita as sete armas por piloto. O voo pelo espaço usa o warp quando o jogador segue para outro planeta. Após a transmissão na sétima fase, a nave percorre os planetas na volta até o confronto com Venom em Nemesis.

Em **Silicon Forge → Theater Mode**, use **Language** para escolher inglês ou japonês. Em **Capture**, as setas laterais escolhem o resultado e os números das armas na ordem de aquisição. **A** reproduz e **B** volta à galeria. O final do primeiro jogo inclui a fuga, a explosão do planeta e o bônus. O selo de passagem, o prólogo, o piloto e a decolagem também têm entradas individuais. A reprodução contínua inclui a transmissão de emergência da fase 7, o epílogo do retorno a Nemesis e o pós-créditos estendido. Na campanha, o fim de *Nemesis 2* leva a *Salamander*. O radar permite escolher a ordem dos três planetas. Encontrar o Crystal Breeze abre a rota especial e muda o desfecho. *Nemesis 3* fecha a campanha com onze percursos e dois finais. Os três mapas encontrados durante o voo abrem o caminho para o confronto final. O item secreto altera o epílogo também no Theater.

Na tela **THE END**, **Select** abre a opção de continuar e **A** confirma. Esses comandos correspondem a F5 e à barra de espaço do MSX. Se a contagem expirar, aparece a despedida original.

## Compilação e verificação

Execute [Compilar.cmd](Compilar.cmd) no Windows, mantendo esta pasta ao lado de `BaseMSX`, `BaseNES`, `config`, `tools` e `vendor`. O script usa o Python portátil do projeto e o montador asm6f em `ferramentas`. A ROM jogável é gravada em `build/Nemesis_Legends_VRC7_N8.nes`.

O processo lê as ROMs e seus catálogos locais, monta o código 6502 e relê PRG e CHR do cartucho pronto. Confere endereços, metassprites, paletas, colunas, retornos de rotas secretas, sequências de notas, pausas e pontos de repetição. As imagens desta pasta reconstituem dados gravados no cartucho. A escrita no VRC7 usa uma espera de pelo menos seis ciclos depois da seleção de registrador e de pelo menos 42 ciclos depois dos dados. A taxa de quadros, o áudio de expansão e o save ainda precisam de medição e teste no N8 físico. [Registradores de áudio do VRC7](https://www.nesdev.org/wiki/VRC7_audio)
