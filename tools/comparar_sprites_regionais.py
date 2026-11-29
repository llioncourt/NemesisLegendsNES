"""Compara padrões, cores e posições dos sprites nas ROMs originais de NES."""
from collections import Counter

import numpy as np
from asset_nes_banked import u16, unpack_ppu
from asset_nes_classic import compose
from asset_rom import signed
from common import ROOT, base, corpus, dump, read, sha
from graphics import tiles_nes


# Uma cor por índice da PPU. Dessa forma dois códigos não se confundem pela conversão para RGB.
PPU_CODES = np.repeat(np.arange(64, dtype=np.uint8)[:, None], 3, axis=1)


def table(r, name):
    return read(base(r) / "AssetsROM" / r["id"] / ("index-" + name + ".json"))["assets"]


def graphics_packs(r, raw):
    start = r["prg_start"]
    prg = raw[start:start + r["prg_size"]]
    fixed = start + len(prg) - 0x10000
    decoder = prg.index(bytes.fromhex("8a4aa8b9"))
    banks = fixed + u16(prg, decoder + 4)
    pointers = fixed + u16(prg, decoder + 10)
    packs = {}
    for i in range(pointers - banks):
        bank = raw[banks + i] & 7
        base_offset = start + bank * 16384
        address = base_offset + (u16(raw, pointers + 2 * i) & 0x3fff)
        segments, size = unpack_ppu(raw, address, base_offset + 16384)
        patterns = [(d, data[:8192-d]) for d, data in segments if d < 8192]
        packs[i] = (address, size, patterns)
    stage_code = prg.index(bytes.fromhex("a2024a9002e8e8"))
    overlays = None if r["region"] == "Japan" else fixed + u16(prg, stage_code + 18)
    palettes = fixed + u16(prg, prg.index(bytes.fromhex("a017a21f8a2903")) - 9)
    stages = {}
    for stage in range(6):
        order = [1 + (stage & 1), 3]
        if overlays is not None and raw[overlays + stage]:
            order.append(raw[overlays + stage] // 2)
        order.append(4 + stage)
        graphics = bytearray(8192)
        for i in order:
            for dest, data in packs[i][2]:
                graphics[dest:dest+len(data)] = data
        pos = fixed + u16(raw, palettes + 2*stage)
        colours = np.full(16, 15, np.uint8)
        colours[np.arange(16) % 4 != 0] = list(raw[pos+12:pos+24])
        stages[stage + 1] = (tiles_nes(bytes(graphics)), colours)
    return stages, packs


def read_pose(raw, row, entry, classic):
    src, detail = entry["source"], entry["details"]
    pos, n = src["file_offset"], src["length"]
    data = raw[pos:pos+n]
    if classic:
        address = u16(raw, src["table_offset"])
        assert row["prg_start"] + address - 0x8000 == pos
        assert n == 1 + 4 * data[0]
        body = data[1:]
    elif detail["record"] < 128:
        assert n == 4
        t, a, v, c = data
        return [(-8, t, a, -8)] + ([(-8, v, c, 0)] if v or row["region"] == "Japan" else [])
    else:
        address = u16(raw, src["pointer_table_entry"])
        assert row["prg_start"] + 3*16384 + (address & 0x3fff) == pos
        flag = data[0]
        japan = row["region"] == "Japan"
        if (japan and flag == 0xfd) or (not japan and flag >= 128):
            assert n == 3
            return [(-8, data[1], data[2], -4)]
        prefix = 2 if japan and flag > 0xfd else 1
        assert n == prefix + 4 * data[prefix-1]
        body = data[prefix:]
    pieces = [(signed(y), t, a, signed(x)) for y, t, a, x in zip(*[iter(body)]*4)]
    if not classic and prefix == 2:
        pieces = [(-16-y, t, a ^ 128, x) for y, t, a, x in pieces]
    return pieces


def drawing(pieces, bank, palette):
    image = compose(pieces, bank, palette, PPU_CODES)
    box = image.getchannel("A").getbbox()
    if box is None:
        return None
    pixels = np.array(image.crop(box))
    colours = np.where(pixels[:, :, 3] != 0, pixels[:, :, 0], 255).astype(np.uint8)
    origin = (min(x for y,t,a,x in pieces) + box[0], min(y for y,t,a,x in pieces) + box[1])
    return origin, (box[2]-box[0], box[3]-box[1]), sha(colours.tobytes())


def inspect(row):
    raw = (ROOT / row["rom"]).read_bytes()
    if sha(raw) != row["sha256"] or raw[:4] != b"NES\x1a":
        raise ValueError(row["rom"])
    info = {"rom": row["rom"], "name": row["name"], "sha256": row["sha256"]}
    if row["game"] == "gradius2":
        return info, {}, {}
    classic = row["game"] == "gradius"
    entries = table(row, "cnrom" if classic else "bancos")
    if classic:
        start = row["chr_start"]
        patterns = {i: raw[start+i*8192:start+(i+1)*8192] for i in range(row["chr_size"]//8192)}
        banks = {i: tiles_nes(data) for i, data in patterns.items()}
        info["chr_sha256"] = sha(raw[start:start+row["chr_size"]])
        cycle = next(a for a in table(row, "animacoes") if a["role"] == "pickup.cycle" and "/estado-6-chr-0" in a["id"])
        src = cycle["source"]
        offset = src["selector_file"]
        info["equipamento"] = {"selector_offset": offset, "bytes": raw[offset:offset+src["length"]].hex(" ")}
    else:
        stages, packs = graphics_packs(row, raw)
        info["paletas_de_sprite_por_fase"] = {stage: colours.tolist() for stage, (_, colours) in stages.items()}
        patterns = {i: tuple(parts) for i, (_, _, parts) in packs.items()}
        info["pacotes"] = [{"id": i, "offset": off, "length": size, "destinations": [
            {"ppu": dest, "length": len(data), "sha256": sha(data)} for dest, data in parts]}
            for i, (off, size, parts) in packs.items()]
        serpent = next(a for a in table(row, "chefe-final") if a["role"] == "boss.final.serpent-path")
        offset = serpent["source"]["segment_count"]["file_offset"]
        assert raw[offset] == 0xa9
        info["serpente"] = {"offset": offset, "bytes": raw[offset:offset+2].hex(" "), "partes": 1 + raw[offset+1]}
    poses = {}
    for entry in entries:
        det = entry.get("details", {})
        if "record" not in det or (not classic and entry["category"] != "metasprites"):
            continue
        pieces = read_pose(raw, row, entry, classic)
        assert pieces == [tuple(v) for v in det["parts_y_tile_attr_x"]], entry["id"]
        rec = det["record"]
        if classic:
            offset = entry["source"]["palette"]["file_offset"] + 2
            pal = np.frombuffer(raw[offset:offset+16], np.uint8)
            contexts = [(i, banks[i], pal) for i in det["banks"]]
        else:
            stage = det["stage"]
            contexts = [(stage, *stages[stage])]
        for context, bank, pal in contexts:
            key = (context, rec)
            assert key not in poses
            poses[key] = (drawing(pieces, bank, pal), tuple(pieces), entry["source"]["file_offset"], entry["file"])
    if classic:
        assert all({s for s,r in poses if r == rec} == banks.keys() for rec in {r for s,r in poses})
        info["equipamento"]["imagens"] = [
            {"ficha": rec, "offset": poses[0,rec][2], "arquivo": poses[0,rec][3]}
            for rec in sorted(set(bytes.fromhex(info["equipamento"]["bytes"])) - {0})]
    info["fichas_por_contexto"] = dict(sorted(Counter(c for c,r in poses).items()))
    return info, poses, patterns


def compare(base_row, other_row):
    left, lposes, lpatterns = base_row
    right, rposes, rpatterns = other_row
    common_keys = lposes.keys() & rposes.keys()
    different = []
    for key in sorted(common_keys):
        lpic, lparts, loffset, lfile = lposes[key]
        rpic, rparts, roffset, rfile = rposes[key]
        if lpic != rpic or lparts != rparts:
            different.append({"contexto": key[0], "ficha": key[1], "pose_diferente": lpic != rpic,
                "composicao_diferente": lparts != rparts, "offsets": [loffset, roffset], "imagens": [lfile, rfile]})
    return {"referencia": left["name"], "edicao": right["name"],
            "fichas_em_comum": len(common_keys), "poses_com_pixels_ou_ancora_diferentes": sum(e["pose_diferente"] for e in different),
            "composicoes_diferentes": sum(e["composicao_diferente"] for e in different), "diferencas": different,
            "so_na_referencia": sorted(lposes.keys() - rposes.keys()), "so_na_edicao": sorted(rposes.keys() - lposes.keys()),
            "bancos_ou_pacotes_com_graficos_diferentes": [i for i in sorted(lpatterns.keys() | rpatterns.keys()) if lpatterns.get(i) != rpatterns.get(i)]}


def main():
    groups = {}
    for row in corpus():
        if row["platform"] == "NES":
            groups.setdefault(row["game"], []).append(inspect(row))
    report = {"escopo": "Contexto = banco CHR em Gradius ou fase em Life Force. Posições, prioridades, espelhos e cores nativas da PPU. As fichas de fase usam os bancos e as paletas iniciais; há também comparação de todos os pacotes gráficos do carregador de Life Force. O resultado não atesta todas as seleções condicionais pelo código.",
              "roms": [v[0] for values in groups.values() for v in values], "comparacoes": []}
    for game, group in groups.items():
        if len(group) < 2:
            continue
        ref = next(v for v in group if v[0]["name"].endswith("(USA)"))
        report["comparacoes"].extend(compare(ref, v) for v in group if v is not ref)
    dump(ROOT / "Comparacao" / "sprites-regionais-nes.json", report)
    for result in report["comparacoes"]:
        print(result["edicao"], result["fichas_em_comum"], result["poses_com_pixels_ou_ancora_diferentes"], len(result["so_na_edicao"]))


if __name__ == "__main__":
    main()
