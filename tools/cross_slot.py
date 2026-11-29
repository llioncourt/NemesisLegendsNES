"""Copia, a partir da tabela do Salamander, os blocos do segundo cartucho e compara com a RAM do MSX."""
from common import ROOT,base,corpus,dump,read,rel,sha,write
def main():
    roms=corpus();r=next(x for x in roms if x["id"].startswith("msx-salamander"));guest=next(x for x in roms if x["id"].startswith("msx-gradius2"))
    raw=(ROOT/r["rom"]).read_bytes();neighbor=(ROOT/guest["rom"]).read_bytes()
    out=base(r)/"Mechanics"/r["id"];raw_files=[];joined=b""
    for idx in range(20):
        off=0x5bfe-0x4000+idx*3;n=raw[off];cpu=int.from_bytes(raw[off+1:off+3],"little")
        pos=7*8192+cpu-0x6000;part=neighbor[pos:pos+n]
        assert len(part)==n
        raw_files.append({"entry_offset":off,"guest_source_cpu":cpu,"guest_offset":pos,"bytes":n,"sha256":sha(part),"destination":0xc100+len(joined)})
        joined+=part
    assert len(joined)==1137
    path=out/"dados-do-segundo-cartucho.bin";write(path,joined)
    proof=[]
    for s in (1,7):
        route=base(r)/"Validation"/r["id"]/f"world-{s:02d}"/"route.json"
        for obs in read(route)["snapshots"]:
            path_ram=ROOT/obs["RAM"];ram=path_ram.read_bytes()
            eq=sum(x==y for x,y in zip(joined,ram[0xc100:0xc100+len(joined)]))
            proof.append({"second_rom":guest["id"] if s==7 else None,"route":rel(route),"memory":rel(path_ram),"F0F4_slot":ram[0xf0f4],"F0F5_flags":ram[0xf0f5],"payload_bytes_equal":eq})
    assert any(a["second_rom"] and a["F0F5_flags"]&1 and a["payload_bytes_equal"]==len(joined) for a in proof)
    assert any(not a["second_rom"] and not a["F0F5_flags"]&1 and a["payload_bytes_equal"]<len(joined) for a in proof)
    signatures=[raw[3*8192+0x1621:3*8192+0x1625],raw[3*8192+0x1625:3*8192+0x162b]]
    nes=[]
    for n in (i for i in roms if i["platform"]=="NES"):
        b=(ROOT/n["rom"]).read_bytes();assert b[:4]==b"NES\x1a"
        nes.append({"id":n["id"],"sha256":sha(b),"mapper":n["mapper"],"header_hex":b[:16].hex(),"payload_exact_offset":b.find(joined),"two_cartridge_signatures_exact_offsets":[b.find(sig) for sig in signatures]})
    dump(out/"segundo-cartucho.json",{"id":r["id"]+":mechanic:external-cartridge-graphics","name":"Importar gráficos do cartucho Nemesis 2 na segunda entrada do MSX",
          "rom_id":r["id"],"guest":guest["id"],"guest_sha256":guest["sha256"],"graphical_data":rel(path),"map":rel(base(r)/"Stages/Maps"/r["id"]/"stage-07.png"),
          "source_slots":{"probe_cpu":0xb599,"signature_cpu":0xb621,"bank":3,"signatures_hex":[s.hex() for s in signatures],"copy_dispatch_cpu":0x5ba5,"table_cpu":0x5bfe,"destination_cpu":0xc100},
          "descriptors":raw_files,"comparisons":proof,"NES_cartridges":nes,"scope":"Mecânica de identificar um segundo cartucho de jogo e consumir bytes de seus bancos durante a partida no hardware original do corpus. A identidade do terreno e de versões internas equivalentes da fase tem avaliação separada."})
if __name__=="__main__":main()
