"""Salamander MSX. Naves individuais, nave combinada, escudo e destruição, a partir da ROM."""
import sys
from asset_animations import animate
from asset_rom import AssetBook, ROOT, corpus, msx_source, signed, tms_pose


def run():
    row = next(r for r in corpus() if r["platform"] == "MSX" and r["game"] == "salamander")
    book = AssetBook(row, "naves-duplas")
    sys.path.insert(0, str(ROOT / "vendor/msx-salamander/tools"))
    from dibuja import PALETA

    def offset(bank, address):
        return bank * 8192 + (address & 8191)

    def word(bank, address):
        pos = offset(bank, address)
        return int.from_bytes(book.raw[pos:pos+2], "little")

    def operand(bank, cpu, opcode):
        pos = offset(bank, cpu)
        assert book.raw[pos] == opcode
        return word(bank, cpu+1)

    def patch(cpu, displacement):
        pos = offset(2, cpu)
        assert book.raw[pos:pos+3] == bytes((0xfd, 0x36, displacement))
        return book.raw[pos+3]

    def make(record, count, slug, name, category, role, context, colour_changes=()):
        pos = offset(9, record)
        raw = book.raw[pos:pos+1+4*count]
        selector = raw[0]
        selector_pc = 0x6075 if count == 2 else 0x60af
        table = operand(1, selector_pc, 0x21) + (selector & 127)*count*2
        source = [msx_source(9, record, len(raw)), msx_source(1, selector_pc, 3),
                  msx_source(14, table, count*2), *context]
        colours = list(raw[4::4])
        for layer, cpu, displacement in colour_changes:
            colours[layer] = patch(cpu, displacement)
            source.append(msx_source(2, cpu, 4))
        parts = []
        for j in range(count):
            dy, dx, pattern, _ = raw[1+4*j:5+4*j]
            address = word(14, table+2*j)
            begin = offset(14,address)
            source.append(msx_source(14, address, 32))
            parts.append((signed(dx), signed(dy), book.raw[begin:begin+32], colours[j]))
        origin = [min(p[0] for p in parts), min(p[1] for p in parts)]
        return book.add(category, slug, name, tms_pose(parts, PALETA), source, role=role,
                        detail={"origin":origin, "pattern_selector":selector,
                                "parts_xy_colour":[[x,y,c] for x,y,pattern,c in parts]})

    for reader, first, total in ((0x8326,0,3), (0x832a,3,4), (0x832f,7,3), (0x8333,10,4)):
        table = operand(2, reader, 0x21)
        context = [msx_source(2, reader, 3), msx_source(2, 0x82a1, 0x2c), msx_source(2, 0x82e2, 0x12)]
        for k in range(total):
            pose = first+k
            rec = table+9*k
            make(rec, 2, f"postura-j2-{pose:02d}", f"Nave do jogador 2 · postura {pose+1}", "naves", "player.ship",
                 context+ [msx_source(2, 0x82e8, 12)], [(1,0x82f0,0x2f)])
            if total == 4:
                for player in (1,2):
                    make(rec, 2, f"escudo-piscando-j{player}-{pose:02d}",
                         f"Nave do jogador {player} · último ponto de escudo · postura {pose+1}", "naves", "player.shield",
                         context+[msx_source(2, 0x82f4, 0x15)], [(1,0x8304,0x2f)])

    for reader,axis,shield,total in ((0x83be,"horizontal",False,3),(0x83c8,"vertical",False,3),
                                     (0x83c2,"horizontal",True,4),(0x83cc,"vertical",True,4)):
        table = operand(2, reader, 0x21)
        context = [msx_source(2, reader, 3), msx_source(2, 0x834f, 0x4b), msx_source(2, 0x9837, 0x7e)]
        directions = ["reto","subida","descida","reto-b"] if axis == "horizontal" else ["reto","esquerda","direita","reto-b"]
        for k, direction in enumerate(directions[:total]):
            prefix = f"combinada-{axis}-{direction}"
            label = f"Nave combinada · {axis} · {direction}"
            if shield:
                prefix += "-escudo"
                label += " · com escudo"
            make(table+17*k, 4, prefix, label, "naves", "player.combined", context)
            if shield:
                make(table+17*k, 4, prefix+"-piscando", label+" · último ponto", "naves", "player.combined",
                     context+[msx_source(2, 0x839a, 0x19)], [(0,0x83aa,0x2b),(1,0x83ae,0x2f)])

    table = operand(2, 0x84f0, 0x21)
    death = []
    for k in range(4):
        death.append(make(table+17*k, 4, f"nave-explosao-{k+1}", f"Explosão da nave · quadro {k+1}",
                          "efeitos", "player.death.frame", [msx_source(2,0x84c2,0x3a)]))
    ticks = patch(0x84cf, 0x39)
    assert ticks == patch(0x84de, 0x39) == 4
    for rate in (50,60):
        png, origin = animate(death, round(ticks*1000/rate), False)
        book.add("animacoes", f"explosao-da-nave-{rate}hz", f"Explosão da nave · {rate} Hz", png,
                 {"frame_assets":[a["id"] for a in death], "timing":msx_source(2,0x84cf,0x1d)},
                 role="player.death", extension="png", detail={"origin":origin, "ticks_per_frame":[ticks]*4, "rate_hz":rate})
    book.finish()


if __name__ == "__main__":
    run()
