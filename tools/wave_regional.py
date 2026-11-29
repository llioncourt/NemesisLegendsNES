"""Alinha roteiros de duas edições do mesmo cartucho e conserva somente âncoras obrigatórias."""
from collections import Counter, defaultdict
from itertools import combinations
from common import ROOT, corpus, dump, read
from catalog import csvfile


def signature(row):
    return (row["scroll_px"], row["axis"], row["mode"], tuple(row["record"]),
            tuple(tuple(x) for x in row["controlled_members"]), row["full_slots_births"])


def prefix_lengths(a, b):
    matrix = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i, value in enumerate(a, 1):
        prior, line = matrix[i - 1], matrix[i]
        for j, other in enumerate(b, 1):
            line[j] = prior[j - 1] + 1 if value == other else max(prior[j], line[j - 1])
    return matrix


def mandatory_edges(left, right):
    pre = prefix_lengths(left, right)
    reverse = prefix_lengths(left[::-1], right[::-1])
    length = pre[-1][-1]
    choices = defaultdict(list)
    for i, value in enumerate(left):
        for j, other in enumerate(right):
            rank = pre[i][j] + 1
            if value == other and rank + reverse[len(left) - i - 1][len(right) - j - 1] == length:
                choices[rank].append((i, j))
    assert len(choices) == length
    return [choices[k][0] for k in range(1, length + 1) if len(choices[k]) == 1], length


def geometry(row):
    members = row["controlled_members"]
    if row["mode"] != "banked" or not members:
        return ("exact", signature(row))
    data = row["record"]
    return (row["scroll_px"], row["axis"], row["type"], row["full_slots_births"],
            tuple(data[:2]), tuple(data[3::2]), tuple((v - data[2]) % 256 for v in data[2::2]),
            tuple((slot, kind, (x - members[0][2]) % 256, (y - members[0][3]) % 256, state, variant)
                  for slot, kind, x, y, state, variant in members))


def anchor(row, other, kind):
    return {"kind": kind, "left": [row["id"]], "right": [other["id"]]}


def remaining(x, y, before, after):
    if not x and not y:
        return []
    if not x or not y:
        case = "somente_no_roteiro_esquerdo" if x else "somente_no_roteiro_direito"
    elif len(x) == len(y) == 1 and x[0]["scroll_px"] == y[0]["scroll_px"] and x[0]["axis"] == y[0]["axis"]:
        case = "registro_variante_na_mesma_posicao"
    elif len(x) == len(y) == 1 and x[0]["mode"] == y[0]["mode"] == "banked" and x[0]["record"][1:] == y[0]["record"][1:] and x[0]["controlled_members"] == y[0]["controlled_members"] and abs(x[0]["scroll_px"] - y[0]["scroll_px"]) <= 16 and x[0]["full_slots_births"] == y[0]["full_slots_births"]:
        case = "gatilho_deslocado_entre_ancoras"
    else:
        case = "intervalo_sem_alinhamento_univoco"
    return [{"kind": case, "left": [e["id"] for e in x], "right": [e["id"] for e in y],
             "before": before, "after": after}]


def compare(left, right):
    a, b = list(map(signature, left)), list(map(signature, right))
    fixed, optimal = mandatory_edges(a, b)
    certified = [(i, j, "mesmo_registro_e_despacho") for i, j in fixed]
    previous = (-1, -1)
    for i, j in fixed + [(len(a), len(b))]:
        u, v = previous
        x, y = left[u+1:i], right[v+1:j]
        additions, _ = mandatory_edges(list(map(geometry, x)), list(map(geometry, y)))
        for ix, iy in additions:
            aa, bb = x[ix], y[iy]
            if signature(aa) == signature(bb):
                continue
            assert aa["mode"] == bb["mode"] == "banked"
            delta = (bb["record"][2] - aa["record"][2] + 128) % 256 - 128
            axis = 3 if aa["axis"] == "X+" else 2
            other = 5 - axis
            if abs(delta) <= 16 and delta and all((b[axis] - a[axis]) % 256 == delta % 256 and b[other] == a[other] for a,b in zip(aa["controlled_members"],bb["controlled_members"])):
                certified.append((u+1+ix, v+1+iy, "formacao_transladada"))
        previous = i, j
    certified.sort()
    rows, previous = [], (-1, -1)
    for i, j, kind in certified + [(len(a), len(b), "")]:
        u, v = previous
        before = [left[u]["id"], right[v]["id"]] if u >= 0 else []
        after = [left[i]["id"], right[j]["id"]] if i < len(a) else []
        rows.extend(remaining(left[u + 1:i], right[v + 1:j], before, after))
        if i < len(a):
            item = anchor(left[i], right[j], kind)
            if kind == "formacao_transladada":
                item["delta_cross_pixels"] = (right[j]["record"][2] - left[i]["record"][2] + 128) % 256 - 128
            rows.append(item)
        previous = i, j
    assert [i for row in rows for i in row["left"]] == [x["id"] for x in left]
    assert [i for row in rows for i in row["right"]] == [x["id"] for x in right]
    return {"optimal_length": optimal, "rows": rows}


def main():
    # Windows of duplicate bytes can have several optimal paths.
    assert mandatory_edges([1, 1], [1]) == ([], 1)
    assert mandatory_edges([1, 2, 3], [1, 4, 2, 3]) == ([(0, 0), (1, 2), (2, 3)], 3)
    out = ROOT / "Comparacao"
    ledger = read(out / "ondas-por-registro.json")
    games = defaultdict(list)
    stages = defaultdict(list)
    by_id = {v["id"]: v for v in ledger}
    parent = {k: k for k in by_id}

    def find(key):
        while key != parent[key]:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for rom in corpus():
        if rom["platform"] == "NES":
            games[rom["game"]].append(rom)
    for row in ledger:
        stages[row["rom_id"], row["stage"]].append(row)
    pairs = []
    for game, editions in sorted(games.items()):
        for a, b in combinations(sorted(editions, key=lambda r: r["id"]), 2):
            left, right = a["id"], b["id"]
            per_stage = []
            for st in sorted(s for rid, s in stages if rid == left):
                aligned = compare(stages[left, st], stages[right, st])
                counts = Counter(row["kind"] for row in aligned["rows"])
                for row in aligned["rows"]:
                    if row["kind"] in ("mesmo_registro_e_despacho","formacao_transladada","gatilho_deslocado_entre_ancoras"):
                        u, v = row["left"][0], row["right"][0]
                        parent[find(u)] = find(v)
                per_stage.append(dict(stage=st, counts=dict(counts), **aligned))
            pairs.append(dict(game=game, left=left, right=right, sha256=[a["sha256"], b["sha256"]], stages=per_stage))
    grouped = defaultdict(list)
    for key in by_id:
        grouped[find(key)].append(key)
    cohorts = sorted([sorted(ids) for ids in grouped.values()])
    for cohort in cohorts:
        assert len({by_id[i]["rom_id"] for i in cohort}) == len(cohort)
        assert len({(by_id[i]["type"],by_id[i]["mode"],by_id[i]["axis"],by_id[i]["count"],tuple((p[0],p[1],p[4],p[5]) for p in by_id[i]["controlled_members"])) for i in cohort}) == 1
        assert len({by_id[i]["stage"] for i in cohort}) == 1
    # Count families of occurrences, never discarding revision IDs.
    histogram = Counter(map(len, cohorts))
    coverage = dict(roms=sum(map(len, games.values())), records=len(by_id), pairs=len(pairs),
                    stage_pairs=sum(len(p["stages"]) for p in pairs), families=len(cohorts),
                    cardinalities={str(k): v for k, v in sorted(histogram.items())},
                    unresolved_families=sum(all(by_id[i]["classification"] == "UNCERTAIN" for i in cohort) for cohort in cohorts))
    dump(out / "ondas-regionais.json", {"method": "Alinhamento monotônico máximo por rolagem, eixo, bytes, modo e despacho 6502. Uma igualdade exige o mesmo par em todos os alinhamentos de comprimento máximo. Entre duas âncoras, a segunda passagem testa translações uniformes de até 16 pixels tanto nos bytes quanto nos slots nativos. O caso de deslocamento do gatilho conserva os parâmetros, o despacho e as duas âncoras vizinhas. Cada ID conserva edição, posição e dados próprios.",
                                        "coverage": coverage, "comparisons": pairs, "cohorts": cohorts})
    csvfile(out / "ondas-regionais.csv", ["familia", "rom", "fase", "id", "offset", "gatilho_px", "bytes", "classe_msx"], [
        [cohort[0], by_id[i]["rom_id"], by_id[i]["stage"], i, by_id[i]["rom_offset"], by_id[i]["scroll_px"], bytes(by_id[i]["record"]).hex(), by_id[i]["classification"]]
        for cohort in cohorts for i in cohort])
    print(coverage, flush=True)


if __name__ == "__main__":
    main()

