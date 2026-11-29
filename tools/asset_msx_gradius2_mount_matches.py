"""Apresenta os desenhos das peças do tipo 1 do Gradius 2 e compara a mira com a artilharia do Famicom."""
from html import escape
from common import ROOT,read,write


def build(rows,items,index,match):
    ms=next(r for r in rows.values() if r["platform"]=="MSX" and r["game"]=="gradius2")
    nes=next(r for r in rows.values() if r["platform"]=="NES" and r["game"]=="gradius2");right=index[nes["id"]+"/ataques/mira-da-torreta"];nr=read(ROOT/right["file"])
    fire=index[nes["id"]+"/ataques/tiro-da-torreta"];nf=read(ROOT/fire["file"]);fc=nf["graphics_contexts"][0]
    def pic(key):
        a=index[key];return '<a href="../'+a["file"]+'" title="'+escape(a["name"],quote=True)+'"><img loading="lazy" src="../'+a["file"]+'" alt="'+escape(a["name"],quote=True)+'"></a>'
    body=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>As torretas em Gradius 2 e Gradius II</title><style>body{font:16px/1.6 system-ui;background:#151b23;color:#eff4fa;max-width:960px;padding:2rem;margin:auto}a{color:#a5dfff}img{vertical-align:middle;width:52px;height:auto;image-rendering:pixelated}section{padding:1rem 0;border-top:1px solid #405065}summary{cursor:pointer}</style><main><p><a href="assets-da-rom.html">Inventário</a></p><h1>Torretas de Gradius 2 do MSX e de Gradius II do Famicom</h1><p>No MSX, a posição da nave escolhe entre seis desenhos de mira. Na fase interna 6, a peça se abre e dispara quando restam quatro ticks até fechar. Os endereços de cada aparição estão nas tabelas abaixo.</p><h2>Gradius II · Famicom</h2><p>Os atores 09 e 49 usam oito setores que apontam para cinco desenhos. '+''.join(pic(k) for k in dict.fromkeys(nr["frame_assets"][:8]))+' <a href="../'+right["file"]+'">Tabela de mira</a></p>']
    body.append('<p>Projétil do Famicom · '+pic(fc["cycle"])+' <a href="../'+fire["file"]+'">Os quatro estados do tiro e os bancos por fase</a></p>')
    for stage in range(12):
        a=index[ms["id"]+f"/ondas/montagens-torretas-fase-{stage:02d}"];data=read(ROOT/a["file"]);positions=data["placements"]
        body.append(f'<section><h2>MSX · fase interna {stage}</h2><p>{len(positions)} entradas. <a href="../'+a["file"]+'">Tabela e posições na ROM</a></p>')
        if positions:
            ordinary=stage!=6
            shot=index[data["bullet"]];dst=index[fc["cycle"]]
            match(shot,dst,f"Bala do canhão de cenário · Gradius 2 MSX, fase interna {stage}","ADAPTED","alta",
                  "O mesmo objeto que acompanha a nave solicita esta bala nas duas plataformas. O MSX atribui o padrão 54 e a cor 9. O Famicom cria o ator 1 com parâmetro zero e alterna quatro inversões da ficha 8F a cada oito ticks.",
                  {"scope":"projétil lançado pela torre","MSX_request":shot["source"]["request"],"NES_request":fire["source"]["request_file"],
                   "NES_native_graphics":nf["attributes_by_global_phase"],"nes_aliases":[fire["id"],*fc["frames"]]})

            evidence=("Ambas as rotinas calculam a direção da nave antes de escolher o desenho e testar se podem disparar. O MSX dobra o ângulo em dois semicírculos e usa seis seletores. Os atores 09 e 49 do Famicom usam oito setores com cinco desenhos."
                      if ordinary else "As duas peças de cenário testam o lado em que a nave está para disparar. A peça do MSX usa uma tampa com quatro desenhos e agenda o tiro pela contagem de fechamento. A torre do NES representa o ângulo do cano.")
            match(a,right,"Torreta "+("direcional" if ordinary else "com tampa")+f" · Gradius 2 MSX, fase interna {stage}","ADAPTED" if ordinary else "PARTIAL",
              "alta para a mira e o disparo" if ordinary else "alta para a função de artilharia",evidence,
              {"scope":"artilharia fixa que seleciona o alvo no campo da nave","MSX_entries":len(positions),"MSX_stage":stage,
               "MSX_selector":a["source"]["selector"],"NES_headings":nr["headings"],"NES_actor_ids":nr["actor_ids"],
               "MSX_bullet":data["bullet"],"MSX_pose_examples":positions[0]["graphic_by_selector"],"NES_pose_examples":nr["frame_assets"]})
            for side in sorted({x["mounting"] for x in positions}):
                sample=next(x for x in positions if x["mounting"]==side);body.append('<p>Montagem '+str(side)+' · '+''.join(pic(k) for k in sample["graphic_by_selector"])+'</p>')
            body.append('<p>Projétil '+pic(data["bullet"])+'</p>')
        body.append('</section>')
    write(ROOT/"Comparacao/torretas-gradius2-msx-nes.html","".join(body)+'<p><a href="verificacao-torretas-gradius2-msx.json">Verificação dos desenhos por ocorrência</a></p></main></html>')

