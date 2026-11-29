"""Publica o relatório técnico local a partir do catálogo e da auditoria independente."""
from collections import Counter,defaultdict
from html import escape
from urllib.parse import quote
import sqlite3
from catalog import CODES,csvfile
from common import *

OUT=ROOT/"Comparacao"
def pct(a,b):return (f"{a*100/b:.2f}".replace(".",",")+"%") if b else "indeterminado"
def short(r):
    if r["platform"]=="NES":return r["name"]
    return {"gradius":"Gradius / Nemesis","gradius2":"Gradius 2 / Nemesis 2","salamander":"Salamander","nemesis3":"Gofer no Yabou Episode II / Nemesis 3"}[r["game"]]
def link(path):return "../"+quote(path,safe="/-_.")
def main():
    regional=read(OUT/"ondas-regionais.json")["coverage"]
    au=read(OUT/"auditoria.json");roms=corpus();byr={r["id"]:r for r in roms};by_a={x["id"]:x for x in au["roms"]};rels=read(OUT/"relacoes.json")
    db=sqlite3.connect(OUT/"correspondencias.sqlite");db.row_factory=sqlite3.Row
    nodes=[dict(x) for x in db.execute("select e.*, a.classification from element e join assessment a on e.id=a.element_id order by e.rom_id,e.category,e.id")]
    byid={x["id"]:x for x in nodes};candidates=defaultdict(list)
    candidate_count=db.execute("select count(*) from candidate").fetchone()[0]
    for a,b,method,score in db.execute("select source_id,target_id,method,score from candidate order by method,score desc,source_id,target_id"):
        for src,dst in ((a,b),(b,a)):
            if len(candidates[src])<3 and not any(v[0]==dst for v in candidates[src]):candidates[src].append([dst,method,round(score,4)])
    db.close()
    sem=[n for n in nodes if n["layer"]=="semantico"];class_counts=Counter(n["classification"] for n in sem);nmsx=sum(n["platform"]=="MSX" for n in sem)
    files=au["files"];counts=defaultdict(Counter)
    for n in nodes:counts[n["rom_id"]][n["category"]]+=1
    maps=sum(r["static_maps"] for r in au["roms"]);continuous=sum(len(r.get("continuous_routes",[])) for r in au["roms"])
    ppu=sum(r["terrain_vs_ppu"]["cells_compared"] for r in au["roms"]);ppe=sum(r["terrain_vs_ppu"]["cells_equal"] for r in au["roms"])
    prg=sum(x.get("PRG_bytes",0) for x in au["roms"]);execbytes=sum(x.get("PRG_CDL_union",0) for x in au["roms"])
    z=sum(x.get("reassembled_bytes",0) for x in au["roms"]);annotated=sum(x.get("addressed_data_bytes",0) for x in au["roms"])
    msxa=sum(x["MSX_audio_commands_verified"] for x in au["roms"]);aux=sum(x["verified_tracks"] for x in au["auxiliary_music"])
    sequences=[s for x in au["roms"] for s in x.get("cutscene_replay",[])];sceneframes=sum(s["keyframes"] for s in sequences);sceneexact=sum(s["entire_screen_pixel_exact"] for s in sequences)
    chrplacements=sum(s["tile_placements"] for x in au["roms"] for s in x.get("VRC4_CHR_validation",[]));rep=sum(x["files_compared"] for x in au["independent_gameplay_repeats"])
    gfx=[x for x in nodes if x["image"]];aud=[x for x in nodes if x["audio"]]
    inventory=[];progress=[]
    for r in roms:
        a=by_a[r["id"]];row=[r["platform"],short(r),a["static_maps"],len(a.get("continuous_routes",[])),counts[r["id"]]["inimigo"]+counts[r["id"]]["tipo de entidade"],counts[r["id"]]["onda"]+counts[r["id"]]["spawn"],a["MSX_audio_commands_verified"] if r["platform"]=="MSX" else a["cartridge_sound"]["commands"],sum(n["rom_id"]==r["id"] and n["layer"]=="semantico" for n in nodes)]
        inventory.append(row)
        progress.append({"id":r["id"],"name":short(r),"platform":r["platform"],"sha256":r["sha256"],"mapper":r["mapper"],"bytes":r["size"],"mapas":a["static_maps"],"percursos":len(a.get("continuous_routes",[])),"coverage":f"{a['PRG_CDL_union']}/{a['PRG_bytes']} bytes PRG lidos ou executados" if r["platform"]=="NES" else f"{a['reassembled_banks']} bancos reassemblados"})
    results=[{"codigo":c,"MSX":sum(x["platform"]=="MSX" and x["classification"]==c for x in sem),"NES":sum(x["platform"]=="NES" and x["classification"]==c for x in sem),"total":class_counts[c],"percentual":pct(class_counts[c],len(sem))} for c in CODES]
    coverage={"roms":len(roms),"rom_bytes":au["rom_bytes"],"msx_byte_reassembly_numerator":z,"msx_byte_reassembly_denominator":sum(x["size"] for x in roms if x["platform"]=="MSX"),"msx_annotated_data_union":annotated,"nes_CDL_numerator":execbytes,"nes_CDL_denominator":prg,"semantic_records":len(sem),"msx_semantic_records":nmsx,"nes_semantic_records":len(sem)-nmsx,"global_semantic_denominator":None,"global_extraction_denominator":None,"global_reconstruction_denominator":None,"directional_status_by_semantic_element":results,"static_maps":maps,"continuous_route_maps":continuous,"msx_sound_commands_rendered":msxa,"auxiliary_NES_tracks":aux,"classified_records":len(sem)-class_counts["UNCERTAIN"],"relations":len(rels),"technical_and_auxiliary_and_observation_records":len(nodes)-len(sem),"criteria":"Contagem por ID e por revisão. Uma relação com várias revisões conta uma vez por ID de elemento no seu sentido. Métricas de bytes são uniões de offsets físicos."}
    audio_replay=read(OUT/"replay-musical-msx.json");coverage["replay_musical_MSX"]=audio_replay
    atlas=read(OUT/"atlas-cobertura.json")
    wave=read(OUT/"ondas-cobertura.json");coverage["ondas_e_paginas"]=wave
    coverage["atlas_Gradius_II_Salamander_Life_Force"]=atlas
    classic=next(a["classic_world"] for a in au["roms"] if "classic_world" in a)
    animated=next(a["character_scenes"] for a in au["roms"] if "character_scenes" in a)
    coverage["Nemesis_3_character_scenes"]=animated
    coverage["Gradius_MSX_confirmed_routes"]=classic
    coverage["Gradius_transitions_NES"]=sum(a["classic_articulated"]["transitions"] for a in au["roms"] if a.get("classic_articulated",{}).get("transitions"))
    coverage["Gradius_NES_camera"]={key:sum(a["classic_camera"][key] for a in au["roms"] if "classic_camera" in a) for key in ("maps","pages","direct_page_palettes","same_address_PPU_blocks","native_6502_cells","pixels_reconstructed_again")}
    coverage["Gradius_NES_video_packets"]={key:sum(a["classic_video_packets"][key] for a in au["roms"] if "classic_video_packets" in a) for key in ("packet_calls","RLE_chunks","RLE_bytes","menu_PPU_bytes","glyph_pixels","diagnostic_states")}
    native=[a["cartridge_sound"] for a in au["roms"] if "cartridge_sound" in a]
    sound={k:sum(v.get(k,0) for v in native) for k in ("commands","requests_seen","oracle_exact","board_tests","board_exact","verified_command_sequences","ticks","equal_ticks","MIDI","DMC_payloads_by_revision","PCM_verified_files","PCM_samples_by_channel")}
    coverage["NES_audio_by_cartridge"]=sound
    dump(OUT/"cobertura.json",coverage)
    gaps=[]
    for r in roms:
        rid=r["id"];msx=r["platform"]=="MSX";info=by_a[rid];c=counts[rid]
        banked=not msx and r["game"]!="gradius"
        route_dirs=base(r)/"Validation"/rid
        routes=len(list(route_dirs.glob("raster-*/capture.json"))) if not msx else sum(len(list(route_dirs.glob(p))) for p in ("route-*/result.json","stage-*/scenario.json","world-*/route.json"))
        if r["game"]=="gradius":
            routes=len(read(base(r)/"Stages/Maps"/rid/"route-index.json")) if msx else info["classic_articulated"]["transitions"]
        if msx and r["game"]=="gradius2":routes=len(info["Nemesis2_progression"]["maps"])
        completed_routes=banked or r["game"]=="gradius"
        for topic,known,measure,need in [
            ("Terreno estático",info["static_maps"],"mapas por tabelas", "testar alterações de terreno, rotas condicionais e efeitos de dificuldade" if completed_routes else "validar transições, áreas secretas, mudanças de tiles e os limites de cada rota"),
            ("Percurso observado",routes,"ensaios instrumentados por fase","testar percursos alternativos e condições de dificuldade" if completed_routes else "comparar rotas condicionais e identificar o evento de término em cada captura"),
            ("Comportamento",c["inimigo"]+c["chefe"]+c["tipo de entidade"]+c["entidade articulada"],"tipos ou fichas","rastrear todas as transições de estado, hitboxes, dano, pontuação e níveis de dificuldade por entidade"),
            ("Animações",c["sequência visual"],"sequências identificadas","determinar duração e ordem de cada ciclo de entidade em todas as condições"),
            ("Texto",c["texto original"]+c["palavra na interface"]+c["letreiro"]+c["texto de encerramento"],"mensagens e palavras de interface","resolver glifos e validar cada ponteiro com seu contexto e fonte"),
            ("Áudio",info["MSX_audio_commands_verified"] if msx else info["cartridge_sound"]["commands"],"comandos de driver com transcrição","verificar ciclos e testar em partida as chamadas cujo contexto continua desconhecido"),
            ("Conteúdo condicional",c["segredo"],"entradas por revisão","seguir referências de todas as rotinas condicionais e testar rotas alternativas"),
            ("Correspondência",sum(n["rom_id"]==rid and n["classification"]!="UNCERTAIN" for n in sem),"IDs com identidade fundamentada","testar candidatos documentados com evidências de função e de execução nas duas plataformas")]:
            gaps.append([rid,short(r),topic,known,measure,"total do jogo indeterminado",need])
    csvfile(OUT/"lacunas-por-rom.csv",["rom","edicao","categoria","quantidade_registrada","unidade","denominador_de_completude","evidencia_que_falta"],gaps)
    defs={"EXACT":"equivalência integral","ADAPTED":"equivalência adaptada","PARTIAL":"equivalência parcial","SPLIT":"elemento dividido","MERGED":"elementos combinados","REPLACED":"substituído","UNCERTAIN":"inconclusivo","ABSENT":"ausência sustentada","EXCLUSIVE":"exclusividade sustentada"}
    def tab(head,rr):return "| "+" | ".join(head)+" |\n|"+"|".join("---" for _ in head)+"|\n"+"\n".join("| "+" | ".join(str(i).replace("|","\\|") for i in row)+" |" for row in rr)+"\n"
    highlights=[]
    for g in rels:
        if not g["evidence"] or "reference_match" not in g["evidence"][0]:continue
        n=byid[g["msx"][0]];m=byid[g["nes"][0]];q=g["evidence"][0]["reference_match"]
        highlights.append([n["name"],m["name"],q["equal_intervals"],pct(q["rhythm_agreement"],1),len(g["nes"])])
    issues=au["open_issues"]
    md=f"""# Engenharia reversa de Gradius, Nemesis e Salamander

## Estado da reconstrução

A análise abrange {len(roms)} revisões originais de cartucho do acervo, quatro de MSX e nove de NES/Famicom, com {au['rom_bytes']:,} bytes de entrada. As bases já permitem consultar mapas, sprites compostos, ondas de inimigos, registros de áudio, diálogos e provas por revisão. A reconstrução integral permanece aberta.

O inventário tem {len(nodes)} registros, dos quais {len(sem)} são unidades de conteúdo identificadas ou localizadas. {len(sem)-class_counts['UNCERTAIN']} dessas unidades participam de uma correspondência fundamentada. Há também {len(nodes)-len(sem)} primitivas gráficas, intervalos anotados, observações ou referências auxiliares. Os arquivos têm manifesto próprio e uma relação pode abranger várias revisões. [Inventário por categoria](inventario.csv) · [Matriz completa](matriz.csv) · [Banco SQLite](correspondencias.sqlite) · [Relatório interativo](relatorio.html)

## Inventário por ROM

Os índices de fase mantêm a numeração interna de cada jogo. Uma onda é uma entrada do roteiro de geração. A contagem de objetos por fase usa uma entrada com sua condição, inclusive quando duas fases reutilizam os mesmos bytes.

{tab(["Sistema","Edição","Mapas por tabelas ROM","Percursos por câmera","Tipos de entidades e inimigos","Ondas e spawns","Áudio próprio","Unidades de conteúdo"],inventory)}
O conjunto inclui a edição promocional ArchiMENdes Hen, as duas revisões americanas de Life Force e Gofer no Yabou Episode II de MSX. A tabela de variantes do acervo preserva os hashes de candidatas externas ao corpus. [Manifesto MSX](../BaseMSX/Manifest/roms.json) · [Manifesto NES](../BaseNES/Manifest/roms.json) · [Variantes examinadas](../BaseMSX/Metadata/candidatos-do-acervo.json)

## Ondas de inimigos nas duas plataformas

As nove ROMs do NES contêm {wave['nes_records']} ocorrências de onda. O Mesen e um segundo núcleo 6502 produziram os mesmos slots, tipos, posições, estados e variantes para {wave['native_allocations']} membros com slots livres. Com os slots já ocupados, {wave['blocked_records']} ocorrências deixaram de criar membros. Os percursos de jogo registraram {wave['trigger_seen']} gatilhos e confirmaram a composição completa de {wave['complete_in_route']} ondas. [Matriz de ondas](ondas-por-registro.csv) · [Registros por onda](ondas-por-registro.json)

No MSX, {wave['msx_indexed_and_groups']} entradas de inimigo ou grupos com disparo registrado alimentaram a busca inversa, acompanhadas de {wave['generator_windows']} janelas de geração e {wave['msx_births']} alocações observadas. Cada registro do NES foi confrontado com todos os registros de aparecimento ou formação elegíveis do MSX. A investigação identificou {wave['counts'].get('ADAPTED',0)} ondas do NES com contrapartes adaptadas, {wave['counts'].get('PARTIAL',0)} com preservação parcial e {wave['counts'].get('UNCERTAIN',0)} cuja identidade continua inconclusiva. Cada onda é contada uma vez por revisão. O último registro do campo solar de Gradius II aciona a ave de fogo, também registrada em Nemesis 3 de MSX. Nas quatro edições de Salamander, a última onda da primeira fase aciona o chefe cerebral. O ensaio da segunda fase associa a última onda aos segmentos dos braços. O corpo do núcleo continua visível com a alocação suprimida. Os pares de formações aceitos em Gradius preservam a ordem a partir da entrada da fase, alternam a altura, repetem a distância entre gatilhos e compartilham a primeira mudança de direção reproduzida nas duas CPUs. [Examinar as evidências](ondas-e-paginas.html) · [Auditoria das ondas](auditoria-ondas-e-paginas.json)

Na fortaleza de Salamander, suprimir a onda do tipo 66 remove a guarda segmentada nas quatro edições de NES. O olho e o corpo esférico continuam visíveis. O MSX registra a entrada da esfera no chefe 07. A identidade da guarda no MSX continua em aberto. [Quadros e OAM das quatro edições](guarda-da-fortaleza.json)

As nove edições do NES contêm {regional['families']} grupos de ocorrências após o alinhamento entre revisões. O teste compara cada par de edições do mesmo jogo, verifica a ordem dos gatilhos e distingue registros idênticos, translações da formação e deslocamentos do gatilho. Os IDs individuais continuam disponíveis nas duas matrizes por plataforma. [Comparação entre edições](ondas-regionais.json) · [Grupos por ocorrência](ondas-regionais.csv)

## Gráficos, fases e entidades

Os {maps} mapas de terreno foram reconstruídos a partir das estruturas das ROMs. Para Gradius II de Famicom e as quatro edições de Salamander e Life Force, o atlas percorre {atlas['stages']} fases e {atlas['pages']} posições de página. Cada página tem seus metatiles, atributos, colisões e limiares de progressão. As rotinas originais de 6502 reproduziram {atlas['native_cells']} células durante os ensaios. A comparação com a PPU confirmou {atlas['ppu_anchors']} posições distintas de blocos. A auditoria também conferiu {atlas['pixels']} pixels da renderização programática. As capturas durante a área visível forneceram perfil gráfico direto para {atlas['direct_profile_pages']} das {atlas['pages']} posições. Das 42 páginas de borda, 25 foram observadas com o índice original e 17 exigiram seleção temporária do índice durante a leitura do cartucho. A captura preserva a paleta, as quatro janelas físicas de CHR e a nametable no mesmo instante do raster. [Medições por página](ondas-e-paginas.html). [Atlas de fases por edição](atlas-fases.html) · [Índice CSV](atlas-fases.csv) · [Conferência por fase](atlas-fases.json)

O roteiro dessas cinco ROMs contém {atlas['waves']} ondas. Na captura usada para montar esse atlas, o Mesen registrou {atlas['waves_observed']} disparos distintos e a mudança de índice de fase em {atlas['stage_change_seen']} de {atlas['stages']} ensaios de fase, considerando os roteiros de controle e a mira dirigida na sequência de chefes da quinta fase de Gradius II. Foram testadas as três posições do scroll ao redor de cada um dos {atlas['thresholds']} limiares de progressão. Gradius II guarda {atlas['stored']-atlas['pages']} entradas adicionais depois do limite indicado pelo roteiro. Elas têm imagens próprias e sua função durante o jogo continua aberta. [Ondas e progressão por página](atlas-fases.html) · [Denominadores](atlas-cobertura.json)

As três edições ocidentais de Life Force compartilham os índices de tiles e os atributos de cenário nas seis fases. Na primeira fase japonesa, o desenho tem uma linha adicional de oito pixels, visível abaixo das 24 linhas comuns. A comparação registra as diferenças de tiles e atributos de cada página para os {atlas['regions']} confrontos entre edições e fases. [Comparação regional célula por célula](terreno-regional.json)

As capturas de câmera produziram {continuous} percursos. Cada um guarda a imagem de gameplay, a reconstrução a partir da memória de vídeo e uma máscara da área realmente observada. Em Salamander de MSX, sete novos percursos mantêm ativa a rotina de atualização e limitam a proteção contra dano às leituras do teste de colisão. Oito invocações controladas do inicializador de chefe registram 150 quadros cada, com estados de RAM, padrões da VRAM e composição dos sprites. Cada uma das 31 fases de NES do atlas tem poses do encontro, registradas com a RAM, a PPU e a OAM. As máscaras indicam quais pixels foram conferidos. Na fase 5 de Gradius II, o cérebro com olho e tentáculos constitui um confronto intermediário da sequência de chefes. O encontro corresponde ao primeiro chefe de Salamander nas duas plataformas. A esfera com núcleo e olho na parte inferior também aparece na fase 6 de Salamander em ambas as plataformas. [Chefes de MSX](../BaseMSX/Entities/Bosses/msx-salamander-edbbba820ac67d6a/bosses.json) · [Chefes da edição japonesa de NES](../BaseNES/Entities/Bosses/nes-salamander-fce0e800062bb97f/bosses.json)

Nas quatro revisões de Gradius de NES, o roteiro contém 718 entradas de ondas por ROM. O catálogo preserva tipo, ponto de disparo no scroll, descritor e parâmetros de formação. A composição da nave do jogador foi confirmada pelo cruzamento das coordenadas da RAM com os atributos de sprites no hardware nas duas plataformas. Em Nemesis 2, cinco tipos de chefes têm fichas de composição, atributos de resistência e os endereços das rotinas de dano. As duas fases de Nemesis 3 que são desenhadas por eventos têm registros de execução separados dos nove terrenos roláveis.

Em Nemesis 2 e Nemesis 3, 65 e 74 tipos de entidades têm fichas individuais de sete bytes. Cada ficha indica o contador inicial de resistência, os limites vertical e horizontal usados na colisão, tipo de desenho, cor, padrão e endereço da rotina de inicialização. A mesma tabela inclui objetos coletáveis. Em 139 ensaios independentes, um por tipo, o Z80 copiou para a RAM os sete valores previstos. Duas partidas com entradas de controle produziram mais 564 inicializações observadas de cinco tipos. Cada ensaio conserva os 64 bytes do registro antes de executar a rotina específica. [Nemesis 2](../BaseMSX/Entities/Enemies/msx-gradius2-227113f94d9900cb/actor-types.json) · [Nemesis 3](../BaseMSX/Entities/Enemies/msx-nemesis3-fb4f66bcc3eabaf7/actor-types.json)

Em Salamander de MSX, o Z80 inicializou os 65 tipos da tabela em ensaios individuais. Para cada tipo, os sete campos foram conferidos com a ficha na RAM, inclusive a resistência e as dimensões usadas no teste de colisão. Nos sete percursos, 44 tipos produziram 110.748 observações. As 491 descrições de pose por tipo e fase registram posição, cor, orientação e figura de cada componente. Cada trajetória conserva os horários de amostragem. [Objetos e trajetórias de Salamander](../BaseMSX/Entities/Enemies/msx-salamander-edbbba820ac67d6a/actor-types.json)

Os 12 percursos de Gradius de MSX alcançaram o código que muda a fase. A auditoria reconstituiu {classic['native_tiles']} células até essas transições. As últimas quatro rotas retornam às fases 3, 4, 5 e 8. Nas fases 3 e 6 o gerador de estrelas continua até o fim observado da operação. Os arquivos de percurso conservam essa extensão e a base também preserva os mapas montados apenas pelas tabelas de cenário. O motor tem 31 tipos com duas tabelas de despacho. As capturas registraram {classic['actor_observations']} posições e estados e confirmaram {classic['hardware_sprite_poses']} poses na tabela de sprites do VDP. [Mapas e transições de Gradius](../BaseMSX/Stages/Maps/msx-gradius-3210f8a0f2309dd4/route-index.json) · [Condições de acesso aos bônus](../BaseMSX/Stages/Events/msx-gradius-3210f8a0f2309dd4/bonus.json)

Nas operações 1 e 4 de Nemesis 3, o valor FFFF na tabela de terreno aciona o gerador de estrelas. O jogo desenha sóis, oponentes e chefes como caracteres no cenário. As duas sequências têm painéis cronológicos, índices de rolagem por quadro e os registros originais de vídeo. O auditor conferiu {animated['boss_pixels']} pixels em {animated['boss_poses']} poses. A fase 4 só iniciou corretamente quando o roteiro entrou nela a partir da fase 3. O ensaio de saída da fase 1 ativou a condição de vitória em RAM. Na fase 4, o roteiro chamou a saída original de cada chefe e ajustou o contador entre os encontros. A tabela física selecionou os quatro chefes na ordem 0B, 01, 03, 04, e a execução registrou a passagem para a fase 5. [Operação solar](../BaseMSX/Stages/Maps/msx-nemesis3-fb4f66bcc3eabaf7/cena-01/cena.json) · [Sequência de chefes](../BaseMSX/Stages/Maps/msx-nemesis3-fb4f66bcc3eabaf7/cena-04/cena.json)

Os recortes documentam 11 correspondências de fase em 41 confrontos por revisão. Os sóis e a ave de fogo ligam a primeira operação de Nemesis 3 de MSX à primeira de Gradius II de Famicom. Nos 28 mapas do primeiro Gradius de NES, o código original reproduziu {coverage["Gradius_NES_camera"]["native_6502_cells"]} células. O vídeo forneceu o banco CHR e a paleta diretamente em {coverage["Gradius_NES_camera"]["direct_page_palettes"]} das {coverage["Gradius_NES_camera"]["pages"]} páginas. O [atlas de Gradius](gradius-nes.html) dá acesso às capturas das quatro edições. As sete fases do primeiro Gradius de NES têm correspondentes identificados no MSX. As cabeças de pedra e os anéis aparecem na terceira fase das duas versões. A fortaleza final passa da oitava para a sétima posição. O corredor celular passa da fase 7 de Gradius no MSX à fase 6 no NES. Os tentáculos da fase 6 de Gradius de MSX correspondem aos da fase 5 de NES. Ali, quatro grupos móveis têm seis segmentos cada. O tiro danifica o terceiro segmento e a resistência aumenta com a dificuldade interna. As quatro edições originais de NES registraram a mudança de fase nos 28 percursos do primeiro Gradius. A segunda operação de Salamander no NES combina o campo vertical e o chefe mecânico da operação 2 de MSX com um tema tocado na operação 3 de MSX. Os registros de chamadas de áudio trazem a fase ativa e o contexto da execução. [Comparação visual das fases](fases-identificadas.html)

O alinhamento dos perfis de terreno e a comparação das silhuetas indexam candidatos em ambos os sentidos. O cálculo do terreno aceita CPU e CUDA. A comparação usa quatro faixas de ocupação e registra a melhor subsequência com penalidade para lacunas. Posição ordinal ou semelhança geométrica, isoladamente, recebem classificação inconclusiva. [Perfis de terreno](estrutura-das-fases.json) · [Sprites do hardware](silhuetas.json) · [Correspondentes de entidades compostas](silhuetas-de-entidades.json) · [Catálogo visual](catalogo-visual.csv)

Seis melhorias do primeiro Gradius têm correspondência funcional comprovada entre o cartucho de MSX e as quatro edições de NES. Para velocidade, míssil, tiro duplo, laser, opção e escudo, a relação registra os bytes das rotinas que implementam o efeito. A busca de correspondentes para ondas e spawns considera momento do scroll, altura e tamanho da formação. Diferenças entre uma entrada de objeto e uma onda de ataque ficam em aberto. [Candidatos por evento](ondas-candidatas.json) · [Busca por texto e contexto](textos-candidatos.json)

Em Gradius II de Famicom, {chrplacements} ocorrências de tiles nos sete percursos coincidiram nos 64 pixels com padrões do CHR físico sob a paleta capturada. Quando o mesmo desenho existe em mais de um endereço físico, a evidência conserva as alternativas. Em Salamander japonês, o ensaio contínuo usa a proteção do jogador no endereço 0074 e verifica o índice de fase em 0030. As primeiras sondas de 7.200 quadros usaram o endereço da edição americana e têm menos força para essa edição.

## Música e efeitos

A execução dos drivers dos cartuchos de MSX produziu {msxa} comandos com registros por quadro, áudio e MIDI tonal. O traço registra PSG e, conforme o cartucho, SCC. Os limites de cada ensaio constam nos metadados. O MIDI representa alturas e durações dos canais tonais. Ruído, envoltórias, PCM e características da síntese dependem dos registros e do áudio. Nas nove ROMs de NES há registros diretos de APU e gravação estéreo de uma segunda implementação de emulador. Os quatro contêineres NSFe totalizam {aux} faixas auxiliares. Cada faixa registra quais bytes utilizados coincidem com cada revisão.

Nos nove cartuchos de NES, os drivers produziram {sound['commands']} comandos com transcrições por canal, MIDI e FLAC. Os leitores musicais guardam os bancos originais byte a byte. A identificação do endereço de cada comando remete à ROM local. Os ensaios de gameplay registraram {sound['requests_seen']} solicitações ao driver. Em outra execução, o Mesen reproduziu {sound['equal_ticks']} de {sound['ticks']} ticks com as mesmas escritas de APU da CPU isolada, na mesma ordem. Nesse leitor, a sequência inteira coincidiu em {sound['oracle_exact']} comandos. A placa diagnóstica refez os dez casos estudados com uma chamada por quadro de vídeo e confirmou {sound['board_exact']} deles. Somando os dois ensaios, {sound['verified_command_sequences']} comandos coincidiram integralmente até seu limite de teste. [Validação na placa de áudio](placa-de-audio-nes.json) A decodificação independente conferiu {sound['PCM_samples_by_channel']} amostras por canal nos {sound['PCM_verified_files']} arquivos FLAC. As transcrições publicadas usam o rastro de hardware e registram qual leitor o produziu. O banco guarda os registradores de síntese, ruído e amostras DMC endereçadas. [Comparação musical entre os cartuchos](musica-dos-cartuchos.json) · [Índice do driver de Gradius II](../BaseNES/Audio/Original/nes-gradius2-0f0990bb5410ce29/comandos/index.json) · [Canais e parâmetros de síntese](../BaseNES/Audio/Instruments/nes-gradius2-0f0990bb5410ce29/indice-APU.json)

As correspondências abaixo usam transcrições extraídas dos dois cartuchos, além de uma chamada registrada na edição de NES ou de um motivo encontrado durante uma partida. A concordância é medida por intervalos e pelo espaçamento entre os ataques após a normalização do andamento.

{tab(["Contexto no MSX","Faixa no NES","Intervalos sucessivos iguais","Concordância rítmica","Edições NES corroboradas"],highlights)}
As faixas, os índices de canal e as janelas em quadros estão disponíveis para reprodução e conferência. [Catálogo musical](catalogo-musical.csv) · [Motivos e candidatos](motivos-musicais.json) · [Relações com provas](relacoes.json)

O replay de todos os pedidos de som, inclusive os repetidos, reproduziu os estados finais de PSG e SCC nos {audio_replay['end_states_equal']} quadros das quatro provas em openMSX. Em {audio_replay['fully_ordered_ticks']} quadros, a sequência de escritas também coincidiu. [Provas por ROM](replay-musical-msx.json)

Também há gravações de partida do próprio misturador do openMSX nas quatro revisões. Os registros de PSG desses ensaios coincidiram integralmente com os do roteiro de controle. Nas edições americanas e europeia de Life Force, um ensaio com duas sequências de entrada confirmou a passagem de 3 para 30 vidas. O traço registra a alteração de 07EF e o contador em 0034.

## Texto e conteúdo condicional

Nas quatro edições de Gradius de NES, o catálogo reproduz os 39 pacotes de vídeo de cada ROM, as duas telas RLE e os letreiros. O título completo, incluindo a seleção dos jogadores, coincide com os 1.024 bytes da tabela de nomes de cada edição. A seleção de um jogador, a de dois jogadores e o cabeçalho PLAY SELECT têm correspondentes no menu de Gradius de MSX. [Letreiros do cartucho europeu](../BaseNES/Text/Original/nes-gradius-268dc4b5b344e06e/gradius/letreiros.json) · [Título japonês com o placar](../BaseNES/Graphics/UI/nes-gradius-b0634c4779b3a289/gradius/titulo-com-menu.png)

Com A e B pressionados desde o reset, as quatro ROMs de Gradius de NES executaram seu autoteste de PRG e CHR. No exemplar europeu, o programa calculou D756 para o PRG e comparou com D4C5. A tela mostrou GRADIUS TEN e KONAMI ONE. No americano, a soma foi D4C5 e a tela mostrou GRADIUS ONE e KONAMI ONE. O relatório individual guarda também as somas dos dois cartuchos japoneses e o ensaio que inverte cada resultado em RAM. [Autoteste europeu](../BaseNES/HiddenContent/nes-gradius-268dc4b5b344e06e/autoteste.json) · [Tela obtida com o controle](../BaseNES/Validation/nes-gradius-268dc4b5b344e06e/autoteste/diagnostico.png)

Em Nemesis 2 de MSX, a viagem principal percorre 1 → 2 → 3 → 4 → 5 → 6 → 7 e retorna por 6 → 5 → 4 → 3 → 2 → 1 → 0. A rotina Z80 usa a paridade de E20A para escolher o sentido. O Z80 isolado e o openMSX concordaram nas 2.048 combinações de fase e contador. As quatro áreas de índices 8 a 11 usam a fase guardada em E22A ao sair pelo carregador. O openMSX verificou as 64 combinações testadas de área, destino e sentido, além de 93 casos de fronteira do seletor musical. As 12 áreas guardam a rolagem e tabelas de nomes em percursos com e sem reposição de escudo. [Grafo e zonas musicais](../BaseMSX/Stages/Events/msx-gradius2-227113f94d9900cb/viagem.json) · [Resultados do Z80 em openMSX](../BaseMSX/Validation/msx-gradius2-227113f94d9900cb/limites/limites.tsv)

O encerramento de Gradius II tem nove cartões de créditos. Cada cartão inclui a transcrição do texto em inglês, a matriz de letras de largura variável, a imagem de gameplay e a reconstrução dos glifos a partir do CHR físico. A tabela de ponteiros preserva a entrada repetida que encaminha para a mesma sequência. [Créditos e evidências do Famicom](../BaseNES/Text/Original/nes-gradius2-0f0990bb5410ce29/creditos/cartoes.json)

Para a apresentação em dois BIOS e os dois encerramentos de Salamander de MSX, o replay das escritas de vídeo reproduziu todos os pixels em {sceneexact} de {sceneframes} instantâneos selecionados. Os dois ramos de encerramento foram exercitados por seleção em RAM e confirmados no processador, em p10:8F8B e p10:8FB2. Os frames restantes identificam onde o replay divergiu do VDP real. [Sequências e arquivos de validação](relatorio.html#visual)

Em Salamander de MSX, cada idioma possui 22 entradas curtas e seis longas. Duas entradas longas de cada idioma desenham ilustrações. Suas 45 e 47 células coincidiram com a memória de vídeo e os pixels foram confirmados no replay da cena. As outras entradas têm transcrição, incluindo as vazias na edição inglesa. Os dois conjuntos de glifos foram reconstituídos por endereço de ROM e comparados no carregador real do MSX. O primeiro algarismo da fonte de janelas ocupa o código 0E. Isso permite ler os capítulos 2, 3, 4 e 5 da profecia nas duas tabelas. A fonte e as tabelas oficiais permitem ler 鉄 na armadura de ferro e 倒 na condição de derrota do núcleo. O original japonês usa 壁 para a muralha. O texto oficial inglês usa SHIELD no capítulo 2. Cada leitura remete aos pixels e offsets do cartucho. [Textos e imagens de cada entrada](../BaseMSX/Text/Original/msx-salamander-edbbba820ac67d6a/japones/mensagens.json) · [Fonte das janelas](../BaseMSX/Text/Original/msx-salamander-edbbba820ac67d6a/japones/fonte-1.png) · [Fonte alternativa](../BaseMSX/Text/Original/msx-salamander-edbbba820ac67d6a/japones/fonte-2.png)

As versões japonesa e inglesa são oficiais e pareadas pelo índice da ROM. As 26 traduções para português foram produzidas nesta investigação a partir do japonês. Cada uma remete à entrada de origem. [Traduções editoriais em português](../BaseMSX/Text/Translations/msx-salamander-edbbba820ac67d6a/editorial-pt-BR.json)

Nemesis 3 contém 40 registros de entradas secretas. Eles incluem as quatro alternativas de posição dos respectivos tipos e o seletor de variante. A rota de Operation X em Salamander de MSX usa dados de Nemesis 2 no segundo slot. A captura registra as duas ROMs. O banco também conserva as três palavras verificadas na ROM de Nemesis 2 e a condição do cartucho vizinho para sua ativação.

## Cobertura e denominadores

A remontagem reproduziu {z} de {coverage['msx_byte_reassembly_denominator']} bytes de MSX ({pct(z,coverage['msx_byte_reassembly_denominator'])}). Os intervalos anotados como dados cobrem {annotated} bytes por união de endereços. O CDL do NES marcou {execbytes} de {prg} bytes de PRG como executados ou lidos ({pct(execbytes,prg)}). Os dois indicadores medem propriedades diferentes.

{tab(["Código","Classificação","MSX → NES","NES → MSX","Total de IDs","% dos IDs de conteúdo"],[[q['codigo'],defs[q['codigo']],q['MSX'],q['NES'],q['total'],q['percentual']] for q in results])}
Os denominadores são {nmsx} IDs para MSX → NES, {len(sem)-nmsx} para NES → MSX e {len(sem)} para o total. Cada ID conta uma única vez por sentido. O arquivo de cobertura distingue contagem por revisão, número de relações e elementos técnicos. O número total de entidades, animações e composições ainda por descobrir é desconhecido. Os percentuais globais de preservação, extração e reconstrução sobre a totalidade dos jogos permanecem indeterminados. [Indicadores estruturados](cobertura.json)

O banco contém {candidate_count} pares candidatos com a medida e a evidência que os originaram. A pontuação depende da técnica usada. Para um motivo musical, por exemplo, o valor é o número de intervalos consecutivos iguais, sem interpretação probabilística. A tabela de lacunas registra a contagem verificada e as provas ainda necessárias em oito categorias por revisão. [Lacunas por ROM](lacunas-por-rom.csv)

## Auditoria e lacunas

A auditoria reabriu as ROMs e os ZIPs, verificou bancos, MIDI, registros, áudio e relações, e conferiu a integridade e as chaves do SQLite. Em Gradius de NES, conferiu {ppe} células coincidentes em {ppu} células comparadas nas janelas com alinhamento localizado. As diferenças incluem sobreposição e atualização de tela e exigem interpretação por estágio. As discrepâncias do áudio MSX aparecem com o número do quadro e o estado dos registradores.

Em duas partidas de controle, {rep} arquivos de memória, vídeo, áudio e cobertura voltaram a ser idênticos, byte a byte, em novos processos. Cada sessão Mesen inicia com um histórico de cobertura isolado. [Resultados da repetição](../checkpoints/reproducibilidade.json)

"""+ "\n".join("- "+issue for issue in issues)+"\n\n[Auditoria técnica](auditoria.md) · [Ausências](ausencias.md) · [Exclusividades](exclusividades.md) · [Reprodução offline](../README.md)\n"
    write(OUT/"relatorio.md",md.replace(f"{au['rom_bytes']:,}",str(au["rom_bytes"])))
    auditorows=[]
    for a in au["roms"]:
        validation=a.get("full_system_audio_check",[]);first=validation[0] if validation else "PCM Nestopia e rastro Mesen"
        v=a.get("msx_terrain_vs_vram",{});w=a["terrain_vs_ppu"]
        auditorows.append([short(byr[a["id"]]),a["physical_bytes"],a.get("reassembled_bytes",a.get("PRG_CDL_union")),v.get("equal_cells",w["cells_equal"]),v.get("different_or_overlay_cells",w["cells_compared"]-w["cells_equal"]),first])
    audit_intro = f"""# Auditoria técnica independente

O auditor reabre os cartuchos, recalcula SHA-256 e CRC32, recompõe os bancos físicos e lê os arquivos intermediários e o banco SQLite. A tabela abaixo registra os confrontos da primeira série de capturas. Uma célula pode ocorrer em várias janelas. Um zero indica que a revisão não teve observação naquele teste.

{tab(["ROM","Bytes de entrada","Bytes remontados (MSX) ou marcados (NES)","Células iguais","Células diferentes ou com sobreposição","Ensaio de áudio"],auditorows)}

## Terreno, eventos e progressão

Em Gradius II e nas quatro revisões de Salamander e Life Force, o código do cartucho produziu as mesmas {atlas['native_cells']} células de tile, atributo e colisão do decodificador. A composição independente conferiu {atlas['pixels']} pixels. A PPU confirmou {atlas['ppu_anchors']} posições de blocos. O atlas distingue as {atlas['direct_profile_pages']} páginas com amostra direta de paleta e CHR entre as {atlas['pages']} páginas da progressão. A tabela de ordem tem {atlas['stored']-atlas['pages']} entradas adicionais. Os percursos registraram o fim das {atlas['stage_change_seen']} fases com seleção e proteção em RAM. [Atlas das fases](atlas-fases.html) · [Contagens e denominadores](atlas-cobertura.json)

## Música e conteúdo condicional

O Mesen executou os {sound['commands']} comandos de NES. Os rastros do driver isolado e do emulador foram idênticos em {sound['oracle_exact']} comandos até o horizonte de cada ensaio. Uma segunda placa de teste completou o confronto dos comandos com divergências. Ela começa com as flags da instrução que carrega o comando e registra apenas a execução do driver a cada vblank. As duas execuções sustentam {sound["verified_command_sequences"]} sequências completas no horizonte medido. Cada MIDI usa o registro de hardware e a auditoria confere eventos de início e término por canal. [Resultados por comando](placa-de-audio-nes.json) As capturas de dois cartuchos no MSX conservaram os dados do convidado e o conteúdo recebido em RAM. [Drivers e comparação por composição](musica-dos-cartuchos.json) · [Importação de gráficos do segundo cartucho](../BaseMSX/Mechanics/msx-salamander-edbbba820ac67d6a/segundo-cartucho.json)

## Ondas e páginas de borda

A conferência independente releu as ROMs, os traços de disparo por endereço, a alocação dos membros nos dois núcleos 6502 e os 42 conjuntos de paleta e padrões gráficos. Nas quatro fortalezas, cada par de arquivos guarda a mesma cena antes da intervenção e o OAM de seis quadros tardios por condição. A comparação entre revisões verificou as âncoras de sequência com uma contagem independente de caminhos ótimos. [Resultados da auditoria](auditoria-ondas-e-paginas.json) · [Evidências por registro](ondas-e-paginas.html)

## Cobertura em aberto

"""
    write(OUT/"auditoria.md", audit_intro+"\n".join("- "+v for v in issues)+"\n\n[Resultado estruturado](auditoria.json) · [Código do auditor](../tools/audit.py)\n")
    for fname,ds in (("ausencias","ausência"),("exclusividades","exclusividade")):
        current=read(OUT/(fname+".json"));detail=[]
        for row in current["records"]:
            unit=byid[row[1]]
            detail.append(f"- **{unit['name']}**. {unit['status']}. [Evidência por revisão]({link(unit['source'])})")
        text=f"# Catálogo de {fname.replace('ausencias','ausências')}\n\nHá {current['count']} caso(s) de {ds} demonstrado(s) no corpus."
        if detail:text+="\n\n"+"\n".join(detail)
        text+="\n\nOs demais elementos têm avaliação individual na matriz, com as evidências necessárias para testar a função e sua eventual contraparte."
        write(OUT/(fname+".md"),text+f"\n\n[Registros estruturados]({fname}.json) · [Matriz](matriz.csv) · [Auditoria](auditoria.md)\n")
    csvfile(OUT/"catalogo-visual.csv",["id","rom","categoria","nome","imagem","dados","status"],[[n[k] for k in ("id","rom_id","category","name","image","source","status")] for n in gfx])
    csvfile(OUT/"catalogo-musical.csv",["id","rom","categoria","nome","audio","dados","estatuto"],[[n[k] for k in ("id","rom_id","category","name","audio","source","status")] for n in aud])
    compact=[[n[k] for k in ("id","rom_id","category","name","layer","classification","source","image","audio","status")] for n in nodes]
    stage_pairs=[[x["msx"],x["nes"],x["local_profile_alignment"]] for x in read(OUT/"estrutura-das-fases.json")]
    payload={"roms":progress,"elements":compact,"relations":rels,"stages":stage_pairs,"candidates":candidates,"coverage":coverage,"issues":issues}
    write(OUT/"catalogo.js","window.atlas="+json.dumps(payload,ensure_ascii=False,separators=(",",":")).replace("</","<\\/")+";\n")
    write(OUT/"relatorio.html",(ROOT/"tools/relatorio.template.html").read_text(encoding="utf8"))
    print("relatório",len(compact),"elementos",len(rels),"relações")
if __name__=="__main__":main()
