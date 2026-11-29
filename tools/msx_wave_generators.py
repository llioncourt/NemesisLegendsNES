"""Lê janelas de geração e suas condições de dificuldade executando o leitor original Z80."""
import struct
from common import ROOT,base,corpus,dump,read,rel
from msx_wave_tables import cpu_image,hardware

def main():
    for r in corpus():
        g=r["game"]
        if r["platform"]!="MSX" or g=="gradius":continue
        out=base(r)/"Stages/Spawns"/r["id"];raw=(ROOT/r["rom"]).read_bytes();z=cpu_image(raw);records=[]
        srange=range(9) if g=="gradius2" else range(1,8) if g=="salamander" else range(1,12)
        for s in srange:
            if g=="nemesis3" and s==4:continue
            path,live=hardware(r,s)
            if g=="gradius2":
                z.carga(raw[14*8192:16*8192],0x8000)
                stage,scroll,start,stop=0xe201,0xe203,0x6dc5,0x6de1
                end=struct.unpack_from("<H",raw,8192+0x986+6*s+4)[0]+1;tables=[(0x99c7,0x6e07,"nibbles")]
            elif g=="salamander":
                z.carga(raw[14*8192:16*8192],0x8000)
                stage,scroll,start,stop=0xe301,0xe302,0x6eda,0x6ef6
                end=struct.unpack_from("<H",raw,2*8192+0x8f2+6*s+2)[0];tables=[(0x8550,0x6f1d,"nibbles")]
            else:
                z.carga(raw[19*8192:20*8192],0xa000)
                stage,scroll,start,stop=0xe361,0xe363,0x6fce,0x6fe8
                end=min(1024,max((v["scroll"]+1 for _,v in live if v["event"]=="birth"),default=0))
                tables=[(0xa27c,0x6fb2,"nibbles")]+([(0xa347,None,"formation")] if 3<=s<=9 else [])
            z.mem[stage]=s
            for tab,dispatch,form in tables:
                base_addr=0xa000 if g=="nemesis3" else 0x8000;bank=19 if g=="nemesis3" else 14
                slot=s-1 if g=="nemesis3" else s;ptr=z._leer16(tab+2*slot)
                for seg in range((end+31)//32):
                    z.de=tab;z.mem[scroll:scroll+2]=struct.pack("<H",seg*32)
                    z.corre_hasta(start,stop,350)
                    addr=ptr+seg;off=bank*8192+addr-base_addr;value=raw[off]
                    assert z.de==addr and z.a==value,(g,s,seg,hex(addr),hex(z.de))
                    for choice,minrank in ([(value,None)] if form=="formation" else [(value>>4,None),(value&15,10)]):
                        if choice==0:continue
                        dest=z._leer16(dispatch+2*(choice-1)) if dispatch else None
                        if dispatch:assert 0x6000<=dest<0x8000,(g,s,choice,hex(dest))
                        records.append(dict(id=f"{r['id']}:generator:{s}:{tab:04x}:{seg}:{minrank or 0}",stage=s,scroll_begin=seg*32,scroll_end_exclusive=min(end,(seg+1)*32),
                            scroll_unit="unidade de câmera do motor",segment=seg,table=tab,bank=bank,rom_offset=off,rom_byte=value,reader_cpu=start,native_pointer=z.de,
                            selector=choice,min_rank=minrank,handler_cpu=dest,fixed_squad_size=6 if form=="formation" else None,
                            extent="até a maior distância com ator registrado neste percurso" if g=="nemesis3" else "até o limite armazenado pelo cartucho",
                            scope="regra habilitada nesta janela; o motor arbitra espaço, temporizadores e quantidade efetiva",trace=path))
        dump(out/"generator-windows.json",{"rom_id":r["id"],"rom_sha256":r["sha256"],"windows":records})
        print(g,len(records),flush=True)
if __name__=="__main__":main()
