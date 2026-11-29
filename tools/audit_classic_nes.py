"""Oráculo 6502 para a fila de VRAM, as telas RLE e o diagnóstico das ROMs CNROM."""
import csv
import struct

from PIL import Image
from py65.devices.mpu6502 import MPU
from common import ROOT,base,read
from verify_terrain import call

class VideoWrites(bytearray):
    def __init__(self,raw):
        super().__init__(raw)
        self.video=bytearray()
    def __setitem__(self,key,value):
        if key==0x2007:self.video.append(value)
        super().__setitem__(key,value)

def verify(r,raw):
    b=base(r);rid=r["id"];d=b/"Text/Original"/rid/"gradius";result=read(d/"pacotes.json")
    prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    ram=VideoWrites(bytes(32768)+prg);cpu=MPU(memory=ram)
    totals={"packet_calls":0,"RLE_chunks":0,"RLE_bytes":0,"menu_PPU_bytes":0,"text_elements":0,"glyph_pixels":0,"diagnostic_states":0,"natural_checksum_status":{}}
    for a in result["packets"]:
        assert struct.unpack_from("<H",raw,a["pointer_file"])[0]==a["source_cpu"]
        original=bytes.fromhex(a["raw"]);assert raw[a["source_file"]:a["source_file"]+len(original)]==original
        for variant in (0,128):
            ram[14]=0;ram[0x9b]=2;ram[0x700:0x760]=bytes([0xe3])*96
            call(cpu,result["copier_cpu"],a["index"]|variant)
            assert ram[0x700:0x700+ram[14]]==bytes.fromhex(a["queue_erased" if variant else "queue_normal"])
            totals["packet_calls"]+=1
    for screen in result["screens"]:
        expected=(ROOT/screen["data"]).read_bytes();assert struct.unpack_from('<H',raw,screen['lookup_file'])[0]==screen['pointer_table_cpu']
        for i,chunk in enumerate(screen['chunks']):
            addr=chunk['pointer'];assert struct.unpack_from("<H",prg,screen['pointer_table_cpu']-32768+2*i)[0]==addr
            ram[0x99:0x9b]=struct.pack("<H",addr);ram.video.clear()
            call(cpu,result["screen_decoder_cpu"]);start=chunk["out_offset"]
            assert ram.video==expected[start:start+chunk['out_bytes']]
            totals["RLE_chunks"]+=1;totals["RLE_bytes"]+=len(ram.video)
        composite=screen.get("composite")
        if composite:
            names=(ROOT/composite["data"]).read_bytes()
            assert (ROOT/composite["snapshot"]).read_bytes()[0x2000:0x2400]==names and len(names)==1024
            totals["menu_PPU_bytes"]+=len(names)
    records=read(d/"letreiros.json");bits_check={}
    for row in records:
        with Image.open(ROOT/row['image']) as im:
            ids=bytes.fromhex(row['tiles_hex'])
            assert im.size==(8*len(ids),8)
            for i,(tile,at) in enumerate(zip(ids,row['glyph_offsets'])):
                assert at==row["CHR_file_offset"]+16*tile
                block=raw[at:at+16]
                for y in range(8):
                    for x in range(8):
                        k=7-x;pixel=85*((block[y]>>k&1)+2*(block[y+8]>>k&1))
                        assert im.getpixel((8*i+x,y))==pixel
                totals["glyph_pixels"]+=64
        for source,addr in row["witness_PPU_addresses"].items():
            if source not in bits_check:bits_check[source]=(ROOT/source).read_bytes()
            assert bits_check[source][addr:addr+len(ids)]==ids
        totals["text_elements"]+=1
    secret=read(b/"HiddenContent"/rid/"autoteste.json")[0];address=secret["offset"]
    expected=list(struct.unpack_from("<2H",raw,address));sums=[sum(prg)%65536,sum(raw[r["chr_start"]:r["chr_start"]+r["chr_size"]])%65536]
    assert secret["expected_PRG_CHR"]==expected and secret["sums_PRG_CHR"]==sums
    for alternative,ref in enumerate([secret["natural_run"],secret["conditional_run"]]):
        run=read(ROOT/ref)
        with (ROOT/run['sequence']).open() as f:trace=list(csv.DictReader(f,delimiter='\t'))
        gate=next(x for x in trace if x['kind']=='controle');cmp=next(x for x in trace if x['kind']=='comparacao')
        assert int(gate["input"])&192==192 and [int(cmp[x]) for x in ("check_PRG","check_CHR")]==sums
        assert len([x for x in trace if x['kind']=="estimulo"])==alternative
        ppu=(ROOT/run["ppu"]).read_bytes();ram=(ROOT/run["ram"]).read_bytes()
        assert raw[run['background_CHR_file']:run['background_CHR_file']+4096]==ppu[:4096]
        for i,(n,addr) in enumerate([(35,0x2248),(37,0x2208)]):
            failed=int(sums[i]!=expected[i])^alternative
            assert ram[0xa0+2*i]==failed
            row=next(p for p in result["packets"] if p["index"]==n+failed)
            text=bytes.fromhex(row['raw'])[2:-1];assert ppu[addr:addr+len(text)]==text
        if not alternative:totals["natural_checksum_status"]={"PRG_calculated":sums[0],"PRG_expected":expected[0],"CHR_calculated":sums[1],"CHR_expected":expected[1]}
        totals["diagnostic_states"]+=1
    return totals
