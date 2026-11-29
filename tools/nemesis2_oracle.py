"""Ensaios independentes no Z80 de openMSX de todas as direções e limiares de música."""
import csv
import os
import struct
from common import ROOT,base,corpus,dump,launch,read,rel,sha

def verify(r):
    folder=base(r)/"Validation"/r["id"]/"limites";folder.mkdir(parents=True,exist_ok=True)
    src=ROOT/"tools/nemesis2_oracle.tcl";key=sha(src.read_bytes()+r["sha256"].encode());flag=folder/"oraculo.json"
    if not flag.exists() or read(flag)["signature"]!=key:
        tool=ROOT/"vendor/openmsx";user=folder/"userdata";user.mkdir(exist_ok=True)
        env=dict(os.environ,OPENMSX_USER_DATA=str(user),OPENMSX_SYSTEM_DATA=str(tool/"share"),SDL_AUDIODRIVER="dummy",N2_CHECK=str(folder))
        launch([tool/"openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",src],timeout=100,
               env=env,log=ROOT/"logs/nemesis2-oraculo.log")
    with (folder/"limites.tsv").open() as f:tests=list(csv.DictReader(f,delimiter="\t"))
    raw=(ROOT/r["rom"]).read_bytes()
    bounds=[];expected_music={}
    for stage in range(12):
        at=struct.unpack_from("<H",raw,0x3ce6+2*stage)[0]-0x4000
        curve=[];cases={0}
        while True:
            bound,sound=struct.unpack_from("<HB",raw,at);at+=3
            curve.append((bound,sound));cases.update(v for v in [bound-1,bound,bound+1] if 0<=v<=65535)
            if bound==65535:break
        for n in cases:
            b,cmd=next(t for t in curve if t[0]>=n);expected_music[stage,n]=241 if b==n else cmd
    computed={"flow":{},"return":{},"music":{}}
    for case in tests:
        stage,n,aux,out,other=(int(case[k]) for k in ("stage","input","auxiliary","result","other"));kind=case["kind"]
        if kind=="flow":
            direction=1 if n%2==0 else -1;next_stage=stage+direction;new_d=n
            if next_stage>7:next_stage,new_d=6,(n+1)&255
            if next_stage<0:next_stage,new_d=1,(n+1)&255
            assert (out,other)==(next_stage,new_d);index=(stage,n)
        elif kind=="return":assert 8<=stage<12 and out==n and other==aux;index=(stage,n,aux)
        else:assert kind=="music" and expected_music[stage,n]==out;index=(stage,n)
        assert index not in computed[kind];computed[kind][index]=out
    assert [len(computed[k]) for k in ("flow","return","music")]==[2048,64,len(expected_music)],{k:len(z) for k,z in computed.items()}
    result={"signature":key,"advance_cases":2048,"return_cases":64,"music_cases":len(expected_music),"trace":rel(folder/"limites.tsv"),
            "method":"O Z80 de openMSX executou o código físico da ROM e o serviço de comparação de inteiros de sua BIOS. O pequeno chamador, a pilha e os estímulos residem na RAM do ensaio."}
    dump(flag,result);return result
if __name__=="__main__":print(verify(next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2")))
