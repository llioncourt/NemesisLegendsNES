"""Telas RLE, pacotes de vídeo e letreiros das quatro edições de Gradius de NES."""
import struct


import numpy as np
from PIL import Image
from common import ROOT,base,corpus,dump,read,rel,sha,write
from graphics import nes_nt,palette_nes,read_state,tiles_nes

# Estes índices dependem do banco de caracteres. Em particular, 34 é P no
# título ocidental e é o algarismo 4 durante a partida.
ALPHA={0:" ",1:"G",2:"A",3:"M",4:"E",5:"O",6:"V",7:"R",8:"L",9:"Y",10:"S",
       11:"C",12:"T",13:"D",14:"K",15:"N",16:"H",17:"I",28:"U",29:"F",
       0x61:"©",0xbf:"9",0xc6:"B",0xd4:".,",0xd5:".",0x66:"P",**{0x30+k:str(k) for k in range(10)}}
TEXT_PACKETS={1:"menu",2:"menu",3:"menu",4:"direitos",28:"fim de jogo",29:"placar",34:"bônus",35:"letreiro",36:"letreiro",37:"letreiro",38:"letreiro"}
STRIPS={15:"SPEED UP",21:"MISSILE",22:"DOUBLE",23:"LASER",24:"OPTION",27:"?"}
TRANSLATIONS={"1 PLAYER":"1 JOGADOR","2 PLAYERS":"2 JOGADORES","PLAY SELECT":"SELEÇÃO DE MODO","1P GAME OVER":"1P FIM DE JOGO",
              "BONUS 100000":"BÔNUS 100000","HI":"RECORDE","SPEED UP":"AUMENTO DE VELOCIDADE","MISSILE":"MÍSSIL","DOUBLE":"TIRO DUPLO",
              "LASER":"LASER","OPTION":"SATÉLITE","?":"?","GRADIUS ONE":"GRADIUS UM","GRADIUS TEN":"GRADIUS DEZ","KONAMI ONE":"KONAMI UM",
              "KONAMI TEN":"KONAMI DEZ","LICENSED BY NINTENDO":"LICENCIADO PELA NINTENDO","LICENSED BY":"LICENCIADO POR"}

def word(prg,cpu):
    return struct.unpack_from("<H",prg,cpu-0x8000)[0]

def packet_bytes(prg,addr):
    end=addr
    while prg[end-0x8000] not in (0xff,0xfe):end+=1
    return prg[addr-0x8000:end-0x8000+1]

def packet_queue(raw,erase):
    out=bytearray();header=2
    for byte in raw:
        if byte in (0xfe,0xff):
            if byte==0xfe:out.append(0xff)
            break
        if byte==0xfd:
            out.extend((255,1));header=2
        else:
            out.append(byte if not erase or header else 0)
            header=max(0,header-1)
    return bytes(out)

def screen_data(prg,at):
    pointer=at;out=bytearray()
    while prg[pointer-0x8000]!=0x39:
        cmd=prg[pointer-0x8000]
        if cmd==0x34:
            length,value=prg[pointer-0x8000+1:pointer-0x8000+3];out.extend([value]*(length or 256));pointer+=3
        else:out.append(cmd);pointer+=1
    assert pointer-at<256
    return bytes(out),pointer-at+1

def source_text(tiles,alpha):
    return "".join(alpha[x] for x in tiles).strip()

def glyph_strip(ppu,state,ids,out):
    ofs=int(state["ppu.control.backgroundPatternAddr"]);patterns=tiles_nes(ppu[ofs:ofs+4096])
    pix=np.concatenate(patterns[list(ids)],axis=1)
    Image.fromarray(np.array([0,85,170,255],dtype=np.uint8)[pix]).save(out)
    return ofs

def process(r):
    rid=r['id'];b=base(r);rom=(ROOT/r['rom']).read_bytes();prg=rom[r['prg_start']:r['prg_start']+r['prg_size']]
    folder=b/'Text/Original'/rid/'gradius';outdir=b/'Graphics/UI'/rid/'gradius';outdir.mkdir(parents=True,exist_ok=True)
    validations=b/'Validation'/rid
    samples=sorted((validations/'partida').glob('*.ppu'))
    for sub in sorted(validations.glob('stage-*')):samples.extend(sorted(sub.glob('*.ppu')))
    diagnostic=[read(validations/name/'captura.json') for name in ('autoteste','autoteste-condicional')]
    samples.extend(ROOT/x['ppu'] for x in diagnostic)
    raw_samples={p:p.read_bytes() for p in samples}
    menu=validations/'partida/f000120.ppu';game=validations/'partida/f001200.ppu'
    states={p:read_state(p.with_suffix('.state')) for p in (menu,game)}
    font={p:{**ALPHA} for p in (menu,game)}
    if r['region']!='Japan':font[menu][0x34]='P'
    def entries(label,kind,ids,p,addr,origin,context,observations=True):
        nonlocal records
        ids=bytes(ids);start=0
        while start<len(ids) and ids[start]==0:start+=1
        ids=ids.strip(b'\0');a=addr+start if addr is not None else None
        image=outdir/(label+'.png');offset=glyph_strip(raw_samples[p],states[p],ids,image)
        pattern=raw_samples[p][offset:offset+4096];physical=rom.find(pattern,r['chr_start']);assert physical>=r['chr_start']
        seen=[]
        witness_addresses={}
        if observations:
            for sample,v in raw_samples.items():
                if v[offset:offset+4096]!=pattern:continue
                actual=a
                if a is None:
                    found=v.find(ids,0x2380,0x23c0)
                    actual=found if found>=0 else None
                if actual is not None and v[actual:actual+len(ids)]==ids:
                    key=rel(sample);seen.append(key);witness_addresses[key]=actual
        normalized=" ".join(kind.split())
        row={"id":rid+":letreiro:"+label,"rom_id":rid,"name":kind,"category":context,"tiles_hex":ids.hex(),"PPU_address":a,"offset":origin,"CHR_file_offset":physical,
             "glyph_offsets":[physical+x*16 for x in ids],"image":rel(image),"font_snapshot":rel(p),"font_PPU_address":offset,"runtime_witnesses":seen,"witness_PPU_addresses":witness_addresses,
             "source":"Tabela da ROM, decodificação no 6502 e glifos do banco CHR.","grayscale":"valores dos dois planos CHR preservados em cinza 0, 85, 170, 255"}
        records.append(row)
        translations.append({"id":row['id']+":pt-BR","original":row['id'],"language":"pt-BR","method":"tradução editorial desta análise",
                             "text":TRANSLATIONS.get(normalized,normalized.replace("TM AND","MARCA COMERCIAL E"))})
        return row
    records=[];packets=[];screens=[];translations=[];words=[]
    pc=prg.index(bytes.fromhex("859a0aaabd"))+0x8000;tab=word(prg,pc+5);i=tab;lo=0x10000
    while i<lo:
        pos=word(prg,i);lo=min(lo,pos);i+=2;idx=(i-tab)//2-1;raw=packet_bytes(prg,pos)
        packets.append(dict(index=idx,pointer_file=r['prg_start']+i-0x8000-2,source_file=r['prg_start']+pos-0x8000,source_cpu=pos,raw=raw.hex(),
                            queue_normal=packet_queue(raw,False).hex(),queue_erased=packet_queue(raw,True).hex()))
    assert i==lo and len(packets)==39
    for item in packets:
        idx=item['index'];raw=bytes.fromhex(item['raw']);start=item['source_file']
        if idx in TEXT_PACKETS:
            p=game if idx==28 else menu
            first=raw[:-1].split(b'\xfd')[0];ids=first[2:]
            if ids:entries(f'pacote-{idx:02d}',source_text(ids,font[p]),ids,p,int.from_bytes(first[:2],"big"),start,TEXT_PACKETS[idx])
        if idx in STRIPS:
            ids=raw[2:-1] if idx==15 else raw[:-1]
            entries(f'barra-{idx:02d}',STRIPS[idx],ids,game,int.from_bytes(raw[:2],"big") if idx==15 else None,start,"indicador de equipamento")
    start=prg.index(bytes.fromhex('a202d002a200bd'))+0x8000;screen_tab=word(prg,start+7)
    decode_pc=prg.index(bytes.fromhex('a000b199c934f00bc939'))+0x8000
    for which,p in enumerate((game,menu)):
        listat=word(prg,screen_tab+2*which);chunks=[];allbytes=bytearray()
        for z in range(6):
            pt=word(prg,listat+z*2);block,n=screen_data(prg,pt);chunks.append(dict(pointer=pt,input_bytes=n,out_bytes=len(block),out_offset=len(allbytes)));allbytes.extend(block)
        assert len(allbytes)==(1024 if which else 2304)
        label='titulo' if which else 'entrada';f=outdir/(label+'.nam');write(f,bytes(allbytes));ppu=bytearray(raw_samples[p])
        for i,x in enumerate(allbytes):ppu[0x2000+i]=x
        if which:
            for y in range(30):
                ids=allbytes[32*y:32*y+32];alpha=font[menu]
                if not any(ids) or any(k not in alpha for k in ids):continue
                msg=source_text(ids,alpha)
                if len(msg)>5:entries(f'titulo-{y:02d}',msg,ids,menu,0x2000+32*y,r['prg_start']+listat-0x8000,'direitos na tela de título')
        pic=outdir/(label+'.png');Image.fromarray(nes_nt(ppu,states[p],palette_nes(),0)).save(pic)
        expected=bytes(allbytes[:960]);v=raw_samples[p]
        equal=[j for j,x in enumerate(expected) if x and x==v[0x2000+j]]
        composite=None
        if which:
            for idx in (4,3,2,1):
                packet=bytes.fromhex(packets[idx]['raw']);dest=int.from_bytes(packet[:2],"big");ppu[dest:dest+len(packet)-3]=packet[2:-1]
            if r["region"]=="Japan":
                packet=bytes.fromhex(packets[29]['raw']);dest=int.from_bytes(packet[:2],"big")
                ram=p.with_suffix('.ram').read_bytes()
                bcd=bytes(reversed(ram[0x7e0:0x7e3]))
                digits=bytes(0x30+(v>>shift&15) for v in bcd for shift in (4,0))+bytes([0x30])
                name=packet[2:-1]+digits;ppu[dest:dest+len(name)]=name
            assert ppu[0x2000:0x2400]==raw_samples[p][0x2000:0x2400]
            view=outdir/'titulo-com-menu.png';Image.fromarray(nes_nt(ppu,states[p],palette_nes(),0)).save(view)
            complete=outdir/'titulo-com-menu.nam';write(complete,bytes(ppu[0x2000:0x2400]))
            composite={"data":rel(complete),"image":rel(view),"nametable_exact_bytes":1024,"snapshot":rel(p),"packets":[4,3,2,1]+([29] if r['region']=='Japan' else []),
                       "BCD_RAM_offsets":[0x7e0,0x7e1,0x7e2] if r['region']=='Japan' else []}
        screens.append(dict(label=label,composite=composite,pointer_table_cpu=listat,lookup_file=r['prg_start']+screen_tab-0x8000+2*which,chunks=chunks,data=rel(f),sha256=sha(allbytes),
                            image=rel(pic),runtime=rel(p),nonzero_cells_checked=len([x for x in expected if x]),nonzero_cells_equal=equal,overlay="A tela base precede a transferência dos letreiros e o desenho de sprites."))
    expected_cpu=diagnostic[0]["CPU"]["EXPECTED"];expected=struct.unpack_from("<2H",prg,expected_cpu-0x8000)
    computed=[sum(prg)&65535,sum(rom[r["chr_start"]:r["chr_start"]+r["chr_size"]])&65535]
    hidden={"id":rid+":secret:autoteste","rom_id":rid,"name":"Autoteste de PRG e CHR no reset","offset":r["prg_start"]+expected_cpu-0x8000,
            "expected_PRG_CHR":list(expected),"sums_PRG_CHR":computed,"control":diagnostic[0]["controls"],"natural_run":rel(validations/"autoteste/captura.json"),
            "conditional_run":rel(validations/"autoteste-condicional/captura.json"),"image":diagnostic[0]["image"],"method":"As somas de todos os bytes de PRG e CHR, módulo 65536, foram recalculadas antes de confrontar os dois resultados do cartucho."}
    dump(b/"HiddenContent"/rid/"autoteste.json",[hidden])
    # A unidade semântica aqui é a palavra no menu. A linha-mãe preserva o espaçamento original.
    for target in ("PLAYER","PLAYERS","SELECT","KONAMI"):
        available=[row for row in records if target in row["name"].split() and row["category"] in ("menu","direitos","direitos na tela de título") and row["runtime_witnesses"]]
        if not available:continue
        row=available[0]
        words.append(dict(id=rid+":ui-packet-word:"+target.lower(),name=target,rom_id=rid,source=row["offset"],parent_text=row["id"],image=row["image"],
                          glyph_bytes=row["tiles_hex"],observations=[{"ppu":p} for p in row["runtime_witnesses"]]))
    dump(folder/'pacotes.json',{"rom_id":rid,"sha256":r["sha256"],"copier_cpu":pc,"packet_table_cpu":tab,"screen_decoder_cpu":decode_pc,"packets":packets,"screens":screens})
    dump(folder/'letreiros.json',records);dump(folder/'palavras.json',words);dump(b/'Text/Translations'/rid/'letreiros-pt-BR.json',translations)
    print(r['name'],len(packets),len(records),len(words),flush=True)
if __name__=="__main__":
    for r in corpus():
        if r['platform']=='NES' and r['game']=='gradius':process(r)
