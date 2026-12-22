"""Check, from the finished cartridge, the box test that now precedes actor_test.

shoot_actors and the cockpit scan of combat_move skip actor_test for an actor
whose centre lies outside [near_lo, near_hi] on either axis. That is only
safe if actor_test could never succeed there, so this audit executes the
cartridge's own near_bounds and local_interval (the first two tests of
actor_test) and requires that local_interval accepts a centre exactly when it
lies inside the bounds, for every window edge on one axis against every
centre, and for every window pair near the screen edges.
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
        cpu.poke(win_lo, lo)
        cpu.poke(win_hi, hi)
        cpu.call(labels["near_bounds"])
        both = cpu.peek(near_lo, 2), cpu.peek(near_hi, 2)
        if both[0][0] != both[0][1] or both[1][0] != both[1][1]:
            raise ValueError(("Axes disagree in near_bounds", lo, hi))
        return both[0][0], both[1][0]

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
                    raise ValueError(("Box test differs from actor_test", lo, hi, centre, low, high))
                checked += 1
    # Every lower edge with a fixed upper edge, and every upper edge with a
    # fixed lower one, against the two centres on each side of the bound.
    for value in range(256):
        for lo, hi in ((value, 255), (0, value), (value, value)):
            low, high = bounds(lo, hi)
            for centre in {low - 1, low, high, high + 1} & set(range(256)):
                if accepts(centre, lo, hi) != (low <= centre <= high):
                    raise ValueError(("Box test differs from actor_test", lo, hi, centre, low, high))
                checked += 1

    # Both scans test the bounds before calling actor_test.
    scan = code("shoot_actors", "near_bounds")
    for part in (op(0x20, labels["near_bounds"]), op(0xcd, near_lo + 1) + b"\x90",
                 op(0xcd, near_hi + 1) + b"\xf0", op(0xcd, near_lo) + b"\x90", op(0xcd, near_hi) + b"\xf0",
                 op(0x20, labels["actor_test"])):
        if part not in scan:
            raise ValueError(("shoot_actors box test", part.hex()))
    pilot = code("combat_move", "bullet_advance")
    for part in (op(0x20, labels["pilot_window"]) + op(0x20, labels["near_bounds"]),
                 op(0xcd, near_lo + 1) + b"\x90", op(0xcc, near_lo) + b"\x90", op(0x20, labels["actor_test"])):
        if part not in pilot:
            raise ValueError(("Cockpit box test", part.hex()))
    return {"source": "final N8 iNES PRG, near_bounds and local_interval executed by Jogo/src/n1_cpu.py",
            "window_and_centre_cases": checked, "rule": "actor_test can only accept a centre in [win_lo-7, win_hi+8]"}
