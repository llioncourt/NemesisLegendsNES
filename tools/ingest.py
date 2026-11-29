"""Ingestão somente leitura. A cópia descompactada preserva inclusive o cabeçalho do dump."""
from pathlib import Path
import hashlib
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from common import ROOT, FOLDERS, base, dump, rel, sha, write

NES = {"gradius":["Gradius (Europe)","Gradius (Japan)","Gradius (Japan) (ArchiMENdes Hen)","Gradius (USA)"],
       "gradius2":["Gradius II (Japan)"],
       "salamander":["Salamander (Japan)","Life Force (USA)","Life Force (USA) (Rev 1)","Life Force - Salamander (Europe)"]}
NES_ATIVAS = {
    "nes-gradius-cda334d473ae84fb": "Gradius — EUA",
    "nes-salamander-a606c6c4c6d81b72": "Life Force — EUA",
    "nes-gradius2-0f0990bb5410ce29": "Gradius II — Japão",
}
MSX = {"gradius":("874","3210f8a0f2309dd4b9a89fc2b24d0f178ce4393a0a1f2854fbce545c361261bc"),
       "gradius2":("888","227113f94d9900cb48d2f9e88627224dd8cc3d9504614a01e94cf6b23ba508dc"),
       "salamander":("1986","edbbba820ac67d6a55b9dc5da9309e45979936d5620c07d09793efaf077e86b9"),
       "nemesis3":("838","fb4f66bcc3eabaf7eea6b91d1e2f5a15aa2f80a31a056af41d948b32646877a9")}

def register(platform,game,source,raw,member=None,archive=None):
    digest=sha(raw)
    row={"platform":platform,"game":game,"id":f"{platform.lower()}-{game}-{digest[:16]}","sha256":digest,
         "sha1":hashlib.sha1(raw).hexdigest(),"size":len(raw),"crc32":f"{zlib.crc32(raw):08x}",
         "source":str(source),"member":member,"name":Path(member or source.name).stem}
    if platform=="NES":
        assert raw[:4]==b"NES\x1a"
        header=raw[:16]; start=16+512*bool(header[6]&4)
        prg=header[4]*16384; chr_size=header[5]*8192
        assert start+prg+chr_size==len(raw)
        row.update(mapper=(header[6]>>4)|(header[7]&0xf0),prg_start=start,prg_size=prg,chr_start=start+prg,chr_size=chr_size,
                   payload_sha256=sha(raw[start:]),header_hex=header.hex(),archive_sha256=sha(archive),
                   region=next((s for s in ("Japan","USA","Europe") if s in source.name),None))
        write(base(row)/"ROMs"/"Archives"/source.name,archive)
    else:
        assert raw[:2]==b"AB"
        row.update(mapper="Konami" if game=="gradius" else "KonamiSCC",init_cpu=int.from_bytes(raw[2:4],"little"))
    row["rom"]=rel(base(row)/"ROMs"/(row["id"]+(".rom" if platform=="MSX" else ".nes")))
    write(ROOT/row["rom"],raw)
    return row

def write_manifests(rows):
    nes = {r["id"]: r for r in rows if r["platform"] == "NES"}
    selected = [dict(nes[rom_id], display_name=label) for rom_id, label in NES_ATIVAS.items()]
    msx = [r for r in rows if r["platform"] == "MSX"]
    dump(ROOT/"config/corpus-regional.json", rows)
    dump(ROOT/"BaseNES/Manifest/roms.json", selected)
    dump(ROOT/"BaseMSX/Manifest/roms.json", msx)
    dump(ROOT/"config/corpus.json", selected + msx)

def main():
    for platform in ("NES","MSX"):
        for folder in FOLDERS:
            (ROOT/("Base"+platform)/folder).mkdir(parents=True,exist_ok=True)
    rows=[]
    for game,names in NES.items():
        for name in names:
            path=Path("R:/nintendo/famicom/01Clean")/name[0]/(name+".zip")
            with zipfile.ZipFile(path) as archive:
                members=[x for x in archive.namelist() if x.lower().endswith(".nes")]
                assert len(members)==1
                raw=archive.read(members[0])
            rows.append(register("NES",game,path,raw,members[0],path.read_bytes()))
    db={r.get("sha1"):{"game":s.get("title"),"company":s.get("company"),**r.attrib}
        for s in ET.parse(ROOT/"vendor/openmsx/share/softwaredb.xml").getroot().findall("software") for r in s.findall("rom")}
    candidates=[]
    for path in sorted(Path("R:/microsoft/msx/MSX1").glob("*.rom")):
        if not re.search("Gradius|Gofer|Salamander",path.name,re.I):
            continue
        raw=path.read_bytes(); digest=sha(raw); rec=db.get(hashlib.sha1(raw).hexdigest(),{})
        match=next((k for k,(n,h) in MSX.items() if digest==h),None)
        candidates.append({"path":str(path),"size":len(raw),"sha256":digest,"openmsx":rec,"in_scope":bool(match)})
        if match:
            row=register("MSX",match,path,raw)
            row["softwaredb"]=rec
            assert rec.get("type")==row["mapper"],(path,rec)
            rows.append(row)
    assert len(rows)==13 and len({r["id"] for r in rows})==13
    dump(ROOT/"BaseMSX/Metadata/candidatos-do-acervo.json",candidates)
    write_manifests(rows)
    print("ROMs",len(rows),"bytes",sum(r["size"] for r in rows))
if __name__=="__main__":
    main()
