"""Mede a guarda articulada e o corpo da esfera na fortaleza de quatro revisões de Salamander."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import io
import struct
import numpy as np
from PIL import Image, ImageDraw
from arena_roles import matching_sprite_pieces
from arena_wave import trace
from cartridge_terrain import Layout
from common import ROOT, base, corpus, dump, read, rel, sha
from encounters import frames
from msx_arena_trigger import run as msx_entry
from world_events import settings


def measure(r, msx):
    d = base(r) / "Validation" / r["id"] / "arena-wave-06"
    captures = {c: read(d / c / "capture.json") for c in ("controle", "bloqueio")}
    anchor = captures["controle"]["frame"]
    assert anchor == captures["bloqueio"]["frame"]
    wire = {c: list(frames(ROOT / v["wire"])) for c, v in captures.items()}
    a, b = wire["controle"], wire["bloqueio"]
    assert a[0][1:7] == b[0][1:7] and a[0][7] == b[0][7]
    assert [f[1] for f in a] == [f[1] for f in b]
    z = settings(Layout(r, 5))
    samples = (512, 1024, 1536, 2048, 3072, 3840)
    plates = (512, 1536, 2048, 3840)
    panel = Image.new("RGB", (1024, 432), (18, 25, 32))
    draw = ImageDraw.Draw(panel)
    stats = []
    for n, (condition, records) in enumerate(wire.items()):
        for f in records:
            tick = f[1] - anchor
            if tick not in (*samples, 0):
                continue
            im = Image.open(io.BytesIO(f[7])).convert("RGB")
            pixels = np.asarray(im, dtype=int)
            # The interior of the round boss has red vascular tissue in both runs.
            red, green, blue = pixels[28:119, 81:176].transpose(2, 0, 1)
            tissue = (red > 70) & (red > green + 30) & (red > blue + 25)
            templates = {(0xe2, 3), (0xe6, 2)}
            pieces = [(slot, x, y + 1) for slot, (y, tile, attr, x) in enumerate(struct.iter_unpack("BBBB", f[6]))
                      if (tile, attr & 3) in templates and 5 < y < 190]
            slots = [[slot, f[4][z["TYPE"] + slot]] for slot in range(17) if f[4][z["ACTIVE"] + slot]
                     and f[4][z["TYPE"] + slot] in (0x62, 0x65, 0x66)]
            stats.append(dict(frame=f[1], tick=tick, condition=condition, sphere_tissue_pixels=int(tissue.sum()),
                              slots=slots, oam_parts=pieces, exact_visible_pieces=matching_sprite_pieces(f, im, templates),
                              wire_offset=f[0], png_sha256=sha(f[7])))
            if tick in plates:
                x = plates.index(tick)*256
                y = n*216
                panel.paste(im.crop((0, 0, 256, 198)), (x, y+18))
                draw.text((x+4, y+1), ("Controle" if n == 0 else "Alocação suprimida") + f"  +{tick}", fill="#dcebee")
    control = [s for s in stats if s["tick"] and s["condition"] == "controle"]
    block = [s for s in stats if s["tick"] and s["condition"] == "bloqueio"]
    assert len(control) == len(block) == len(samples)
    assert all(t["sphere_tissue_pixels"] > 1750 for t in control + block)
    assert all(len(t["oam_parts"]) >= 6 and any(k == 0x66 for slot, k in t["slots"]) for t in control)
    assert not any(t["oam_parts"] or t["slots"] for t in block)
    assert any(t["exact_visible_pieces"] for t in control)
    panel.save(d / "comparacao.png")
    entry = base(msx) / "Validation" / msx["id"] / "arena-entry-06/proof.json"
    source = read(entry)
    assert source["actual_openMSX"] and source["native_gate_boss_leg"] == [[0, 0, 0], [1, 7, 1]]
    proof = dict(rom_id=r["id"], stage=6, sha256=r["sha256"], nes=captures["controle"]["wave"], msx=source["id"],
                 role="guarda segmentada da esfera na fortaleza", classification="UNCERTAIN",
                 reason="O tipo 66 cria a guarda segmentada. O olho e o corpo esférico continuam visíveis ao suprimir a onda. O gatilho Z80 confirma a entrada da esfera no MSX. As amostras de MSX ainda não identificam a guarda móvel como contraparte.",
                 MSX_activation=rel(entry), plate=rel(d/"comparacao.png"), differential_test=rel(d/"role.json"),
                 control=captures["controle"]["wire"], blocked=captures["bloqueio"]["wire"], same_pretrigger_state=True, frames=stats)
    dump(d/"role.json", proof)
    return proof


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=4)
    args=p.parse_args()
    rs=corpus()
    nes=[r for r in rs if r["platform"] == "NES" and r["game"] == "salamander"]
    msx=next(r for r in rs if r["platform"] == "MSX" and r["game"] == "salamander")
    msx_entry(msx, 6)
    with ThreadPoolExecutor(args.jobs) as ex:
        list(ex.map(trace, [(r, 5, b) for r in nes for b in (False, True)]))
    proofs=[measure(r,msx) for r in nes]
    dump(ROOT/"Comparacao/guarda-da-fortaleza.json", proofs)
    print([(v["rom_id"], v["classification"]) for v in proofs], flush=True)


if __name__ == "__main__":
    main()

