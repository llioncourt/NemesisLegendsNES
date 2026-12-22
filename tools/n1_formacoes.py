"""Print, stage by stage, every enemy producer of the first Nemesis (MSX).

The tables come from Jogo/src/n1_formations.py, which reads the original
cartridge through the instructions of the complete disassembly. The output is
the Markdown used in docs/vrc7/n1-formacoes.md.

  python tools/n1_formacoes.py > tabela.md
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Jogo" / "src"))
from n1_formations import formations  # noqa: E402

PRODUCERS = ("pareja: 2 do tipo 3", "reguero: fila do tipo 4", "esquerda: 8 do tipo 5",
             "4 de baixo: tipo 6", "bandada: 8 do tipo 9", "misturados: 4+4 tipos 5/6")


ENDING = {
    1: lambda e: f"na distância {h(e['pieces'])} os cinco lançadores; quando a rolagem para, a erupção de "
                 f"{e['eruption_count']} pedras; depois a rolagem vai até {h(e['limit_after'])} e entra o Big Core",
    2: lambda e: f"quando a rolagem para, a chuva de pedras; depois a rolagem vai até {h(e['limit_after'])} e entra o Big Core",
    3: lambda e: f"quando a rolagem para, as naves de quatro pistas (rotina de chefe 1); depois a rolagem vai até "
                 f"{h(e['limit_after'])} e entra o Big Core (na segunda volta, outro chefe na distância {h(e['second_round_boss_at'])})",
    4: lambda e: f"na distância {h(e['eruption'])} a erupção de {e['eruption_count']} pedras; na {h(e['pieces'])} os cinco "
                 f"lançadores; quando a rolagem para, a formação (rotina de chefe 5); depois a rolagem vai até "
                 f"{h(e['limit_after'])} e entra o Big Core",
    5: lambda e: f"quando a rolagem para, a bandada longa (tipo $1D) e depois a dos grandes (tipo $1E); a rolagem vai até "
                 f"{h(e['limit_after'])} e entra o Big Core",
    6: lambda e: f"a partir da distância {h(e['boss_from'])}, os núcleos com tentáculos",
    7: lambda e: "quando a rolagem para, o canhão da fortaleza",
    8: lambda e: f"na distância {h(e['boss_at'])}, a fortaleza final",
}


def h(v):
    return f"${v:02X}" if v < 256 else f"${v:03X}"


def main():
    f = formations()
    t = f["tanda"]
    print(f"Dificuldade usada nas contas abaixo: d (o MSX usa fase-1 + 4*volta, mais um por missil, option e escudo; "
          f"o cartucho VRC7 fixa 5 nas fases 1 a 4). Atraso no começo de cada fase: {f['startup_frames']} quadros.\n")
    print(f"Tandas (p03:$A50E): {t['members']} do mesmo tipo, uma a cada {t['grid']+1} colunas antes da distância "
          f"{h(t['limit'])} ({h(t['stage8_limit'])} na fase 8), entrando em X {h(t['x'])}; só começam com menos de "
          f"{t['start_when_live_below']} objetos vivos. Espera entre membros: tipo 2 {t['gaps']['type_2']} quadros, tipo $C "
          f"{t['gaps']['type_C']}, outros {t['gaps']['pair_first']} e {t['gaps']['pair_second']} alternados. "
          f"Alturas: {h(t['heights']['top'])} ou {h(t['heights']['bottom'])} (tipo $A: {', '.join(map(h, t['heights']['type_A']))}; "
          f"tipo $C: {', '.join(map(h, t['heights']['type_C']))}).\n")
    g = f["groups"]
    print("| Bit | Produtor (p03) | Quantos | Onde entra | Espera |")
    print("|---|---|---|---|---|")
    print(f"| 0 | par do tipo 3 | 2 | X {h(g['bit0_pair']['xy'][0][0])}, Y {h(g['bit0_pair']['xy'][0][1])} e {h(g['bit0_pair']['xy'][1][1])} | $70-2d, só com menos de {g['bit0_pair']['live_limit']} vivos |")
    print(f"| 1 | fila do tipo 4 | rampa[d] = {g['bit1_row']['count_by_difficulty']} | X {h(g['bit1_row']['x'])}, Y {', '.join(map(h, g['bit1_row']['rows']))} em rodízio | {g['bit1_row']['gap']} entre membros, $70-2d entre filas |")
    print(f"| 2 | tipo 5 pela esquerda | {g['bit2_left']['count']} | X {h(g['bit2_left']['x'])}, Y {', '.join(map(h, g['bit2_left']['rows']))} | $70-4d |")
    print(f"| 3 | tipo 6 por baixo | {g['bit3_bottom']['count']} | Y {h(g['bit3_bottom']['y'])}, três por X {h(g['bit3_bottom']['x'])} e o último por X {h(g['bit3_bottom']['last_x'])} | $60-4d |")
    print(f"| 4 | bandada do tipo 9 | {g['bit4_flock']['count']} | X {h(g['bit4_flock']['x'])}, quatro por Y {h(g['bit4_flock']['rows'][0])} e quatro por {h(g['bit4_flock']['rows'][1])} | {g['bit4_flock']['gap']} entre membros, {g['bit4_flock']['rest']} entre bandadas |")
    print(f"| 5 | 4 do tipo 5 e 4 do tipo 6 | {g['bit5_mixed']['count']} | tipo 5 pela esquerda, Y {h(g['bit5_mixed']['rows'][0])} ou {h(g['bit5_mixed']['rows'][1])} do lado oposto à nave; tipo 6 Y {h(g['bit5_mixed']['bottom_row'])} alternando os lados | $50-4d |")
    print(f"\nMarca dos produtores 2, 3 e 5 (p03:$A5C7, em rodízio): {f['marks']}.\n")
    for st, s in f["stages"].items():
        print(f"\n### Fase {st}\n")
        if "sectors" in s:
            lo, hi = s["tanda_kinds"] >> 4, s["tanda_kinds"] & 15
            print(f"- Tandas: tipos {h(lo)} e {h(hi)} alternados (byte {h(s['tanda_kinds'])}).")
            rows = []
            for i, mask in enumerate(s["sectors"]):
                if mask:
                    names = [PRODUCERS[b].split(':')[0] for b in range(6) if mask >> b & 1]
                    rows.append(f"{h(32*i)}-{h(32*i+31)}: {h(mask)} ({', '.join(names)})")
            print("- Setores: " + ("; ".join(rows) if rows else "nenhum") + ".")
        if s.get("cannons"):
            pats = ", ".join(h(p) for p in s["cannon_patterns"])
            print(f"- Canhões (tipo 1): {len(s['cannons'])}, desenhos-base {pats}: " +
                  "; ".join(f"{h(c['distance'])} Y{h(c['y'])}" + (f" marca {c['mark']}" if c['mark'] else "")
                            for c in s["cannons"]) + ".")
        bg = s.get("background")
        if isinstance(bg, list) and bg:
            kind = "moais" if st == 3 else "escotilhas"
            print(f"- Objetos de fundo ({kind}): {len(bg)}: " +
                  "; ".join(f"{h(b['distance'])} Y{h(b['y'])} tipo {b['kind']}" for b in bg) + ".")
        elif isinstance(bg, str):
            print(f"- Objetos de fundo: {bg}.")
        if "walls" in s:
            w = s["walls"]
            print(f"- Paredes: {len(w['entries'])} de {w['stones']} pedras, Y {', '.join(map(h, w['rows']))}: " +
                  "; ".join(f"{h(e['distance'])} X{h(e['x'])}" for e in w["entries"]) + ".")
        if "rain" in s:
            r = s["rain"]
            print(f"- Chuva de pedras: {r['duration']} quadros, uma a cada $14-d, por 16 portas.")
        if "chasers" in s:
            print(f"- Roteiro da fase 7 (tipo $0D): {len(s['chasers'])} aparições.")
        if "bouncers" in s:
            print(f"- Roteiro da fase 5 (tipo $1B): {len(s['bouncers'])} aparições.")
        if "prizes" in s:
            kinds = {}
            for p in s["prizes"]:
                kinds[p["type"]] = kinds.get(p["type"], 0) + 1
            print(f"- Prêmios do bônus: {len(s['prizes'])} ({', '.join(f'{n} do tipo {h(k)}' for k, n in sorted(kinds.items()))}).")
        if st in ENDING:
            print("- Encontros do fim da fase (p01:$6CEF): " + ENDING[st](f["ending"][st]) + ".")
    p = f["pieces"]
    print(f"\nOs cinco lançadores (p02:$8E77) entram na distância {h(p['stage1'])} na fase 1 e {h(p['stage4'])} na fase 4, "
          f"nas posições (Y, X) {p['positions_yx']}, um passo a cada $5C-4d quadros.")


if __name__ == "__main__":
    main()
