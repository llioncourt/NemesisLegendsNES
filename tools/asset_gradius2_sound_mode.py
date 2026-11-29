"""A tela SOUND MODE de Gradius II, os rótulos oficiais, os pedidos de áudio e o roteiro da MEDOLEY."""
import numpy as np
from PIL import Image
from common import read
from asset_rom import AssetBook,ROOT,corpus
from asset_nes_banked import unpack_ppu
from graphics import palette_nes,tiles_nes


def run():
    row=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="NES")
    b=AssetBook(row,"modo-de-som");raw=b.raw;start=row["prg_start"]
    def off(bank,cpu):return start+8192*bank+(cpu&8191)
    def by(bank,pc):return raw[off(bank,pc)]
    def word(bank,pc):return int.from_bytes(raw[off(bank,pc):off(bank,pc)+2],"little")
    def op(bank,pc,val,size):
        assert by(bank,pc)==val,(hex(pc),hex(by(bank,pc)))
        return by(bank,pc+1) if size==1 else word(bank,pc+1)
    def ref(bank,cpu,n):return {"bank":bank,"cpu":cpu,"file_offset":off(bank,cpu),"length":n}
    def group(sec):return read(b.root/("index-"+sec+".json"))["assets"]
    index={a["id"]:a for sec in ("audio","audicoes","percussao","bancos","titulo","amostras-dmc") for a in group(sec)}
    title=next(a for a in group("titulo") if a["role"]=="screen.title");src=title["source"]
    names=bytearray(1024)
    # As escritas no quadro anterior persistem acima das linhas limpas pelo menu.
    for packet in src["RLE_and_labels"]:
        if "destinations" in packet:
            addr=packet["file_offset"];parts,_=unpack_ppu(raw,addr,addr+packet["length"])
            for dest,bs in parts:names[dest-8192:dest-8192+len(bs)]=bs
    for line in read(ROOT/next(a["file"] for a in group("titulo") if a["category"]=="glifos")):
        idx=line["address"]-8192;names[idx:idx+len(line["tiles"])]=bytes(line["tiles"])
    erase=(op(8,0x969d,0xa9,1)<<8)+op(8,0x96a1,0xa9,1);n=op(8,0x96a5,0xa9,1);step=op(8,0x981a,0xe9,1)
    for j in range(n):
        idx=erase-step*j-8192;names[idx:idx+32]=bytes(32)
    headers=op(8,0x9829,0xb9,2);number=op(8,0x96cd,0xc9,1);layout=[]
    for j in range(number):
        ptr=word(8,headers+j*2);p=ptr
        while by(8,p)!=255:
            dest=256*by(8,p)+by(8,p+1);size=by(8,p+2);address=dest-8192;p+=3
            assert 0<=address<1024 and address+size<=1024 and size
            names[address:address+size]=raw[off(8,p):off(8,p)+size];p+=size
        layout.append(ref(8,ptr,p-ptr+1))
    pal=np.full(32,15,np.uint8);pal[np.arange(32)%4!=0]=np.frombuffer(raw[src["palette_file"]:src["palette_file"]+24],np.uint8)
    cstart=row["chr_start"];patterns=tiles_nes(b"".join(raw[cstart+1024*x:cstart+1024*(x+1)] for x in src["chr_banks_1k"]));master=palette_nes()
    attrs=np.asarray(list(names[960:]),np.uint8);yy,xx=np.indices((30,32));sub=(attrs[(yy//4)*8+xx//4]>>((yy&2)*2+(xx&2)))&3
    def bg(grid):
        nt=np.frombuffer(grid,np.uint8)[:960].reshape(30,32);pixels=patterns[256+nt.astype(int)]
        inks=np.where(pixels,pal[4*sub[:,:,None,None]+pixels],pal[0])
        return Image.fromarray(master[inks].transpose(0,2,1,3,4).reshape(240,256,3)),pixels.transpose(0,2,1,3).reshape(240,256)
    first=op(8,0x978a,0xa9,1)+256*op(8,0x9786,0xa9,1)-8192
    w=op(8,0x97c3,0xa9,1);visible=op(8,0x97b1,0xa9,1)+1;maximum=op(8,0x9760,0xc9,1)
    labels=word(8,op(8,0x979d,0x6d,2));commands=op(8,0x971d,0xb9,2);selrec=op(8,0x96e5,0xa9,1)
    # FA=1 é selecionado no estado de título. 8167 usa o registro de objeto do banco 7.
    table=op(6,0x819b,0xb9,2);p=word(7,table+2*selrec);cnt=by(7,p);assert cnt and cnt%4==0
    parts=[list(raw[off(7,p)+i:off(7,p)+i+4]) for i in range(1,1+cnt,4)]
    x=op(8,0x96ea,0xa9,1);y0=op(8,0x96f7,0x69,1);flags=op(8,0x96e0,0xa9,1)
    signed=lambda a:(a+128)%256-128
    def cursor(back,pixels,n):
        im=back.copy();px=im.load()
        for dy,t,a,dx in parts:
            a|=flags;origin_x=x+signed(dx);origin_y=1+y0+8*n+signed(dy)
            tile=(t&1)*256+(t&254)
            ink=np.vstack([patterns[tile],patterns[tile+1]])
            if a&64:ink=ink[:,::-1]
            if a&128:ink=ink[::-1]
            for cy,cx in np.argwhere(ink!=0):
                ty=origin_y+int(cy);tx=origin_x+int(cx)
                if 0<=ty<240 and 0<=tx<256 and (not a&32 or not pixels[ty,tx]):
                    px[tx,ty]=tuple(master[pal[16+4*(a&3)+ink[cy,cx]]])
        return im
    def alphabet(v):
        if not v:return " "
        if 192<=v<=201:return chr(48+v-192)
        assert 202<=v<=227,hex(v)
        return chr(65+v-202)
    scope={"entry":ref(15,0xe339,29),"label_area":ref(8,0x9786,109),"frame packets":layout,"title_context":title["id"],
           "cursor":ref(7,p,cnt+1),"cursor_dispatch":ref(6,0x8199,71),"cursor_owner":ref(8,0x96e0,29)}
    def sound_for(k):
        id_=row["id"]+"/"
        def find(c,ids):return next((id_+c+"/"+s for s in ids if id_+c+"/"+s in index),None)
        wav=find("audio",[f"dmc-{k:02x}",f"grupo-{k:02x}",f"som-{k:02x}",f"som-{k:02x}-ruido"])
        midi=find("midi",[f"grupo-{k:02x}",f"som-{k:02x}"]);noise=find("audio",[f"som-{k:02x}-ruido"])
        grp=index.get(midi,{}).get("source",{}).get("descriptor_offsets",[]) if midi else []
        parts_=[find("partituras",[f"som-{k+j:02x}"]) for j in range(len(grp) or 1)]
        return {"request":k,"wav":wav,"midi":midi,"scores":[z for z in parts_ if z is not None],"noise":noise,"sample":find("audio-nativo",[f"dmc-{k:02x}"])}
    tracks=[];native_labels=[]
    for j in range(maximum+1):
        at=labels+j*w;codes=list(raw[off(8,at):off(8,at)+w])
        text="".join(alphabet(v) for v in codes).rstrip();native_labels.append(codes)
        option=b.add("textos",f"modo-de-som-{j:02d}",text,text+"\n",{"name":ref(8,at,w),"name_pointer":ref(8,op(8,0x979d,0x6d,2),2),
                     "index_limit":ref(8,0x975e,6)},role="text.sound-mode",detail={"tiles":codes,"menu_index":j})
        item={"index":j,"native_name":text,"text":option["id"],"tiles":ref(8,at,w),"code_byte":ref(8,commands+j,1)}
        if j!=op(8,0x9710,0xc9,1):
            item.update(sound_for(by(8,commands+j)));assert item["wav"]
        else:
            q=word(8,op(8,0x9726,0xad,2));begin=q;commands_=[];time=0
            while by(8,q)!=255:
                hi,lo,k=raw[off(8,q):off(8,q)+3];mode=hi&192;h=hi&63
                delay=(256*((h-1)&255)+lo if lo else 256*h)
                item_=sound_for(k);assert item_["wav"],hex(k)
                commands_.append({**item_,"file_offset":off(8,q),"bytes":[hi,lo,k],"at_tick":time,"countdown":delay,"queue_or_mix":mode})
                time+=1+delay;q+=3
            item["medley"]=commands_;item["sequence"]=ref(8,begin,q-begin+1);item["time_to_terminator_ticks"]=time
            item["schedule"]=ref(8,0x9b0e,76)
        tracks.append(item)
    panels=[]
    for top in range(maximum-visible+2):
        nt=bytearray(names)
        for j in range(visible):nt[first+j*32:first+j*32+w]=bytes(native_labels[top+j])
        picture,background=bg(nt);frames=[]
        for j in range(visible):
            a=b.add("telas",f"som-janela-{top:02d}-cursor-{j}",f"SOUND MODE · {tracks[top+j]['native_name']} · início {top:02d}",cursor(picture,background,j),
                    {**scope,"label_rows":ref(8,labels+top*w,w*visible),"sound_option":tracks[top+j]["text"]},role="screen.sound-mode.selection",
                    detail={"first_item":top,"selection":top+j,"cursor_row":j})
            frames.append(a["id"])
        panels.append({"top":top,"screens":frames})
    b.add("menus","modo-de-som","Gradius II · músicas, efeitos e amostras nomeados no cartucho",{"options":tracks,"panels":panels,"seven_row_write_start":8192+first},
          {**scope,"name_table":ref(8,labels,w*(maximum+1)),"sound_table":ref(8,commands,maximum+1),"play":ref(8,0x970b,56),"audio_driver":ref(12,0x803d,76)},
          role="audio.sound-test.program")
    b.finish()
if __name__=="__main__":run()

