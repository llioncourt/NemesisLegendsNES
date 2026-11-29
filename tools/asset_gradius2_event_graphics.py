"""Montagem de objetos de onda desenhados por sprites, por filhos e por escritas de nametable."""
from collections import defaultdict
import hashlib
from functools import lru_cache
import numpy as np
from asset_animations import animate
from asset_nes_classic import compose
from asset_nes_boss_layers import tile_picture
from cartridge_terrain import Layout
from common import read
from graphics import palette_nes

class Drawings:
    def __init__(self,book,stage,physical,scene,cycle,pictures):
        self.book=book;self.stage=stage;self.raw=book.raw;self.off=physical
        self.scene=scene;self.read_cycle=cycle;self.pictures=pictures;self.master=palette_nes()
        self.layout=Layout(book.row,stage-1)
        pages=[self.layout.render_page(p) for p in self.layout.seq]
        self.grid,self.attrs,self.valid=(np.hstack([p[i] for p in pages]) for i in range(3))
        self.graphics={};self.curves={};self.cache={};self.external_files={}
    def byte(self,a):return self.raw[self.off(a)]
    def word(self,a):return self.byte(a)|(self.byte(a+1)<<8)
    def expect(self,a,code):
        expected=bytes.fromhex(code);p=self.off(a)
        assert self.raw[p:p+len(expected)]==expected,(self.stage,hex(a),expected.hex())
    def imm(self,a,opcode=0xa9):
        assert self.byte(a)==opcode,(self.stage,hex(a),hex(opcode))
        return self.byte(a+1)
    def arg(self,a,opcode=0xb9):
        assert self.byte(a)==opcode,(self.stage,hex(a),hex(opcode))
        return self.word(a+1)
    def data(self,a,n):return list(self.raw[self.off(a):self.off(a)+n])
    def span(self,pc,n):return {"file_offset":self.off(pc),"length":n,"cpu":pc}
    def sig(self,kind,tag,content,source,more):
        key=(self.actor,kind,tag,content.size,content.tobytes())
        context=source.pop("context",None)
        if key in self.graphics:
            item=self.graphics[key]
            if context is not None and context not in item["source"]["contexts"]:item["source"]["contexts"].append(context)
            return item
        word=hashlib.sha256(content.tobytes()+str(content.size).encode()).hexdigest()[:14]
        filename=f"onda-f{self.stage}-ator-{self.actor:02x}-{tag}-{word}"
        if context is not None:source["contexts"]=[context]
        item=self.book.add(kind,filename,self.label+" · "+more["state"],content,source,role="enemy.wave."+("pose" if kind=="inimigos" else "background"),
                           detail={"stage":self.stage,"actor":self.actor,**more})
        self.graphics[key]=item;return item
    def sprites(self,name,recs,ink,pcs,*,ticks=None,cycle=None,loop=True,shown_by=None,extra=None):
        tiles,pal,gfx=self.scene(self.stage,self.ctx)
        native_recs=list(recs);items=[];select={"instruction_files":[self.off(pc) for pc in pcs],**(extra or {})}
        for rec in recs:
            a=self.pictures.get((self.stage,rec))
            if not a:
                # A ficha 0 oculta o objeto e a 1 é o marcador sem desenho.
                assert rec in (0,1),(self.stage,hex(self.actor),hex(rec))
                continue
            pieces=[(y,t,f|ink,x) for y,t,f,x in a["details"]["parts_y_tile_attr_x"]]
            img=compose(pieces,tiles,pal,self.master);origin=[min(p[3] for p in pieces),min(p[0] for p in pieces)]
            context={"scroll":self.ctx,"record_asset":a["id"],"graphics":gfx}
            m=self.sig("inimigos",f"f{rec:02x}-a{ink:02x}",img,
                       {"context":context,"selector":select,"state_table":self.state,"record":a["source"]},
                       {"state":name,"record":rec,"attribute":ink,"origin":origin,"parts_y_tile_attr_x":pieces,"drawing_actor":self.actor if shown_by is None else shown_by})
            items.append(m)
        ids=[m["id"] for m in items]
        if not ids:return
        action={"name":name,"pose_assets":ids,"native_records":native_recs,"attribute":ink,"source":select,"drawing_actor":self.actor if shown_by is None else shown_by}
        if ticks and len(items)==len(native_recs) and len(items)>1:
            dt=[ticks]*len(items) if isinstance(ticks,int) else list(ticks)
            assert len(dt)==len(items) and min(dt)>0
            seq=(tuple(ids),tuple(dt),loop)
            if seq not in self.curves:
                t=0;ms=[]
                for k in dt:ms.append(round(1000*(t+k)/60)-round(1000*t/60));t+=k
                movie,xy=animate(items,ms,loop);tag=hashlib.sha256(repr(seq).encode()).hexdigest()[:14]
                self.curves[seq]=self.book.add("animacoes",f"onda-f{self.stage}-ator-{self.actor:02x}-{tag}",self.label+" · "+name,movie,
                   {"frame_assets":ids,"selector":select,"state_table":self.state},extension="png",role="enemy.wave.animation",
                   detail={"stage":self.stage,"actor":self.actor,"record_cycle":native_recs,"origin":xy,"ticks_per_frame":dt,"rate_hz":60,"loop":loop,"native_cycle":cycle})
            action["animation_asset"]=self.curves[seq]["id"]
        self.actions.append(action)
    def cycle(self,name,slot,ink,pcs,shown_by=None):
        ids,ticks,info=self.read_cycle(slot)
        self.sprites(name,ids,ink,pcs,ticks=ticks,cycle=slot,shown_by=shown_by,extra=info)
    def reuse(self,section,test,name,pcs):
        if section not in self.external_files:self.external_files[section]=read(self.book.root/("index-"+section+".json"))["assets"]
        refs=[a["id"] for a in self.external_files[section] if test(a)]
        assert refs,(self.stage,self.actor,section)
        self.actions.append({"name":name,"pose_assets":refs,"source":{"instruction_files":[self.off(pc) for pc in pcs]},"category":"cenário do chefe"})
    def backdrop(self,name,tag,changes,pcs,*,framebox=None,attrs=None,alpha=False,source=None):
        # Coordenadas em tiles do mapa contínuo, segundo as duas nametables que o cartucho organiza em altura.
        attrs=attrs or {};changes={k:v for k,v in changes.items() if 0<=k[0]<self.grid.shape[1] and 0<=k[1]<self.grid.shape[0]}
        if framebox is None:
            if not changes:return
            xx,yy=zip(*changes);framebox=min(xx),min(yy),max(xx)+1,max(yy)+1
        l,t,r,b=framebox;l=max(0,l);t=max(0,t);r=min(self.grid.shape[1],r);b=min(self.grid.shape[0],b)
        if r<=l or b<=t:return
        cells=self.grid[t:b,l:r].copy();colors=self.attrs[t:b,l:r].copy()
        mask=np.zeros_like(cells) if alpha else self.valid[t:b,l:r].copy()
        writes=[]
        for (x,y),(tile,p) in changes.items():
            if l<=x<r and t<=y<b:
                cells[y-t,x-l]=tile;mask[y-t,x-l]=1;writes.append([x-l,y-t,tile,p])
        for (x,y),val in attrs.items():
            if l<=x<r and t<=y<b:colors[y-t,x-l]=val
        data,bgpal,gfx=self.bg_memory(self.ctx)
        img=tile_picture(cells,colors,mask,data,bgpal,False).convert("RGBA")
        context={"scroll":self.ctx,"graphics":gfx,"world_tile_box":[l,t,r,b],"map_pages":[[k,self.layout.seq[k],self.layout.offset(self.layout.order)+k] for k in range(l//32,(r-1)//32+1)],
                 "writes_xy_tile_file":writes,"written_attributes":[[x-l,y-t,v] for (x,y),v in attrs.items() if l<=x<r and t<=y<b],"transparency_outside_writes":alpha}
        item=self.sig("objetos-de-cenario",tag,img,{"context":context,"instructions":[self.off(a) for a in pcs],"selector_data":source or {},"state_table":self.state},
             {"state":name,"origin":[0,0],"native_tile_matrix":cells.tolist(),"palette_indices":colors.tolist(),"cell_mask":mask.astype(int).tolist()})
        self.actions.append({"name":name,"pose_assets":[item["id"]],"source":{"instruction_files":[self.off(pc) for pc in pcs],**(source or {})},"category":"camada de cenário"})
    def film(self,name,states,steps,pcs,loop=False):
        if len(states)<2:return
        refs=[a["pose_assets"][0] for a in states];cache={v["id"]:v for v in self.graphics.values()}
        pictures=[cache[k] for k in refs];key=(tuple(refs),tuple(steps),loop)
        if key not in self.curves:
            time=0;ms=[]
            for n in steps:
                ms.append(round(1000*(time+n)/60)-round(1000*time/60));time+=n
            movie,xy=animate(pictures,ms,loop)
            token=hashlib.sha256(repr(key).encode()).hexdigest()[:14]
            self.curves[key]=self.book.add("animacoes",f"onda-f{self.stage}-ator-{self.actor:02x}-{token}",self.label+" · "+name,movie,
                 {"frame_assets":refs,"reader_files":[self.off(z) for z in pcs],"state_table":self.state},extension="png",role="enemy.wave.background.animation",
                 detail={"stage":self.stage,"actor":self.actor,"origin":xy,"ticks_per_frame":steps,"rate_hz":60,"loop":loop})
        self.actions.append({"name":name,"pose_assets":refs,"animation_asset":self.curves[key]["id"],"source":{"instruction_files":[self.off(pc) for pc in pcs]}})
    @lru_cache(maxsize=32)
    def bg_memory(self,ctx):
        from asset_nes_boss_layers import palette_and_chr
        return palette_and_chr(self.book,self.stage,ctx)
    def start(self,actor,e,ctx,label):
        self.actor=actor;self.member=e;self.ctx=self.spawnctx=ctx;self.label=label;self.actions=[]
        self.cx=(e["page"]*256+e["trigger"]);self.cy=((2*e["cross"]+1)&255)+240*(e["cross"]>>7)
        self.page=e["page"];self.flag=e["parameter"];ptr=self.word(0xf810+2*actor)
        self.state={"dispatch_file":self.off(0xf810+2*actor),"state_table_cpu":ptr,"init_pointer_file":self.off(ptr+2),"init_cpu":self.word(ptr+2)}
    def with_child(self,call,actor):
        if self.byte(call) in (0x20,0x4c):
            assert self.word(call+1) in (0xac8f,0xf655,0xf669)
        return {"child_type":actor,"allocation_file":self.off(call),"child_dispatch_file":self.off(0xf810+2*actor)}
    def finish(self):
        refs=list(dict.fromkeys(a for x in self.actions for a in x["pose_assets"]))
        assert refs,(self.stage,hex(self.actor),self.member)
        return {"actor":self.actor,"parameter":self.flag,"scroll_context":self.spawnctx,"mode":"roteiro","name":self.label,
                "pose_assets":refs,"animation_asset":None,"actions":self.actions,"state_table":self.state,"occurrences":[]}

