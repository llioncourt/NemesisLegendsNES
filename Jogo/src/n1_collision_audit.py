"""Check, from the finished cartridge, the row test that now precedes actor_test.

shoot_actors skips actor_test for a field actor whose centre row lies outside
[near_lo+1, near_hi+1], the bounds that near_bounds derives from the shot
window. That is only safe if actor_test could never succeed there, so this
audit executes the cartridge's own near_bounds and local_interval (the first
test of actor_test, on the rows) and requires that local_interval accepts a
centre exactly when it lies inside the bounds: for every pair of window edges
drawn from the screen borders and the middle, against every centre, and for
every single edge against the centres on both sides of its bound.
"""
import struct

from n1_cpu import Cpu
from n1_rank_audit import EQU


def verify(rom, labels, end_bank):
    combat = end_bank + 3
    win_lo, win_hi = EQU["win_lo"], EQU["win_hi"]
    near_lo, near_hi = EQU["near_lo"], EQU["near_hi"]

    def code(start, stop):
        a = labels[start]
        at = 16 + 8192*combat + (a & 8191)
        return rom[at:at + labels[stop] - a]

    def op(opcode, target):
        return bytes([opcode]) + struct.pack("<H", target)

    cpu = Cpu(rom, combat)

    def bounds(lo, hi):
        cpu.poke(win_lo + 1, lo)
        cpu.poke(win_hi + 1, hi)
        cpu.call(labels["near_bounds"])
        return cpu.peek(near_lo + 1)[0], cpu.peek(near_hi + 1)[0]

    def accepts(centre, lo, hi):
        cpu.poke(win_lo + 1, lo)
        cpu.poke(win_hi + 1, hi)
        cpu.a = centre
        cpu.y = 1
        cpu.call(labels["local_interval"])
        return bool(cpu.p & 1)

    checked = 0
    edges = sorted({0, 1, 2, 6, 7, 8, 9, 15, 16, 100, 128, 200, 239, 240, 246, 247, 248, 249, 253, 254, 255})
    for lo in edges:
        for hi in edges:
            low, high = bounds(lo, hi)
            for centre in range(256):
                if accepts(centre, lo, hi) != (low <= centre <= high):
                    raise ValueError(("Row test differs from actor_test", lo, hi, centre, low, high))
                checked += 1
    for value in range(256):
        for lo, hi in ((value, 255), (0, value), (value, value)):
            low, high = bounds(lo, hi)
            for centre in {low - 1, low, high, high + 1} & set(range(256)):
                if accepts(centre, lo, hi) != (low <= centre <= high):
                    raise ValueError(("Row test differs from actor_test", lo, hi, centre, low, high))
                checked += 1

    # The shot scan tests the row bounds of field actors before actor_test.
    scan = code("shoot_actors", "kill_actor")
    for part in (op(0x20, labels["near_bounds"]),
                 op(0xbd, EQU["enemy_y"]) + op(0xcd, near_lo + 1) + b"\x90",
                 op(0xcd, near_hi + 1) + b"\xf0", op(0x20, labels["actor_test"])):
        if part not in scan:
            raise ValueError(("shoot_actors row test", part.hex()))
    return {"source": "final N8 iNES PRG, near_bounds and local_interval executed by Jogo/src/n1_cpu.py",
            "window_and_centre_cases": checked,
            "rule": "actor_test can only accept a centre row in [win_lo+1-7, win_hi+1+8]"}
