"""Store repeated runs of literal SCC+ events once within each 8 KiB PRG window."""
from collections import Counter
import struct


def store_lane(storage, raw, loop, width):
    events = [bytes(raw[i:i+width]) for i in range(0, len(raw), width)]
    cut = len(events) if loop is None else loop // width
    sections = [events[:cut], events[cut:]]
    phrases = []
    for n in (64, 48, 32, 24, 16, 12, 8, 6, 4, 3, 2):
        count = Counter()
        for section in sections:
            for i in range(len(section)-n+1):
                run = tuple(section[i:i+n])
                if all(isinstance(x, bytes) for x in run):
                    count[run] += 1
        for run, hits in count.most_common():
            if (hits-1)*n*width <= 3*(hits+1):
                continue
            found = []
            for section in sections:
                i = 0
                matches = []
                while i <= len(section)-n:
                    if section[i] == run[0] and tuple(section[i:i+n]) == run:
                        matches.append(i)
                        i += n
                    else:
                        i += 1
                found.append(matches)
            hits = sum(map(len, found))
            if (hits-1)*n*width <= 3*(hits+1):
                continue
            for section, matches in zip(sections, found):
                for i in reversed(matches):
                    section[i:i+n] = [len(phrases)]
            phrases.append(b''.join(run))
    def size(section):
        return sum(len(x) if isinstance(x, bytes) else 3 for x in section)
    main_size = sum(map(size, sections)) + 3
    total = main_size + sum(len(p)+3 for p in phrases)
    bank, base = storage.add(bytes(total))
    tail = bytearray()
    targets = []
    for phrase in phrases:
        targets.append(base+main_size+len(tail))
        tail.extend(phrase+b'\0\0\1')
    main = bytearray()
    for section in sections:
        for item in section:
            if isinstance(item, bytes):
                main.extend(item)
            else:
                main.extend(struct.pack('<BH', 0, targets[item] & 0x7fff))
    loop_addr = 0 if loop is None else base+size(sections[0])
    main.extend(struct.pack('<BH', 0, loop_addr))
    payload = bytes(main+tail)
    storage.write(bank, base, payload)
    return bank, base, payload


def decode_lane(blob, base, width):
    """Read linked native calls, returns and the final loop, with bounded addresses."""
    pc = 0
    resume = None
    starts = {}
    events = []
    visited = set()
    while (pc, resume) not in visited:
        visited.add((pc, resume))
        if not 0 <= pc <= len(blob)-3:
            raise ValueError(('Score PC', pc))
        if resume is None:
            starts[pc] = len(events)
        if blob[pc]:
            if pc+width > len(blob):
                raise ValueError('Truncated note')
            events.append(bytes(blob[pc:pc+width]))
            pc += width
            continue
        target = int.from_bytes(blob[pc+1:pc+3], 'little')
        if target == 0x100 and resume is not None:
            pc, resume = resume, None
        elif 0x4000 <= target < 0x6000 and resume is None:
            resume, pc = pc+3, (target | 0x8000)-base
        elif resume is None and (not target or target-base in starts):
            return events, (starts[target-base] if target else None)
        else:
            raise ValueError(('Invalid score control', pc, target, resume))
    raise ValueError('Unterminated native score')
