"""Store repeated runs of literal SCC+ events once within each 8 KiB PRG window.

Score banks (store_scores) begin with token tables: byte $C000+t is the
duration of token t, $C100+t the pitch and, for four-byte SCC+ events,
$C200+t and $C300+t the instrument/level and noise bytes. A lane is a byte
stream of tokens 1..254, $FF followed by one literal event, or $00 followed
by a control word (end/loop, phrase call $4000-$5FFF, return $0100).
$C000 itself holds the literal stride (1 + event width), $C0FF (the duration
of token $FF) is 0 and $C100 is $80 in four-page banks, 0 in two-page banks.
"""
from collections import Counter
import struct

ESCAPE = 0xff
TABLE_PAGES = {2: 2, 4: 4}
BANK_BYTES = 8192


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


def factor(events, loop):
    """Greedy phrase factoring of one lane, costed at one byte per token."""
    cut = len(events) if loop is None else loop
    sections = [list(events[:cut]), list(events[cut:])]
    phrases = []
    for n in (64, 48, 32, 24, 16, 12, 8, 6, 4, 3, 2):
        count = Counter()
        for section in sections:
            for i in range(len(section)-n+1):
                run = tuple(section[i:i+n])
                if all(isinstance(x, bytes) for x in run):
                    count[run] += 1
        for run, hits in count.most_common():
            if (hits-1)*n <= 3*(hits+1):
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
            if (hits-1)*n <= 3*(hits+1):
                continue
            for section, matches in zip(sections, found):
                for i in reversed(matches):
                    section[i:i+n] = [len(phrases)]
            phrases.append(run)
    return sections, phrases


def bank_plan(lanes, width):
    """Token table (the 254 most used events) and exact size of a score bank."""
    use = Counter()
    control = 0
    for sections, phrases in lanes:
        for section in sections:
            for item in section:
                if isinstance(item, int):
                    control += 3
                else:
                    use[item] += 1
        for phrase in phrases:
            use.update(phrase)
        control += 3*(len(phrases)+1)
    ranked = sorted(use.items(), key=lambda pair: -pair[1])[:254]
    tokens = {event: number for number, (event, _) in enumerate(ranked, 1)}
    size = 256*TABLE_PAGES[width] + control
    size += sum(n*(1 if event in tokens else 1+width) for event, n in use.items())
    return size, tokens


def lane_payload(sections, phrases, tokens, base, looped):
    def symbol(event):
        return bytes([tokens[event]]) if event in tokens else bytes([ESCAPE])+event
    def size(section):
        return sum(3 if isinstance(x, int) else len(symbol(x)) for x in section)
    main_size = sum(map(size, sections)) + 3
    tail = bytearray()
    targets = []
    for phrase in phrases:
        targets.append(base+main_size+len(tail))
        tail.extend(b''.join(map(symbol, phrase))+b'\0\0\1')
    main = bytearray()
    for section in sections:
        for item in section:
            if isinstance(item, int):
                main.extend(struct.pack('<BH', 0, targets[item] & 0x7fff))
            else:
                main.extend(symbol(item))
    main.extend(struct.pack('<BH', 0, base+size(sections[0]) if looped else 0))
    return bytes(main+tail)


def store_scores(storage, lanes, width, capacity=5120):
    """Pack (raw events, loop byte offset) lanes into token banks opened at $C000.

    Lanes keep their order and fill a bank until its exact size would pass
    `capacity`; the rest of each window stays available to other data.
    Returns (bank, address, payload) for every lane."""
    factored = []
    for raw, loop in lanes:
        events = [bytes(raw[i:i+width]) for i in range(0, len(raw), width)]
        factored.append(factor(events, None if loop is None else loop // width))
    groups = [[]]
    for i in range(len(lanes)):
        trial = groups[-1]+[i]
        if groups[-1] and bank_plan([factored[j] for j in trial], width)[0] > capacity:
            groups.append([i])
        else:
            groups[-1] = trial
    placed = [None]*len(lanes)
    for group in groups:
        size, tokens = bank_plan([factored[j] for j in group], width)
        if size > BANK_BYTES:
            raise ValueError(('Score lane exceeds one PRG window', size))
        image = bytearray(256*TABLE_PAGES[width])
        for event, number in tokens.items():
            for k, value in enumerate(event):
                image[256*k+number] = value
        image[0] = 1+width                # literal stride; token 255 keeps duration 0
        image[0x100] = 0x80 if width == 4 else 0
        payloads = []
        for j in group:
            sections, phrases = factored[j]
            base = 0xc000+len(image)
            payload = lane_payload(sections, phrases, tokens, base, lanes[j][1] is not None)
            payloads.append((j, base, payload))
            image.extend(payload)
        if len(image) != size:
            raise ValueError(('Score bank size', len(image), size))
        bank, origin = storage.fresh(bytes(image))
        if origin != 0xc000:
            raise ValueError('Score bank must start at $C000')
        for j, base, payload in payloads:
            placed[j] = (bank, base, payload)
    return placed


def read_lane(read, bank, address, width, length=None):
    """Decode a token lane from a cartridge reader: read(bank, address, count)."""
    table = read(bank, 0xc000, 256*TABLE_PAGES[width])
    if table[0] != 1+width or table[0xff] or table[0x100] != (0x80 if width == 4 else 0):
        raise ValueError(('Score token bank', bank, table[0], table[0xff], table[0x100]))
    blob = read(bank, address, length if length else 0xe000-address)
    return decode_lane(blob, address, width, table)


def decode_lane(blob, base, width, table=None):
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
            if table is None:
                step, event = width, bytes(blob[pc:pc+width])
            elif blob[pc] == ESCAPE:
                step, event = 1+width, bytes(blob[pc+1:pc+1+width])
            else:
                step, event = 1, bytes(table[256*k+blob[pc]] for k in range(width))
            if pc+step > len(blob):
                raise ValueError('Truncated note')
            events.append(event)
            pc += step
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
