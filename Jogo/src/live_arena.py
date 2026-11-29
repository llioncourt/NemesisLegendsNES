"""Compile bounded, renderer-on VRAM uploads for the six scrolling arena entrances."""


def live_batches(scene, first, slot):
    if first%4 not in (0,1) or len(scene)!=26*32:
        raise ValueError("Unsupported arena nametable boundary")
    side=0 if first%4 else 31
    shadow=int(side==0)
    prefix=f'live_{slot}_'
    chunks = [[] for _ in range(4)]
    edge = []
    for y in range(4,26):
        addr=0x2000+32*y
        chunks[(y-4)//6].append((addr+shadow,scene[32*y+shadow:32*y+shadow+31]))
    for row in range(1,7):
        addr=0x23c0+row*8
        value=0xf0 if row==6 else 0
        chunks[-1].append((addr+shadow,bytes([value])*7))
        edge.append((addr+side//4,bytes([value])))
    def commands(name, spans, vertical=None):
        lines=[name+":"]
        if vertical is not None:
            lines.extend((" lda #$a4"," sta $2000"))
            spans=[vertical,*spans]
        for i,(dest,data) in enumerate(spans):
            if vertical is not None and i==1:
                lines.extend((" lda #$a0"," sta $2000"))
            lines.extend((f" lda #{dest>>8}"," sta $2006",f" lda #{dest&255}"," sta $2006"))
            old=None
            for value in data:
                if value!=old:
                    lines.append(f" lda #{value}")
                    old=value
                lines.append(" sta $2007")
        return "\n".join([*lines," rts",""])
    targets=[prefix+'batch_'+str(i) for i in range(len(chunks))]+[prefix+'edge']
    assembly="".join(commands(targets[i],s) for i,s in enumerate(chunks))
    assembly+=commands(targets[-1],edge,(0x2080+side,scene[128+side:832:32]))
    assembly+=prefix+'end:\n'
    directory=''
    for part,op in (("lo","<"),("hi",">")):
        directory+=prefix+'ptr_'+part+':\n db '+','.join(op+t for t in targets)+'\n'
    for name,op in (("lo","<"),("hi",">")):
        bounds=targets+[prefix+'end']
        directory+=prefix+'size_'+name+':\n db '+','.join(f'{op}({b}-{a})' for a,b in zip(bounds,bounds[1:]))+'\n'
    return assembly,directory
