"""Compile the three PSG and five SCC score lanes for native APU/VRC7 playback."""
from hashlib import sha256
import json
from score_phrases import store_scores
from assets import BASE, cartridge, catalogue
from score import timeline


def score_directory(read, labels, code_bank, song):
    bank,lo,hi=(read(code_bank,labels['fm_dir_'+s]+song,1)[0] for s in ('bank','lo','hi'))
    row=read(bank,lo+256*hi,24)
    return [(row[i],row[i+8]+256*row[i+16]) for i in range(8)]


def chapter_music(storage, db, requests, kgc_ids):
    row, raw = cartridge("MSX", "gradius2")
    if raw[10*8192+0x643:10*8192+0x648] != bytes.fromhex("3e3fcde44a"):
        raise ValueError("Nemesis 2 story music request")
    scores = {int(a["id"].rsplit("-",1)[-1],16):a for a in catalogue(row,"audio") if a["category"]=="partituras"}
    refs, report = [], []
    stored = {}
    for number in requests:
        a=scores[number]
        encoded=(BASE/a["file"]).read_bytes()
        if sha256(encoded).hexdigest()!=a["sha256"]:raise ValueError(a["file"])
        origin=a["source"]
        head=bytes.fromhex(origin["header"]);start=origin["header_file"]
        if raw[start:start+len(head)]!=head:raise ValueError("Original score header")
        voices={v["channel"]:v for v in json.loads(encoded)["channels"]}
        note_count=0
        for lane in range(8):
            if lane not in voices:
                refs.append((0,0));continue
            voice=voices[lane]
            for _,pc,op in voice["original_events_tick_cpu_bytes"]:
                segment=(pc-0x6000)//8192
                off=8192*origin["bank_6000_8000_a000"][segment]+(pc&8191)
                command=bytes.fromhex(op)
                if raw[off:off+len(command)]!=command:raise ValueError(("Music event",number,lane,pc))
            seq,loop=timeline(voice)
            key=bytes(seq),loop
            refs.append(('lane',stored.setdefault(key,len(stored))))
            note_count+=len(voice["notes"])
        report.append({"request":number,"msx_score":a["id"],"source_header_offset":start,
                       "voices":list(voices),"notes":note_count})
    from kgc_native import compile_scores
    kgc_report=compile_scores(storage,refs,kgc_ids)
    from latis_fields import source as latis_cart
    latis,latis_raw=cartridge("MSX","salamander")
    originals={int(a["id"].rsplit("-",1)[-1],16):a for a in catalogue(latis,"audio") if a["category"]=="partituras"}
    numbers=sorted({r['track'] for stage in range(1,8) for r in latis_cart().music(stage)['records']}|{0x28,0x2f,0x30,0x31})
    late_tracks=[]
    for request in numbers:
        a=originals[request];info=a['source'];payload=(BASE/a['file']).read_bytes()
        if sha256(payload).hexdigest()!=a['sha256'] or latis_raw[info['header_file']:info['header_file']+len(bytes.fromhex(info['header']))]!=bytes.fromhex(info['header']):
            raise ValueError(("Salamander score",request))
        lanes={v['channel']:v for v in json.loads(payload)['channels']}
        for ch in range(8):
            if ch not in lanes:
                refs.append((0,0));continue
            for _,pc,op in lanes[ch]['original_events_tick_cpu_bytes']:
                bank=info['bank_6000_8000_a000'][(pc-0x6000)//8192]
                pos=bank*8192+(pc&8191);cmd=bytes.fromhex(op)
                if latis_raw[pos:pos+len(cmd)]!=cmd:raise ValueError(("Salamander driver",pc))
            seq,loop=timeline(lanes[ch]);key=bytes(seq),loop
            refs.append(('lane',stored.setdefault(key,len(stored))))
        late_tracks.append({"request":request,"msx_score":a["id"],"voices":sorted(lanes)})
    # Two-byte lanes of Nemesis 2 and Salamander, each stored once, in token banks.
    placed=store_scores(storage,list(stored),2)
    refs=[placed[r[1]][:2] if r and r[0]=='lane' else r for r in refs]
    freqs=[440*2**((n-69)/12) for n in range(128)]
    blocks=[min(7,max(0,n//12-1)) for n in range(128)]
    numbers=[min(511,round(f*2**(19-b)/(3579545/72))) for f,b in zip(freqs,blocks)]
    pages=[]
    for i in range(0,len(refs),8):
        voices=refs[i:i+8]
        directory=bytes([b for b,a in voices]+[a&255 for b,a in voices]+[a>>8 for b,a in voices])
        pages.append(storage.intern(directory))
    out=db("fm_dir_bank",[b for b,a in pages])+db("fm_dir_lo",[a&255 for b,a in pages])+db("fm_dir_hi",[a>>8 for b,a in pages])
    out+=db("fm_low",[x&255 for x in numbers])+db("fm_high",[16+2*b+(n>>8) for b,n in zip(blocks,numbers)])
    # The distress signal uses the two lanes left free by request $40. Keep
    # its own clock so that the warning does not restart the background score.
    alarm=scores[0x28];encoded=(BASE/alarm["file"]).read_bytes()
    if sha256(encoded).hexdigest()!=alarm["sha256"]:raise ValueError("Radio score")
    channels=json.loads(encoded)["channels"]
    length=max(ch["ticks"] for ch in channels)+1
    if {v["channel"] for v in channels}!={0,3}:raise ValueError("Radio lanes")
    for ch in channels:
        for _,pc,op in ch["original_events_tick_cpu_bytes"]:
            off=8192*alarm["source"]["bank_6000_8000_a000"][(pc-0x6000)//8192]+(pc&8191)
            command=bytes.fromhex(op)
            if raw[off:off+len(command)]!=command:raise ValueError("Radio source event")
        lane=bytearray([254])*length
        for start,stop,pitch in ch["notes"]:
            lane[start]=pitch;lane[stop]=255
        out+=db("cin_radio_lane"+str(ch["channel"]),lane)
    out+=f"CIN_RADIO_LENGTH = {length}\n"
    return out,report,kgc_report,late_tracks
