"""Auditoria independente que reabre binários da PPU, traços de slots, ROMs e a matriz SQLite."""
from collections import Counter,defaultdict
import csv
import gzip
import json
import sqlite3
import struct
from common import ROOT,base,corpus,dump,read,rel,sha

def tsv(path):
    with path.open(encoding="ascii") as f:return list(csv.DictReader(f,delimiter="\t"))

def check_pages(byrom):
    groups=Counter();ntcells=0
    for p in read(ROOT/"Comparacao/paginas-de-borda.json")["pages"]:
        r=byrom[p["rom_id"]];b=base(r);d=b/"Stages/Maps"/r["id"]
        stage=json.loads(gzip.decompress((d/f"stage-{p['stage']:02}.json.gz").read_bytes()))
        orig=(ROOT/r["rom"]).read_bytes()
        assert sha(orig)==p["rom_sha256"] and orig[p["order_offset"]]==stage["page_order"][p["page"]]==p["screen_id"]
        raw=(ROOT/p["file"]).read_bytes();assert len(raw)==4112 and raw[:4096]==(ROOT/p["physical_file"]).read_bytes() and list(raw[4096:])==p["palette"]
        sel=stage["profile_selections"][p["page"]]
        assert sel["profile_page"]==p["page"] and sel["file"]==p["file"]
        ev=tsv(ROOT/p["trace_file"])[p["trace_line"]-2];order=next(t for t in tsv(ROOT/p["order_file"]) if int(t["index"])==p["page"])
        assert int(order["original"])==p["original_index"] and int(order["prg"])+r["prg_start"]==p["order_offset"]
        assert int(ev["stage"])+1==p["stage"] and int(ev["frame"])>=int(order["frame"]) and 80<=int(ev["scanline"])<=140
        assert (p["display_condition"]=="assisted_native_reader")==(p["original_index"]!=p["page"])
        assert p["physical_chr_offsets"]==list(map(int,ev["physical"].split(",")))
        for slot,off in enumerate(p["physical_chr_offsets"]):
            if r["chr_size"]:
                begin=r["chr_start"]+off;assert orig[begin:begin+1024]==raw[slot*1024:slot*1024+1024]
        a=p["nametable_agreement"];assert 0<=a["nonzero_both_equal"]<=a["tiles_and_attributes_equal"]<=a["tiles_equal"]<=a["expected_cells"]
        ntcells+=a["tiles_and_attributes_equal"];groups[p["display_condition"]]+=1
    assert groups=={"unaltered_page_index":25,"assisted_native_reader":17}
    return {"pages":sum(groups.values()),"modes":groups,"tile_and_attribute_cells_in_selected_planes":ntcells}

def native_blob(blob):
    i=0;out={}
    while i<len(blob):
        num,pressure,slot,size=struct.unpack_from("<HBBB",blob,i);i+=5
        if slot==255:
            assert size==0 and (num,pressure) not in out;out[num,pressure]=[]
        else:
            assert size==6 and blob[i]==slot
            out[num,pressure].append(list(blob[i:i+6]));i+=6
    assert i==len(blob)
    return out

def main(dbcheck=True):
    roms={r["id"]:r for r in corpus()};edges=check_pages(roms)
    out=ROOT/"Comparacao";ledger=read(out/"ondas-por-registro.json");reports=read(out/"ondas-cobertura.json")
    msx={}
    for r in roms.values():
        if r["platform"]!="MSX":continue
        if r["game"]=="salamander":
            for phase in (1,2,6):
                t=read(base(r)/"Validation"/r["id"]/f"arena-entry-{phase:02}"/"proof.json");msx[t["id"]]=dict(t,kind="arena")
        if r["game"]=="nemesis3":
            t=read(base(r)/"Validation"/r["id"]/"solar-wave-entry.json");msx[t["id"]]=dict(t,kind="arena")
        waves=read(base(r)/"Stages/Spawns"/r["id"]/"wave-index.json");raw=(ROOT/r["rom"]).read_bytes()
        assert sha(raw)==waves["rom_sha256"]
        for w in waves["events"]:
            assert w["id"] not in msx;msx[w["id"]]=w
            if "rom_offset" in w:assert raw[w["rom_offset"]:w["rom_offset"]+len(bytes.fromhex(w["bytes"]))].hex()==w["bytes"]
    wanted={e["id"]:e for e in ledger};assert len(wanted)==len(ledger)==6460
    for w in ledger:
        assert len(w["candidates"])==4 and len({v["id"] for v in w["candidates"]})==4 and all(v["id"] in msx for v in w["candidates"])
    stages=defaultdict(list)
    for w in ledger:stages[w["rom_id"],w["stage"]].append(w)
    free=pressure=matched=0;allrows=set();negative=0
    for (rid,s),waves in stages.items():
        r=roms[rid];rom=(ROOT/r["rom"]).read_bytes();trace=tsv(ROOT/waves[0]["trace"]);members=tsv(ROOT/waves[0]["members_trace"])
        trials=read(ROOT/waves[0]["independent_cpu"]);res=native_blob((ROOT/trials["trace"]).read_bytes())
        assert len(res)==len(waves)*2
        for i,v in enumerate(waves,1):
            offset=v["rom_offset"];assert list(rom[offset:offset+len(v["record"])])==v["record"]
            assert res[i,0]==v["controlled_members"] and len(res[i,0])==v["count"] and len(res[i,1])==v["full_slots_births"]
            free+=len(res[i,0]);pressure+=len(res[i,1]);ok=False
            for run in v["route"]:
                t=trace[run["trigger_line"]-2]
                assert int(t["prg"])+r["prg_start"]==offset and int(t["chunk"])==v["chunk"] and int(t["seq"])==run["seq"]
                ids=[];positions=[]
                for line in run["member_lines"]:
                    z=members[line-2];assert int(z["seq"])==run["seq"] and int(z["stage"])==s-1 and int(z["frame"])>=int(t["frame"])
                    ids.append(int(z["type"]));positions.append([int(z[k]) for k in ("slot","x","y")])
                assert ids==run["types"] and positions==run["slot_xy"];ok|=len(ids)==v["count"] and sorted(ids)==sorted(x[1] for x in res[i,0])
            assert ok==v["complete_in_route"]
            matched+=int(ok);allrows.add(v["id"])
        file=(ROOT/trials["reader"]).read_bytes();assert file[:4]==b"NSFE"
        j=4;nsf={}
        while j<len(file):
            length,tag=struct.unpack_from("<I4s",file,j);j+=8;nsf[tag]=file[j:j+length];j+=length
        assert nsf[b"BANK"]==bytes((0,1,2,3,8,5,6,7)) and sha(rom)==r["sha256"]
        prg=rom[r["prg_start"]:r["prg_start"]+r["prg_size"]];bank=(waves[0]["rom_offset"]-r["prg_start"])//16384
        window=prg if r["game"]=="gradius" else prg[bank*16384:(bank+1)*16384]+prg[-16384:]
        assert nsf[b"DATA"][:32768]==window and sha(window)==trials["window_sha256"]
    for link in read(out/"ondas-relacoes.json"):
        aa=[msx[i] for i in link["msx"]];bb=[wanted[i] for i in link["nes"]]
        if link.get("relation_kind")=="first_upper_formation":
            v=aa[0];w=bb[0];assert len(aa)==len(bb)==1 and v["type"]==2 and w["type"]==5 and w["order"]==0 and w["complete_in_route"]
            assert v["cross"]<96 and w["cross"]<120 and len(v["live"])==6 and all(t["x"]==240 for t in v["live"]) and all(t[2]==240 for t in w["controlled_members"])
            assert link["evidence"]["next_MSX_type"]!=2 and link["evidence"]["next_NES_type"]==5
            continue
        if len(aa)==len(bb)==1:
            t=aa[0];v=bb[0];phase=t["stage"];assert t["kind"]=="arena" and v["stage"]==phase and t["actual_openMSX"]
            if roms[v["rom_id"]]["game"]=="gradius2":
                panel=read(ROOT/"BaseNES/Validation"/v["rom_id"]/"solar-wave/effect.json");assert panel["nes"]==v["id"] and panel["msx"]==t["id"]
                ctl=[q for q in panel["frames"] if q["tick"]>=512 and q["condition"]=="control"];blocked=[q for q in panel["frames"] if q["tick"]>=512 and q["condition"]=="blocked"]
                assert len(ctl)==len(blocked)==4 and all(q["actual_slots"] and q["ink"]>1000 for q in ctl) and all(not q["actual_slots"] and q["ink"]<50 for q in blocked)
                continue
            dd=ROOT/"BaseNES/Validation"/v["rom_id"]/f"arena-wave-{phase:02}"
            role=read(dd/"role.json");assert role["nes"]==v["id"] and role["msx"]==t["id"] and role["qualified"] and role["classification"]==link["classification"]
            c=[s for s in role["frames"] if s["tick"]>=512 and s["condition"]=="control"];b=[s for s in role["frames"] if s["tick"]>=512 and s["condition"]=="blocked"]
            if phase==1:assert sum(k["body_ink"]>=350 for k in c)>=2 and all(k["body_ink"]<350 for k in b)
            else:assert sum(len(k["verified_arm_parts"])>=3 for k in c)>=2 and not any(k["verified_arm_parts"] for k in b) and sum(bool(k["body_box"]) for k in b)>=2
            continue
        assert len(aa)==len(bb)==2 and len({v["stage"] for v in aa})==len({v["stage"] for v in bb})==1
        assert [v["type"] for v in aa]==[2,2] and [v["type"] for v in bb]==[5,5]
        assert aa[1]["scroll_px"]-aa[0]["scroll_px"]==bb[1]["scroll_px"]-bb[0]["scroll_px"]==64
        assert all(len(v["live"])==6 for v in aa) and all(v["complete_in_route"] for v in bb) and all(len({p["x"] for p in v["live"]})==1 for v in aa)
        negatives=[v for v in stages[bb[0]["rom_id"],bb[0]["stage"]] if v["type"]!=5 and v["scroll_px"]<600]
        assert negatives and all(v["id"] not in link["nes"] for v in negatives);negative+=len(negatives)
    assert reports["complete_in_route"]==matched and reports["native_allocations"]==free and reports["births_under_pressure"]==pressure
    rev=read(out/"ondas-msx-para-nes.json")
    assert {v["id"] for v in rev}=={k for k,v in msx.items() if v["kind"]!="object_table"}
    pairs=defaultdict(set)
    for v in ledger:
        for i in v["counterparts"]:pairs[i].add(v["id"])
    for v in rev:
        assert set(v["counterparts"])==pairs[v["id"]] and v["nes_records_compared"]==len(ledger)
        assert all(j in wanted for k in v["candidates"] for j in k["ids"])
    from audit_wave_regional import run as regional_check
    regional=regional_check(ledger)
    for guard in read(out/"guarda-da-fortaleza.json"):
        row=wanted[guard["nes"]];assert row["type"]==0x66 and row["stage"]==6 and row["classification"]=="UNCERTAIN"
        assert row["counterfactual"]==guard["differential_test"] and guard["same_pretrigger_state"]
        assert msx[guard["msx"]]["native_gate_boss_leg"]==[[0,0,0],[1,7,1]]
        for cond,key in (("controle","control"),("bloqueio","blocked")):
            with (ROOT/guard[key]).open("rb") as wire:
                stats=[q for q in guard["frames"] if q["condition"]==cond and q["tick"]]
                assert len(stats)==6
                for q in stats:
                    wire.seek(q["wire_offset"]);frame,state,minor,stage,pattern,n=struct.unpack("<IBBBHI",wire.read(13))
                    assert frame==q["frame"] and stage==5
                    wire.seek(2048+16384,1);oam=wire.read(256);png=wire.read(n)
                    assert q["png_sha256"]==sha(png)
                    parts=[(slot,x,y+1) for slot,(y,tile,attr,x) in enumerate(struct.iter_unpack("BBBB",oam)) if (tile,attr&3) in ((0xe2,3),(0xe6,2)) and 5<y<190]
                    assert [list(p) for p in parts]==q["oam_parts"] and bool(parts)==(cond=="controle") and q["sphere_tissue_pixels"]>1750
    if dbcheck:
        con=sqlite3.connect(out/"correspondencias.sqlite")
        status=dict(con.execute("select element_id,classification from assessment"));assert all(status[v["id"]]==v["classification"] for v in ledger)
        assert set(msx)<=set(status);con.close()
    summary={"page_proofs":edges,"wave_records":len(allrows),"free_slot_members_in_two_CPUs":free,"occupied_slot_members_in_Mesen":pressure,"complete_groups_in_gameplay":matched,
             "cross_platform_classification":dict(Counter(w["classification"] for w in ledger)),"local_counterexamples_excluded_from_accepted_cohorts":negative,"opposite_source_objects":len(msx),"regional_wave_crosscheck":regional,"fortress_guard_interventions":4,"database_verified":dbcheck}
    dump(out/"auditoria-ondas-e-paginas.json",summary)
    print(summary,flush=True)
if __name__=="__main__":main()
