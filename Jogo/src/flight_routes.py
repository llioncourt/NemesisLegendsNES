"""Compile the first MSX cartridge's end distances, invisible triggers and branches."""
import struct


def route_tables(raw):
    def byte(bank, addr, opcode):
        pos = bank * 8192 + (addr & 8191)
        if raw[pos] != opcode:
            raise ValueError(f"Unexpected opcode at {bank}:{addr:04X}")
        return raw[pos + 1]

    def word(bank, addr, opcode):
        byte(bank, addr, opcode)
        return struct.unpack_from("<H", raw, bank * 8192 + (addr & 8191) + 1)[0]

    # 0x4499 holds two map extents and the initial scroll limit for each room.
    stops = [struct.unpack_from("<H", raw, 0x499 + 6 * s + 4)[0] for s in range(1, 13)]
    for i, addr in enumerate((0x6d36, 0x6d97, 0x6e04, 0x6e97, 0x6edf)):
        stops[i] = word(1, addr, 0x21)
    stops[5] = word(1, 0x7fe1, 0x11)
    enters = [255] * 12
    exits = [1, 2, 3, 4, 5, 6, 7, 255, 0, 0, 0, 0]
    for i, addr in zip((1, 2, 3, 6), (0x6d71, 0x6db2, 0x6e20, 0x6f24)):
        enters[i] = byte(1, addr, 0x3e) - 1
    for i, addr in enumerate((0x6f9c, 0x6fa5, 0x6fae, 0x6fb7), 8):
        exits[i] = byte(1, addr, 0x3e) - 1
    secret_limits = [0] * 12
    for i, addr in zip((1, 2, 3, 6), (0xb11e, 0xb123, 0xb114, 0xb119)):
        secret_limits[i] = word(3, addr, 0x21)
    gates = []
    for room, dest, ordinate, kind in (
        (0, 0xb086, 0xb08b, 0xb08d), (1, 0xb091, 0xb096, 0xb0bf),
        (2, 0xb09a, 0xb09f, 0xb0bf), (3, 0xb0a3, 0xb0a7, 0xb0a9),
        (3, 0xb0ad, 0xb0b2, 0xb0b4), (6, 0xb0b8, 0xb0bd, 0xb0bf)
    ):
        gates.append((room, word(3, dest, 0x11), byte(3, ordinate, 0x1e), byte(3, kind, 0x0e)))
    return {
        "end_lo": [s & 255 for s in stops], "end_hi": [s >> 8 for s in stops],
        "exit_normal": exits, "exit_bonus": enters,
        "bonus_end_lo": [s & 255 for s in secret_limits], "bonus_end_hi": [s >> 8 for s in secret_limits],
        "gate_room": [g[0] for g in gates], "gate_col_lo": [g[1] & 255 for g in gates],
        "gate_col_hi": [g[1] >> 8 for g in gates], "gate_y": [g[2] + 40 for g in gates],
        "gate_kind": [g[3] for g in gates],
        "gate_spawn_x": [byte(3, 0xb0c8, 0x36)], "gate_wait": [byte(3, 0xb129, 0x3e)],
        "entry_x": [raw[0x199]], "entry_y": [raw[0x197] + 40],
    }
