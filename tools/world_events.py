"""Ondas de spawn, limiares de progressão e estados efetivamente despachados pelo NES."""
import argparse
import os
import struct
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import ROOT,base,dump,launch,read,rel,sha,write
from msx import write_grid
from mesen_isolated import executable
from cartridge_terrain import Layout,word
from terrain_trace import rows,stages

def stage_triggers(layout):
    raw=layout.prg
    addr=0x78 if layout.g2 else 0x45 if layout.jp else 0x44
    ixreg=0x79 if layout.g2 else 0x100 if layout.jp else 0x60
    result=[]
    for i in range(9,len(raw)-16):
        if raw[i:i+3]!=bytes((0xc5,addr,0x90)) or raw[i-5:i-2]!=bytes.fromhex("0aa8b9") or raw[i+4]!=0xd0:continue
        table=word(raw,i-2);bank=i//8192;cpu=(0xc000 if bank>=14 else 0x8000)+i%16384
        offset=(i-cpu)+table;events=[];pos=offset
        while raw[pos]!=255:
            events.append({"page":raw[pos],"pixel":raw[pos+1],"offset":layout.r["prg_start"]+pos});pos+=2
            assert pos<=offset+128
        result.append({"cpu":cpu,"bank":bank,"table":table,"ordinal_register":ixreg,"thresholds":events,"sentinel_rom":pos+layout.r["prg_start"]})
    assert len(result)==layout.count
    return result

def settings(m):
    if m.g2:return dict(SELECTOR=0x63,GUARD=0x4f8,SPAWNPAGE=0x78,CURSOR=0x7c,SPAWN=0xf93d,DISPATCH=0xa5bc,ACTIVE=0x5d0,TYPE=0x684,XPOS=0x4c0,YPOS=0x49a,VISUAL=0x474,SLOTS=18)
    if m.jp:return dict(SELECTOR=0x30,GUARD=0x74,SPAWNPAGE=0x45,CURSOR=0x4e,SPAWN=0xdbe1,DISPATCH=0xd266,ACTIVE=0x42a,TYPE=0x4a1,XPOS=0x35e,YPOS=0x339,VISUAL=0x314,SLOTS=17)
    return dict(SELECTOR=0x30,GUARD=0x84,SPAWNPAGE=0x44,CURSOR=0x4d,SPAWN=0xdeb1,DISPATCH=0xd592,ACTIVE=0x384,TYPE=0x3fb,XPOS=0x352,YPOS=0x331,VISUAL=0x310,SLOTS=17)

def capture(m,triggers,limit):
    r,s=m.r,m.s;d=base(r)/"Validation"/r["id"]/f"world-{s+1:02d}";d.mkdir(parents=True,exist_ok=True)
    defs=settings(m);setup="\n".join(f"local {key}={v}" for key,v in dict(defs,SLOT=s,LIMIT=limit).items())
    setup+="\nlocal G2="+("true" if m.g2 else "false")+"\nlocal CONDITIONS={"+",".join("{%d,%d,%d,%d}"%(e["cpu"],e["bank"],e["table"],e["ordinal_register"]) for e in triggers)+"}\n"
    lua=ROOT/"tools/world_events.lua";fingerprint=sha(lua.read_bytes()+setup.encode()+r["sha256"].encode());flag=d/"capture.json"
    if flag.exists() and read(flag)["signature"]==fingerprint:return d
    script=d/"session.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+setup+lua.read_text(encoding="utf8"))
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=350",script,ROOT/r["rom"]],
            env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=378,log=ROOT/"logs"/f"events-{r['id']}-{s+1:02d}.log")
    assert (d/"runtime.cdl").stat().st_size==len(m.prg) and (d/"actors.bin").stat().st_size%11==0 and (d/"actors.bin").stat().st_size>0
    dump(flag,{"signature":fingerprint,"frames":limit,"rom_id":r["id"],"stage":s+1,"addresses":defs,"events":rel(d/"events.tsv"),"actors":rel(d/"actors.bin"),
               "format":"<H BBBBBB H B: frame, slot, type, state, x, y, visual byte, state handler CPU, handler physical 8K bank",
               "sampling":"todas as mudanças de estado/rotina/tipo e um registro por despacho em cada quarto quadro; controle com movimento transversal, seleção de fase e proteção do jogador em RAM"})
    return d

FORMAT=np.dtype([("frame","<u2"),("slot","u1"),("typ","u1"),("state","u1"),("x","u1"),("y","u1"),("visual","u1"),("target","<u2"),("bank","u1")])
def population(m,d):
    data=np.fromfile(d/"actors.bin",dtype=FORMAT)
    bytype=defaultdict(lambda:{"states":Counter(),"routines":Counter(),"images":Counter(),"transitions":Counter(),"velocities":Counter(),"tracks":[]})
    previous={}
    for frm,slot,typ,state,x,y,visual,addr,bank in data.tolist():
        if frm<700 or bank==255:continue
        actor=bytype[typ];actor["states"][state]+=1;actor["routines"][state,bank,addr]+=1;actor["images"][visual]+=1
        prev=previous.get(slot)
        if prev and prev[0]==typ and 0<=frm-prev[2]<=4:
            if state!=prev[1]:actor["transitions"][prev[1],state]+=1
            dt=frm-prev[2];dx=(x-prev[3]+128)%256-128;dy=(y-prev[4]+128)%256-128
            if dt and abs(dx)<=16*dt and abs(dy)<=16*dt:actor["velocities"][dt,dx,dy]+=1
        if len(actor["tracks"])<64:actor["tracks"].append([frm,slot,state,x,y,visual])
        previous[slot]=(typ,state,frm,x,y)
    return [{"type":k,"states":dict(v["states"]),"handlers":[[i,bank,addr,n] for (i,bank,addr),n in sorted(v["routines"].items())],
             "transitions_observed":[[a,b,n] for (a,b),n in sorted(v["transitions"].items())],
             "visual_indices_observed":dict(v["images"]),"most_frequent_dt_dx_dy":[[*move,n] for move,n in v["velocities"].most_common(32)],
             "first_observations_frame_slot_state_xy_visual":v["tracks"]} for k,v in sorted(bytype.items())]

def area(m,d,all_conditions):
    r,s=m.r,m.s;rid=r["id"];b=base(r);obs=rows(d/"events.tsv")
    waves_obs=defaultdict(list);threshold_obs=defaultdict(list)
    for v in obs:
        if int(v["stage"])!=s:continue
        if v["kind"]=="wave":waves_obs[int(v["prg"]),int(v["page"])].append(int(v["frame"]))
        if v["kind"]=="threshold":threshold_obs[int(v["reader_prg"])//8192,int(v["reader"])].append((int(v["index"]),int(v["frame"])))
    active=[c for c in all_conditions if (c["bank"],c["cpu"]) in threshold_obs]
    if len(active)!=1:raise ValueError(("cronologia",rid,s,[(c['bank'],c['cpu']) for c in active]))
    trigger=active[0];witness=threshold_obs[trigger["bank"],trigger["cpu"]]
    for ix,e in enumerate(trigger["thresholds"]):
        e.update(ordinal=ix,id=f"{rid}:scroll-condition:{s+1}:{ix}",first_observed_evaluation=min((f for y,f in witness if y==ix),default=None),
                 first_observed_next_ordinal=min((f for y,f in witness if y==ix+1),default=None))
    spawn_stage=m.fixed_word((0xf338 if m.g2 else 0xc065 if m.jp else 0xc2ad)+2*s)
    if m.g2:bank=m.fixed[0xfd62-0xc000]&15
    else:bank=8 if m.jp or s else 10
    data=m.prg[bank*8192:(bank+2)*8192];start=1 if m.g2 else 0
    n=(word(data,spawn_stage-0x8000+2*start)-spawn_stage)//2
    if m.g2:assert n==trigger["thresholds"][-1]["page"]+1
    events=[];found=set();page_sources=[]
    for page in range(start,n):
        Table=spawn_stage+2*page;ptr=word(data,Table-0x8000);i=ptr-0x8000
        assert 0<=i<len(data)
        seq=[]
        for idx in range(256):
            begin=i;sub=data[i]
            if sub==255:break
            kind=data[i+1];i+=2;count=1+(kind>>6);typ=kind&63
            if (m.g2 and s>=4) or (not m.g2 and s>=3 and typ!=0):typ+=64
            members=[]
            for member in range(count):
                cross,flags=data[i:i+2];i+=2
                members.append({"raw_cross":cross,"cross_position":cross*2+1 if m.g2 else cross,"flags":flags,"indirect_type":bool(flags&128)})
            absolute=bank*8192+begin;mark=waves_obs.get((absolute,page),[])
            if mark:found.add((absolute,page))
            event=dict(id=f"{rid}:stage-wave:{s+1}:{page:02x}:{begin-(ptr-0x8000):02x}",stage=s+1,chunk=page,scroll_px=page*(240 if m.vertical else 256)+sub,
                       source_axis="Y-" if m.vertical else "X+",trigger_page=page,trigger_subpixel=sub,rom_offset=r["prg_start"]+absolute,reader_cpu=settings(m)["SPAWN"],
                       record=list(data[begin:i]),type=typ,count=count,members=members,command=kind,first_observed_trigger_frame=min(mark,default=None))
            if not m.vertical:event["y"]=members[0]["cross_position"]
            events.append(event);seq.append(event["id"])
        else:raise ValueError("Onda sem FF")
        page_sources.append({"page":page,"pointer_rom_offset":r["prg_start"]+bank*8192+Table-0x8000,"list_cpu":ptr,"terminator_rom_offset":r["prg_start"]+bank*8192+i,"event_ids":seq})
    extra=set(waves_obs)-found
    coverage={"rom_id":rid,"stage":s+1,"direction":"Y-" if m.vertical else "X+","progression":trigger,"page_event_lists":page_sources,
              "trace":rel(d/"events.tsv"),"events":events,"observed_group_count":len(found),"outside_static_table":[[k,p,waves_obs[k,p][0]] for k,p in sorted(extra)],
              "stage_transitions_after_entry":[[int(t["frame"]),int(t["stage"])] for t in obs if t["kind"]=="stage" and int(t["frame"])>530]}
    dump(b/"Stages/Events"/rid/f"progression-{s+1:02d}.json",{k:v for k,v in coverage.items() if k!="events"})
    actors=population(m,d)
    write_grid(b/"Entities/Enemies"/rid/f"states-{s+1:02d}.json.gz",{"stage":s+1,"actors":actors,"source":rel(d/"actors.bin")})
    return events,actors

def run(t,limit):
    r,s=t;m=Layout(r,s);conditions=stage_triggers(m);d=capture(m,conditions,limit);events,actors=area(m,d,conditions)
    print(r["id"],s+1,len(events),len(actors),flush=True)
    return events,actors

def main():
    p=argparse.ArgumentParser();p.add_argument("--select",default="");p.add_argument("--jobs",type=int,default=4);p.add_argument("--frames",type=int,default=26000);a=p.parse_args()
    tasks=[(r,s) for r,s in stages() if a.select in r["id"]];out=defaultdict(list);forms=defaultdict(list)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for (r,s),(events,actors) in zip(tasks,pool.map(lambda t:run(t,a.frames),tasks)):
            out[r["id"]].extend(events);forms[r["id"]].append((s,actors))
    for rid,events in out.items():
        b=ROOT/"BaseNES";dump(b/"Stages/Spawns"/rid/"waves.json",{"rom_id":rid,"events":events})
        types=set(e["type"] for e in events)
        types.update(v["type"] for s,a in forms[rid] for v in a)
        records=[]
        for k in sorted(types):
            per=[(s,v) for s,a in forms[rid] for v in a if v["type"]==k]
            records.append({"id":f"{rid}:dispatch-type:{k:02x}","type":k,"name":f"Tipo executável {k:02X}","spawns":[e["id"] for e in events if e["type"]==k],
                            "by_stage":[{"stage":s+1,"data":rel(b/"Entities/Enemies"/rid/f"states-{s+1:02d}.json.gz"),
                            "state_handlers":v["handlers"],"transitions":v["transitions_observed"]} for s,v in per]})
        dump(b/"Entities/Enemies"/rid/"dispatch-types.json",records)

if __name__=="__main__":main()
