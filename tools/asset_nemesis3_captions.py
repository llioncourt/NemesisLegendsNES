"""Camadas de letreiros da história, computador de bordo e final de Nemesis 3."""
from collections import defaultdict
import sys
import numpy as np
from asset_rom import *
from asset_msx_scenes import Reads

def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="nemesis3")
    book=AssetBook(row,"mensagens")
    sys.path.insert(0,str(ROOT/"vendor/msx-nemesis3/tools"))
    import bloques as B
    assert B.ROM==book.raw
    raw=Reads(book.raw);raw.reset();B.ROM=raw
    v=B.Ventana((26,27,28));font=B.ventana_de(20)
    tab=v.w(0x62b0);font_table=B.ventana_de(0).w(0x4f10)
    assert tab==0x8f02 and font_table==0x6018
    # The first pointer is followed immediately by the first variable-length packet.
    count=(v.w(tab)-tab)//2
    assert count==0x89
    by=defaultdict(list)
    for n in range(count):by[v.w(tab+2*n)].append(n)
    sequence=defaultdict(list)
    for scene in range(7):
        a=v.w(v.w(0x6115)+2*scene);part=0
        while v(a)!=255:
            for lang,i in (("ja",v(a)),("en",v(a+1))):
                sequence[i].append(dict(sequence=scene,part=part,language=lang,ticks=v.w(a+2),record_cpu=a))
            part+=1;a+=4
    chars={0:" ",**{i+1:str(i) for i in range(10)},**{11+i:chr(65+i) for i in range(26)},
           0x25:".",0x26:"?",0x27:"!",0x28:"、",0x29:"。",0x2a:"(",0x2b:")",0x2c:"『",0x2d:"』",0x2e:"%",0x2f:"-",0x30:".",0x31:",",0x32:"'",0x33:":",0x34:"X",0x35:"V",0x36:"III",0x37:".』"}
    ends=sorted(by)
    for j,addr in enumerate(ends):
        slots=by[addr];number=slots[0];raw.reset()
        assert v.w(tab+2*number)==addr
        rows=[];physical=[];a=addr;mask=np.zeros((192,256),np.uint8)
        while True:
            target=v.w(a);flag=v(a+2);a+=3
            n=flag&31;assert n
            y,x=divmod(target-0xca00,32);third=flag>>5&3
            assert 0<=y<24 and x+n<=32 and y//8==third
            codes=[]
            if number<0x40:
                while len(codes)<n:
                    bits=v(a);a+=1
                    for k in range(min(8,n-len(codes))):
                        codes.append(v(a)+(((bits>>(7-k))&1)<<8));a+=1
            else:
                while len(codes)<n:
                    group=[v(a+k) for k in range(min(3,n-len(codes)))];a+=len(group)
                    codes.extend(value&63 for value in group)
                    if len(codes)<n:
                        codes.append(sum((value>>6)<<(2*h) for h,value in enumerate(group)))
            for k,code in enumerate(codes):
                start=font_table+8*code
                data=np.array([font(start+h) for h in range(8)],np.uint8)
                mask[8*y:8*y+8,(x+k)*8:(x+k+1)*8]=np.unpackbits(data).reshape(8,8)*255
                physical.append(20*8192+(start&8191))
            rows.append({"target_cpu":target,"row":y,"column":x,"third":third,"glyphs":codes})
            if flag&128:break
        if j+1<len(ends):assert a==ends[j+1],(hex(addr),hex(a),hex(ends[j+1]))
        src={**raw.ranges(),"pointer_file":27*8192+(tab+2*number&8191),"data_bank_window":[26,27,28],"start_cpu":addr,"end_cpu_exclusive":a,
             "font_bank":20,"glyph_file_offsets":sorted(set(physical)),"native_format_cpu":0x6349}
        key=f"sequencia-{number:02x}";uses=sequence.get(number,[])
        layer={"tile_rows":rows,"slots":slots,"calls_in_seven_intro_sequences":uses,"mask":"contorno de tinta, cor de exibição controlada pela sequência"}
        book.add("legendas",key,f"Letreiro 0x{number:02X} · pixels nas posições nativas",Image.fromarray(np.dstack((mask,mask,mask,mask))),
                 src,role="scene.caption",detail={"slots":slots,"uses":uses})
        book.add("glifos",key,f"Letreiro 0x{number:02X} · composição",layer,src,role="text.encoded")
        text_rows=[line for line in rows if not (number>=0x40 and set(line["glyphs"])<={0x38,0x39,0x3a,0x3b})]
        if text_rows and all(c in chars for line in text_rows for c in line["glyphs"]):
            text="\n".join("".join(chars[c] for c in line["glyphs"]) for line in text_rows)
            book.add("textos",key,f"Letreiro 0x{number:02X} · texto",text,src,role="text.narrative",detail={"slots":slots,"uses":uses,"illustration_rows":[l["row"] for l in rows if l not in text_rows]})
    book.finish()

if __name__=="__main__":run()

