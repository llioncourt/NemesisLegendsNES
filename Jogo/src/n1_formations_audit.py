"""Read the first-Nemesis formation producers back from the finished cartridge.

Every check compares bytes of the final iNES image (tables and the instructions
that use them) with the MSX values that Jogo/src/n1_formations.py reads from
the original cartridge. The result is the "depois" side of the MSX x
cartridge table in docs/vrc7/n1-formacoes.md for fields 1 and 2.
"""
import struct

from n1_formations import formations, N1_WITHHELD, cart_x, cart_y
from n1_rank_audit import RAM


def verify(rom, labels, end_bank):
    actor, combat, third, seventh = end_bank+1, end_bank+3, end_bank+5, end_bank+16
    f = formations()

    def read(bank, addr, n=1):
        addr = labels[addr] if isinstance(addr, str) else addr
        if (addr & 8191) + n > 8192:
            raise ValueError(("Formation read crosses a bank", bank, hex(addr), n))
        at = 16 + 8192*bank + (addr & 8191)
        return rom[at:at+n]

    def code(bank, start, stop):
        return read(bank, start, labels[stop] - labels[start])

    def op(opcode, target):
        addr = labels[target] if isinstance(target, str) else target
        return bytes([opcode]) + struct.pack("<H", addr)

    def require(what, blob, *parts):
        at = 0
        for part in parts:
            found = blob.find(part, at)
            if found < 0:
                raise ValueError(("First Nemesis formation code", what, part.hex()))
            at = found + len(part)

    def branch_to(blob, opcode, base, target):
        """Every relative branch of this opcode in blob that lands on target."""
        return [i for i in range(len(blob)-1) if blob[i] == opcode and
                base + i + 2 + (blob[i+1] - 256 if blob[i+1] > 127 else blob[i+1]) == target]

    gone = [name for name in ("legacy_wave", "turning_step", "legacy_sectors", "stone_sectors",
                              "field_ground_spawn", "spawn_ground", "s4_sectors") if name in labels]
    if gone:
        raise ValueError(("Legacy first-field producers still assembled", gone))

    # 1. The room-indexed sector table: MSX p03:$A3A6, stages 1-8.
    table = read(third, "sectors", 128)
    for st in range(1, 9):
        want = f["stages"][st]["sectors"]
        if st == 1:
            want = [m & ~N1_WITHHELD for m in want]
        if list(table[16*(st-1):16*st]) != want:
            raise ValueError(("Sector masks", st, list(table[16*(st-1):16*st]), want))
    tick = code(third, "s4_sector_tick", "s4_walkers")
    require("s4_sector_tick", tick, op(0x20, "field_open_groups"),
            bytes.fromhex("a5110a0a0a0a0d5271a8") + op(0xb9, "sectors"),
            op(0x20, "fourth_fliers"), op(0x20, "s4_walkers"), op(0x4c, "s4_ground_wave"))
    entry = code(third, "n1_field_tick", "s4_walkers")[:17]
    if entry[:8] != bytes([0xa9, 0]) + op(0x8d, 0x7d47) + op(0x8d, 0x7dc7)[:3]:
        raise ValueError(("Field 1/2 per-update flags", entry.hex()))
    gate = entry[8:]
    if gate[:3] != op(0xad, 0x7d4f) or gate[3] != 0xf0 or gate[5:8] != op(0xce, 0x7d4f) or gate[8] != 0x60:
        raise ValueError(("Field 1/2 startup gate", entry.hex()))
    if branch_to(gate, 0xf0, labels["n1_field_tick"] + 8, labels["s4_sector_tick"]) != [3]:
        raise ValueError("Field 1/2 gate does not enter the shared producers")

    # 2. Fields 1 and 2 call the shared producers from the resident world update.
    world = code(4, "step_world", "move_ship")
    require("step_world", world, bytes.fromhex("a53fd0"), bytes.fromhex("a511c902b0"), bytes.fromhex("4a90"),
            bytes([0xa9, actor, 0x8d, 0x00, 0x90]) + op(0x20, "s2_tick"),
            bytes([0xa9, third, 0x8d, 0x00, 0x90]) + op(0x20, "n1_field_tick"), op(0x20, "update_enemies"))

    # 3. p00:$41EA: 64 updates of silence at every field (re)start. The
    # difficulty is no longer fixed here: n1_rank_audit checks E111.
    reset = code(actor, "s2_reset", "s2_rng")
    require("s2_reset", reset, bytes([0xa9, f["startup_frames"]]) + op(0x8d, 0x7d4f))
    if op(0x8d, 0x6551) in reset:
        raise ValueError("s2_reset still fixes the difficulty")

    # 4. Tandas, p03:$A50E-$A5AF, through field_open_groups and s3_member.
    t = f["tanda"]
    groups = code(third, "field_open_groups", "s3_sector")
    require("field_open_groups", groups, bytes([0xc9, t["limit"]]), bytes([0x29, t["grid"]]),
            op(0x20, "third_squad"), bytes.fromhex("a511c90290"), bytes.fromhex("c90690"),
            op(0xb9, "s7_open_y"), bytes([0xa9, t["members"]]))
    heights = list(read(third, "s7_open_y", 2))
    if heights != [cart_y(t["heights"]["top"]), cart_y(t["heights"]["bottom"])]:
        raise ValueError(("Tanda heights", heights))
    member = code(third, "s3_member", "s3_random")
    require("s3_member", member, bytes([0xc9, t["start_when_live_below"]]), bytes([0xa9, t["x"]]),
            op(0x20, "third_alloc"), bytes([0xa9, t["gaps"]["type_2"]]),
            bytes.fromhex("ad4b7d") + op(0x9d, 0x6634) + bytes.fromhex("186908") + op(0x9d, 0x32c))
    if bytes.fromhex("a511c907") in member:
        raise ValueError("Type 2 origin still depends on the room")
    turning = read(4, "turning_fighter", 8)
    if turning != bytes([0xa9, seventh, 0x8d, 0x00, 0x90]) + op(0x4c, "s7_turner"):
        raise ValueError(("Type 2 motion", turning.hex()))

    # 5. Fliers and Duckers enter 8 to the right of the MSX left edge in every field.
    alloc = code(actor, "s2_alloc", "s2_stone")
    require("s2_alloc", alloc, bytes.fromhex("9d2003c90390"), bytes.fromhex("c906b0"), bytes.fromhex("ad4b7d186908"))
    if bytes.fromhex("a411c007") in alloc:
        raise ValueError("Flier origin still depends on the room")

    # 6. The producers of bits 2 and 3, p03:$A60D and $A648, for field 1.
    g = f["groups"]
    walkers = code(third, "s4_walkers", "s4_ground_wave")
    require("s4_walkers", walkers, bytes([0xa9, g["bit2_left"]["count"]]),
            op(0xad, RAM["n1_walk_gap"]), op(0xb9, "s4_walk_y"),
            bytes([0xa9, g["bit2_left"]["x"]]), bytes([0xa9, g["bit2_left"]["type"]]))
    if list(read(third, "s4_walk_y", 8)) != [cart_y(v) for v in g["bit2_left"]["rows"]]:
        raise ValueError("Ducker rows")
    wave = code(third, "s4_ground_wave", "s4_start_nodes")
    require("s4_ground_wave", wave, bytes([0xa0, g["bit3_bottom"]["count"]]),
            op(0xad, RAM["n1_jump_gap"]), bytes([0xa9, cart_y(g["bit3_bottom"]["y"])]),
            bytes([0xa9, g["bit3_bottom"]["x"]]), bytes([0xa9, g["bit3_bottom"]["type"]]))

    stage1 = f["stages"][1]["sectors"]
    return {
        "source": "final N8 iNES PRG",
        "msx": f["msx_sha256"],
        "sector_masks_by_room": {st-1: list(table[16*(st-1):16*st]) for st in range(1, 9)},
        "room0_withheld_bits": N1_WITHHELD,
        "room0_withheld_sectors": [i for i, m in enumerate(stage1) if m & N1_WITHHELD],
        "startup_updates": f["startup_frames"],
        "tanda": {"rooms": [0, 1, 6, 7], "heights_nes": heights, "heights_msx": [t["heights"]["top"], t["heights"]["bottom"]],
                  "entry_x_msx": t["x"], "entry_x_nes": cart_x(t["x"]), "limit": t["limit"], "grid": t["grid"] + 1,
                  "members": t["members"], "start_when_live_below": t["start_when_live_below"], "gap": t["gaps"]["type_2"]},
        "type2_motion": "s7_turner in every field",
        "flier_x_offset": 8,
        "walkers": {"count": g["bit2_left"]["count"], "rows_nes": list(read(third, "s4_walk_y", 8)),
                    "wait": f"${g['bit2_left']['wait_base']:02X} - 4*E111"},
        "jumpers": {"count": g["bit3_bottom"]["count"], "y_nes": cart_y(g["bit3_bottom"]["y"]),
                    "wait": f"${g['bit3_bottom']['wait_base']:02X} - 4*E111"},
    }
