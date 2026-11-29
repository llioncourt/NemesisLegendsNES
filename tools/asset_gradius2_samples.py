"""Amostras de um bit do canal DMC do Gradius II para Famicom, lidas da PRG."""
import array
import io
import sys
import wave
from fractions import Fraction
from asset_rom import AssetBook, corpus
from cartridge_audio_layout import layout


PERIOD_NTSC = (428,380,340,320,286,254,226,214,190,160,142,128,106,85,72,54)


def run():
    row=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2")
    book=AssetBook(row,"amostras-dmc")
    image,config=layout(row)
    def physical(cpu):
        return config["source_offsets"][(cpu-0x8000)//8192]+(cpu&8191)
    def word(cpu):
        return int.from_bytes(book.raw[physical(cpu):physical(cpu)+2],"little")
    def byte(cpu):
        return book.raw[physical(cpu)]
    table=word(0x85f0)
    assert [word(at) for at in (0x85f0,0x85f6,0x85fc,0x8602)]==list(range(table,table+4))
    assert [word(at) for at in (0x85f3,0x85f9,0x85ff,0x8605)]==list(range(0x4010,0x4014))
    request0=byte(0x85c5)
    descriptor=word(0x8001)+3*request0
    equipment_table=row["prg_start"]+(0x9fc2&8191)
    purchases=book.raw[equipment_table:equipment_table+6]
    assert list(purchases)==list(range(0x8d,0x93))
    roles=("Speed Up","Missile","Double","Laser","Option","escudo")
    index=0
    while byte(descriptor+3*index)==6 and word(descriptor+3*index+1)==table+4*index:
        base=table+4*index
        control,initial,address,length=(byte(base+i) for i in range(4))
        assert not (control&0xc0) and initial<=127
        start_cpu=0xc000+64*address
        remaining=16*length+1
        cpu=start_cpu
        payload=bytearray()
        spans=[]
        while remaining:
            n=min(remaining,8192-(cpu&8191))
            offset=physical(cpu)
            payload.extend(book.raw[offset:offset+n])
            spans.append([offset,n])
            remaining-=n
            cpu=(cpu+n)&0xffff
            if cpu<0x8000:
                cpu+=0x8000
        request=request0+index
        context="Amostra DMC"
        source={"file_ranges_offset_length":spans,"parameter_file":physical(base),"parameter_cpu":base,
                "descriptor_file":physical(descriptor+3*index),"driver_register_writes_file":physical(0x85ef),
                "request_dispatch_file":physical(0x803d),"fixed_prg_windows":config["bank_numbers"][2:]}
        if request in purchases:
            slot=purchases.index(request)
            context="Som ao selecionar "+roles[slot]
            source["equipment_request_file"]=equipment_table+slot
            source["equipment_dispatch_file"]=row["prg_start"]+0x1fa8
        elif index<5:
            source["sequencer_trigger_file"]=physical(0x8616+index)
        key=f"dmc-{request:02x}"
        exact_rate=Fraction(39375000,22*PERIOD_NTSC[control&15])
        details={"request":request,"registers_4010_through_4013":[control,initial,address,length],"cpu_start":start_cpu,
                 "bit_order":"LSB primeiro","rate_exact_hz":str(exact_rate),"payload_bytes":len(payload),
                 "lookup":"descritor de canal 6 e tabela usada pelas escritas nos quatro registradores do DMC"}
        item=book.add("audio-nativo",key,context+f" · dados DMC 0x{request:02X}",bytes(payload),source,
                      role="audio.sample.native",group=key,extension="dmc",detail=details)
        levels=array.array("h")
        level=initial
        for value in payload:
            for bit in range(8):
                if value&(1<<bit):
                    if level<=125:
                        level+=2
                elif level>=2:
                    level-=2
                levels.append((level-64)*512)
        if sys.byteorder!="little":
            levels.byteswap()
        stream=io.BytesIO()
        with wave.open(stream,"wb") as sound:
            sound.setparams((1,2,round(exact_rate),0,"NONE","NONE"))
            sound.writeframes(levels.tobytes())
        book.add("audio",key,context+f" · DMC 0x{request:02X}",stream.getvalue(),{**source,"native_asset":item["id"]},
                 role="audio.sample.dmc",group=key,extension="wav",
                 detail={**details,"render":"níveis do canal DMC isolado, antes da mistura com os outros canais da APU"})
        index+=1
    assert index==14
    book.finish()


if __name__=="__main__":
    run()
