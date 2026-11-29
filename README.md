# Acervo de engenharia reversa MSX e NES

O [Nemesis Legends para EverDrive N8](Jogo/build/Nemesis_Legends_VRC7_N8.nes), o [manual do jogo](Jogo/LEIA-ME.md) e as [versões de *Beginning Of The History*](Jogo/Audio/Beginning%20Of%20The%20History/) estão na pasta `Jogo`.

A [lista ativa do NES](BaseNES/Manifest/roms.json) contém Gradius — EUA, Life Force — EUA (edição original) e Gradius II — Japão. A [comparação regional de sprites](Comparacao/sprites-regionais-nes.json) registra as fichas, as imagens e os endereços das diferenças. Para repetir essa conferência, execute `.\vendor\python\python.exe tools/comparar_sprites_regionais.py`.

Abra o [inventário dos assets remontados diretamente das ROMs](Comparacao/assets-da-rom.html). A [lista por cartucho e revisão](Comparacao/assets-da-rom.csv) e a [comparação MSX × NES](Comparacao/assets-em-comum.csv) acompanham a galeria.

Para reproduzir a extração direta, execute `.\vendor\python\python.exe tools/extrair_assets_rom.py` nesta pasta.

## Análises anteriores

Abra [o relatório interativo](Comparacao/relatorio.html) em um navegador local. A [versão em Markdown](Comparacao/relatorio.md) permite ler os resultados e suas limitações sem JavaScript. O estado da investigação, as divergências e a origem de cada resultado estão na [auditoria](Comparacao/auditoria.md).

As [ondas de inimigos e as 42 páginas de borda](Comparacao/ondas-e-paginas.html) têm busca por edição, fase e condição de captura. Cada registro de onda contém a posição na ROM, o resultado em dois núcleos 6502 e as linhas do traço da partida. As duas primeiras arenas de Salamander e a ave de fogo de Gradius II têm imagens pareadas do controle e do bloqueio de uma única alocação. [NES → MSX](Comparacao/ondas-por-registro.csv) · [MSX → NES](Comparacao/ondas-msx-para-nes.csv)

O atlas registra quatro blocos de 1 KiB de padrões de fundo e os 16 códigos de paleta da PPU no mesmo instante de cada captura de borda. A coluna de condição permite filtrar leituras com o índice original e leituras com a entrada selecionada no leitor nativo. O traço conserva o índice anterior, o endereço da ordem, o quadro, a linha de varredura e o banco físico. Nas páginas selecionadas, a exibição pelo percurso ordinário continua em aberto. [Evidência por página](Comparacao/paginas-de-borda.json)

Cada registro de onda remete aos bytes no cartucho, ao gatilho durante a partida quando observado e a dois ensaios de ocupação dos slots. A coluna de comando identifica o descritor do roteiro. O campo de tipo de cada membro registra o valor efetivamente gravado pelo alocador. Na matriz de ondas, uma formação completa exige os tipos e a contagem esperados em uma única ativação. No alinhamento entre edições, cada par do mesmo jogo tem âncoras presentes em todos os alinhamentos máximos. Os deslocamentos de posição são confrontados tanto nos bytes de origem quanto nos slots. O ensaio da guarda segmentada acompanha a arena da sexta fase de Salamander pelos quadros de controle e de bloqueio. [Alinhamentos regionais](Comparacao/ondas-regionais.json) · [Guarda da fortaleza](Comparacao/guarda-da-fortaleza.json) · [Leitores e auditoria](tools/audit_wave_evidence.py)

## Reproduzir em Windows x64

Os mapas de Gradius II, Salamander e Life Force estão no [atlas por página](Comparacao/atlas-fases.html). Cada fase inclui o PNG integral, as tabelas da ROM, a matriz de colisões, os eventos de rolagem e os resultados da execução independente das rotinas 6502. A [comparação de revisões](Comparacao/terreno-regional.json) indica em quais páginas os índices de tile e os seletores de paleta divergem. Em Gradius II, os bytes de ordem posteriores ao último evento têm uma imagem separada. A coluna de página dos arquivos usa índice inicial zero. No primeiro Gradius, a câmera para exatamente em 3.072 pixels na última página da fortaleza. A captura desse instante verificou 41 blocos completos por edição.

Os [recortes entre plataformas](Comparacao/fases-identificadas.html) ligam cada revisão ao mapa e aos seus marcos. Em Gradius de MSX, a captura registra os desvios de bônus e o limite real do percurso observado nas 12 fases. Os arquivos originais de montagem por tabela continuam em Stages/Maps. A pasta percursos traz as grades até a transição observada. Os mapas das operações 1 e 4 de Nemesis 3 têm uma sequência temporal de VDP e coordenadas de rolagem. A captura conserva a entrada natural pela fase anterior e o ensaio assistido dos chefes. Na quarta operação, os registros signals.tsv e gates.tsv identificam as chamadas à rotina de saída e os ajustes do contador entre os quatro encontros. As fontes de Salamander também guardam a leitura japonesa por glifo e a tradução editorial em português.

O [atlas de Gradius](Comparacao/gradius-nes.html) permite navegar pelas 28 fases por edição. O diretório Stages/Maps de cada Gradius de NES inclui uma pasta camera com os mapas coloridos por página, a referência a cada quadro de jogo e as verificações na PPU. As sete fases de Gradius de NES em cada uma das quatro edições têm registros de câmera por quadro e da mudança para a fase seguinte em Stages/Events. O [estudo dos tentáculos](Comparacao/fases-identificadas.html) relaciona a sexta fase de MSX com a quinta do NES. As fichas em Entities/Enemies indicam onde o Z80 desenha os caracteres e onde o 6502 compõe e testa os segmentos no OAM.

A [tela de título japonesa de Gradius](BaseNES/Graphics/UI/nes-gradius-b0634c4779b3a289/gradius/titulo-com-menu.png) conserva o placar e o menu recompostos das duas tabelas. A pasta Text/Original de cada edição contém os 39 pacotes de vídeo e seus letreiros. O autoteste acionado por A e B tem a tela e as somas de PRG e CHR em HiddenContent e Validation.

A [viagem de Nemesis 2 de MSX](BaseMSX/Stages/Events/msx-gradius2-227113f94d9900cb/viagem.json) reúne os percursos das 12 áreas, o sentido de retorno, as entradas musicais por coluna e o ensaio independente no Z80 do openMSX.

O [catálogo musical](Comparacao/catalogo-musical.csv) remete aos FLAC, MIDI e registradores dos cartuchos. A [comparação direta dos drivers](Comparacao/musica-dos-cartuchos.json) conserva a janela melódica e o canal em cada edição. Cada ficha em `BaseNES/Audio/Instruments` identifica o rastreio do Mesen e o resultado de sua comparação com a CPU isolada. Os [ensaios de APU em placa de diagnóstico](Comparacao/placa-de-audio-nes.json) conservam os dez confrontos adicionais. A CPU carrega o comando com a instrução original e o leitor aguarda o vblank da PPU entre as chamadas. O auditor reabre as tabelas e a memória do driver em todos os endereços consultados. Os [créditos de Gradius II](BaseNES/Text/Original/nes-gradius2-0f0990bb5410ce29/creditos/cartoes.json) incluem os tiles da ROM e as imagens verificadas.


Execute no diretório deste arquivo, com espaço para as ROMs, as ferramentas, as capturas e os artefatos gerados.

```powershell
.\Reproduzir.cmd --verify
.\Reproduzir.cmd --jobs 4
```

O primeiro comando relê os arquivos dos manifestos das duas bases, valida as somas SHA-256 e executa a auditoria independente. O segundo executa as etapas pendentes segundo os hashes de entradas e saídas em [etapas.json](checkpoints/etapas.json). O número de trabalhos controla o paralelismo das etapas que o aceitam. O alinhamento de terreno usa CUDA quando há uma GPU NVIDIA compatível e usa CPU nos demais ambientes. A distribuição inclui o compilador NVRTC, o código do kernel e os respectivos hashes em [gpu.lock.json](config/gpu.lock.json). A variável NEMESIS_COMPUTE aceita cpu, cuda ou auto. O programa [verify_acceleration.py](tools/verify_acceleration.py) compara as matrizes completas calculadas pelos dois caminhos. [Documentação da CUDA Driver API](https://docs.nvidia.com/cuda/cuda-driver-api/group__CUDA__EXEC.html)

Para reconstruir em uma pasta nova, crie uma cópia de trabalho com o comando abaixo e execute o segundo comando dentro dela. A pasta de destino deve estar vazia para proteger arquivos existentes. O material de entrada acompanha a cópia.

```powershell
.\Reproduzir.cmd --fresh D:\ReproducaoNemesis
D:\ReproducaoNemesis\Reproduzir.cmd --jobs 4
```

Após as duas execuções, o comando abaixo compara os registros do banco pela chave primária e o SHA-256 dos arquivos de ambas as bases. O resultado fica em `checkpoints/segunda-construcao.md`, e o JSON correspondente traz os caminhos e as divergências.

```powershell
.\vendor\python\python.exe tools\compare_builds.py D:\ReproducaoNemesis
```

A distribuição contém CPython, bibliotecas Python, Mesen, openMSX com C-BIOS, SJAsmPlus, FFmpeg e Nestopia. As revisões das ferramentas e os binários nativos têm hashes nos arquivos [dependencies.lock.json](config/dependencies.lock.json) e [native.lock.json](config/native.lock.json). O preparo original de downloads está em [bootstrap.py](tools/bootstrap.py). A execução com as entradas fornecidas funciona sem acesso ao NAS ou à internet. As ROMs de trabalho são cópias byte a byte e os ZIPs NES também estão preservados. Os ensaios de seleção de fase atuam em RAM ou no estado transitório do emulador.

## Estrutura

- [BaseMSX](BaseMSX/Manifest/roms.json) e [BaseNES](BaseNES/Manifest/roms.json) têm a mesma árvore por categoria. As revisões recebem IDs derivados de SHA-256. A associação entre ID, jogo, região, mapper, arquivo e origem fica nos manifestos.
- Em cada base, os subdiretórios de Validation contêm capturas de partida, RAM, memória de vídeo, registros, scripts de estímulo e ensaios por fase. Em cada ROM NES, os arquivos de áudio APU têm registros ordenados de sete bytes, com quadro de 32 bits, endereço de 16 bits e valor de oito bits, little-endian. Os ensaios contínuos documentam seu formato binário, entradas e registradores em capture.json.
- Stages/Maps contém a imagem e a grade comprimida em JSON por mapa decodificado. Nos percursos contínuos, gameplay.png acompanha a área visitada e nametables.png mostra os trechos de fundo reconstituídos da PPU e confirmados pela saída de vídeo. Os dois arquivos usam as mesmas coordenadas de câmera. Deslocamentos da captura são registrados em camera.json.gz.
- ReverseEngineering contém os bancos e suas listagens. As listagens MSX têm verificações binárias por banco. No NES, o CDL distingue bytes executados, dados lidos e bytes sem marca nas execuções feitas. Os bancos preservam os bytes físicos inclusive onde a interpretação continua aberta.
- Cada base guarda os hashes de seus arquivos e o catálogo por revisão em Manifest. Os arquivos JSON do manifesto de arquivos excluem a própria lista para evitar autorreferência.
- [Comparacao](Comparacao/relatorio.md) guarda matrizes por sentido, evidência relacional, índices de semelhança, catálogos, relatórios e a base SQLite. Um grupo de relação pode ter vários IDs em cada lado. A coluna layer identifica conteúdo semântico, observação, primitiva técnica ou referência auxiliar.
- Em logs ficam as saídas dos extratores e em checkpoints ficam as assinaturas das etapas e as repetições de controle. As trilhas MIDI são aproximações tonais. Os registros brutos e o áudio PCM permitem examinar detalhes que o MIDI não representa.

## Consultar o banco

O banco contém as tabelas rom, element, relation, member, evidence, assessment e candidate. A visão matrix expõe o sentido, a classificação e os arquivos associados. A consulta abaixo lista as contrapartes de áudio por revisão. A tabela candidate guarda os pares sugeridos, o método, a pontuação e as medições originais. O código de classificação UNCERTAIN abrange hipóteses abertas.

```sql
SELECT g.id, a.name AS nome_msx, b.name AS nome_nes, g.classification
FROM relation AS g
JOIN member AS ma ON ma.relation_id = g.id AND ma.side = 'MSX'
JOIN member AS mb ON mb.relation_id = g.id AND mb.side = 'NES'
JOIN element AS a ON a.id = ma.element_id
JOIN element AS b ON b.id = mb.element_id
WHERE a.category = 'áudio'
ORDER BY g.id, b.rom_id;
```

O campo detail_json da tabela evidence traz os quadros e canais da comparação. A confiança é uma avaliação técnica ligada aos testes documentados. As porcentagens do relatório usam IDs por revisão ou uniões de endereços físicos conforme o indicador.

## Referências técnicas

As anotações e os decodificadores MSX usados como ponto de partida são rastreáveis a quatro repositórios fixados por commit. A remontagem foi realizada sobre as ROMs do acervo com o montador incluído. [Nemesis](https://github.com/antxiko/Nemesis-disassembly) · [Nemesis 2](https://github.com/antxiko/Nemesis2-disassembly) · [Nemesis 3](https://github.com/antxiko/Nemesis3-disassembly) · [Salamander](https://github.com/antxiko/Salamander-disassembly)

O decodificador de terreno e ondas CNROM usa referências de formato e procura os leitores em cada revisão real. Os registros empregados na seleção de fase japonesa foram confrontados com os rastros e as músicas de execução. [Mixup](https://github.com/Fabulu/Mixup) · [Ensaio original de RAM de Salamander, Famicom](https://wikiwiki.jp/nnnes1/%E6%B2%99%E7%BE%85%E6%9B%BC%E8%9B%87)

Os arquivos brutos, as gravações de driver e os jogos originais permanecem as referências primárias do projeto. [API Lua do Mesen](https://github.com/SourMesen/Mesen2/blob/2.1.1/UI/Debugger/Documentation/LuaDocumentation.json) · [Comandos do openMSX](https://openmsx.org/manual/commands.html)
