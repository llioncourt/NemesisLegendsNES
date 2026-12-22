"""Compare the shot and cockpit pass (move_shots) of two ROMs on real game states.

  capturar ROM SAIDA.npz SALA QUADROS PASSO
      flies a first-Nemesis room in ares_sf with the route and the fire-and-weave
      inputs of tools/n1_ares_formacoes.py and keeps the 2 KiB of CPU RAM every
      PASSO frames.
  comparar ROM_A LISTAGEM_A ROM_B LISTAGEM_B ESTADOS.npz
      runs move_shots of each ROM from every captured state with the 6502
      interpreter of Jogo/src/n1_cpu.py and reports the cycles of each and every
      byte of RAM that differs afterwards, outside the collision scratch cells
      (zero page $90-$D2, the stack page, near_lo/near_hi and the Y register
      saved by blast_spawn).

The cartridge RAM at $6000-$7FFF cannot be read in ares_sf; the states get
flow_state = 0, s4_mode = 0 and random rock poses, the same for both ROMs.
"""
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Jogo' / 'src'))


def capture(rom, out, stage, length, step):
    sys.path.insert(0, os.environ.get('ARES_SF_TOOLS', str(ROOT.parent / 'ares_sf' / 'tools')))
    from aressf import Bot
    U, D, L, R, A, B, ST = 1, 2, 4, 8, 16, 32, 128
    snaps = []
    with Bot(rom, system='Famicom') as bot:
        def run(n, mask=0):
            for _ in range(n):
                bot.frame(mask, 0)

        def tap(mask, hold=4, gap=8):
            run(hold, mask)
            run(gap, 0)
        run(240); tap(ST, 6, 90); run(200)
        for m in (U, U, D, D, L, R, L, R, B, A):
            tap(m, 4, 4)
        run(30)
        tap(D); tap(D); tap(A, 4, 10); tap(D); tap(D); tap(A, 4, 30)
        tap(D)
        for _ in range(stage):
            tap(R, 4, 6)
        tap(D); tap(A, 4, 0)
        for f in range(length):
            phase = (f // 90) % 4
            bot.frame((B if f & 2 else 0) | (U if phase == 1 else D if phase == 3 else 0), 0)
            if f % step == step - 1:
                snaps.append(np.frombuffer(bytes(bot.mem('CPU RAM', 0, 2048)), np.uint8))
    np.savez_compressed(out, ram=np.array(snaps))
    print(len(snaps), 'estados')


def compare(rom_a, lst_a, rom_b, lst_b, states):
    from flight_audit import labels_from_listing
    from n1_cpu import Cpu
    from n1_rank_audit import EQU
    pairs = [(Path(rom_a).read_bytes(), labels_from_listing(Path(lst_a))),
             (Path(rom_b).read_bytes(), labels_from_listing(Path(lst_b)))]
    snaps = np.load(states)['ram']
    scratch = set(range(0x90, 0xd3)) | set(range(0x100, 0x200)) | \
        set(range(EQU['near_lo'], EQU['near_hi'] + 2)) | {EQU['fx_save_y']}
    rng = np.random.default_rng(1)
    cycles, differing = [[], []], 0
    for ram in snaps:
        cart = {EQU['flow_state']: 0, EQU['s4_mode']: 0}
        cart.update({EQU['s2_pose'] + s: int(rng.integers(0, 4)) for s in range(12)})
        runs = []
        for k, (rom, labels) in enumerate(pairs):
            cpu = Cpu(rom, 43)
            cpu.ram[:] = bytes(ram)
            cpu.ram[0x100:0x200] = bytes(256)
            cpu.sp = 0xfd
            for addr, val in cart.items():
                cpu.poke(addr, val)
            cycles[k].append(cpu.call(labels['move_shots'], limit=2_000_000))
            runs.append(cpu)
        a, b = runs
        bad = [i for i in range(0x800) if a.ram[i] != b.ram[i] and i not in scratch]
        bad += [0x6000 + i for i in range(0x2000) if a.wram[i] != b.wram[i] and 0x6000 + i not in scratch]
        if bad or a.bank != b.bank:
            differing += 1
    ca, cb = np.array(cycles[0]), np.array(cycles[1])
    print(f'estados {len(snaps)}, com diferença {differing}')
    print(f'ciclos A: média {ca.mean():.0f}, p90 {np.percentile(ca, 90):.0f}, máximo {ca.max()}')
    print(f'ciclos B: média {cb.mean():.0f}, p90 {np.percentile(cb, 90):.0f}, máximo {cb.max()}')
    return differing


if __name__ == '__main__':
    if sys.argv[1] == 'capturar':
        capture(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]))
    else:
        sys.exit(1 if compare(*sys.argv[2:7]) else 0)
