"""Reconstrói chefes desenhados no plano de fundo e a revelação do cérebro a partir da PRG/CHR."""
import io
import sys
from functools import lru_cache
import numpy as np
from PIL import Image
from asset_rom import AssetBook, ROOT, corpus, read
from asset_nes_banked import u16, unpack_ppu
from cartridge_terrain import Layout
from graphics import palette_nes, tiles_nes


def palette_and_chr(book, stage, at_scroll=None):
    entries = read(book.root / "index-bancos.json")["assets"]
    stage_map = next(a for a in entries if a["category"] == "mapas" and a["group"] == str(stage))
    source = stage_map["source"]
    graphics = source["chr"]
    raw = book.raw
    pal = np.full(32, 15, np.uint8)
    p = source["palette_file"]
    pal[np.arange(32) % 4 != 0] = np.frombuffer(raw[p:p+24], np.uint8)
    patterns = bytearray(8192)
    changes = []
    if "physical_banks_1k" in graphics:
        banks = graphics["physical_banks_1k"]
        if at_scroll is not None:
            for event in read(book.root / "eventos-graficos" / f"fase-{stage}.json"):
                if at_scroll <= event["after_scroll_pixel"]:
                    break
                for c in event["changes"]:
                    q = c["table_file"]
                    if c["op"] == "chr":
                        banks = list(raw[q:q+8])
                        assert banks == c["banks"]
                    else:
                        index = raw[q]
                        assert [index, *raw[q+1:q+4]] == [c["index"], *c["colours"]]
                        pal[index:index+3] = list(raw[q+1:q+4])
                    changes.append(c)
        for j, bank in enumerate(banks):
            q = graphics["chr_start"] + 1024*bank
            patterns[1024*j:1024*j+1024] = raw[q:q+1024]
    else:
        for stream in graphics["streams"]:
            q = stream["file_offset"]
            chunks, n = unpack_ppu(raw, q, q+stream["length"])
            assert n == stream["length"]
            for dest, data in chunks:
                if dest < 8192:
                    data = data[:8192-dest]
                    patterns[dest:dest+len(data)] = data
    return patterns, pal, {"map":stage_map["id"], "palette_file":p, "chr":graphics, "scroll_changes":changes}


@lru_cache(maxsize=1)
def display_colours():
    return palette_nes().tobytes()+bytes((0,0,0))


def tile_picture(ids, attrs, valid, patterns, pal, isolate):
    pix = tiles_nes(patterns[4096:8192])[ids]
    idx = np.where(pix, pal[4*attrs[:,:,None,None] + pix], pal[0])
    opacity = valid[:,:,None,None] & ((pix != 0) if isolate else np.ones_like(pix, bool))
    h, w = ids.shape
    samples = np.where(opacity, idx, 64).transpose(0,2,1,3).reshape(h*8, w*8).astype(np.uint8)
    image = Image.frombytes("P", (w*8, h*8), samples.tobytes())
    image.putpalette(display_colours())
    image.info["transparency"] = 64
    return image


def crop_grid(grid, mask):
    y, x = np.where(mask)
    box = (int(x.min()), int(y.min()), int(x.max()+1), int(y.max()+1))
    l,t,r,b = box
    return (grid[0][t:b,l:r], grid[1][t:b,l:r], mask[t:b,l:r]), box


def brain(book, layout, page, order, patterns, pal, base_source):
    raw = book.raw
    masks = bytes.fromhex("7fbfdfeff7fbfdfe8040201008040201")
    assert raw.count(masks) == 1
    m = raw.index(masks)
    start = m - 0xe7
    bank = (m-book.row["prg_start"])//16384
    to_file = lambda cpu: book.row["prg_start"] + bank*16384 + (cpu&16383)
    cpu = 0x8000 + (m-book.row["prg_start"])%16384
    assert raw[start:start+5] == bytes.fromhex("a904850f20")
    assert to_file(u16(raw,start+5)) == start+59 and raw[m-41:m-38] == bytes((0xb9,cpu&255,cpu>>8))
    assert to_file(u16(raw,m-31)) == m+8 and to_file(u16(raw,m-88)) == m+16
    pulse, cut, first, limit, wall = (raw[start+k] for k in (1,14,18,25,35))
    step, mod, sweeps = (raw[start+k] for k in (44,46,57))
    assert (pulse,cut,first,limit,wall,step,mod,sweeps) == (4,0x30,0xa0,0xc7,0x2c,19,63,64)
    blank = to_file(u16(raw,m+16))
    body = to_file(u16(raw,m+18))
    assert not any(raw[blank:blank+16])
    generated = list(range(wall,cut)) + list(range(first,limit))
    grid = layout.render_page(page)
    ids, attrs, valid = grid[0], grid[1], grid[2].astype(bool)
    body_mask = (ids >= first) & (ids < limit) & valid
    assert set(map(int,ids[body_mask])) == set(range(first,limit)) and int(body_mask.sum()) == 86
    body_grid, box = crop_grid(grid,body_mask)
    seq = list(layout.seq)
    assert seq.count(page)==1 and seq.index(page)==order
    call = bytes((0x20,(0x8000+(start-book.row["prg_start"])%16384)&255, (0x8000+(start-book.row["prg_start"])%16384)>>8,0x90))
    assert raw[book.row["prg_start"]+bank*16384:book.row["prg_start"]+(bank+1)*16384].count(call) == 1
    src = dict(base_source, stage=1, native_page=page, order_file=layout.offset(layout.order)+order,
               page_table_file=layout.offset(layout.layout), block_table_file=layout.offset(layout.meta),
               stage_update_file=raw.index(call,book.row["prg_start"]+bank*16384), reveal_file=start,
               mask_file=m, pattern_pointers_file=m+16, wall_source={"file_offset":blank,"length":16},
               brain_source={"file_offset":body,"length":16*(limit-first)})
    hz = 50 if book.row["region"]=="Europe" else 60
    images = []
    ticks = []
    stages = []
    updates = []
    def capture(tick):
        image = tile_picture(ids,attrs,valid,patterns,pal,False)
        if not images or images[-1].tobytes()!=image.tobytes():
            images.append(image)
            ticks.append(tick)
        return image
    capture(0)
    phase = 0
    tick = 0
    for sweep in range(sweeps):
        row, bit = divmod(phase,8)
        clear, mask = raw[m+bit], raw[m+8+bit]
        assert clear ^ mask == 255
        for begin in range(0,len(generated),pulse):
            batch = generated[begin:begin+pulse]
            for tile in batch:
                dest = 4096 + 16*tile + row
                q = (body+16*(tile-first) if tile >= first else blank) + row
                for plane in (0,8):
                    patterns[dest+plane] = (patterns[dest+plane]&clear) | (raw[q+plane]&mask)
            tick += 1
            updates.append([phase,batch])
            current = capture(tick)
        phase = (phase + step) & mod
        if (sweep+1) % 16 == 0:
            stages.append((sweep+1,tick,current.copy()))
    assert phase==0 and tick==704 and len({p for p,_ in updates})==64
    assert all(patterns[4096+16*t:4112+16*t] == raw[(body+16*(t-first) if t>=first else blank): (body+16*(t-first) if t>=first else blank)+16] for t in generated)
    book.add("arenas","fase-1-cerebro-inicio","Cérebro · arena antes da revelação",images[0],src,role="boss.reveal.arena")
    for sweep,tick_no,img in stages:
        book.add("arenas",f"fase-1-cerebro-passo-{sweep:02d}",f"Cérebro · {sweep} de 64 passagens",img,src,role="boss.reveal.arena",
                 detail={"sweeps":sweep,"native_updates":tick_no})
    one = tile_picture(*body_grid,patterns,pal,True)
    book.add("chefes","fase-1-cerebro","Cérebro da primeira fase · corpo revelado",one,src,role="boss.brain.background",
             detail={"stage":1,"box_tiles":box,"used_cells":int(body_mask.sum()),"patterns":limit-first,"scope":"corpo no plano de fundo"})
    trace = book.add("sequencias-chefes","fase-1-cerebro","Cérebro · ordem das escritas nos dois planos de CHR",
        {"columns":["bit_position","native_tiles"],"updates":updates,"visible_start_ticks":ticks,"reference_hz":hz,"final_tick":tick},
        src,role="boss.reveal.sequence")
    bound = ticks+[tick+1]
    millis = [round(1000*b/hz)-round(1000*a/hz) for a,b in zip(bound,bound[1:])]
    out = io.BytesIO()
    images[0].save(out,"PNG",save_all=True,append_images=images[1:],duration=millis,loop=1,disposal=0,blend=0,
                   transparency=64,optimize=False,compress_level=5)
    book.add("animacoes","fase-1-nascimento-do-cerebro","Primeira fase · nascimento do cérebro na arena",out.getvalue(),
             dict(src,sequence_asset=trace["id"]),extension="png",role="boss.reveal.animation",
             detail={"sweeps":sweeps,"updates":tick,"distinct_transitions":len(images)-1,"reference_hz":hz,
                     "tile_pixel_writes":sum(len(a) for p,a in updates),"duration_ms":sum(millis),
                     "scope":"atualizações do plano de fundo desde a primeira chamada à rotina até o último pixel"})


def run(row):
    book = AssetBook(row,"chefes-de-fundo")
    if row["game"] == "gradius2":
        groups = {5:[(1,"big-core","Big Core"),(2,"cerebro","Cérebro"),(3,"casco","Casco com torres"),
                     (4,"esfera","Esfera vermelha com tentáculos"),(5,"anel","Chefe anelar")]}
    else:
        groups = {1:[(19,"cerebro","Cérebro")],2:[(1,"nucleo","Núcleo da segunda fase")],
                  3:[(3,"dragao","Cabeça do dragão de fogo")],4:[(1,"mascara","Máscara da quarta fase")]}
    for stage,entries in groups.items():
        layout = Layout(row,stage-1)
        empty = layout.render_page(0)
        for page,key,label in entries:
            order = list(layout.seq).index(page)
            grid = layout.render_page(page)
            if stage==1 and row["game"]=="salamander":
                patterns,pal,src = palette_and_chr(book,stage)
                brain(book,layout,page,order,patterns,pal,src)
                continue
            mask = (grid[0]!=empty[0]) & grid[2].astype(bool) & (grid[0]!=0)
            cropped,box = crop_grid(grid,mask)
            left,right = order*256+8*box[0], order*256+8*box[2]-1
            patterns,pal,src = palette_and_chr(book,stage,left)
            if row["game"]=="gradius2":
                last,final,other_src = palette_and_chr(book,stage,right)
                assert patterns==last and np.array_equal(pal,final)
            img = tile_picture(*cropped,patterns,pal,True)
            assert img.convert("RGBA").getchannel("A").getbbox()
            source = dict(src,order_file=layout.offset(layout.order)+order,page_table_file=layout.offset(layout.layout),
                          block_table_file=layout.offset(layout.meta),attributes_file=layout.offset(layout.attr),
                          native_page=page,page_position=order,first_world_pixel=left,last_world_pixel=right)
            details = {"stage":stage,"native_page":page,"box_tiles":box,"used_cells":int(mask.sum()),
                       "scope":"camada de cenário do chefe isolada sobre transparência", "tile_ids":cropped[0].tolist(),
                       "attribute_indices":cropped[1].tolist(),"cell_mask":cropped[2].astype(int).tolist()}
            book.add("chefes",f"fase-{stage}-{key}",f"Fase {stage} · {label}",img,source,role="boss.static.background",detail=details)
            if stage==3 and row["game"]=="salamander":
                from asset_dragon_mouth import dragon
                dragon(book,layout,page,grid,patterns,pal,source)
    book.finish()


if __name__ == "__main__":
    for entry in corpus():
        if entry["platform"]=="NES" and entry["game"]!="gradius" and (len(sys.argv)==1 or sys.argv[1] in entry["id"]):
            run(entry)

