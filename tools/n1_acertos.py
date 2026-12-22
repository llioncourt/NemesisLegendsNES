"""Log every hit per game update in a first-Nemesis room, with inputs fixed per update.

Same route as tools/ares_smoke.py (Konami code, INVINCIBLE, Stage Select). In
flight, the pad of each video frame is chosen from the number of the game
update that will read it (ticks at $1E plus one): fire pressed on every other
update and the same up and down weave as tools/n1_ares_formacoes.py, counted
in updates. A faster cartridge then sees exactly the same input on every update,
whatever frames it loses, so two ROMs can be compared update by update.

The flight logic runs one update every other refresh (the 30 Hz pace of
`pace_quarters`) and the refresh in between only draws, so the last frame
that still shows update n holds its finished state. For each update it keeps
the score, the twelve actor slots (type, X, Y), the nine shot slots, the ten
hostile bolts and the ship. Each change of the score or of an actor slot
between two consecutive updates is one line of OUTDIR/cCsSS_acertos.tsv; the
full states go to OUTDIR/cCsSS_estados.tsv.

  python tools/n1_acertos.py ROM OUTDIR 0:0 [--updates 6000]
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get('ARES_SF_TOOLS', str(Path(__file__).resolve().parents[2] / 'ares_sf' / 'tools')))
from aressf import Bot  # noqa: E402

U, D, L, R, A, B, ST = 1, 2, 4, 8, 16, 32, 128
TICKS = 0x1e
SCORE, ENEMY, SHOTS, BOLTS, SHIP = (0x422, 6), (0x320, 36), (0x440, 27), (0x600, 40), (0x1a, 2)


def pad(update):
    # The recorder's rate in updates: a new shot every other update and a
    # weave that changes every 45 updates (90 frames at the 30 Hz pace).
    phase = (update // 45) % 4
    return (B if update & 1 else 0) | (U if phase == 1 else D if phase == 3 else 0)


def room(rom, out, chapter, stage, updates):
    tag = f'c{chapter}s{stage:02d}'
    states = {}
    frames = 0
    with Bot(str(rom), system='Famicom') as bot:
        def run(n, mask=0):
            for _ in range(n):
                bot.frame(mask, 0)

        def tap(mask, hold=4, gap=8):
            run(hold, mask)
            run(gap, 0)
        run(240)
        tap(ST, 6, 90)
        run(200)
        for m in (U, U, D, D, L, R, L, R, B, A):
            tap(m, 4, 4)
        run(30)
        tap(D); tap(D); tap(A, 4, 10); tap(D); tap(D); tap(A, 4, 30)
        for _ in range(chapter):
            tap(R, 4, 10)
        tap(D)
        for _ in range(stage):
            tap(R, 4, 6)
        tap(D); tap(A, 4, 0)
        # warm_room sets ticks to 0: count updates from there.
        for _ in range(600):
            ticks = bot.mem('CPU RAM', TICKS, 1)[0]
            if ticks <= 2:
                break
            bot.frame(0, 0)
            frames += 1
        previous, count = ticks, ticks
        while count < updates:
            bot.frame(pad(count + 1), 0)
            frames += 1
            ticks = bot.mem('CPU RAM', TICKS, 1)[0]
            count += (ticks - previous) & 255
            previous = ticks
            states[count] = b''.join(bytes(bot.mem('CPU RAM', a, n)) for a, n in (SCORE, ENEMY, SHOTS, BOLTS, SHIP))
    lines = []
    keys = sorted(states)
    for a, b in zip(keys, keys[1:]):
        if b != a + 1:
            continue
        sa, sb = states[a], states[b]
        if sa[:6] != sb[:6]:
            lines.append(f'{b}\tscore\t{sa[:6].hex()}\t{sb[:6].hex()}')
        for s in range(12):
            ka, kb = sa[6+s], sb[6+s]
            if ka and kb != ka:
                lines.append(f'{b}\tslot{s}\t{ka}\t{kb}\t{sa[18+s]}\t{sa[30+s]}')
    (out / f'{tag}_acertos.tsv').write_text('update\twhat\tbefore\tafter\tx\ty\n' + '\n'.join(lines) + '\n')
    (out / f'{tag}_estados.tsv').write_text(''.join(f'{k}\t{states[k].hex()}\n' for k in keys))
    return len(lines), len(keys), frames


def main():
    args = sys.argv[1:]
    updates = 6000
    if '--updates' in args:
        i = args.index('--updates')
        updates = int(args[i+1])
        del args[i:i+2]
    rom, out = Path(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    for pick in args[2:]:
        chapter, stage = map(int, pick.split(':'))
        hits, kept, frames = room(rom, out, chapter, stage, updates)
        print(f'c{chapter}s{stage:02d}', hits, 'mudancas', kept, 'atualizacoes', frames, 'quadros', flush=True)


if __name__ == '__main__':
    main()
