"""Confronta o fluxo Z80 salvo com o log de hardware do openMSX sem usar o decodificador do replay."""
import gzip
import struct
from common import ROOT,base,corpus,dump,read,rel

def main():
    checked=[]
    for r in corpus():
        if r["platform"]!="MSX":continue
        d=base(r)/"Validation"/r["id"]/"audio-openmsx";f=d/"replay-pedidos.json";v=read(f)
        buf=gzip.decompress((ROOT/v["expected_driver_writes"]).read_bytes())
        drive=[];i=0
        while i<len(buf):
            n=struct.unpack_from("<H",buf,i)[0];i+=2
            drive.append(list(struct.iter_unpack("<HB",buf[i:i+3*n])));i+=3*n
        obs=[];before={k:0 for k in range(14)};seq=[];started=False
        for ln in (d/"psg.txt").read_text("utf8").splitlines():
            t=ln.split()
            if not t:continue
            if t[0]=="S":
                started=True;seq.append([len(obs),int(t[1])])
            elif t[0]=="F" and started:obs.append([])
            elif t[0] in ("W","C"):
                a=int(t[1])+(0x100 if t[0]=="C" else 0)
                if 14<=a<256 or a>0x18f:continue
                if obs:obs[-1].append((a,int(t[2])))
                else:before[a]=int(t[2])
        assert seq==v["replayed_command_sequence"] and len(obs)==len(drive)==v["frames"]
        a=dict(before);b=dict(before);equal=ordered=0;exceptions=[]
        for t,(x,y) in enumerate(zip(obs,drive),1):
            a.update(x);b.update(y)
            if a==b:equal+=1
            if x==y:ordered+=1
            else:exceptions.append(dict(tick=t,state_equal=a==b,openMSX_writes=len(x),isolated_writes=len(y)))
        assert equal==v["register_state_equal"] and ordered==v["exact_ordered_writes"]
        old=read(d/"result.json")["comparison"]
        checked.append(dict(rom_id=r["id"],rom_sha256=r["sha256"],frames=len(obs),equal_final_registers=equal,ordered_writes_identical=ordered,requests=len(seq),
                            order_exceptions=exceptions,previous_fused_test=old,record=rel(f),hardware_log=rel(d/"psg.txt"),driver_stream=v["expected_driver_writes"]))
    dump(ROOT/"Comparacao/replay-musical-msx.json",{"roms":checked,"ticks":sum(x["frames"] for x in checked),"end_states_equal":sum(x["equal_final_registers"] for x in checked),
            "fully_ordered_ticks":sum(x["ordered_writes_identical"] for x in checked),"note":"O teste usa um comando selecionado por ROM e reapresenta todas as solicitações no instante registrado. O estado inicial dos chips precede o primeiro quadro. Os dois quadros com diferença na sequência de escritas são localizáveis nos fluxos brutos."})
    print([(v["frames"],v["equal_final_registers"],v["ordered_writes_identical"]) for v in checked])
if __name__=="__main__":main()
