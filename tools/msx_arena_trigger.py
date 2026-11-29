"""Registra o início dos dois confrontos em openMSX e testa o ramo Z80 com a mesma condição."""
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from msx_wave_tables import cpu_image
from terrain_trace import rows

def run(r,s):
    raw=(ROOT/r["rom"]).read_bytes();d=base(r)/"Validation"/r["id"]/f"arena-entry-{s:02}";d.mkdir(parents=True,exist_ok=True)
    guard=(ROOT/"tools/msx_collision_watch.tcl").read_text("utf8").split("# Comando")[0]
    base_script=ROOT/"vendor/msx-salamander/tools/omsx_vram.tcl"
    code=base_script.read_text("utf8").replace('after time $t "vuelca $t"','after time $t {flush $::eout}')
    code+="\n"+guard+'''
set ::eout [open [file join $::env(VRAM_SALIDA) activation.tsv] w]
fconfigure $::eout -buffering line
puts $::eout "frame\tpc\tstage\tscroll\tleg\tgate\tselector\tregister_L\tbank"
set ::eframe 0
proc etick {} {incr ::eframe;after frame etick}
after frame etick
proc entry {} {
 set values [list $::eframe [reg PC] [peek 0xe301] [expr {[peek 0xe302]+256*[peek 0xe303]}] [peek 0xe309] [peek 0xe629] [peek 0xe640] [reg L] [peek 0xf0f2]]
 puts $::eout [join $values "\t"]
}
foreach pc {0x8593 0x859b} {
 debug breakpoint create -address $pc -condition {[peek 0xf0f2]==2 && [peek 0xe301]==$::env(VRAM_FASE)} -command entry
}
'''
    cfg={"VRAM_SALIDA":str(d),"VRAM_TIEMPOS":"360","VRAM_TECLAS":"5:0:2 8:0:2 12:0:2 16:0:2","VRAM_FASE":str(s),"VRAM_BP":f"0x8703:0xE21B:{s}","VRAM_DISPARA":"4"}
    sig=sha((code+r["sha256"]+str(s)).encode());flag=d/"proof.json"
    if flag.is_file() and read(flag)["signature"]==sig:return
    script=d/"run.tcl";write(script,code)
    core=ROOT/"vendor/openmsx";launch([core/"openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",script],
           env=dict(os.environ,OPENMSX_SYSTEM_DATA=str(core/"share"),OPENMSX_USER_DATA=str(d/"userdata"),SDL_AUDIODRIVER="dummy",**cfg),timeout=350,log=ROOT/"logs"/f"msx-arena-entry-{s}.log")
    calls=rows(d/"activation.tsv");pairs=[]
    for i,v in enumerate(calls[:-1]):
        selector=7 if s==6 else s
        if int(v["pc"])!=0x8593 or int(v["register_L"])!=selector:continue
        nxt=calls[i+1]
        assert int(nxt["pc"])==0x859b and int(nxt["selector"])==selector and int(v["gate"])!=0 and int(v["frame"])==int(nxt["frame"])
        pairs.append({"frame":int(v["frame"]),"scroll":int(v["scroll"]),"leg":int(v["leg"]),"gate":int(v["gate"]),"line":i+2,"after":i+3})
    z=cpu_image(raw);z.carga(raw[16384:32768],0x8000);cpu={1:0x858c,2:0x85ac,6:0x86a0}[s];selector=7 if s==6 else s
    cases=[]
    for gate in (0,1):
        z.mem[0xe629]=gate;z.mem[0xe309]=0;z.mem[0xe640:0xe645]=bytes(5);z.corre(cpu,50)
        assert (z.mem[0xe640],z.mem[0xe309])==(selector*gate,gate)
        cases.append([gate,z.mem[0xe640],z.mem[0xe309]])
    dump(flag,{"signature":sig,"id":f"{r['id']}:arena-entry:{s}","stage":s,"boss":f"{r['id']}:boss:{selector:02}","rom_sha256":r["sha256"],"source":r["rom"],"cpu":cpu,"bank":2,"rom_offset":16384+cpu-32768,
               "actual_openMSX":pairs,"trace":rel(d/"activation.tsv"),"native_gate_boss_leg":cases,"scope":"Controle de fase e proteção contra dano em RAM. O jogo escolheu o chefe na progressão do cenário."})
    print(s,len(pairs),flush=True)
if __name__=="__main__":
    r=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="salamander")
    for s in (1,2):run(r,s)
