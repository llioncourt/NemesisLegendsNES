"""Extrai somente as diferenças de sprites das edições de NES em relação à edição ativa do mesmo jogo."""
import base64
from collections import defaultdict
from dataclasses import dataclass
from html import escape
import io
import json
import os
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from asset_lifeforce_final import orbit, transparent_animation
from asset_nes_banked import u16, unpack_ppu
from asset_nes_classic import compose
from common import ROOT, corpus, corpus_ativo, dump, sha, write
from comparar_sprites_regionais import PPU_CODES, compare, graphics_packs, inspect, table
from graphics import palette_nes, tiles_nes

OUT = ROOT / "Comparacao/diferencas-sprites-nes"
RGB = palette_nes()
NEAREST = Image.Resampling.NEAREST


def png(image):
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


@dataclass
class Pose:
    ink: np.ndarray
    xy: tuple

    def key(self):
        return ((self.ink.shape[1], self.ink.shape[0]), sha(self.ink.tobytes()))

    def image(self):
        visible = self.ink != 255
        data = np.zeros((*visible.shape, 4), np.uint8)
        data[visible, :3] = RGB[self.ink[visible]]
        data[visible, 3] = 255
        return Image.fromarray(data)

    def stamp(self):
        return *self.xy, np.where(self.ink == 255, 0, self.ink + 1).astype(np.uint8)


def native_pose(parts, bank, pal):
    pic = compose(parts, bank, pal, PPU_CODES)
    box = pic.getchannel("A").getbbox()
    if box is None:
        return None
    data = np.asarray(pic.crop(box))
    ink = np.where(data[:, :, 3], data[:, :, 0], 255).astype(np.uint8)
    return Pose(ink, (min(x for y,t,a,x in parts)+box[0], min(y for y,t,a,x in parts)+box[1]))


class Cart:
    def __init__(self, row):
        self.row = row
        self.raw = (ROOT / row["rom"]).read_bytes()
        if sha(self.raw) != row["sha256"]:
            raise ValueError(row["rom"])
        self.inspection = inspect(row)
        self.records = self.inspection[1]
        self.sources = {}
        if row["game"] == "gradius":
            ent = next(a for a in table(row, "cnrom") if "banks" in a.get("details", {}))
            offset = ent["source"]["palette"]["file_offset"] + 2
            pal = np.frombuffer(self.raw[offset:offset+16], np.uint8)
            self.banks = {}
            for i in range(row["chr_size"]//8192):
                lo = row["chr_start"] + 8192*i
                self.banks[i] = (tiles_nes(self.raw[lo:lo+8192]), pal)
                self.sources[i] = {"chr_offset": lo, "palette_offset": offset}
        else:
            self.banks, self.packs = graphics_packs(row, self.raw)
            for a in table(row, "bancos"):
                if a["category"] == "mapas":
                    s = a["source"]
                    self.sources[int(a["group"])] = {"rle_offsets": [e["file_offset"] for e in s["chr"]["streams"]], "palette_offset": s["palette_file"]+12}

    def pose(self, ctx, rec):
        signature, parts, _, _ = self.records[ctx, rec]
        pic = native_pose(parts, *self.banks[ctx])
        assert (None if pic is None else (pic.xy, *pic.key())) == signature
        return pic

    def proof(self, ctx, rec):
        _, parts, offset, _ = self.records[ctx, rec]
        return {"rom": self.row["id"], "contexto": ctx, "ficha": rec, "offset": offset,
                "pecas_y_tile_atributo_x": parts, **self.sources[ctx]}


def apng(poses, ticks, hz, loop):
    visible = [p for p in poses if p is not None]
    x = min(p.xy[0] for p in visible); y = min(p.xy[1] for p in visible)
    w = max(p.xy[0]+p.ink.shape[1] for p in visible)-x
    h = max(p.xy[1]+p.ink.shape[0] for p in visible)-y
    frames, ms, elapsed = [], [], 0
    for p,t in zip(poses,ticks,strict=True):
        canvas = Image.new("RGBA",(w,h))
        if p is not None:
            canvas.paste(p.image(),(p.xy[0]-x,p.xy[1]-y))
        frames.append(canvas)
        ms.append(round((elapsed+t)*1000/hz)-round(elapsed*1000/hz));elapsed += t
    output = io.BytesIO()
    frames[0].save(output,"PNG",save_all=True,append_images=frames[1:],duration=ms,loop=0 if loop else 1,disposal=0,blend=0)
    return output.getvalue()


def ending_portraits(cart):
    raw = cart.raw
    base = cart.row["prg_start"] + 16384
    def offset(a): return base + (a & 16383)
    def word(a): return u16(raw,offset(a))
    src = next(a["source"] for a in table(cart.row,"encerramento") if a["role"]=="scene.ending.background")
    tiles = bytearray(8192)
    for s in src["chr"]:
        at, length = s["file_offset"],s["length"]
        chunks,n = unpack_ppu(raw, at, at+length)
        assert n == length
        for dest,data in chunks:
            if dest < 8192:
                data = data[:8192-dest];tiles[dest:dest+len(data)] = data
    bank=tiles_nes(bytes(tiles));cycles=[]
    poses, colours, seqs = (word(pc) for pc in (0xba92,0xbab4,0xbda0))
    for mode in range(4):
        body,initial = raw[offset(poses)+2*mode:offset(poses)+2*mode+2]
        paloff=offset(word(colours+2*mode)); first=offset(word(seqs+2*mode))
        pal=np.full(16,15,np.uint8);pal[np.arange(16)%4!=0]=list(raw[paloff:paloff+12])
        at=first;frames=[]; used={}
        while True:
            repeats,delay,face=raw[at:at+3]
            front = cart.records[1,face][1]
            if mode in (1,2):front=[(y,t,(f&252)|1,x) for y,t,f,x in front]
            back=cart.records[1,body][1]
            used[face]=native_pose(front,bank,pal);used[body]=native_pose(back,bank,pal)
            pic=native_pose([*front,*back],bank,pal)
            hold=repeats==delay==255
            frames.append((face,at,None if hold else delay+(repeats-1)*256,pic))
            at+=3
            if hold:break
            assert at-first<3*32
        assert frames[0][0]==initial
        cycles.append((body,frames,used,{"rom":cart.row["id"],"tabela_corpo":offset(poses)+2*mode,
                       "tabela_sequencia":offset(seqs)+2*mode,"paleta":paloff,
                       "pacotes_chr":[r["file_offset"] for r in src["chr"]]}))
    return cycles


def serpent(cart):
    source=next(a["source"] for a in table(cart.row,"chefe-final") if a["role"]=="boss.final.serpent-path")
    raw=cart.raw;jp=cart.row["region"]=="Japan";start=cart.row["prg_start"]
    bank=raw[source["stage_mapper"]["file_offset"]]&7
    shift=0x20f if jp else 0
    def operand(cpu, opcode):
        off=start+16384*bank+((cpu+shift)&16383)
        assert raw[off]==opcode
        return raw[off+1]
    tail=raw[source["segment_count"]["file_offset"]+1]
    def read_range(item):return raw[item["file_offset"]:item["file_offset"]+item["length"]]
    trig=[]
    for s in source["trigonometric_tables"]:
        if "file_offset" in s:
            trig.append(read_range(s))
        else:
            mode,amplitude,stride,length=[read_range(a)[0] for a in s["parameters"]]
            assert mode==1 and stride==1
            delta=s["ram_cpu"]-int.from_bytes(read_range(s["destination"]),"little")
            assert 0<=delta<=length-64
            wave=read_range(s["wave"])
            trig.append(bytes((wave[(delta+i)%64]*amplitude)>>8 for i in range(64)))
    rates=[operand(a,0xa9) for a in (0xb1b4,0xb1cc,0xb1e4)]
    steps=[operand(a,0xa9) for a in (0xb1b9,0xb1d1,0xb1e9)]
    seq=(rates,[x-256 if x>=128 else x for x in steps],trig,operand(0xb1bf,0x29))
    head,body,centre=[s["file_offset"] for s in (source["head_reader"],source["body_reader"],source["centre"])]
    draw={"head":list(read_range(source["orientation_table"])),"angle_offset":raw[head+15],"body":raw[body+42],
          "attributes":[operand(0xb2ea,0xa9),operand(0xb2ee,0xa9)]}
    delays=read_range(source["path_lags"]);assert len(delays)==tail
    xy=[raw[centre+21+int(jp)],raw[centre+10+int(jp)]]
    path=orbit(seq,xy,[v//4 for v in delays],draw)
    stamps={}
    for k,flag in sorted({(r,f) for frame in path for x,y,r,f in frame}):
        _,pieces,at,_=cart.records[6,k];marker=raw[at]
        simple=k<128 or (marker==253 if jp else marker>=128)
        native=[(y,t,a|flag if simple or not flag else (a&252)|(flag&3),x) for y,t,a,x in pieces]
        stamps[k,flag]=native_pose(native,*cart.banks[6]).stamp()
    assert all(len(f)==tail+1 for f in path)
    return path,stamps,{"rom":cart.row["id"],"offset_numero_partes":source["segment_count"]["file_offset"],
                        "partes":tail+1,"periodo_quadro":len(path),"tabela_atrasos":source["path_lags"]["file_offset"],
                        "grafico":cart.sources[6]}


def serpent_image(path,stamps,index):
    image=Image.new("RGBA",(256,240))
    for x,y,r,flag in reversed(path[index]):
        dx,dy,stamp=stamps[r,flag]
        pic=Pose(np.where(stamp,stamp-1,255).astype(np.uint8),(dx,dy))
        image.alpha_composite(pic.image(),(x+dx,y+dy))
    return image


class Export:
    def __init__(self, refs):
        self.base = {c.row["game"]: {v[0][1:]:v[3] for v in c.records.values() if v[0]} for c in refs}
        self.unique = {}
        self.anim_hashes = {}
        self.files = {}
        self.pairs = {}
        self.rows = []
        self.portraits = []
        self.cycles = []
        self.snake = {}
        self.uses = {}

    def still(self, game, pose, slug, conditional=False):
        if pose is None:return {"estado":"transparente"}
        key=pose.key()
        if key in self.base[game]:
            return {"estado":"desenho presente na base","arquivo_base":self.base[game][key]}
        if (game,key) not in self.unique:
            f=("fichas/" if conditional else "sprites/")+slug+".png"
            data=png(pose.image());write(OUT/f,data)
            self.files[f]=sha(data);self.unique[game,key]=f
        return {"arquivo":self.unique[game,key]}

    def anim(self, slug, data, conditional=False):
        digest=sha(data)
        if digest not in self.anim_hashes:
            f=("fichas/" if conditional else "animacoes/")+slug+".apng"
            write(OUT/f,data);self.files[f]=digest;self.anim_hashes[digest]=f
        return self.anim_hashes[digest]


def validate_image(pose, path, origin=None):
    with Image.open(ROOT/path) as src:
        raw=src.convert("RGBA");box=raw.getchannel("A").getbbox()
        if pose is None:
            assert box is None,path
            return
        im=raw.crop(box);p=pose.image()
        assert im.size==p.size and im.getchannel("A").tobytes()==p.getchannel("A").tobytes(),path
        mask=np.asarray(im)[:,:,3]!=0
        assert np.array_equal(np.asarray(im)[mask],np.asarray(p)[mask]),path
        if origin is not None:
            assert (box[0]-origin[0],box[1]-origin[1])==pose.xy,path


def portraits(cart, out):
    cycles=ending_portraits(cart);components=defaultdict(list);groups=[];records=[]
    archived={(a["details"]["selector_3c"],a["details"]["eye_pose"]):a for a in table(cart.row,"retratos") if a["role"]=="scene.ending.portrait"}
    stage=cart.records
    for mode,(body,frames,used,source) in enumerate(cycles,1):
        within={};program=[]
        for face,at,t,p in frames:
            validate_image(p,archived[mode,face]["file"],(64,177))
            saved=out.still("salamander",p,f"salamander-final-{mode}-corpo-{body:02x}-rosto-{face:02x}")
            program.append({"ficha_rosto":face,"offset":at,"duracao_ticks":t,"origem_xy":p.xy,**saved})
            within.setdefault(p.key(),p)
        data=apng([p for _,_,_,p in frames],[t if t is not None else 1 for _,_,t,_ in frames],60,False)
        f=out.anim(f"salamander-final-{mode}",data)
        groups.append((mode,list(within.values()),f))
        records.append({"final":mode,"corpo":body,"origem":source,"quadros":program,"animacao":f,"ultimo_quadro":"mantido até o fim dos créditos"})
        for rec,p in used.items():
            components[stage[1,rec][2]].append((mode,rec,p,source))
    out.portraits=records
    return components,groups


def gradius_cycles(ref,cart,out):
    arm=next(a for a in table(cart.row,"bracos-fase-5") if a["role"]=="enemy.arm.initial")
    init=arm["source"]["initializer"]["file_offset"]
    assert cart.raw[init]==0xa9 and cart.raw[init+2:init+5]==bytes.fromhex("9d2c01")
    stage=next(a for a in table(cart.row,"cnrom") if a["category"]=="mapas" and a["group"]=="5")
    start=cart.row["prg_start"];prg=cart.raw[start:start+cart.row["prg_size"]]
    latch=u16(prg,prg.index(bytes.fromhex("a42db9"))+3)
    table_offset=stage["source"]["bank_table"]
    bank_offset=start+latch-0x8000+cart.raw[table_offset]
    bank=cart.raw[bank_offset]&3;rec=cart.raw[init+1]
    assert bank==arm["source"]["chr_bank"] and cart.records[bank,rec][3].endswith(arm["source"]["record"].split("/")[-1]+".png")
    out.uses[cart.row["id"],bank,rec]={"acao":"criação do núcleo do tentáculo na fase 5","seletor":init,"banco":bank_offset}
    result=[]
    for stem,title in (("estado-6","Cápsula de equipamento"),("estado-7","Cápsula especial"),("explosao-3","Explosão · sequência 3 no banco 0")):
        sides=[];sequences=[]
        for c in (ref,cart):
            ent=next(a for a in table(c.row,"animacoes") if a["id"].endswith("/"+stem+"-chr-0"))
            source=ent["source"];at=source["selector_file"];codes=list(c.raw[at:at+source["length"]])
            if stem.startswith("estado"):
                clock=c.raw.index(bytes.fromhex("9d4c01bd0c010a0a8598"))-1
            else:
                clock=c.raw.index(bytes.fromhex("a9059d4c01bd6c010aa8"))+1
            ticks=c.raw[clock];assert ticks==ent["details"]["ticks_per_frame"]
            ids=[k for k in codes if k];frames=[c.pose(0,k) for k in ids]
            if c is cart and stem.startswith("estado"):
                for rec in set(ids):
                    assert len({c.records[i,rec][0] for i in c.banks})==1
                    for ctx in c.banks:
                        out.uses[c.row["id"],ctx,rec]={"acao":title,"seletor":at,"desenho_identico_em_todos_os_bancos":True}
            sides.append(frames)
            sequences.append({"rom":c.row["id"],"seletor_offset":at,"bytes":codes,"fichas":ids,
                              "relogio_offset":clock,"ticks_por_ficha":ticks,"arquivo_anterior":ent["file"]})
        def track(poses):return [(p.xy,p.key()) if p is not None else None for p in poses]
        if track(sides[0])==track(sides[1]):continue
        ticks=sequences[1]["ticks_por_ficha"]
        alternate=out.anim("gradius-archimendes-"+stem,apng(sides[1],[ticks]*len(sides[1]),60,stem.startswith("estado")),conditional=stem=="explosao-3")
        out.cycles.append({"nome":title,"eua":sequences[0],"archimendes":sequences[1],"animacao":alternate})
        result.append((title,sides,alternate))
    return result


def snake_comparison(ref,cart,out):
    left,ls,ll=serpent(ref);right,rs,rr=serpent(cart)
    assert ll["partes"]==7 and rr["partes"]==8 and len(left)==len(right)
    def spread(frame):
        return min((a[0]-b[0])**2+(a[1]-b[1])**2 for i,a in enumerate(frame) for b in frame[i+1:])
    chosen=max(range(len(left)),key=lambda i:min(spread(left[i]),spread(right[i])))
    pics=[serpent_image(path,stamps,chosen) for path,stamps in ((left,ls),(right,rs))]
    def cited(c):return next(a for a in table(c.row,"chefe-final") if a["role"]=="boss.final.serpent-orbit")
    data,frame_count=transparent_animation(right,rs,RGB,60)
    assert sha(data)==cited(cart)["sha256"]
    f=out.anim("salamander-serpente-final",data)
    out.snake={"eua":ll,"japao":rr,"fotograma_da_previa":chosen,"quadros_visuais":frame_count,
               "animacao":f,"referencia":cited(ref)["file"]}
    return pics


def slot_label(game,ctx,k):
    if game=="gradius":
        if k in (0x10,0x11):return "Cápsula de equipamento"
        if k in (0x13,0x14):return "Cápsula especial"
        if k in (0x12,0x15):return "Ficha fora do ciclo ArchiMENdes"
        if (ctx,k)==(0,0x33):return "Explosão · primeiro quadro"
        if (ctx,k)==(1,0x89):return "Tentáculo · criação do núcleo"
    return "Ficha de sprite"


def changed_slots(ref,cart,out,components):
    diff=compare(ref.inspection,cart.inspection)
    game=cart.row["game"]; short="salamander-jp" if game=="salamander" else ("archimendes" if "Archi" in cart.row["name"] else "gradius-jp")
    keys=sorted({(a["contexto"],a["ficha"]) for a in diff["diferencas"]} | set(map(tuple,diff["so_na_edicao"])) | set(map(tuple,diff["so_na_referencia"])))
    for ctx,k in keys:
        record={"edicao":cart.row["name"],"contexto":ctx,"ficha":k}
        left=ref.pose(ctx,k) if (ctx,k) in ref.records else None
        right=cart.pose(ctx,k) if (ctx,k) in cart.records else None
        if (ctx,k) in ref.records:record["origem_eua"]=ref.proof(ctx,k)
        if (ctx,k) in cart.records:record["origem_edicao"]=cart.proof(ctx,k)
        if ctx==1 and k>=0xe1 and (ctx,k) in cart.records and cart.records[ctx,k][2] in components:
            record["contexto_de_uso"]="retratos do encerramento"
            part_info={}
            for mode,used_rec,p,src in components[cart.records[ctx,k][2]]:
                item=out.still(game,p,f"salamander-final-peca-{used_rec:02x}")
                group=part_info.setdefault((used_rec,p.key()),{"ficha_usada":used_rec,"finais":[],"origens":[],"xy":p.xy,**item})
                group["finais"].append(mode);group["origens"].append(src)
            record["componentes"]=list(part_info.values())
        else:
            def sig(p):return (p.xy,p.key()) if p is not None else None
            if sig(left)==sig(right):
                record["resultado"]="composição diferente com imagem idêntica"
            else:
                usage=out.uses.get((cart.row["id"],ctx,k))
                record["uso"]=usage or "diferença na combinação de ficha e banco; uso em jogo em aberto"
                record["regional"]=out.still(game,right,f"{short}-b{ctx}-f{k:02x}",conditional=usage is None)
                record["origem_visivel_xy"]=[left.xy if left else None,right.xy if right else None]
                record["resultado"]="mudança de posição" if left and right and left.key()==right.key() else "diferença de desenho"
                key=(game,k,sig(left),sig(right));name=slot_label(game,ctx,k)
                card=out.pairs.setdefault(key,{"ficha":k,"game":game,"label":name,"sides":(left,right),"ocorrencias":[]})
                card["ocorrencias"].append((cart.row["name"],ctx))
            for c,pose in ((ref,left),(cart,right)):
                if (ctx,k) in c.records:validate_image(pose,c.records[ctx,k][3])
        out.rows.append(record)
    return {"referencia":ref.row["name"],"edicao":cart.row["name"],"fichas_em_comum":diff["fichas_em_comum"],
            "poses_alteradas":diff["poses_com_pixels_ou_ancora_diferentes"],"fichas_adicionadas":len(diff["so_na_edicao"]),
            "fichas_retiradas":len(diff["so_na_referencia"]),"sem_mudanca_visual":sum(not x["pose_diferente"] for x in diff["diferencas"])}


def font(size,heavy=False):
    try:return ImageFont.truetype("segoeuib.ttf" if heavy else "segoeui.ttf",size)
    except OSError:return ImageFont.load_default(size=size)


PAPER="#101927"; PANEL="#19273a"; INK="#f3f6fa"; DIM="#b5c4d7"; RULE="#33455d"


def put_pic(board,pic,x,y,scale):
    if scale!=1:pic=pic.resize((pic.width*scale,pic.height*scale),NEAREST)
    board.paste(pic,(int(x-pic.width/2),int(y-pic.height/2)),pic)


def preview(cycles,snakes,portrait_groups):
    w=920
    board=Image.new("RGB",(w,570),PAPER);d=ImageDraw.Draw(board)
    def label(x,y,s,size=16,colour=DIM,heavy=False):d.text((x,y),s,font=font(size,heavy),fill=colour)
    label(24,12,"Gradius",26,INK,True)
    centers=(374,731)
    for cx,txt in zip(centers,("EUA","Japão · ArchiMENdes")):
        d.text((cx,33),txt,font=font(19,True),fill=INK,anchor="mm")
    for j,(title,sides,_) in enumerate(cycles[:2]):
        top=58+79*j;d.rounded_rectangle((19,top,w-19,top+70),radius=5,fill=PANEL)
        label(32,top+21,title,17,INK)
        for cx,frames in zip(centers,sides):
            seen=set();imgs=[]
            for pose in frames:
                if pose.key() not in seen:imgs.append(pose.image());seen.add(pose.key())
            x=cx-(sum(i.width*4 for i in imgs)+16*(len(imgs)-1))/2
            for im in imgs:
                put_pic(board,im,x+im.width*2,top+34,4);x+=im.width*4+16
    d.line((24,225,w-24,225),fill=RULE)
    label(24,237,"Serpente do chefe final",25,INK,True)
    for cx,txt in zip((242,676),("Life Force · EUA · 7 partes","Salamander · Japão · 8 partes")):
        d.text((cx,294),txt,font=font(18,True),fill=INK,anchor="mm")
    d.rounded_rectangle((19,315,450,554),radius=5,fill=PANEL);d.rounded_rectangle((465,315,900,554),radius=5,fill=PANEL)
    boxes=[im.getchannel("A").getbbox() for im in snakes]
    box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
    scale=max(1,min(4,410//(box[2]-box[0]),225//(box[3]-box[1])))
    for cx,im in zip((234,682),snakes):put_pic(board,im.crop(box),cx,434,scale)
    write(OUT/"comparativo.png",png(board))

    grouped={}
    for mode,frames,_ in portrait_groups:
        key=tuple(p.key() for p in frames)
        grouped.setdefault(key,([],frames))[0].append(mode)
    w=1080;h=65+len(grouped)*180
    board=Image.new("RGB",(w,h),PAPER);d=ImageDraw.Draw(board)
    d.text((24,12),"Salamander · retratos do encerramento japonês",font=font(26,True),fill=INK)
    for i,(modes,frames) in enumerate(grouped.values()):
        y=65+180*i
        d.rounded_rectangle((16,y,w-16,y+165),radius=5,fill=PANEL)
        name=("Final " if len(modes)==1 else "Finais ")+" e ".join(map(str,modes))
        d.text((31,y+5),name,font=font(18,True),fill=INK)
        cell=(w-56)//len(frames)
        for j,pose in enumerate(frames):
            put_pic(board,pose.image(),28+(j+.5)*cell,y+94,2)
    write(OUT/"retratos.png",png(board))


def href(path):
    return escape(os.path.relpath(ROOT/path,OUT).replace(os.sep,"/"),quote=True)


def inline(pic):
    return "data:image/png;base64,"+base64.b64encode(png(pic)).decode("ascii")


def pair_html(card,out):
    left,right=card["sides"];shown=[p for p in (left,right) if p is not None]
    x=min(p.xy[0] for p in shown);y=min(p.xy[1] for p in shown)
    w=max(p.xy[0]+p.ink.shape[1] for p in shown)-x;h=max(p.xy[1]+p.ink.shape[0] for p in shown)-y
    figures=[];layers=[]
    for label,pose in zip(("EUA","Japão"),(left,right)):
        indices=np.full((h,w),255,np.uint8)
        if pose is None:visual='<span>Sem pixels</span>'
        else:
            dx,dy=pose.xy[0]-x,pose.xy[1]-y
            indices[dy:dy+pose.ink.shape[0],dx:dx+pose.ink.shape[1]]=pose.ink
            canvas=Image.new("RGBA",(w,h));canvas.paste(pose.image(),(dx,dy))
            visual=f'<img width="{w*max(1,min(4,148//w,105//h))}" src="{inline(canvas)}" alt="{label}">'
        layers.append(indices)
        figures.append(f'<figure><div>{visual}</div><figcaption>{label}</figcaption></figure>')
    names=defaultdict(list)
    for name,ctx in card["ocorrencias"]:
        ed="ArchiMENdes" if "Archi" in name else ("Gradius JP" if card["game"]=="gradius" else "Salamander JP")
        names[ed].append(str(ctx))
    ctxname="banco" if card["game"]=="gradius" else "fase"
    note=" · ".join(name+" ("+ctxname+" "+", ".join(dict.fromkeys(values))+")" for name,values in names.items())
    changed=layers[0]!=layers[1]
    mask=np.zeros((h,w,4),np.uint8)
    mask[(layers[0]!=255)|(layers[1]!=255)]=[73,91,115,255]
    mask[changed]=[255,197,99,255]
    delta=f'<details><summary>{int(changed.sum())} pixels alterados</summary><img width="{w*min(4,220//w or 1)}" src="{inline(Image.fromarray(mask))}" alt="Pixels alterados em amarelo"></details>'
    native=out.unique.get((card["game"],right.key())) if right is not None else None
    download=f'<a href="{native}" download>Baixar PNG</a>' if native else ""
    return f'<article><h3>{card["label"]} · ${card["ficha"]:02X}</h3><small>{note}</small><div class="pair">{"".join(figures)}</div>{delta}{download}</article>'


def gradius_board(out):
    chosen={}
    for card in out.pairs.values():
        left,right=card["sides"]
        if card["game"]=="gradius" and right is not None and ("gradius",right.key()) in out.unique:
            chosen.setdefault(right.key(),card)
    width,cols,cell,step=1080,5,208,164
    board=Image.new("RGB",(width,85+step*((len(chosen)+cols-1)//cols)),PAPER);d=ImageDraw.Draw(board)
    d.text((24,9),"Gradius · diferenças de ficha e banco",font=font(26,True),fill=INK)
    d.text((25,48),"EUA à esquerda e Japão à direita em cada par. B indica o banco gráfico.",font=font(17),fill=DIM)
    for i,card in enumerate(chosen.values()):
        x=16+(i%cols)*(cell+2);y=83+(i//cols)*step
        d.rounded_rectangle((x,y,x+cell,y+step-7),radius=5,fill=PANEL)
        contexts=sorted({b for n,b in card["ocorrencias"]});names={n for n,b in card["ocorrencias"]}
        tag="Japão e ArchiMENdes" if len(names)>1 else "ArchiMENdes" if any("Archi" in n for n in names) else "Japão"
        d.text((x+10,y+4),f'Ficha ${card["ficha"]:02X} · B'+", ".join(map(str,contexts)),font=font(15,True),fill=INK)
        d.text((x+10,y+24),tag,font=font(13),fill=DIM)
        pics=[p for p in card["sides"] if p is not None]
        x0=min(p.xy[0] for p in pics);y0=min(p.xy[1] for p in pics)
        w=max(p.xy[0]+p.ink.shape[1] for p in pics)-x0;h=max(p.xy[1]+p.ink.shape[0] for p in pics)-y0
        scale=max(1,min(4,94//w,102//h))
        for cx,p in zip((x+53,x+154),card["sides"]):
            if p is None:d.text((cx,y+98),"vazio",anchor="mm",font=font(14),fill=DIM);continue
            img=Image.new("RGBA",(w,h));img.paste(p.image(),(p.xy[0]-x0,p.xy[1]-y0))
            put_pic(board,img,cx,y+99,scale)
    write(OUT/"fichas-gradius.png",png(board))


def gallery(out,portraits):
    cards="".join(pair_html(c,out) for c in out.pairs.values())
    native_components={}
    for r in out.rows:
        for a in r.get("componentes",[]):
            if "arquivo" in a:native_components.setdefault(a["arquivo"],[]).append(f'{r["ficha"]:02X}')
    comps="".join(f'<figure class="piece"><a href="{f}"><img src="{f}" alt="Peça de retrato"></a><figcaption>Ficha '+"/".join(dict.fromkeys(rec))+'</figcaption></figure>' for f,rec in native_components.items())
    links=[]
    for item in out.cycles:
        links.append(f'<p>{item["nome"]} · <a href="{href(item["eua"]["arquivo_anterior"])}">EUA</a> · <a href="{item["animacao"]}">ArchiMENdes</a></p>')
    snake=out.snake
    links.append(f'<p>Órbita completa da serpente · <a href="{href(snake["referencia"])}">Life Force EUA</a> · <a href="{snake["animacao"]}">Salamander Japão</a></p>')
    animation_modes=defaultdict(list)
    for mode,frames,f in portraits:animation_modes[f].append(str(mode))
    faces=" · ".join(f'<a href="{f}">Final {" e ".join(modes)}</a>' for f,modes in animation_modes.items())
    html='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Diferenças de sprites do NES</title><style>*{box-sizing:border-box}body{margin:0;background:#101927;color:#f3f6fa;font:16px/1.5 Inter,Segoe UI,sans-serif}main{max-width:1080px;margin:auto;padding:24px}h1,h2,h3,p{margin:0 0 10px}h2{margin-top:26px}h3{font-size:16px}a{color:#aad7ff}small,figcaption{color:#c1cfdf}img{image-rendering:pixelated;max-width:100%;height:auto}.board{display:block;max-width:100%;margin-bottom:14px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(265px,1fr));gap:12px}.pair,.pieces{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.pair{flex-wrap:nowrap}.pair figure{flex:1;min-width:0}.pair figure>div{height:114px;display:grid;place-items:center}.pair span{font-size:12px;color:#bac8d7}figure{margin:0;text-align:center}article,.piece{padding:10px;background:#19273a;border:1px solid #33455d;border-radius:5px}.piece img{height:80px;max-width:130px;object-fit:contain}.piece figcaption{font-size:13px}</style><main><h1>Diferenças de sprites do NES</h1>'''
    html+='<p><a href="sprites-regionais.zip">Baixar sprites e animações com uso identificado</a> · <a href="manifesto.json">Ver fichas e endereços nas ROMs</a></p>'
    html+='<img class="board" width="920" src="comparativo.png" alt="Cápsulas de Gradius e serpente final comparadas lado a lado">'
    html+=''.join(links)+'<h2>Retratos de Salamander</h2><img class="board" src="retratos.png" alt="As 14 poses dos retratos do encerramento"><p>'+faces+'</p>'
    html+='<details><summary>Peças usadas nos retratos</summary><div class="pieces">'+comps+'</div></details>'
    html+='<h2>Diferenças nas fichas de sprites</h2><p>As duas imagens usam a mesma escala e a mesma origem. O banco indica onde o desenho foi lido. A aparição em jogo depende de o programa selecionar aquela ficha e aquele banco juntos.</p><p><a href="fichas-gradius.png">Ver a prancha de Gradius</a> · <a href="fichas-por-banco.zip">Baixar as diferenças de banco com uso em aberto</a></p><div class="grid">'+cards+'</div></main></html>'
    write(OUT/"index.html",html)


def bundle(filename, manifest, conditional):
    def included(path):return path.startswith("fichas/") == conditional
    files={f:h for f,h in manifest["arquivos_sha256"].items() if included(f)}
    subset={**manifest,"arquivos_sha256":files}
    subset["fichas"]=[r for r in manifest["fichas"] if r.get("regional",{}).get("arquivo") in files
                      or any(a.get("arquivo") in files for a in r.get("componentes",[]))]
    subset["ciclos_gradius"]=[c for c in manifest["ciclos_gradius"] if c["animacao"] in files]
    subset["retratos"]=[c for c in manifest["retratos"] if c["animacao"] in files]
    if manifest["serpente"]["animacao"] not in files:subset.pop("serpente")
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as archive:
        for name in sorted([*files,"manifesto.json"]):
            if name=="manifesto.json":
                data=json.dumps(subset,ensure_ascii=False,indent=1).encode("utf8")
            else:
                data=(OUT/name).read_bytes()
                assert sha(data)==files[name]
            entry=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED if name.endswith(".json") else zipfile.ZIP_STORED
            archive.writestr(entry,data)
    write(OUT/filename,stream.getvalue())


def main():
    inventory=[r for r in corpus() if r["platform"]=="NES"]
    active=[r for r in corpus_ativo() if r["platform"]=="NES"]
    refs={r["game"]:Cart(r) for r in active if any(x["game"]==r["game"] and x["id"]!=r["id"] for x in inventory)}
    out=Export(refs.values());sources={c.row["id"]:c.row["sha256"] for c in refs.values()}
    summaries=[];portraits_gallery=[];cycle_images=[];snakes=[]
    for row in inventory:
        ref=refs.get(row["game"])
        if ref is None or row["id"]==ref.row["id"]:continue
        cart=Cart(row);sources[row["id"]]=row["sha256"];components={}
        if "ArchiMENdes" in row["name"]:
            cycle_images=gradius_cycles(ref,cart,out)
        if row["game"]=="salamander" and row["region"]=="Japan":
            components,portraits_gallery=portraits(cart,out)
            snakes=snake_comparison(ref,cart,out)
        summaries.append(changed_slots(ref,cart,out,components))
    preview(cycle_images,snakes,portraits_gallery);gradius_board(out);gallery(out,portraits_gallery)
    manifest={"escopo":"Fichas de sprites, suas combinações de banco e as sequências regionais identificadas. As peças dos retratos usam os bancos do encerramento. Fichas genéricas têm o contexto de banco indicado; o uso em jogo pode estar em aberto.",
              "roms_sha256":sources,"edicoes":summaries,"fichas":out.rows,"retratos":out.portraits,
              "ciclos_gradius":out.cycles,"serpente":out.snake,"arquivos_sha256":out.files}
    dump(OUT/"manifesto.json",manifest)
    bundle("sprites-regionais.zip",manifest,conditional=False)
    bundle("fichas-por-banco.zip",manifest,conditional=True)
    print(len(out.unique),"PNG distintos;",len(out.anim_hashes),"animações;", len(out.rows),"fichas com diferença.",flush=True)


if __name__=="__main__":
    main()
