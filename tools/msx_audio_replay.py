"""Reexecuta a sequência completa de pedidos ao driver, preservando a RAM entre quadros."""
from collections import Counter
import argparse
import gzip
import struct
import sys
from common import ROOT,PY,base,corpus,dump,launch,read,rel,write

def run(r):
    package=ROOT/("vendor/msx-"+r["game"])/"tools"
    sys.path.insert(0,str(package))
    import musica
    import motor_musica as sound
    cfg=musica.CFG;rom=(ROOT/r["rom"]).read_bytes();d=base(r)/"Validation"/r["id"]/"audio-openmsx";src=d/"psg.txt"
    real={k:0 for k in range(14)};test=dict(real);z=None;ticks=0;active=False
    requests=0;sequence=[];errors=[];same=0;exact_writes=0;observed=[];predicted=[]
    written=set(range(14));bychip=Counter();stream=bytearray()
    def admit(reg):return reg<14 or 256<=reg<400
    def end():
        nonlocal same,exact_writes
        if not active:return
        stream.extend(struct.pack("<H",len(predicted)))
        for reg,v in predicted:stream.extend(struct.pack("<HB",reg,v))
        for reg,v in predicted:
            if admit(reg):test[reg]=v;written.add(reg)
        keys=sorted(k for k in written if real.get(k,0)!=test.get(k,0))
        if keys:
            errors.append({"tick":ticks,"latest_request":sequence[-1],"differing_registers":keys,"observed":[real.get(k,0) for k in keys],"replay":[test.get(k,0) for k in keys]})
            for k in keys:bychip["PSG" if k<14 else "SCC"]+=1
        else:same+=1
        exact_writes+=int(observed==predicted)
    for line in src.read_text("utf8").splitlines():
        cols=line.split()
        if not cols:continue
        name=cols[0]
        if name in ("C","W"):
            reg=int(cols[1])+(256 if name=="C" else 0);val=int(cols[2])
            if admit(reg):
                real[reg]=val
                if active:observed.append((reg,val));written.add(reg)
        elif name=="S":
            cmd=int(cols[1]);requests+=1;sequence.append([ticks,cmd])
            if z is None:
                z=sound.arranca(cfg,rom,cmd);test=dict(real)
            else:
                if "pistas" in cfg:sound.pide_pistas(z,cmd)
                else:
                    z.a=cmd
                    for k,v in dict(cfg.get("regs_pide",{}),**cfg.get("regs_pide_de",{}).get(cmd,{})).items():setattr(z,k,v)
                    z.corre(cfg["pide"])
        elif name=="F" and z is not None:
            end();ticks+=1;active=True;observed=[]
            predicted=[(a,b) for a,b in sound.cuadro(z) if admit(a)]
    end()
    expected=d/"replay-driver.bin.gz";write(expected,gzip.compress(bytes(stream),mtime=0))
    result=dict(expected_driver_writes=rel(expected),expected_binary_format="u16 count per frame then count × (u16 chip/register, u8 value), little endian",rom_id=r["id"],rom_sha256=r["sha256"],source=rel(src),requests=requests,frames=ticks,register_state_equal=same,
                exact_ordered_writes=exact_writes,replayed_command_sequence=sequence,differing_frames=len(errors),register_differences_by_chip=bychip,
                differences=errors,criterion="Comparação dos registros PSG e SCC escritos pelo driver em cada quadro. Cada ocorrência do pedido é reapresentada ao Z80 sem reiniciar o driver entre pedidos. A ordem de escrita é medida à parte.")
    dump(d/"replay-pedidos.json",result);print(r["game"],ticks,same,len(errors),errors[0]["tick"] if errors else None,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--one");a=p.parse_args()
    rr=[r for r in corpus() if r["platform"]=="MSX"]
    if a.one:run(next(r for r in rr if r["game"]==a.one))
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as ex:
            for data in ex.map(lambda r:launch([PY,"-X","utf8",__file__,"--one",r["game"]],timeout=300),rr):print(data.decode().strip())
