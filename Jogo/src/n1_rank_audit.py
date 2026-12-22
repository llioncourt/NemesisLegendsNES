"""Read the MSX difficulty of fields 1-4 back from the finished cartridge.

The routines are executed from the final iNES image with n1_cpu (a plain 6502
interpreter) for every input they can receive, and their results are compared
with the MSX values that n1_formations.rank_rules reads from the original
cartridge. Nothing here trusts the assembler source: only the equates that name
RAM cells are read from it.
"""
import itertools
import pathlib
import re
import struct

from n1_cpu import Cpu
from n1_formations import rank_rules, rank_values, scaled

SRC = pathlib.Path(__file__).resolve().parent


def _equates():
    out = {}
    for path in sorted(SRC.glob("*.asm")):
        for name, value in re.findall(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\$([0-9A-Fa-f]+)\b",
                                      path.read_text(encoding="utf-8", errors="replace"), re.M):
            out.setdefault(name, int(value, 16))
    return out


EQU = _equates()
RAM = {k: EQU[k] for k in ("n1_detour", "n1_base", "n1_reload", "s2_rain_gap", "n1_walk_gap", "n1_jump_gap",
                           "n1_mix_gap", "n1_rush_gap", "n1_rush_shot", "n1_rush_range", "n1_rush_time",
                           "n1_s4_gap", "n1_node_gap", "n1_moai_gap", "n1_mul", "n1_lo", "n1_hi", "n1_fire",
                           "s6_velocity_tag", "s6_velocity_lo", "s6_velocity_hi")}

# Cart cell -> key of n1_formations.rank_values
DERIVED = {"s5_shoot_gap": "shoot", "s5_burst_size": "bursts", "s5_curve_gap": "curve", "n1_moai_gap": "moai",
           "n1_rush_gap": "rush_gap", "n1_rush_shot": "rush_shot", "n1_s4_gap": "s4_gap",
           "n1_walk_gap": "walk", "n1_jump_gap": "jump", "n1_mix_gap": "mix", "n1_rush_range": "range",
           "n1_node_gap": "node"}


def verify(rom, labels, end_bank):
    actor, third, sixth = end_bank + 1, end_bank + 5, end_bank + 15
    rules = rank_rules()
    e = EQU

    def prg(bank, addr, n):
        at = 16 + 8192*bank + (addr & 8191)
        return rom[at:at+n]

    def code(bank, start, stop):
        return prg(bank, labels[start], labels[stop] - labels[start])

    def op(opcode, target):
        addr = labels[target] if isinstance(target, str) else target
        return bytes([opcode]) + struct.pack("<H", addr)

    def require(where, block, *parts):
        for part in parts:
            if part not in block:
                raise ValueError(("Difficulty instruction missing", where, part.hex()))

    # 1. Tables copied from the MSX.
    for name, bank, want in (("n1_shoot", sixth, rules["shoot"]), ("n1_bursts", sixth, rules["bursts"]),
                             ("n1_time_lo", sixth, [t & 255 for t in rules["rush_time"]]),
                             ("n1_time_hi", sixth, [t >> 8 for t in rules["rush_time"]]),
                             ("n1_sine", actor, rules["sine"]), ("n1_vsine", sixth, rules["sine"])):
        if list(prg(bank, labels[name], len(want))) != want:
            raise ValueError(("Difficulty table differs from the MSX", name))

    # 2. n1_rank for every gear, power-up count and field base.
    def run_rank(shield, options, missile, bonus, base):
        cpu = Cpu(rom, sixth)
        cpu.poke(e["shield"], shield)
        cpu.poke(e["options"], options)
        cpu.poke(e["missile_level"], missile)
        cpu.poke(e["s5_bonus_rank"], bonus)
        cpu.poke(RAM["n1_base"], base)
        cycles = cpu.call(labels["n1_rank"])
        return cpu, cycles

    worst = 0
    checked = 0
    for shield, options, missile, bonus, base in itertools.product((0, 1, 10), range(3), range(3), range(16), range(8)):
        cpu, cycles = run_rank(shield, options, missile, bonus, base)
        worst = max(worst, cycles)
        gear = options + missile + (shield >= 1)
        rank = min(base + max(gear, bonus), rules["cap"])
        if cpu.peek(e["s5_rank"])[0] != rank:
            raise ValueError(("E111 differs", shield, options, missile, bonus, base, cpu.peek(e["s5_rank"])[0], rank))
        want = rank_values(rank, rules)
        for cell, key in DERIVED.items():
            addr = e[cell] if cell in e else RAM[cell]
            if cpu.peek(addr)[0] != want[key]:
                raise ValueError(("Derived value differs", cell, rank, cpu.peek(addr)[0], want[key]))
        t = cpu.peek(RAM["n1_rush_time"], 2)
        if t[0] + 256*t[1] != want["rush_time"]:
            raise ValueError(("Rush length differs", rank))
        checked += 1

    # 3. s2_reset (every field entry): stage less one at a cold start, +1 per field cleared,
    # nothing for the warps into and out of the bonus fields (p01:$6FB9).
    exit_normal = list(prg(3, labels["exit_normal"], 12))
    exit_bonus = list(prg(3, labels["exit_bonus"], 12))
    if exit_normal[:7] != [1, 2, 3, 4, 5, 6, 7] or [exit_bonus[i] for i in (1, 2, 3, 6)] != [8, 9, 10, 11]:
        raise ValueError(("First cartridge route", exit_normal, exit_bonus))
    if [exit_normal[i] for i in (8, 9, 10, 11)] != [2, 3, 4, 7]:
        raise ValueError(("Bonus returns", exit_normal))

    def entries(cpu, room, warm):
        cpu.poke(e["flow_state"], 2 if warm else 0)
        cpu.poke(e["room"], room)
        cpu.bank = actor                 # s2_reset leaves the third bank mapped
        cpu.call(labels["s2_reset"])
        return cpu.peek(RAM["n1_base"])[0]

    routes = []
    for start in range(8):
        for detours in itertools.product((False, True), repeat=4):
            cpu = Cpu(rom, actor)
            msx = start                      # p00:$41A3, first round
            room = start
            seen = [(room, entries(cpu, room, False), msx)]
            take = dict(zip((1, 2, 3, 6), detours))
            while room < 7:
                if take.get(room):
                    bonus = exit_bonus[room]
                    entries(cpu, bonus, True)  # p01:$6FB9, no change
                    room = exit_normal[bonus]
                else:
                    room = exit_normal[room]
                    msx += 1                   # p01:$6FD0
                seen.append((room, entries(cpu, room, True), msx))
            for room, base, want in seen:
                if base != min(want, 255):
                    raise ValueError(("Field base differs from the MSX route", start, detours, room, base, want))
            routes.append(seen)
    # A life lost restarts cold: the detours are forgotten, as $41A3 recomputes.
    cpu = Cpu(rom, actor)
    entries(cpu, 1, False)
    entries(cpu, 8, True)
    if entries(cpu, 2, True) != 1 or entries(cpu, 2, False) != 2:
        raise ValueError("Cold restart after a bonus field")

    # 4. Fields 5-8 use the same base; fields 1-4 call n1_rank every update.
    require("s5_tick", code(end_bank + 13, "s5_tick", "s5_disc_spawn"), op(0x6d, RAM["n1_base"]))
    require("s6_rank_init", code(sixth, "s6_rank_init", "s6_tick"), op(0x6d, RAM["n1_base"]),
            op(0x20, "n1_velocity"))
    world = code(4, "step_world", "move_ship")
    require("step_world", world, op(0x20, "first_rank") + bytes([0xc9, 3]))
    body = (bytes([0xa9, sixth]) + op(0x8d, 0x9000) + op(0x20, "n1_rank") + op(0x20, "n1_velocity") +
            bytes([0xa5, e["room"]]))
    if code(4, "first_rank", "ring_speed") != bytes([0xc9, 4, 0xb0, len(body)]) + body + b"\x60":
        raise ValueError(("Rank bridge", code(4, "first_rank", "ring_speed").hex()))
    bridges = code(4, "ring_speed", "actor_back") + prg(4, labels["actor_back"], 6)
    if bridges != (bytes([0xa9, sixth]) + op(0x8d, 0x9000) + op(0x20, "n1_ring_speed") + op(0x4c, "actor_back") +
                   bytes([0xa9, sixth]) + op(0x8d, 0x9000) + op(0x20, "n1_walker_clock") +
                   bytes([0xa0, actor]) + op(0x8c, 0x9000) + b"\x60"):
        raise ValueError(("Actor-bank bridges", bridges.hex()))

    # 5. Aimed shots: min($50 + 2*E111, $60), built once per rank.
    for rank in range(16):
        cpu = Cpu(rom, sixth)
        cpu.poke(e["s5_rank"], rank)
        cpu.poke(RAM["s6_velocity_tag"], 0)
        cpu.call(labels["n1_velocity"])
        speed = rank_values(rank, rules)["bolt_speed"]
        want = scaled(rules["sine"], speed)
        got = [cpu.peek(RAM["s6_velocity_lo"] + i)[0] + 256*cpu.peek(RAM["s6_velocity_hi"] + i)[0] for i in range(64)]
        if got != want or cpu.peek(RAM["s6_velocity_tag"])[0] != rank + 1:
            raise ValueError(("Aimed-shot velocity differs", rank))
        cpu.writes.clear()
        cpu.call(labels["n1_velocity"])
        if any(a >= 0x6000 for a, _ in cpu.writes):
            raise ValueError(("Velocity rebuilt without a rank change", rank))
    # bolt_component: fields 1-4 and 6-8 read that table, field 5 and later fields the fixed one.
    picks = {}
    cpu = Cpu(rom, actor)
    for i in range(64):
        cpu.poke(RAM["s6_velocity_lo"] + i, 0x5a)
        cpu.poke(RAM["s6_velocity_hi"] + i, 0x07)
    for room in range(16):
        cpu.poke(e["room"], room)
        cpu.y = 7
        cpu.call(labels["bolt_component"])
        fixed = (cpu.read(labels["aim_lo"] + 7), cpu.read(labels["aim_hi"] + 7))
        picks[room] = "ranked" if (cpu.a, cpu.y) == (0x5a, 0x07) else "fixed" if (cpu.a, cpu.y) == fixed else "?"
    if [r for r in range(16) if picks[r] == "ranked"] != [0, 1, 2, 3, 5, 6, 7]:
        raise ValueError(("Rooms that take the ranked shot speed", picks))

    # 6. Moai rings, stones, planted walkers and the Big Core.
    for rank in range(16):
        v = rank_values(rank, rules)
        for angle in (0, 17, 40, 63):
            for sy, sx in ((0, 0), (1, 0), (0, 1), (1, 1)):
                cpu = Cpu(rom, sixth)
                cpu.poke(e["s5_rank"], rank)
                cpu.poke(e["bolt_angle"], angle)
                cpu.poke(e["bolt_sign_y"], sy)
                cpu.poke(e["bolt_sign_x"], sx)
                cpu.x = 3
                cpu.call(labels["n1_ring_speed"])
                dy = cpu.peek(e["bolt_dy"] + 3)[0] + 256*cpu.peek(e["bolt_dy_hi"] + 3)[0]
                dx = cpu.peek(e["bolt_dx"] + 3)[0] + 256*cpu.peek(e["bolt_dx_hi"] + 3)[0]
                wy = scaled(rules["sine"], v["ring_speed"])[angle]
                wx = scaled(rules["sine"], v["ring_speed"])[63 - angle]
                if dy != (-wy if sy else wy) & 0xffff or dx != (-wx if sx else wx) & 0xffff:
                    raise ValueError(("Moai ring speed", rank, angle, sy, sx))
        for index in range(64):
            cpu = Cpu(rom, actor)
            cpu.poke(e["s5_rank"], rank)
            cpu.y = index
            cpu.x = 5
            cpu.call(labels["n1_stone_speed"])
            if cpu.a + 256*cpu.peek(RAM["n1_hi"])[0] != scaled(rules["sine"], v["stone_speed"])[index] or cpu.x != 5:
                raise ValueError(("Stone speed", rank, index))
        cpu = Cpu(rom, sixth)
        cpu.poke(e["s5_rank"], rank)
        cpu.x = 9
        cpu.call(labels["n1_walker_clock"])
        if cpu.peek(RAM["n1_fire"] + 9)[0] != v["walker_fire"]:
            raise ValueError(("Walker shot clock", rank))
        cpu = Cpu(rom, actor)
        cpu.poke(e["s5_rank"], rank)
        cpu.call(labels["big_rate"])
        if cpu.peek(e["big_wait"])[0] != v["core_frames"]:
            raise ValueError(("Big Core step", rank))
    # The walker producer and the Big Core use those clocks.
    actors = code(actor, "ground_step", "ground_move_x")
    require("ground_step", actors, op(0x20, "walker_clock") + op(0x4c, "ground_fit"),
            op(0xde, RAM["n1_fire"]) + bytes([0xd0]))
    step = code(actor, "big_step", "big_rate")
    if step.count(op(0x20, "big_rate")) != 2 or op(0xad, "big_cadence") in step:
        raise ValueError("Big Core cadence")
    volley = code(actor, "big_volley", "big_hit")
    require("big_volley", volley, op(0xad, e["s5_rank"]) + bytes([0x49, 0xff]),
            bytes([0x69, rules["core_speed"] >> 8]), op(0xad, RAM["n1_lo"]) + op(0x9d, e["bolt_dx"]),
            op(0xad, RAM["n1_hi"]) + op(0x9d, e["bolt_dx_hi"]))
    for rank in range(16):
        cpu = Cpu(rom, actor)
        cpu.poke(e["s5_rank"], rank)
        # Run only the part before the muzzle loop: up to `ldy #3`.
        stop = labels["big_volley"] + volley.index(bytes([0xa0, 3]))
        cpu.pc = labels["big_volley"]
        while cpu.pc != stop:
            cpu.step()
        got = cpu.peek(RAM["n1_lo"])[0] + 256*cpu.peek(RAM["n1_hi"])[0]
        if got != rank_values(rank, rules)["core_vx"]:
            raise ValueError(("Big Core shot speed", rank, hex(got)))

    # 7. The sites read the values, never a constant.
    s2 = code(actor, "s2_tick", "s2_curves")
    require("s2_tick", s2, bytes([0xa9, rules["rain"], 0x38]) + op(0xed, e["s5_rank"]) + op(0x8d, e["s2_wait"]) +
            op(0x8d, RAM["s2_rain_gap"]))
    require("s2_rain", code(actor, "s2_rain", "s2_or_ground"), op(0xad, RAM["s2_rain_gap"]) + op(0x8d, e["s2_wait"]))
    require("s2_curves", code(actor, "s2_curves", "s2_trackers"), op(0xad, e["s5_curve_gap"]))
    require("s2_trackers", code(actor, "s2_trackers", "s2_shot_delay"),
            op(0xad, e["s5_burst_size"]) + op(0x8d, e["s2_burst"]) + op(0xad, e["s5_curve_gap"]))
    require("s2_shot_delay", code(actor, "s2_shot_delay", "s2_rain"), bytes.fromhex("290718") + op(0x6d, e["s5_shoot_gap"]))
    require("s2_aim", code(actor, "s2_aim", "n1_stone_speed"), op(0x20, "n1_stone_speed"))
    moai_code = rom[16 + 8192*actor:16 + 8192*(actor + 1)]
    require("moai", moai_code, op(0x20, "fire_typed") + bytes([0x90, 0x03]) + op(0x20, "ring_speed"),
            op(0xad, RAM["n1_moai_gap"]) + op(0x9d, e["mo_wait"]))
    third_code = rom[16 + 8192*third:16 + 8192*(third + 1)]
    require("third", third_code, op(0xad, RAM["n1_rush_time"]) + op(0x8d, e["s3_time"]),
            op(0xad, RAM["n1_rush_gap"]) + op(0x8d, e["s3_period"]) + op(0x8d, RAM["n1_reload"]),
            op(0xed, RAM["n1_rush_range"]), op(0xad, RAM["n1_rush_shot"]),
            op(0x6d, e["s5_shoot_gap"]), op(0xad, RAM["n1_mix_gap"]))

    table = {r: rank_values(r, rules) for r in range(16)}
    return {
        "source": "final N8 iNES PRG, routines executed by Jogo/src/n1_cpu.py",
        "rule": {"cold_start": "p00:$41A3 E111 = stage - 1 (first round), at a game start and after a life is lost",
                 "stage_clear": "p01:$6FD0 +1", "bonus_warps": "p01:$6FB9 no change, in or out",
                 "power_ups": "p01:$70CA +1 per missile, Option and shield", "cap": rules["cap"],
                 "cart": "s5_rank = min(n1_base + max(gear, s5_bonus_rank), 15); n1_base = field - bonus detours"},
        "rank_inputs_checked": checked, "n1_rank_worst_cycles": worst,
        "routes_checked": len(routes), "shot_table_rooms": picks,
        "values_by_rank": table,
    }
