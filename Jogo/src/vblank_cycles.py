"""Static longest-path bound for the flight NMI from the assembled instructions."""
from functools import lru_cache
import struct

def flight_nmi_cycles(rom,labels,third_bank):
    bank=rom[16+4*8192:16+5*8192]
    def byte(pc):
        page={0x8000:3,0xa000:4,0xc000:third_bank,0xe000:rom[4]*2-1}[pc&0xe000]
        return rom[16+8192*page+(pc&8191)]
    def target(pc):return byte(pc+1)+256*byte(pc+2)
    def unique(signature,start,end):
        data=bank[start-0xa000:end-0xa000]
        if data.count(signature)!=1:raise ValueError(("NMI path",signature.hex()))
        return start+data.index(signature)+len(signature)-1
    # RAM display lists come from six cartridge banks. Count their actual
    # instructions, including the terminating RTS, before timing the NMI.
    batches=[]
    edges=[]
    for variant,slot in enumerate((0,1,2,3,4,12,14,16)):
        for i in range(5):
            base=16+8192*(third_bank+2+byte(labels["live_bank_slot"]+variant))
            pc=labels[f'live_{slot}_'+('edge' if i==4 else f'batch_{i}')]&8191
            ticks=0
            while pc<8192 and rom[base+pc]!=0x60:
                op=rom[base+pc]
                if op==0xa9: size,cost=2,2
                elif op==0x8d: size,cost=3,4
                else: raise ValueError(('Unbounded RAM display list',slot,i,pc,op))
                ticks+=cost
                pc+=size
            if pc>=8192: raise ValueError('Display list crosses its bank')
            (edges if i==4 else batches).append(ticks+6)
    # Stage 2 rebuilds the animated-rock list from one of the four sorted
    # MSX coordinate tables. At most 33 adjacent columns can be published.
    rock_base=16+8192*(third_bank+15)
    def rocks(label,n):
        ofs=rock_base+(labels[label]&8191)
        return rom[ofs:ofs+n]
    rock_cost=0
    for i,count in enumerate(rocks('p2_anim_count',4)):
        xs=rocks('p2_acol_'+str(i),count)
        peak=max(sum(left<=x<left+33 for x in xs) for left in range(-32,256))
        rock_cost=max(rock_cost,18*peak+6)
    ruin_bank=third_bank+17
    start=16+8192*ruin_bank+(labels['p3_flush_limit']&8191)
    assert rom[start]==0xa9 and rom[start+2:start+5]==bytes.fromhex('8d4477')
    ruin_writes=rom[start+1]+2
    assert 5*ruin_writes+1<=0x7480-0x7200
    rock_cost=max(rock_cost,6*ruin_writes+6)
    if rocks('p2_write_cell',15)!=bytes.fromhex('a9008d0620a9008d0620a9008d0720'):
        raise ValueError('Animated rock PPU instruction timing')
    start,end=labels["game_nmi"],labels["game_rti"]
    # Only a physical flight VBlank reaches this path. Menu and cutscene NMIs
    # have independent upload routines and are outside this particular bound.
    take={unique(bytes.fromhex("2c022030"),start,end),
          unique(bytes.fromhex("adf607f0"),start,end),
          unique(bytes.fromhex("ad9a05c90290"),start,end)}
    # Indexed reads allow a page crossing even if a particular array stays
    # on one page. Writes include their full bus cost.
    costs={0x48:(1,3),0x68:(1,4),0x8a:(1,2),0x98:(1,2),0xa8:(1,2),0xaa:(1,2),
           0x2c:(3,4),0xee:(3,6),0xa9:(2,2),0xa2:(2,2),0xad:(3,4),0xa5:(2,3),
           0x85:(2,3),0x8d:(3,4),0xbd:(3,5),0xe8:(1,2),0xe0:(2,2),0x29:(2,2),
           0xc9:(2,2),0x09:(2,2),0x4a:(1,2),0x0a:(1,2),0x18:(1,2),0x38:(1,2),
           0x69:(2,2),0xe9:(2,2),0x05:(2,3),0x0d:(3,4),0x86:(2,3),0x8e:(3,4),0xcd:(3,4),0xa6:(2,3),0x8c:(3,4),0xac:(3,4),0xcc:(3,4),0xb9:(3,5),
           0xae:(3,4),0xa0:(2,2),0xc0:(2,2),0xc8:(1,2)}
    def immediate_before_store(bank,name,after,store):
        p=16+8192*bank+(labels[name]&8191)
        code=rom[p:p+labels[after]-labels[name]]
        hits=[code[i+1] for i in range(len(code)-4) if code[i]==0xa9 and code[i+2:i+5]==store]
        assert len(hits)==1,(name,store.hex(),hits)
        return hits[0]
    hull_writes=immediate_before_store(2,'p4_publish','p4_emit_store',bytes.fromhex('8d2762'))
    field_writes=2+immediate_before_store(55,'p5_flush','p5_transfer',bytes.fromhex('8dc162'))
    family_writes=max(hull_writes,field_writes)
    assert 5*family_writes+1<=0x7480-0x7200
    factory=False
    forced={}
    def branch_at(label,limit,pattern):
        p=labels[label];data=bytes(byte(pc) for pc in range(p,p+limit));assert data.count(pattern)==1
        return p+data.index(pattern)+len(pattern)-1
    factory_hud=branch_at("arm_hud",165,bytes.fromhex("ad3971f0"))
    factory_palette=branch_at("flow_set_obj",28,bytes.fromhex("ad3971f0"))
    @lru_cache(maxsize=None)
    def path(pc,back=()):
        op=byte(pc)
        if op in (0x40,0x60):return 6
        if op==0x6c:
            if pc!=labels['live_execute'] or target(pc)!=0xee:
                raise ValueError(('Unknown indirect NMI jump',hex(pc)))
            return 5+max(max(batches),path(labels['live_commit']),path(labels['sixth_sky_commit']),path(labels['sixth_palette_commit']))
        if op==0x4c:return 3+path(target(pc),back)
        if op==0x20:
            # A motion step moves at most one tile on one axis. Even a
            # diagonal union is bounded by 13x11 tiles and 4x4 attributes.
            # Each row uses two $2006 writes. Each immediate/STA pair is six cycles.
            if target(pc)==0x7200 and pc==labels['p2_pattern_list']:
                return 6+(factory_light_cost if factory else rock_cost)+path(pc+3,back)
            if target(pc)==0x7200 and pc==labels['live_first_hull']:
                # At x=248,y=96 only one tile and one attribute column are visible.
                return 6+30*6+6+path(pc+3,back)
            if target(pc)==0x7200 and pc==labels['live_shadow_list']:
                return 6+max(batches)+path(pc+3,back)
            if target(pc)==0x6800 and pc==labels['sixth_sky_commit']:
                # LDX, 32 clears, LDX/LDY, 32 writes and RTS. Each cell
                # contains two immediate/STAs to PPUADDR and one STX/STY.
                return 6+(2+32*16+4+32*16+6)+path(pc+3,back)
            if target(pc)==0x6800 and pc==labels['live_commit']:
                return 6+max(edges)+path(pc+3,back)
            if target(pc)==0x7200:
                # Type four caps differential hull/beam drawing at 145 writes,
                # plus five attribute rows of four cells and two address writes.
                assert 145+5*(4+2)<=13*11+4*4+2*(11+4)
                writes=family_writes if factory else 13*11+4*4+2*(11+4)
                return 6+writes*6+6+path(pc+3,back)
            return 6+path(target(pc))+path(pc+3,back)
        if op in (0x10,0x30,0x90,0xb0,0xd0,0xf0):
            displacement=byte(pc+1);dest=pc+2+(displacement if displacement<128 else displacement-256)
            branch=3+int((pc+2)//256!=dest//256)
            if forced.get(pc) is False:return 2+path(pc+2,back)
            if pc in take or forced.get(pc) is True:return branch+path(dest,back)
            fall=2+path(pc+2,tuple((k,v) for k,v in back if k!=pc))
            if dest<pc:
                if byte(pc-2) not in (0xe0,0xc0):raise ValueError(("Unbounded flight NMI loop",hex(pc)))
                counts=dict(back);n=counts.get(pc,0)
                if n>=byte(pc-1)-1:return fall
                counts[pc]=n+1
                return max(fall,branch+path(dest,tuple(sorted(counts.items()))))
            return max(fall,branch+path(dest,back))
        if op not in costs:raise ValueError(("Unaccounted NMI opcode",hex(pc),hex(op)))
        size,ticks=costs[op]
        if op==0x8d and target(pc)==0x4014:ticks+=514
        return ticks+path(pc+size,back)
    # Include seven interrupt-entry cycles and a seven-cycle interrupted
    # foreground instruction. OAM DMA is charged inside the store path.
    def field_table(label,n):
        p=16+8192+(labels[label]&8191)
        return rom[p:p+n]
    starts=field_table('p4_light_first',19)
    xs=field_table('p4_lx',starts[-1]);ys=field_table('p4_ly',starts[-1])
    lights=[(sector*32+xs[i],ys[i]>>7) for sector in range(18) for i in range(starts[sector],starts[sector+1])]
    factory_light_cost=6+18*max(sum(left<=x<left+32 and tag==n for x,tag in lights) for left in range(548) for n in (0,1))
    # Only the eight earlier arenas prepare live batches. Read the branch that
    # follows the actual NMI's BIT PPUSTATUS / LDA live_pending sequence.
    sig=bytes.fromhex('2c0220')
    live=next(pc for pc in range(start,end-7) if bytes(byte(pc+j) for j in range(3))==sig and byte(pc+3) in (0xa5,0xad) and byte(pc+(5 if byte(pc+3)==0xa5 else 6))==0xf0)
    live+=5 if byte(live+3)==0xa5 else 6
    bounds=[]
    for factory in (False,True):
        forced={factory_hud:not factory,factory_palette:not factory}
        if factory:forced[live]=True
        path.cache_clear();bounds.append(14+path(start))
    return max(bounds)
