"""Conferência das matrizes SCREEN 2, dos elos CNROM e de seus encadeamentos diretamente nos bytes originais."""
import sys
from collections import Counter
from PIL import Image
import numpy as np
from common import ROOT,read,base,corpus,dump
from graphics import palette_nes
from nes_maps import once


def msx(r):
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"))
    import graficos as g
    raw=(ROOT/r["rom"]).read_bytes();idx=read(base(r)/"AssetsROM"/r["id"]/"index-bracos-fase-6.json")["assets"];counts=Counter()
    bank=lambda page,pc:8192*page+(pc&8191)
    word=lambda p:raw[p]+256*raw[p+1]
    vr=g.caracteres_de_la_fase(raw,6);s=next(a for a in idx if a["category"]=="ondas");d=read(ROOT/s["file"])
    assert raw[bank(1,0x7ffe)]==0x21
    # A instrução cruza de banco em 0x8000.
    pg=raw[bank(1,0x7fff)]+256*raw[bank(2,0x8000)];assert list(raw[bank(2,pg):bank(2,pg)+16])==d["sequence_masks"]
    lookup={a["id"]:a for a in idx};matrices={}
    def picture(cells,screen_y):
        cells=np.array(cells);h,w=cells.shape;rgba=np.zeros((8*h,8*w,4),np.uint8)
        for j in range(h):
            for k in range(w):
                code=int(cells[j,k])
                if not code:continue
                off=((screen_y+j)//8%3)*2048+8*code
                for yy in range(8):
                    patt,ink=vr[8192+off+yy],vr[off+yy]
                    for xx in range(8):
                        col=(ink>>4) if patt&(128>>xx) else (ink&15)
                        rgba[8*j+yy,8*k+xx]=[*g.PALETA[col],255 if col else 0]
        return rgba
    shot=lookup[d["shot"]];pattern=raw[bank(1,0x666c)];ink=raw[bank(1,0x666f)]
    sprite=bytearray(16384);load0=word(bank(0,0x424d))
    g.descomprime(raw,sprite,g.banco_de(load0,g.GRAFICOS),load0,6144)
    for t in (0,3):
        p=bank(0,0x42ad+36+t);a=word(p)
        g.descomprime(raw,sprite,g.banco_de(a,g.GRAFICOS),a,6144+8*raw[p+2])
    p=6144+8*(pattern&252);shot_rgba=np.zeros((16,16,4),np.uint8)
    for x in range(16):
        for y in range(16):
            if sprite[p+16*(x//8)+y]&(128>>(x%8)):shot_rgba[y,x]=[*g.PALETA[ink],255]
    assert np.array_equal(shot_rgba,np.asarray(Image.open(ROOT/shot["file"]).convert("RGBA")));counts["MSX_projectiles"]+=1
    for i,o in enumerate(d["projectile_origins"]):
        p=bank(2,word(bank(2,0x809e)))+2*i
        assert o["x_from_arm"]==(raw[p+1]+128)%256-128 and o["sprite_y_from_arm"]==(raw[p]+128)%256-128+8
        counts["MSX_muzzle_positions"]+=1
    for obj in d["native_draws"]:
        kind,i=obj["kind"],obj["index"]
        addr=word(bank(10,(0xaaa6,0xaab0)[kind]+2*i));p=bank(10,addr);w,h,dx=raw[p:p+3]
        native=np.frombuffer(raw[p+3:p+3+w*h],np.uint8).reshape(h,w);assert native.tolist()==obj["matrix"] and dx==obj["header"]
        matrices[kind,i]=(native,dx)
        for key in obj["rows"]:
            a=lookup[key];pixels=np.asarray(Image.open(ROOT/a["file"]).convert("RGBA"))
            for y in a["details"]["compatible_screen_rows"]:assert np.array_equal(pixels,picture(native,y));counts["SCREEN2_pose_row_checks"]+=1
        counts["MSX_matrices"]+=1
    template=[raw[bank(2,x):bank(2,x)+12] for x in (0x8051,0x805b,0x8067)]
    order=raw[bank(2,0x81ad):bank(2,0x81ad)+40];offsets=raw[bank(2,0x8377):bank(2,0x8377)+40]
    for a in idx:
        if a["role"] not in ("enemy.arm.msx-attached","enemy.arm.msx-assembly"):continue
        z=a["details"];core,dx=matrices[0,template[0][6]];x,y=template[0][5],template[0][3]
        if "mask" in z:parts=[(j,template[j+1][6]) for j in (0,1) if z["mask"]&(1<<j)]
        else:parts=[(int(a["id"].split("articulado-")[1][0]),order[z["selector"]])]
        panels=[(x//8,y//8,core)]
        for side,pose in parts:
            patch,_=matrices[1,pose];ox=x+dx+(offsets[pose]+128)%256-128;oy=y+(core.shape[0] if side else -patch.shape[0])*8
            panels.append((ox//8,oy//8,patch))
        l=min(px for px,py,m in panels);t=min(py for px,py,m in panels);right=max(px+m.shape[1] for px,py,m in panels);bot=max(py+m.shape[0] for px,py,m in panels)
        grid=np.zeros((bot-t,right-l),np.uint8)
        for px,py,m in panels:grid[py-t:py-t+m.shape[0],px-l:px-l+m.shape[1]]=m
        assert np.array_equal(picture(grid,t),np.asarray(Image.open(ROOT/a["file"]).convert("RGBA")));counts["MSX_assembled"]+=1
    return counts


def nes(r):
    raw=(ROOT/r["rom"]).read_bytes();ix=read(base(r)/"AssetsROM"/r["id"]/"index-bracos-fase-5.json")["assets"]
    root=r["prg_start"];pr=raw[root:root+r["prg_size"]];bank=lambda a:root+a-32768
    w=lambda p:raw[p]+256*raw[p+1];draw=once(pr,bytes.fromhex("a90585aaa4a884a9b91506"))
    table=[w(bank(draw)+i) for i in (20,25)];counts=Counter()
    schedule=next(a for a in ix if a["category"]=="ondas");z=read(ROOT/schedule["file"])
    for e in z["placements"]:
        p=e["file_offset"];trigger,cmd,value,code,y=raw[p:p+5];assert cmd==240 and code==20 and trigger==e["trigger"] and y==e["spawn_xy"][1]
        assert [v-1 for v in (value&15,value>>4) if v]==e["arm_order"];counts["NES_placements"]+=1;counts["NES_requested_arms"]+=len(e["arm_order"])
    cr=schedule["source"]["chr_file"];ps=schedule["source"]["palette"]["file_offset"]+2;master=palette_nes()
    def drawpieces(parts):
        x0=min(x for y,t,a,x in parts);y0=min(y for y,t,a,x in parts);x1=max(x+8 for y,t,a,x in parts);y1=max(y+16 for y,t,a,x in parts)
        pic=np.zeros((y1-y0,x1-x0,4),np.uint8)
        for y,value,ink,x in reversed(parts):
            for yy in range(16):
                rr=15-yy if ink&128 else yy
                tile=(value&1)*256+(value&254)+rr//8;ofs=cr+16*tile+rr%8
                for xx in range(8):
                    bit=xx if ink&64 else 7-xx
                    v=((raw[ofs]>>bit)&1)+2*((raw[ofs+8]>>bit)&1)
                    if v:pic[y-y0+yy,x-x0+xx]=[*master[raw[ps+4*(ink&3)+v]&63],255]
        return pic
    for a in ix:
        if a["category"] not in ("inimigos","tiros"):continue
        parts=a["details"]["parts_y_tile_attr_x"]
        if a["role"]=="enemy.arm.head":
            i=int(a["id"][-2:],16);tile=raw[bank(table[0])+i];ink=raw[bank(table[1])+i//4];assert parts==[[(-8 if ink&128 else 0),tile,ink,0]]
        actual=np.array(Image.open(ROOT/a["file"]).convert("RGBA"));expected=drawpieces(parts)
        assert np.array_equal(actual,expected),(a["id"],actual.shape,expected.shape);counts["NES_sprite_composites"]+=1
    loc=lambda h:once(pr,bytes.fromhex(h))
    ref=loc("bd0306de0306bd03062901")-5
    def tab(offset,n):p=bank(w(bank(ref+offset+1)));return raw[p:p+n]
    limits0,limits1=tab(48,2),tab(53,2);dxb,dyb=tab(73,8),tab(82,8)
    dxp=bank(w(bank(loc("bd1806f9")+4)));dyp=bank(w(bank(loc("bd200638f9")+5)))
    dx,dy=raw[dxp:dxp+32],raw[dyp:dyp+32]
    for a in ix:
        if a["category"]!="entidades":continue
        d=read(ROOT/a["file"]);env=d["conditional_example"];cx,cy=env["core_xy"];px,py=env["ship_xy"]
        for arm in d["arms"]:
            prev=[[0]*6 for _ in range(3)];typ=arm["type"];slot=arm["pool_slot"]
            for tick,state in enumerate(arm["geometry_by_update"]):
                xx,yy,angles=state;assert xx[0]==(cx+dxb[4+typ])%256 and yy[0]==(cy+dyb[4+typ])%256
                total=(slot*2)%256+2*tick+slot//128;target=(((total&127)+px+total//256)%256)&240
                for i in range(1,6):
                    lasta=prev[2][i];lastx=prev[0][i]&240
                    if typ:delta=1 if lastx>target else -1
                    else:delta=(target>lastx)-(target<lastx)
                    a0,a1=(limits0[typ],limits1[typ]) if i==1 else ((angles[i-1]-6)%256,(angles[i-1]+6)%256)
                    v=min(max((lasta+delta)%256,a0),a1)
                    if typ and v>=132 and prev[1][i]>=py:v=124
                    if not typ and v<60 and prev[1][i]<py:v=68
                    assert v==angles[i]
                    k=v%32;scale=(-1 if v&32 else 1);ex=(xx[i-1]+scale*dx[k])%256;ey=(yy[i-1]+scale*dy[k])%256
                    if ex<16 and cx>=160 or ex>=240 and cx<48:ex=0
                    assert (ex,ey)==(xx[i],yy[i]);counts["NES_joint_steps"]+=1
                prev=state
    return counts


def run():
    total=Counter();cartchecks={}
    for row in corpus():
        if row["game"]!="gradius":continue
        counts=(msx if row["platform"]=="MSX" else nes)(row);total.update(counts);cartchecks[row["id"]]=dict(counts)
    dump(ROOT/"Comparacao/verificacao-tentaculos-diretos.json",{"roms":cartchecks,"total":dict(total)})
    print("Tentáculos de Gradius",dict(total),flush=True)
if __name__=="__main__":run()

