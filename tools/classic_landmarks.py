"""Marcos específicos das cabeças de pedra e da fortaleza final do primeiro Gradius."""
from PIL import Image,ImageDraw
from character_scenes import composed
from common import ROOT,base,read,rel

def groups(entries,out):
    original=next(r for r in entries if r["game"]=="gradius" and r["platform"]=="MSX")
    rid=original["id"];b=base(original);routes=read(b/"Stages/Maps"/rid/"route-index.json");result=[]
    for ms,nes,frame,page,title,kept,changed in (
        (3,3,4384,7,"Cabeças de pedra","Fileiras de estátuas com perfis inclinados repousam no teto e no piso. Elas lançam anéis que atravessam o espaço livre depois das ondas que abrem a fase.",
         "O MSX desenha estátuas e projéteis sobre o fundo de estrelas. O NES combina ilhas e rostos ocre, outra distribuição de plataformas e anéis de cor diferente."),
        (8,7,5392,8,"Fortaleza final","Corredores mecânicos com degraus, colunas no teto e no piso e canhões conduzem à última área. O motor de cada cartucho retorna à primeira fase após essa operação.",
         "O desenho das paredes, o posicionamento das defesas e o número da fase. A fase 8 do MSX corresponde à sétima do NES.")):
        src=routes[ms-1];facts=[]
        mdir=b/"Validation"/rid/f"classic-{ms:02d}-guard";v=mdir/f"{frame:05d}.vram";regs=v.with_suffix(".vdp")
        _,display=composed(v.read_bytes(),regs.read_bytes());snap=b/"Graphics/Backgrounds"/rid/f"marco-fase-{ms:02d}.png";snap.parent.mkdir(parents=True,exist_ok=True);Image.fromarray(display).save(snap)
        left={"image":rel(snap),"frame":frame,"VRAM":rel(v),"registers":rel(regs),"route":src["comparison"],"successor":src["successor"]}
        for target in (q for q in entries if q["platform"]=="NES" and q["game"]=="gradius"):
            folder=base(target)/"Stages/Maps"/target["id"]/"camera";world=read(folder/f"fase-{nes:02d}.json");right=world["pages"][page]
            assert page==right["sample_page"] and right["native_4x4_blocks_at_same_PPU_position"]
            if ms==8:assert left["successor"]==1 and int(world["transition"]["stage"])==0
            plate=Image.new("RGB",(768,282),"#161b20");pen=ImageDraw.Draw(plate)
            for k,(p,c,f) in enumerate(((snap,"MSX",frame),(ROOT/right["screenshot"],"NES",right["frame"]))):
                x=k*384+10;pen.text((x,5),c+f"  |  Fase {ms if k==0 else nes}",fill="white")
                with Image.open(p) as image:
                    image=image.convert("RGB");image.thumbnail((366,234),Image.Resampling.NEAREST);plate.paste(image,(x,24))
                pen.text((x,260),f"Quadro {f}",fill="white")
            path=out/f"gradius-marco-{ms}-{target['id']}.png";plate.save(path)
            info={"msx":src["id"],"nes":world["id"],"source_map":src["data"],"target_map":world["data"],"plate":rel(path),
                  "samples":[left,dict(right,image=right["screenshot"])],"NES_route":world["route"],"NES_transition":world["transition"]}
            facts.append(info)
        result.append(dict(msx=src["id"],nes=[k["nes"] for k in facts],name=title,classification="ADAPTED",confidence=.98 if ms==3 else .96,
                           preserved=kept,modified=changed,evidence=facts))
    return result
