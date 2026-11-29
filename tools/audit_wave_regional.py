"""Checa o alinhamento regional por contagem independente das cadeias ótimas de pares de posições."""
from collections import Counter, defaultdict
from common import ROOT, read


def forced(pairs):
    if not pairs:
        return set()

    def lengths(edges):
        answers = []
        for i, j in edges:
            best, count = 1, 1
            for (u, v), (length, paths) in zip(edges, answers):
                if u >= i or v >= j:
                    continue
                if length + 1 > best:
                    best, count = length + 1, paths
                elif length + 1 == best:
                    count += paths
            answers.append((best, count))
        return answers

    front = lengths(pairs)
    back = lengths([(-i,-j) for i,j in reversed(pairs)])[::-1]
    size = max(n for n,_ in front)
    paths = sum(c for n,c in front if n == size)
    return {pair for pair, (a, n), (b, m) in zip(pairs, front, back)
            if a+b-1 == size and n*m == paths}


def raw_record(e):
    return (e["scroll_px"], e["axis"], e["mode"], tuple(e["record"]),
            tuple(map(tuple,e["controlled_members"])), e["full_slots_births"])


def run(ledger):
    data = read(ROOT/"Comparacao/ondas-regionais.json")
    lookup = {v["id"]:v for v in ledger}
    phase = defaultdict(list)
    for v in ledger:
        phase[v["rom_id"],v["stage"]].append(v)
    flags = Counter()
    for pair in data["comparisons"]:
        for stage in pair["stages"]:
            a = phase[pair["left"],stage["stage"]]
            b = phase[pair["right"],stage["stage"]]
            idx = defaultdict(list)
            for j,r in enumerate(b):
                idx[raw_record(r)].append(j)
            matches = [(i,j) for i,r in enumerate(a) for j in idx[raw_record(r)]]
            must = {(a[i]["id"],b[j]["id"]) for i,j in forced(matches)}
            got = {(p["left"][0],p["right"][0]) for p in stage["rows"] if p["kind"]=="mesmo_registro_e_despacho"}
            assert must == got
            assert [u for p in stage["rows"] for u in p["left"]] == [v["id"] for v in a]
            assert [u for p in stage["rows"] for u in p["right"]] == [v["id"] for v in b]
            for row in stage["rows"]:
                kind = row["kind"]
                flags[kind] += 1
                if kind not in ("formacao_transladada","gatilho_deslocado_entre_ancoras"):
                    continue
                one,two = lookup[row["left"][0]],lookup[row["right"][0]]
                assert len(row["left"]) == len(row["right"]) == 1
                if kind == "gatilho_deslocado_entre_ancoras":
                    assert row["before"] and row["after"] and one["controlled_members"] == two["controlled_members"]
                    assert one["record"][1:] == two["record"][1:] and 0 < abs(one["scroll_px"]-two["scroll_px"]) <=16
                    continue
                delta = row["delta_cross_pixels"]
                assert 0<abs(delta)<=16 and one["scroll_px"]==two["scroll_px"] and one["axis"]==two["axis"]
                axis = 3 if one["axis"] == "X+" else 2
                byte_index = {i for i in range(2,len(one["record"]),2)}
                assert all((b-a)%256 == (delta%256 if k in byte_index else 0)
                           for k,(a,b) in enumerate(zip(one["record"],two["record"])))
                for x,y in zip(one["controlled_members"],two["controlled_members"]):
                    assert all((v-u)%256 == (delta%256 if k==axis else 0) for k,(u,v) in enumerate(zip(x,y)))
    all_ids = [i for group in data["cohorts"] for i in group]
    assert len(all_ids) == len(set(all_ids)) == len(ledger) and set(all_ids) == set(lookup)
    return dict(editions=data["coverage"]["roms"], stage_pairs=data["coverage"]["stage_pairs"],
                families=len(data["cohorts"]), exact_alignment_independent=True, compared_records_or_intervals=dict(flags))


if __name__=="__main__":
    print(run(read(ROOT/"Comparacao/ondas-por-registro.json")))

