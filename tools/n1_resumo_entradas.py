"""Summarize the entries recorded by tools/n1_ares_formacoes.py, per producer.

  python tools/n1_resumo_entradas.py ANTES.tsv DEPOIS.tsv

Type 2 entries are grouped into tandas (entries less than 8 columns apart);
types 5 and 6 are listed with their side, row and the updates between them.
"""
import sys

NAMES = {2: "tipo 2 (tanda)", 3: "tipo 3 (par)", 4: "tipo 4 (fila)", 5: "tipo 5 (andarilho)", 6: "tipo 6 (saltador)"}


def load(path):
    rows = []
    for line in open(path).read().splitlines()[1:]:
        if line.strip():
            frame, distance, slot, kind, x, y = map(int, line.split("\t"))
            rows.append(dict(frame=frame, distance=distance, kind=kind, x=x, y=y))
    return rows


def tandas(rows):
    groups = []
    for r in (r for r in rows if r["kind"] == 2):
        if groups and r["distance"] - groups[-1][0]["distance"] < 8 and r["y"] == groups[-1][0]["y"]:
            groups[-1].append(r)
        else:
            groups.append([r])
    return [f"{g[0]['distance']}: {len(g)} em Y {g[0]['y']}, X {g[0]['x']}" for g in groups]


def ground(rows, kind):
    out, last = [], None
    for r in (r for r in rows if r["kind"] == kind):
        side = "esq." if r["x"] < 128 else "dir."
        gap = "" if last is None else f", +{(r['frame'] - last)//2} atualizações"
        out.append(f"{r['distance']}: {side} X {r['x']} Y {r['y']}{gap}")
        last = r["frame"]
    return out


def main():
    before, after = load(sys.argv[1]), load(sys.argv[2])
    for label, rows in (("Antes", before), ("Depois", after)):
        kinds = {}
        for r in rows:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        print(f"\n{label}: " + ", ".join(f"{n} do {NAMES.get(k, k)}" for k, n in sorted(kinds.items())))
        print("  tandas (distância: membros): " + "; ".join(tandas(rows)))
        for kind in (5, 6, 3, 4):
            entries = ground(rows, kind)
            if entries:
                print(f"  {NAMES[kind]}: " + "; ".join(entries))


if __name__ == "__main__":
    main()
