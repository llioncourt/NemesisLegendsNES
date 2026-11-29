"""Asteroides do segundo estágio, seleção das partes e vetores escritos na criação de cada filho."""
import sys
from asset_rom import AssetBook,corpus,read
from asset_nes_boss_layers import palette_and_chr
from asset_nes_classic import compose
from graphics import palette_nes,tiles_nes


def run(row):
    b=AssetBook(row,"asteroides");raw=b.raw;jp=row["region"]=="Japan";prg=row["prg_start"];end=prg+row["prg_size"]
    fixed=lambda a:end-16384+(a&16383)
    sel=fixed((0xe5ba if jp else 0xe6b4)+1);bank=raw[sel]&7
    off=lambda a:fixed(a) if a>=0xc000 else prg+16384*bank+(a&16383)
    def word(a):return int.from_bytes(raw[off(a):off(a)+2],"little")
    def imm(a,op=0xa9):
        assert raw[off(a)]==op,(row["name"],hex(a),op)
        return raw[off(a)+1]
    def arg(a,op=0xb9):
        assert raw[off(a)]==op
        return word(a+1)
    def ref(a,n):return {"cpu":a,"file_offset":off(a),"length":n}
    stage=2;s=1;table=0xd269 if jp else 0xd595
    page_ptr=(0xc065 if jp else 0xc2ad)+2*s;list_base=word(page_ptr);wp=lambda a:prg+8*8192+a-0x8000
    wword=lambda a:int.from_bytes(raw[wp(a):wp(a)+2],"little")
    waves={0x3a:[],0x3c:[]}
    for pg in range((wword(list_base)-list_base)//2):
        entry=list_base+2*pg;p=wp(wword(entry))
        while raw[p]!=255:
            n=1+(raw[p+1]>>6);t=raw[p+1]&63
            if t in waves:
                for k in range(n):
                    j=p+2+2*k;waves[t].append({"page":pg,"command":p,"member_file":j,"flags":raw[j+1],"cross":raw[j],"scroll":pg*240+raw[p],"pointer_file":wp(entry)})
            p+=2+2*n
    parent=word(word(table+2*0x3a)+2);split=word(word(table+2*0x3a)+6)
    counter=split+(0 if jp else 5);count=imm(counter);where=counter+14;child=imm(where)
    assert child==0x3b and count==2
    c=word(word(table+2*child)+2)
    # O AND do parâmetro, seguido por TAY e a leitura da ficha, está no próprio inicializador do filho.
    reg=(0x529 if jp else 0x483).to_bytes(2,"little");sig=bytes([0xbd])+reg+bytes.fromhex("29 01 a8 b9")
    found=raw.index(sig,off(c),off(c)+48)-off(c)+c;load=found+6;cho=arg(load);firstx=arg(load+9);firsty=arg(load+21)
    assert arg(load+15)==firstx+1 and arg(load+27)==firsty+1
    flagop=where+19;assert imm(flagop,0x49)==3 and imm(flagop+2,0x29)==3
    ref3c=word(word(table+2*0x3c)+2)
    patterns,pal,gfx=palette_and_chr(b,stage);tiles=tiles_nes(patterns)
    idx={a["details"]["record"]:a for a in read(b.root/"index-bancos.json")["assets"] if a["category"]=="metasprites" and a["details"]["stage"]==stage}
    def draw(key,label,rec,attribute,source):
        a=idx[rec];f=a["source"]["file_offset"]
        simple=rec<128 or (raw[f]==0xfd if jp else raw[f]>=128)
        parts=[(y,t,(flags|attribute) if simple or not attribute else ((flags&252)|(attribute&3)),x) for y,t,flags,x in a["details"]["parts_y_tile_attr_x"]]
        image=compose(parts,tiles,pal[16:],palette_nes())
        return b.add("inimigos",key,label,image,{"record_asset":a["id"],"record_file":f,"graphics":gfx,"selector":source},role="enemy.asteroid.pose",
                     detail={"stage":stage,"record":rec,"actor_attribute":attribute,"parts_y_tile_attr_x":parts,"origin":[min(p[3] for p in parts),min(p[0] for p in parts)]})
    body=draw("asteroide-fase-2","Asteroide antes da separação",imm(parent),0,[ref(parent,5)])
    little=draw("asteroide-menor-fase-2","Asteroide menor que entra sozinho",imm(ref3c),imm(ref3c+5),[ref(ref3c,10)])
    children=[]
    for remaining in range(count,0,-1):
        flag=(remaining^imm(flagop,0x49))&imm(flagop+2,0x29);which=flag&imm(found+3,0x29);rec=raw[off(cho+which)]
        sh=draw(f"asteroide-fragmento-{which}","Asteroide · parte lançada "+str(which+1),rec,imm(c),[ref(c,5),ref(load,6),ref(cho+which,1)])
        i=2*which
        children.append({"actor":child,"parameter":flag,"pose":sh["id"],"XY_velocity_native_8_8":[int.from_bytes(raw[off(firstx+i):off(firstx+i)+2],"little",signed=True),int.from_bytes(raw[off(firsty+i):off(firsty+i)+2],"little",signed=True)],"offset_xy":[0,0]})
    b.add("ondas","asteroides-fase-2","Asteroides da fase 2 · entradas e separação",{"large":waves[0x3a],"small":waves[0x3c],"parent":body["id"],
          "small_pose":little["id"],"children":children,"parent_continues":True},{"stage_table":ref(page_ptr,2),"state_pointer":ref(word(table+2*0x3a)+6,2),
          "split":ref(counter,43),"parent_following_state":ref(word(word(table+2*0x3a)+8),15),"child_tables":[ref(cho,2),ref(firstx,4),ref(firsty,4)]},
          role="enemy.asteroid.split",detail={"n_large":len(waves[0x3a]),"n_small":len(waves[0x3c]),"n_children":count})
    b.finish()

if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="salamander" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):run(r)

