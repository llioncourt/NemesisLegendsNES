"""Transcrição por canal a partir das escritas efetivamente observadas na APU do Mesen."""
import argparse
import gzip
import struct
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,read,rel,sha,write
from music import notes_to_midi,tonal
from msx import write_grid
from cartridge_audio_layout import layout

NAMES=("pulse1","pulse2","triangle","noise","DMC","common")

def run(r):
    img,drv=layout(r);b=base(r);rid=r["id"];src=b/"Audio/Original"/rid/"comandos";area=b/"Audio/Instruments"/rid;records=[]
    for p in sorted(src.glob("cmd-*.json")):
        q=read(p);stem=p.stem;cmd=q["command"];verify=b/"Validation"/rid/"sound-driver"/(stem+".json")
        proof=read(verify)
        if not proof["exact"]:
            board=b/"Validation"/rid/f"sound-board-{cmd:02x}"/"ensaio.json"
            if board.is_file() and read(board)["exact"]:verify=board;proof=read(verify)
        data=gzip.decompress((ROOT/proof["hardware_trace"]).read_bytes());n=q["ticks"]
        frames=[[] for _ in range(n)];frames[0]=[(0x4015,15),(0x4017,64)]
        state=bytearray(24);state[21]=15;banks=defaultdict(list);instruments=defaultdict(Counter);order={};samples={}
        for f,addr,v in struct.iter_unpack("<iHB",data):
            assert -1<=f<n;tick=max(0,f);a=addr-0x4000
            frames[tick].append((addr,v));state[a]=v
            chan=min(a//4,5);banks[NAMES[chan]].append([f,a,v])
            if a in (0,4):
                value=(v>>6,(v>>5)&1,(v>>4)&1,v&15,state[a+1]);instruments[NAMES[chan]][value]+=1
            elif a==8:instruments["triangle"][(v>>7,v&127)]+=1
            elif a==14:instruments["noise"][((v>>7)&1,v&15,state[12]>>5&1,state[12]>>4&1,state[12]&15)]+=1
            elif a==16:instruments["DMC"][(v>>7,v>>6&1,v&15)]+=1
            if a==21 and v&16:
                start=0xc000+64*state[18];length=1+16*state[19];offset=start-0x8000
                segment=bytes(img[(offset+i)%32768] for i in range(length));code=sha(segment)
                if code not in samples:
                    binfile=area/"DMC"/(code+".bin");write(binfile,segment);samples[code]=rel(binfile)
                order.setdefault(code,[]).append([f,start,length,state[16],state[17]])
        notes,_=tonal(frames,q["fps"],"NES")
        mid=b/"Audio/MIDI"/rid/"APU"/(stem+".mid");write(mid,notes_to_midi(notes,q["fps"]))
        stream=area/"canais"/(stem+".json.gz");write_grid(stream,{"record_fields":["tick","APU_register_minus_4000","value"],"channels":banks})
        file=area/(stem+".json");meta={"id":q["id"],"rom_id":rid,"native_command":cmd,"source":rel(p),"driver":drv,"emulator_check":rel(verify),
            "ticks":n,"hardware_trace":proof["hardware_trace"],"per_channel":rel(stream),"audio":q["audio"],"midi":rel(mid),"notes_by_channel":notes,
            "instrument_fields":{"pulse1":["duty","length_halt","constant_volume","level_or_envelope_period","last_sweep_register"],"pulse2":["duty","length_halt","constant_volume","level_or_envelope_period","last_sweep_register"],
            "triangle":["length_control","linear_counter_reload"],"noise":["short_mode","noise_period_index","length_halt","constant_volume","level_or_period"],"DMC":["IRQ_enabled","loop","rate_index"]},
            "parameter_counts":{name:[[*v,count] for v,count in sorted(options.items())] for name,options in instruments.items()},
            "DMC_requests":[{"bytes":samples[code],"sha256":code,"register_history":reg,"fields":["tick","sample_CPU_address","length","control","last_direct_DAC_value"]} for code,reg in sorted(order.items())],
            "scope":"APU do NES em Mesen. O MIDI registra as alturas dos dois pulsos e do triângulo. Ruído, DMC e parâmetros do sintetizador têm seus próprios eventos."}
        dump(file,meta);records.append({"id":q["id"],"source":rel(file),"original_command":rel(p),"DMC_samples":len(samples),"channel_register_writes":sum(map(len,banks.values()))})
    dump(area/"indice-APU.json",records);print(rid,len(records),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);a=p.parse_args()
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:list(ex.map(run,[r for r in corpus() if r["platform"]=="NES"]))
