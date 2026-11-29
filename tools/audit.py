"""Auditor independente. Reabre dados e saídas sem importar os decodificadores."""
import csv
import gzip
import sqlite3
import struct
import zipfile
import wave
import io
import re
from functools import lru_cache
from collections import Counter,defaultdict
from PIL import Image
import zlib
from common import *

def verify_midi(path,channels):
    buf=path.read_bytes()
    assert buf[:4]==b"MThd" and int.from_bytes(buf[10:12],"big")==len(channels)
    pos=14
    def variable(data,i):
        n=0
        for _ in range(4):
            alt=data[i];i+=1;n=(n<<7)|(alt&127)
            if alt<128:return n,i
        raise ValueError("VLQ inválido")
    for i,events in enumerate(channels):
        assert buf[pos:pos+4]==b"MTrk";n=int.from_bytes(buf[pos+4:pos+8],"big");tr=buf[pos+8:pos+8+n];pos+=8+n
        k=0;on=[];off=[]
        while k<n:
            _,k=variable(tr,k);cmd=tr[k];k+=1
            if cmd==255:
                k+=1;size,k=variable(tr,k);k+=size
            else:
                note,vel=tr[k:k+2];k+=2
                if cmd&240==144 and vel:on.append(note)
                elif cmd&240==128:off.append(note)
                else:raise ValueError("evento MIDI inesperado")
        assert on==off==[x[2] for x in events]
    assert pos==len(buf)

def manifest(rset):
    r=rset[0];b=base(r);rows=[];ids=[a["id"] for a in rset]
    for p in sorted(b.rglob("*")):
        if not p.is_file() or p==b/"Manifest/arquivos.json":continue
        name=rel(p);rid=next((i for i in ids if i in name),None)
        if rid is None and p.parent.name=="Archives":
            rid=next((a["id"] for a in rset if Path(a["source"]).name==p.name),None)
        rows.append({"id":"file-"+sha(name.encode())[:24],"rom_id":rid,"path":name,"bytes":p.stat().st_size,"sha256":file_sha(p)})
    dump(b/"Manifest/arquivos.json",rows)
    return {"files":len(rows),"file_bytes":sum(x["bytes"] for x in rows),"manifest":rel(b/"Manifest/arquivos.json")}

def analyze(r):
    rid=r["id"];b=base(r);raw=(ROOT/r["rom"]).read_bytes();msx=r["platform"]=="MSX"
    assert len(raw)==r["size"] and sha(raw)==r["sha256"] and f"{zlib.crc32(raw):08x}"==r["crc32"]
    info={"id":rid,"physical_bytes":len(raw),"physical_sha256":sha(raw)}
    if not msx:
        arc=b/"ROMs/Archives"/Path(r["source"]).name
        with zipfile.ZipFile(arc) as f:assert f.read(r["member"])==raw
        assert file_sha(arc)==r["archive_sha256"]
    rev=b/"ReverseEngineering"/rid
    if msx:
        native=b/"Audio/Rendered"/rid/"partida-openmsx.json";mixed=read(native)
        assert file_sha(ROOT/mixed["audio"])==mixed["sha256"] and mixed["psg_replay_equal"]
        with wave.open(str(ROOT/mixed["audio"])) as wav:assert wav.getnframes()==mixed["samples_per_channel"]
        info["full_system_MSX_PCM_samples"]=mixed["samples_per_channel"]
        pieces=sorted(rev.glob("p??.rebuilt.bin"))
        assert b"".join(p.read_bytes() for p in pieces)==raw
        info.update(reassembled_banks=len(pieces),reassembled_bytes=len(raw))
        ranges=read(rev/"ranges.json");covered=bytearray(len(raw))
        for d in ranges:
            a=d["offset"];n=d["length"];assert 0<=a<a+n<=len(raw)
            assert sha(raw[a:a+n])==d["sha256"]
            covered[a:a+n]=b"\1"*n
        info.update(annotated_intervals=len(ranges),addressed_data_bytes=sum(covered))
        p=b/"Validation"/rid/"audio-openmsx/result.json"
        if p.exists():info["full_system_audio_check"]=read(p)["comparison"]
    else:
        prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]];patterns=raw[r["chr_start"]:]
        assert b"".join(p.read_bytes() for p in sorted(rev.glob("prg-*.bin")))==prg
        flags=bytearray(len(prg));observations=0
        for p in sorted((b/"Validation"/rid).glob("*/prg.cdl")):
            if not (p.parent/"complete.json").exists() or (p.parent.name!="partida" and not p.parent.name.startswith("stage-")):continue
            mask=p.read_bytes();assert len(mask)==len(prg)
            flags=bytearray(a|c for a,c in zip(flags,mask));observations+=1
        for p in sorted((b/"Validation"/rid).glob("world-*/runtime.cdl")):
            assert (p.parent/"capture.json").is_file()
            mask=p.read_bytes();assert len(mask)==len(prg)
            flags=bytearray(a|c for a,c in zip(flags,mask));observations+=1
        union=sum(bool(x&3) for x in flags);official=read(b/"Validation"/rid/"code-coverage.json");assert union==official["union_code_or_data"]
        info.update(PRG_bytes=len(prg),PRG_CDL_union=union,CDL_scenarios=observations)
        if patterns:
            checked=0
            for j in range(len(patterns)//16):
                if j%19:continue
                page=j//256;im=b/"Graphics/Tiles"/rid/f"page-{page:02d}.png"
                with Image.open(im) as picture:
                    for y in (0,3,7):
                        for x in (0,2,7):
                            shift=7-x;expected=85*((patterns[16*j+y]>>shift&1)+2*(patterns[16*j+8+y]>>shift&1))
                            assert picture.getpixel(((j%16)*8+x,((j%256)//16)*8+y))==expected;checked+=1
            info["individual_CHR_pixels_redecoded"]=checked
    maps=b/"Stages/Maps"/rid/"index.json";gridtests=0;totalcells=0;agree=0
    if maps.exists():
        for m in read(maps):
            with Image.open(ROOT/m["image"]) as im:assert list(im.size)==m["dimensions_px"];im.verify()
            g=json.loads(gzip.decompress((ROOT/m["data"]).read_bytes()))
            if g.get("format")=="banked-terrain-v1":
                v=read(b/"Validation"/rid/("terrain-%02d"%m["slot"])/"validation.json")
                assert m["pages"]==len(g["page_order"])==v["main_pages"]
                assert v["native_order_dispatches"]==len(g["order_storage"])
                coll=json.loads(gzip.decompress((ROOT/g["collision"]).read_bytes()))
                for arr,digest in [(g["owned"],"mask_sha256"),(g["tiles"],"tiles_sha256"),(g["attributes"],"attributes_sha256"),(coll["cells"],"collision_sha256")]:
                    assert sha(b"".join(bytes(row) for row in arr))==v[digest]
                assert sum(sum(line) for line in g["owned"])==v["native_tile_cells_checked"]==v["native_collision_cells_checked"]
                assert m["dimensions_px"][0]*m["dimensions_px"][1]==v["rendered_pixels_checked"]
                for pg in g["page_definitions"]:
                    a=pg["rom_offset"];assert sha(raw[a:a+pg["source_bytes"]])==pg["source_sha256"]
                frames=v["continuous_PPU"]
                info.setdefault("banked_terrain",[]).append({"stage":m["slot"],"pages":m["pages"],"physical_order_bytes":len(g["order_storage"]),"observed_order_pages":m["observed_pages"],
                    "native_cells":v["native_tile_cells_checked"],"pixels":v["rendered_pixels_checked"],"PPU_block_placements":frames["distinct_page_placements"]})
            elif not msx:
                for blk in g["block_sources"].values():assert raw[blk["attribute_offset"]] in range(256)
                for p in sorted((b/"Stages/Events"/rid/f"stage-{m['slot']-1:02d}").glob("route.json")):
                    rows=read(p)["observations"]
                    for ob in rows:
                        a=ob.get("ROM_grid_alignment")
                        if not a:continue
                        mem=(ROOT/ob["ppu"]).read_bytes();hits=cells=0
                        for yy in range(30):
                            y=yy+a["world_tile_y"]
                            if not 0<=y<len(g["tiles"]):continue
                            for xx in range(32):
                                x=xx+a["world_tile_x"]
                                if not 0<=x<len(g["tiles"][y]):continue
                                cells+=1;hits+=g["tiles"][y][x]==mem[8192+1024*a["nametable"]+32*yy+xx]
                        assert (cells,hits)==(a["tested_cells"],a["agreeing_cells"]);gridtests+=1;totalcells+=cells;agree+=hits
    info["static_maps"]=len(read(maps)) if maps.exists() else 0
    info["terrain_vs_ppu"]={"aligned_observations":gridtests,"cells_compared":totalcells,"cells_equal":agree}
    scores=[]
    for p in (b/"Validation"/rid).glob("route-*/result.json"):
        for ob in read(p)["observations"]:
            if "map_check" in ob:scores.append(ob["map_check"])
    if scores:info["msx_terrain_vs_vram"]={"snapshots":len(scores),"equal_cells":sum(x["agree"] for x in scores),"different_or_overlay_cells":sum(x["overlay_or_different"] for x in scores),"different_patterns":sum(len(x["different_patterns"]) for x in scores)}
    p=b/"Validation"/rid/"partida"
    blank=[rel(x) for x in p.glob("*.png") if x.stat().st_size==0]
    info["empty_video_files_at_boot"]=blank
    assert int((p/"frames.txt").read_text())==read(p/"complete.json")["frames"]
    audio=list((b/"Audio/Original"/rid).glob("cmd-*.json"))+list((b/"Audio/SFX"/rid).glob("cmd-*.json"))
    events=0
    for file in audio:
        t=read(file);last=-1;buf=gzip.decompress((ROOT/t["events"]).read_bytes())
        assert len(buf)==7*t["register_event_count"]
        for f,a,v in struct.iter_unpack("<IHB",buf):
            assert last<=f<t["frames"] and (a<16 or 256<=a<512);last=f
        with wave.open(str(ROOT/t["wav"])) as w:assert abs(w.getnframes()-t["frames"]*w.getframerate()/t["fps"])<=1
        verify_midi(ROOT/t["midi"],t["notes_by_channel"]);events+=len(buf)//7
    info["MSX_audio_commands_verified"]=len(audio);info["MSX_register_events"]=events
    if not msx:
        audio=b/"Audio/Rendered"/rid/"partida-nestopia.json";t=read(audio);p=audio.with_suffix(".wav")
        assert file_sha(p)==t["sha256_pcm_file"] and t["sha256_rom"]==r["sha256"]
        with wave.open(str(p)) as w:assert w.getnframes()==t["stereo_frames"] and w.getnchannels()==2
        info["independent_PCM_stereo_frames"]=t["stereo_frames"]
        observed=sorted((b/"Stages/Maps"/rid).glob("observed-*/index.json"))
        info["continuous_routes"]=[]
        for path in observed:
            v=read(path)
            with Image.open(ROOT/v["reconstructed"]) as im:
                assert list(im.size)==v["dimensions"];alpha=im.getchannel("A");axis=v["axis"]
                # Uma faixa inteira da dimensão ortogonal foi composta em cada amostra aprovada.
                line=alpha.crop((0,0,im.width,1) if axis=="X" else (0,0,1,im.height))
                assert sum(px!=0 for px in line.getdata())==v["longitudinal_pixels_verified"]
            info["continuous_routes"].append({k:v[k] for k in ("slot_base_zero","span_pixels","verified_frames","longitudinal_pixels_verified","longitudinal_pixels_total")})
        proof=[]
        for p in sorted((b/"Stages/Maps"/rid).glob("observed-*/chr-proof.json")):
            v=read(p);s=read(p.parent/"index.json");wire=(ROOT/s["source"]).open("rb");count=0
            for frame in json.loads(gzip.decompress((ROOT/v["records"]).read_bytes()))[::8]:
                wire.seek(frame["wire_offset"]);ff,_,_,_,_,length=struct.unpack("<IBBBHI",wire.read(13));assert ff==frame["frame"]
                wire.seek(2048+16384+256,1);ss=Image.open(io.BytesIO(wire.read(length))).convert("RGB")
                rgb_values={}
                for x,y,opts in frame["verified_tiles"][::9]:
                    at,_,q=opts[0];pal=frame["palettes"][q]
                    for dy in (0,2,5,7):
                        for dx in (0,3,7):
                            sh=7-dx;c=(raw[at+dy]>>sh&1)|((raw[at+dy+8]>>sh&1)<<1);key=pal[c];value=ss.getpixel((x+dx,y+dy))
                            assert rgb_values.setdefault(key,value)==value;count+=1
            wire.close();proof.append({"stage":v["stage"],"sampled_pixel_checks":count,"tile_placements":v["matched_placements"],"validated_frames":v["validated_frames"]})
        if proof:info["VRC4_CHR_validation"]=proof
    else:
        scenes=[]
        for p in sorted((b/"Graphics/Animations"/rid).glob("*/index.json")):
            v=read(p);pairs=[];cap=(ROOT/v["stimulus"]).parent
            for f in v["keyframes"]:
                a=Image.open(ROOT/f["actual"]).convert("RGB");z=Image.open(ROOT/f["replayed"]).convert("RGB");equal=sum(x==y for x,y in zip(a.getdata(),z.getdata()))
                assert equal==f["equal_screen_pixels"];pairs.append(equal==f["pixels_tested"])
            tested=None
            if v["name"].startswith("ending"):
                expected="8F8B" if v["name"]=="ending-good" else "8FB2";tested=sum(x.startswith(expected) for x in (cap/"branches.txt").read_text().splitlines());assert tested
            scenes.append({"sequence":v["name"],"keyframes":len(pairs),"entire_screen_pixel_exact":sum(pairs),"ending_branch_observations":tested})
        if scenes:info["cutscene_replay"]=scenes
    if msx and r["game"] in ("gradius2","nemesis3"):
        entities=read(b/"Entities/Enemies"/rid/"actor-types.json")
        rows=list(csv.DictReader((ROOT/entities[0]["trace"]).open(encoding="ascii"),delimiter="\t"))
        kinds=set();count=0;exact=0;controlled_equal=0;controlled_copied=0
        for e in entities:
            start=e["source"]["offset"];fields=raw[start:start+7]
            assert fields==bytes([e["flags"],e["initial_HP_counter"],e["collision_extent_y"],e["collision_extent_x"],e["first_sprite_pattern"],e["first_sprite_colour"],e["character_picture"]])
            p=e["initialization_pointer"];assert int.from_bytes(raw[p["entry_offset"]:p["entry_offset"]+2],"little")==p["target_cpu"]
            trial=e["controlled_initialization"];cols=(ROOT/trial["source"]).read_text().strip().split("\t")
            assert int(cols[3])==e["type"] and int(cols[4])==trial["pc"] and int(cols[1])==trial["attempts"]
            if trial["record_hex"]:
                ram=bytes.fromhex(cols[-1]);assert len(ram)==64 and cols[-1]==trial["record_hex"]
                metrics=[ram[idx]==v for idx,v in zip((11,13,14,15,48,49,50),fields)]
                assert metrics==trial["equal_by_field"]
                controlled_copied+=1;controlled_equal+=all(metrics)
            for sample in e["observed_initializations"]:
                line=rows[sample["line"]-2];ram=bytes.fromhex(line["record_hex"]);assert int(line["declared_type"])==e["type"]
                checks=[ram[idx]==v for idx,v in zip((11,13,14,15,48,49,50),fields)]
                assert checks==sample["equal_by_field"];exact+=all(checks);count+=1;kinds.add(e["type"])
        assert count==len(rows) and count>0 and exact>0
        info["enemy_type_factories"]={"types":len(entities),"types_observed":len(kinds),"initializations_recorded":count,"complete_seven_field_matches":exact,"controlled_types_probed":len(entities),"controlled_instantiations":controlled_copied,"controlled_seven_field_matches":controlled_equal}
    if msx and r["game"]=="salamander":
        folder=b/"Text/Original"/rid/"japones";fonts={}
        for profile in (1,2):
            data=read(folder/f"fonte-{profile}.json");vram=(ROOT/data["trace"]["vram"]).read_bytes()
            glyphs={g["code"]:g for g in data["glyphs"]}
            for k,g in glyphs.items():
                if not k:continue
                pat=bytes(raw[i] for i in g["source_offsets"])
                assert pat.hex()==g["bits_hex"] and vram[0x3000+k*8:0x3008+k*8]==pat
            fonts[profile]=glyphs
        messages=read(folder/"mensagens.json");graphic_tests=0;letter_pixels=0
        for s in messages:
            src=s["source"];buf=bytes.fromhex(src["bytes_hex"]);assert raw[src["offset"]:src["offset"]+len(buf)]==buf
            if s.get("proofs"):
                assert all(v["sampled_pixels"]==len(s["tile_positions"])*64 for v in s["proofs"])
                for v in s["proofs"]:
                    mem=(ROOT/v["VDP"]).read_bytes();assert all(mem[a]==c for a,c in s["tile_positions"])
                assert any(v["confirmed_pixels"]==v["sampled_pixels"] for v in s["proofs"]);graphic_tests+=1
            if "profile" not in s:continue
            fonts_used=fonts[s["profile"]];recovered=bytearray()
            for pg,(lines,path) in enumerate(zip(s["pages"],s["images"])):
                im=Image.open(ROOT/path).convert("L")
                for y,(col,codes) in enumerate(lines):
                    if pg or y:recovered.append(254 if y else 253)
                    recovered.append(col);recovered.extend(codes)
                    for x,c in enumerate(codes):
                        if c not in fonts_used:continue
                        values=bytes.fromhex(fonts_used[c]["bits_hex"])
                        for j,byte in enumerate(values):
                            observed=sum((im.getpixel(((col+x)*8+i,8*y+j))>0)<<(7-i) for i in range(8))
                            assert observed==byte
                        letter_pixels+=64
            assert bytes(recovered)+bytes([255])==buf
        translations=read(b/"Text/Translations"/rid/"editorial-pt-BR.json");known={s["id"] for s in messages if s["language"]=="ja" and s["transcription"] is not None}
        assert known=={t["source_id"] for t in translations} and all(t["origin"].startswith("tradução editorial") for t in translations)
        info["narrative_glyphs"]={"glyphs_checked_by_profile":[len(v)-1 for v in fonts.values()],"message_records":len(messages),"graphical_insertions_with_VDP_confirmation":graphic_tests,"pages":sum(len(s.get("images",[])) for s in messages),"glyph_pixels_rechecked":letter_pixels,"editorial_translations":len(translations),"unresolved_codes_in_japanese":{s["id"]:s["unknown_codes"] for s in messages if s["language"]=="ja" and s.get("unknown_codes")}}
    if msx and r["game"]=="salamander":
        actors=read(b/"Entities/Enemies"/rid/"actor-types.json")
        assert {a["type"] for a in actors}==set(range(1,66))
        evidence=Counter();trace_bytes={}
        for a in actors:
            t=a["type"];off=0x2000+0x0c5d+7*t;fields=raw[off:off+7]
            assert fields.hex()==a["source"]["bytes_hex"] and off==a["source"]["offset"]
            ptr=0x2000+0x06c1+2*(t-1)
            assert a["initialization_pointer"]["target_cpu"]==int.from_bytes(raw[ptr:ptr+2],"little")
            sample=(ROOT/a["controlled_initialization"]["evidence"]).read_text().strip().split("\t")
            ram=bytes.fromhex(sample[6])
            assert bytes.fromhex(sample[5])==fields and ram[0]==t
            assert bytes(ram[i] for i in (11,13,14,15,48,49,50))==bytes([*fields[:5],8 if int(sample[4]) else fields[5]&15,fields[6]])
            evidence["native_initializations"]+=1
            evidence["types_in_routes"]+=bool(a["stages_observed"])
            for stage in a["stages_observed"]:
                trip=json.loads(gzip.decompress((ROOT/stage["trajectory"]).read_bytes()));src=trip["source"]
                if src not in trace_bytes:trace_bytes[src]=(ROOT/src).read_bytes()
                trace=trace_bytes[src]
                assert len(trip["samples"])==stage["samples"] and trip["type"]==t and len(trip["poses"])==stage["poses"]
                for i,k,scroll,x,y,state,hp,ey,ex,pose in trip["samples"]:
                    index=i*0x410+k*64;block=trace[index:index+64]
                    assert [block[j] for j in (0,6,4,1,13,14,15)]==[t,x,y,state,hp,ey,ex]
                    assert scroll==int.from_bytes(trace[i*0x410+0x402:i*0x410+0x404],"little") and (pose is None or 0<=pose<len(trip["poses"]))
                evidence["pose_descriptions"]+=stage["poses"];evidence["observations_verified"]+=len(trip["samples"])
        info["salamander_object_trials"]=dict(evidence)
    archives=[p for p in [b/"Entities/Bosses"/rid/"bosses.json",b/"Entities/Bosses"/rid/"late-encounters.json"] if p.is_file()]
    if archives and (r["game"]=="salamander" or not msx and r["game"]=="gradius2"):
        info["boss_visual_audit"]=[]
        for unit in (a for archive in archives for a in read(archive)):
            if msx:
                proof=[]
                for frame in unit["keyframes"]:
                    actual=Image.open(ROOT/frame["hardware"]).convert("RGB")
                    decoded=Image.open(ROOT/frame["rom_reconstructed"]).convert("RGB")
                    assert actual.size==decoded.size==(256,168)
                    same=sum(a==z for a,z in zip(actual.getdata(),decoded.getdata()))
                    assert same==frame["matching_pixels"]
                    ram=(ROOT/frame["RAM"]).read_bytes()
                    assert ram[0xe640]==unit["type"] and ram[0xe301]==unit["stage"]
                    proof.append(same)
                assert (ROOT/unit["frame_data"]).stat().st_size==unit["frames_captured"]*(16384+16)
                info["boss_visual_audit"].append({"id":unit["id"],"frames":unit["frames_captured"],"keyframes":len(proof),"equal_pixels":sum(proof),"tested_pixels":len(proof)*256*168})
            else:
                blocks={v["frame"]:v for v in json.loads(gzip.decompress((ROOT/unit["ppu_oam_proof"]).read_bytes()))}
                palette_js=(ROOT/"vendor/nes-gradius/games/gradius/src/render/nespalette.js").read_text(encoding="utf8").split("NES_RGB =",1)[1].split("]);",1)[0]
                rgb=[bytes.fromhex(x) for x in re.findall(r"0x([0-9a-fA-F]{6})\b",palette_js)]
                @lru_cache(maxsize=16384)
                def physical_pixels(pattern,tones):
                    return b"".join(rgb[tones[((pattern[y]>>(7-x))&1)+2*((pattern[y+8]>>(7-x))&1)]] for y in range(8) for x in range(8))
                placements=0
                with (ROOT/unit["source"]).open("rb") as wire:
                    for entry in unit["observations"]:
                        wire.seek(entry["wire_offset"]);f,_,_,_,_,n=struct.unpack("<IBBBHI",wire.read(13))
                        wire.seek(2048+16384+256,1);png=wire.read(n)
                        assert f==entry["frame"] and sha(png)==entry["screen_sha256"]
                        screen=Image.open(io.BytesIO(png)).convert("RGB");real=screen.crop(tuple(entry["box"]))
                        rebuilt=Image.open(ROOT/entry["crop"]).convert("RGB");assert real.tobytes()==rebuilt.tobytes()
                        mask=Image.open(ROOT/entry["proof_mask"]).getchannel("A")
                        assert sum(v!=0 for v in mask.getdata())==entry["pixels_proven"]
                        rec=blocks[f];pal=rec["palette"]
                        for x,y,variants in rec.get("CHR_physical_offsets_and_palette",[]):
                            target=screen.crop((x,y,x+8,y+8)).tobytes()
                            for addresses,n in variants:
                                pat=raw[addresses[0]:addresses[0]+16]
                                assert all(a>=r["chr_start"] and raw[a:a+16]==pat for a in addresses)
                                tones=tuple(v&63 for v in [pal[0],*pal[4*n+1:4*n+4]])
                                assert physical_pixels(pat,tones)==target
                            placements+=1
                info["boss_visual_audit"].append({"id":unit["id"],"sampled_poses":len(unit["observations"]),"pixels_registered":sum(o["pixels_proven"] for o in unit["observations"]),"physical_CHR_placements_verified":placements})
    if msx and r["game"]=="salamander":
        imported=read(b/"Mechanics"/rid/"segundo-cartucho.json")
        neighbor=next(row for row in corpus() if row["id"]==imported["guest"]);extra=(ROOT/neighbor["rom"]).read_bytes()
        all_data=b""
        for entry in imported["descriptors"]:
            offset=entry["entry_offset"];n=raw[offset];cpu=int.from_bytes(raw[offset+1:offset+3],"little")
            start=7*8192+cpu-0x6000;segment=extra[start:start+n]
            assert n==entry["bytes"] and start==entry["guest_offset"] and sha(segment)==entry["sha256"]
            all_data+=segment
        assert len(all_data)==1137 and (ROOT/imported["graphical_data"]).read_bytes()==all_data
        for p in imported["comparisons"]:
            ram=(ROOT/p["memory"]).read_bytes();assert ram[0xf0f5]==p["F0F5_flags"]
            assert sum(x==y for x,y in zip(all_data,ram[0xc100:]))==p["payload_bytes_equal"]
        info["two_cartridge_evidence"]={"guest":neighbor["id"],"bytes":len(all_data),"segments":len(imported["descriptors"]),"RAM_snapshots":len(imported["comparisons"])}
    if not msx:
        if r["game"]=="gradius":
            from audit_classic_nes import verify as verify_classic_nes
            info["classic_video_packets"]=verify_classic_nes(r,raw)
            from audit_tentacles import nes_verify,camera_verify
            info["classic_camera"]=camera_verify(r,raw)
            info["classic_articulated"]=nes_verify(r,raw)
        if r["game"]=="gradius2":
            cards=read(b/"Text/Original"/rid/"creditos"/"cartoes.json");credits=[]
            for card in cards:
                with (ROOT/card["source"]).open("rb") as f:
                    f.seek(card["wire_offset"]);nframe,_,_,stage,_,npng=struct.unpack("<IBBBHI",f.read(13))
                    f.seek(0x800,1);ppu=f.read(0x4000);f.seek(256,1);png=f.read(npng)
                assert nframe==card["frame"] and stage==6 and (ROOT/card["screen"]).read_bytes()==png
                table=card["cartridge_table"]
                for item in table.get("writes",[]):
                    a=item["offset"];n=item["length"];address=item["PPU_address"]
                    assert int.from_bytes(raw[a:a+2],"big")==address and raw[a+2]==n and raw[a+3:a+3+n]==bytes(item["tiles"])
                    assert all(not t or ppu[card["nametable"]+address-0x2000+i]==t for i,t in enumerate(item["tiles"]))
                for part in card["CHR_registrations"]:
                    cx,cy=part["cell"];tile=ppu[card["nametable"]+32*cy+cx];assert tile==part["tile"]
                    assert all(a>=r["chr_start"] and ((a-r["chr_start"])//16)%64==tile%64 for a,q in part["source_options"])
                credits.append(len(card["CHR_registrations"]))
            info["ending_credits"]={"frames":len(credits),"nonflat_CHR_registrations":sum(credits)}
        index=read(b/"Audio/Original"/rid/"comandos"/"index.json");met=Counter();payloads=set();hashes={}
        for i in index:
            q=read(ROOT/i["source"]);command=q["command"];drv=q["driver"];stem=f"cmd-{command:02x}"
            oracle=read(b/"Validation"/rid/"sound-driver"/(stem+".json"));hardware=read(b/"Audio/Instruments"/rid/(stem+".json"))
            player=(ROOT/q["nsfe_reader"]).read_bytes();assert player[:4]==b"NSFE"
            k=4;blocks={}
            while k<len(player):
                size,key=struct.unpack_from("<I4s",player,k);blocks[key]=player[k+8:k+8+size];k+=size+8
            assert k==len(player) and blocks[b"DATA"][:32768]==b"".join(raw[a:a+8192] for a in drv["source_offsets"])
            assert int.from_bytes(blocks[b"INFO"][4:6],"little")==drv["tick_cpu"]
            nsfpage=q["sound_only_extra_bank_cpu_page"]-8;assert blocks[b"BANK"][nsfpage]==8
            n=q["ticks"];host=[[] for _ in range(n)];emu=[[] for _ in range(n)]
            for tick,a,v in struct.iter_unpack("<IHB",gzip.decompress((ROOT/q["native_trace"]).read_bytes())):host[tick].append((a,v))
            for tick,a,v in struct.iter_unpack("<iHB",gzip.decompress((ROOT/oracle["hardware_trace"]).read_bytes())):emu[max(0,tick)].append((a,v))
            assert host[0][:2]==[(0x4015,15),(0x4017,64)];host[0]=host[0][2:]
            equal=sum(a==z for a,z in zip(host,emu));assert equal==oracle["ticks_equal"] and (equal==n)==oracle["exact"]
            chosen=oracle
            if (r["game"]=="gradius2" and command in (0x34,0x36)) or (r["game"]=="salamander" and command in (0,0x40)):
                board=read(b/"Validation"/rid/f"sound-board-{command:02x}"/"ensaio.json")
                prog=(ROOT/board["board_reader"]).read_bytes();assert sha(prog)==board["reader_sha256"] and prog[:7]==bytes.fromhex("4e45531a020000")
                assert prog[12]==int(r["region"]=="Europe") and board["rom_sha256"]==r["sha256"]
                for off,size in q["program_read_spans_file_offset_length"]:
                    page=next(i for i,s in enumerate(drv["source_offsets"]) if s<=off<s+8192)
                    mapped=16+page*8192+off-drv["source_offsets"][page]
                    assert raw[off:off+size]==prog[mapped:mapped+size]
                if r["game"]=="salamander" and command==0:
                    from cartridge_sound import OriginalBus
                    from nes_music import call as driver_call
                    from py65.devices.mpu6502 import MPU
                    reads=[]
                    for zflag in (False,True):
                        bus=OriginalBus(blocks[b"DATA"][:32768],r["region"]=="Europe");cpu=MPU(memory=bus,pc=drv["init_cpu"]);cpu.sp=0xfd;cpu.a=0
                        if zflag:cpu.FlagsNZ(0)
                        bus[0x4015]=15;bus[0x4017]=64;driver_call(cpu,drv["init_cpu"]);driver_call(cpu,drv["tick_cpu"])
                        reads.append(bus.events[2:])
                    assert reads[1]==host[0] and reads[0]!=reads[1] and blocks[b"DATA"][drv["init_cpu"]-32768:drv["init_cpu"]-32768+4]==bytes.fromhex("8de006f0")
                obs=[[] for _ in range(n)]
                for tick,a,v in struct.iter_unpack("<iHB",gzip.decompress((ROOT/board["hardware_trace"]).read_bytes())):obs[max(0,tick)].append((a,v))
                matches=sum(a==z for a,z in zip(host,obs));assert matches==board["matching_ticks"] and (matches==n)==board["exact"]
                met.update(board_tests=1,board_exact=int(matches==n))
                if matches==n and equal<n:chosen=board
            assert hardware["hardware_trace"]==chosen["hardware_trace"]
            met["verified_command_sequences"]+=int(chosen["exact"])
            verify_midi(ROOT/hardware["midi"],hardware["notes_by_channel"])
            assert (ROOT/q["audio"]).read_bytes()[:4]==b"fLaC" and (ROOT/hardware["per_channel"]).is_file()
            for sample in hardware["DMC_requests"]:
                binfile=ROOT/sample["bytes"];assert file_sha(binfile)==sample["sha256"];payloads.add(sample["sha256"])
                for tick,cpu,length,c,dac in sample["register_history"]:
                    assert binfile.read_bytes()==bytes(blocks[b"DATA"][(cpu-0x8000+i)%32768] for i in range(length))
            for src,line,f,stage,caller,prg in q["observed_requests"]:
                if src not in hashes:
                    with (ROOT/src).open(encoding="ascii") as text:hashes[src]=list(csv.DictReader(text,delimiter="\t"))
                rec=hashes[src][line-2];assert [int(rec[key]) for key in ("frame","stage","command","reader_prg","caller_cpu","caller_prg")]==[f,stage,command,drv["init_PRG"],caller,prg]
            met.update(commands=1,requests_seen=len(q["observed_requests"]),oracle_exact=int(equal==n),ticks=n,equal_ticks=equal,MIDI=1)
        pcm=read(b/"Audio/Rendered"/rid/"PCM.json")
        assert len(pcm)==met["commands"] and len({i["id"] for i in pcm})==len(pcm)
        for recording in pcm:
            flac=(ROOT/recording["file"]).read_bytes()
            assert sha(flac)==recording["FLAC_sha256"] and flac[:8]==bytes.fromhex("664c614300000022")
            assert flac[26:42].hex()==recording["PCM_md5_FLAC"] and flac[42]==0x84
            encoded=int.from_bytes(flac[18:26],"big")
            assert encoded>>44==recording["Hz"] and encoded&0xfffffffff==recording["samples_per_channel"]
        met["PCM_samples_by_channel"]=sum(k["samples_per_channel"] for k in pcm)
        met["PCM_verified_files"]=len(pcm)
        met["DMC_payloads_by_revision"]=len(payloads);info["cartridge_sound"]=dict(met)
    if msx and r["game"]=="nemesis3":
        from audit_character_scenes import verify as verify_scenes
        info["character_scenes"]=verify_scenes(r,raw)
    if msx and r["game"]=="gradius":
        from audit_classic import verify as verify_classic
        info["classic_world"]=verify_classic(r,raw)
        from audit_tentacles import msx_verify
        info["classic_articulated"]=msx_verify(r)
    if msx and r["game"]=="gradius2":
        from audit_nemesis2 import check as audit_journey
        info["Nemesis2_progression"]=audit_journey(r,raw)
    return info

def auxiliary():
    rows=[]
    for p in sorted((ROOT/"BaseNES/Audio/Original/referencias-nsfe").glob("*/source.json")):
        meta=read(p);raw=(p.parent/"input.nsfe").read_bytes();assert sha(raw)==meta["sha256"]
        cur=4;blocks={}
        while cur<len(raw):
            n,k=struct.unpack_from("<I4s",raw,cur);blocks[k]=raw[cur+8:cur+8+n];cur+=8+n
        assert cur==len(raw);sample=blocks[b"DATA"]
        mappings={}
        for q in p.parent.glob("nes-*.json"):
            d=read(q);r=next(x for x in corpus() if x["id"]==d["rom_id"]);orig=(ROOT/r["rom"]).read_bytes()
            for i,j,n in d["source_spans_nsf_prg_length"]:assert sample[i:i+n]==orig[r["prg_start"]+j:r["prg_start"]+j+n]
            mappings[r["id"]]=d["source_spans_nsf_prg_length"]
        verified=0
        for q in p.parent.glob("tracks/*.json"):
            t=read(q);verify_midi(ROOT/t["midi"],t["notes_by_channel"]);touched=gzip.decompress((ROOT/t["used_reference_bytes"]).read_bytes())
            assert (ROOT/t["audio"]).read_bytes()[:4]==b"fLaC" and len(touched)==len(sample)
            for k,spans in mappings.items():
                assert sum(sum(touched[i:i+n]) for i,j,n in spans)==t["driver_touched_PRG"][k]["matched_touched_bytes"]
            verified+=1
        assert verified==meta["count"];rows.append({"catalog":p.parent.name,"verified_tracks":verified,"PRG_comparisons":len(mappings)})
    return rows

def main():
    from concurrent.futures import ThreadPoolExecutor
    roms=corpus()
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(analyze,roms))
    db=sqlite3.connect(ROOT/"Comparacao/correspondencias.sqlite");db.row_factory=sqlite3.Row
    assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok" and not db.execute("PRAGMA foreign_key_check").fetchall()
    elements={x["id"]:dict(x) for x in db.execute("select * from element")}
    assert len(roms)==len({r["sha256"] for r in roms})==len(list(db.execute("select * from rom")))
    for n in elements.values():
        for field in ("source","image","audio"):
            if n[field]:assert (ROOT/n[field]).is_file(),(n["id"],n[field])
    matrix=list(csv.DictReader((ROOT/"Comparacao/matriz.csv").open(encoding="utf8",newline="")))
    assert {x["elemento"] for x in matrix}==set(elements) and len(matrix)==len(elements)
    for row in matrix:
        for other in json.loads(row["contrapartes"]):assert elements[other]["platform"]!=elements[row["elemento"]]["platform"]
    candidate_groups={}
    for hit in db.execute("SELECT source_id,target_id,method,score,evidence_json FROM candidate"):
        assert elements[hit["source_id"]]["platform"]!=elements[hit["target_id"]]["platform"]
        assert json.loads(hit["evidence_json"]) and hit["score"] is not None
        candidate_groups[hit["method"]]=candidate_groups.get(hit["method"],0)+1
    relations=read(ROOT/"Comparacao/relacoes.json")
    verified=0
    for link in relations:
        for e in link["evidence"]:
            if "reference_match" not in e:continue
            match=e["reference_match"];left=read(ROOT/e["msx_track"]);right=read(ROOT/e["nes_track"])
            def subset(track,channel,bounds):
                return [note for a,z,note in track["notes_by_channel"][channel] if bounds[0]<=a<=bounds[1] and z-a>=2 and 18<note<116]
            one=subset(left,match["channels"][0],match["left_frames"]);two=subset(right,match["channels"][1],match["right_frames"])
            assert len(one)-1==match["equal_intervals"] and len(one)==len(two) and len({a-b for a,b in zip(one,two)})==1
            assert (ROOT/e["in_game_match"]["source"]).is_file();verified+=1
    checks=[]
    for pl in ("MSX","NES"):checks.append(dict(platform=pl,**manifest([r for r in roms if r["platform"]==pl])))
    counts=[dict(x) for x in db.execute("""select e.platform,e.layer,a.classification,count(*) as n from assessment a join element e on e.id=a.element_id group by 1,2,3 order by 1,2,3""")]
    db.close()
    result={"status":"parcial","technical_checks_passed":True,"release_count":len(roms),"rom_bytes":sum(x["size"] for x in roms),"roms":results,"files":checks,"auxiliary_music":auxiliary(),"independent_transposed_interval_checks":verified,"classifications":counts,"semantic_content_denominator":"desconhecido para conteúdo ainda por descobrir","assessment":"A integridade estrutural e os ensaios acima passaram. Há questões de fidelidade e cobertura abertas.","open_issues":["Duas sequências de escrita dos drivers MSX têm diferenças de ordem ou quantidade. O estado final dos registros coincidiu nos quatro ensaios com repetição de pedidos.","Hitboxes, ciclos de animação, estados de chefes, colisões e condições alternativas têm cobertura desigual entre títulos e revisões.","Trechos de áudio auxiliares sem reprodução identificada na ROM conservam atribuição inconclusiva. Nomes iguais e famílias de jogos não confirmam identidade.","Os nomes e cores inseridos pelo jogo em diálogos dependem do estado da partida. Os bytes dos glifos e as leituras editoriais ficam vinculados às mensagens.","As capturas da PPU amostram as áreas alcançadas. Paletas, bancos gráficos, sobreposições e variantes condicionais fora das páginas observadas exigem confirmação específica.","As correspondências de fundo e sprite por semelhança são candidatas. Falsos negativos não podem ser estimados sem anotação independente de todos os assets."]}
    from audit_audio_requests import main as audio_retest
    audio_retest()
    result["MSX_audio_request_replay"]=read(ROOT/"Comparacao/replay-musical-msx.json")
    from audit_wave_evidence import main as wave_checks
    wave_checks()
    result["independent_wave_page_checks"]=read(ROOT/"Comparacao/auditoria-ondas-e-paginas.json")
    result["independent_gameplay_repeats"]=read(ROOT/"checkpoints/reproducibilidade.json")
    result["candidate_edges_by_method"]=candidate_groups
    assert all(not s["different"] for s in result["independent_gameplay_repeats"])
    dump(ROOT/"Comparacao/auditoria.json",result);print(len(results),"ROMs",len(matrix),"elementos",verified,"testes musicais",flush=True)
if __name__=="__main__":main()
