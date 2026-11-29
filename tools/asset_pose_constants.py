"""Propagação de constantes em pequenos trechos 6502, limitada aos seletores de figura e cor."""
from asset_nes_banked import u16


def paths(raw,phys,root,advance,visual,attribute,parameter,parameter_addr,protected,existing=(0,0)):
    # Node facts describe two visual fields and constant expressions used by their stores.
    # Unknown RAM reads have no value. Unknown side effects make the selector ineligible.
    def signed(n):return (n^128)-128
    def flags(n):return (None,None) if n is None else (int(n==0),int(bool(n&128)))
    todo=[(root,(),None,None,None,None,None,*existing,frozenset())];seen=set();ends=[]
    while todo:
        pc,calls,A,Y,C,Z,N,rec,ink,stores=todo.pop()
        key=(pc,calls,A,Y,C,Z,N,rec,ink)
        if key in seen:continue
        seen.add(key)
        if len(seen)>420 or len(calls)>4 or not 0x8000<=pc<0xfffd:return
        if pc in advance and not calls:
            ends.append((rec,ink,stores,True));continue
        p=phys(pc);op,k=raw[p:p+2];addr=u16(raw,p+1);length=1
        if op==0x60:
            if not calls:ends.append((rec,ink,stores,False));continue
            todo.append((calls[-1],calls[:-1],A,Y,C,Z,N,rec,ink,stores));continue
        if op in (0x4c,0x20):
            if op==0x20:calls=calls+(pc+3,)
            todo.append((addr,calls,A,Y,C,Z,N,rec,ink,stores));continue
        if op in (0x10,0x30,0x90,0xb0,0xd0,0xf0,0x50,0x70):
            test={0x10:N,0x30:N,0x90:C,0xb0:C,0xd0:Z,0xf0:Z,0x50:None,0x70:None}[op]
            want=int(op in (0x30,0xb0,0xf0,0x70))
            if test is None or test==want:
                todo.append((pc+2+signed(k),calls,A,Y,C,Z,N,rec,ink,stores))
            if test is not None and test==want:continue
            length=2
        elif op==0xa9:A=k;length=2;Z,N=flags(A)
        elif op==0xa0:Y=k;length=2;Z,N=flags(Y)
        elif op in (0xa8,0x98):
            if op==0xa8:Y=A
            else:A=Y
            Z,N=flags(A)
        elif op in (0xc8,0x88):
            if Y is not None:Y=(Y+(1 if op==0xc8 else -1))&255
            Z,N=flags(Y)
        elif op in (0x18,0x38):C=int(op==0x38)
        elif op==0xa6 and k==0x10:length=2;Z=N=None
        elif op in (0xa4,0xb4,0xac,0xbc):
            length=3 if op>=0xa0 and op in (0xac,0xbc) else 2
            Y=(parameter if addr==parameter_addr else ink if addr==attribute else rec if addr==visual else None) if op==0xbc else None
            Z,N=flags(Y)
        elif op in (0xa1,0xa5,0xb1,0xb5,0xad,0xbd,0xb9):
            length=2 if op in (0xa1,0xa5,0xb1,0xb5) else 3
            if op==0xbd:A={parameter_addr:parameter,visual:rec,attribute:ink}.get(addr)
            elif op==0xad and addr>=0x8000:A=raw[phys(addr)]
            elif op==0xb9 and addr>=0x8000 and Y is not None:A=raw[phys((addr+Y)&65535)]
            else:A=None
            Z,N=flags(A)
        elif op in (0x09,0x29,0x49,0x69,0xe9):
            length=2
            if op in (0x69,0xe9):
                v=None if A is None or C is None else A+(k if op==0x69 else k^255)+C
                A=None if v is None else v&255;C=None if v is None else int(v>255)
            elif A is not None:A={0x09:A|k,0x29:A&k,0x49:A^k}[op]
            Z,N=flags(A)
        elif op in (0x0a,0x4a,0x2a,0x6a):
            if A is not None:
                old=A
                if op==0x0a:A=(old<<1)&255
                if op==0x4a:A=old>>1
                if op==0x2a:A=None if C is None else ((old<<1)|C)&255
                if op==0x6a:A=None if C is None else (old>>1)|(C<<7)
                C=int(bool(old&(128 if op in (0x0a,0x2a) else 1)))
            else:C=None
            Z,N=flags(A)
        elif op in (0xc9,0xc0):
            length=2;v=A if op==0xc9 else Y
            C=None if v is None else int(v>=k);Z,N=flags(None if v is None else (v-k)&255)
        elif op==0x9d:
            if addr>=0x8000 or addr==parameter_addr or addr in protected:return
            if addr==visual:rec=A;stores=stores|{p}
            if addr==attribute:ink=A;stores=stores|{p}
            length=3
        elif op in (0x8d,0x8c,0x8e,0xee,0xce,0xfe,0xde,0x4e,0x0e,0x2e,0x6e,0x1e,0x3e,0x5e,0x7e):
            if addr>=0x8000 or min(abs(addr-v) for v in (visual,attribute,parameter_addr,*protected))<18:return
            if op not in (0x8d,0x8c,0x8e):Z=N=None
            if op in (0x4e,0x0e,0x2e,0x6e,0x1e,0x3e,0x5e,0x7e):C=None
            length=3
        elif op in (0x84,0x85,0x86,0x94,0x95,0x96):length=2
        elif op in (0xe6,0xf6,0xc6,0xd6,0x24,0x2c):
            length=3 if op==0x2c else 2;Z=N=None
        elif op in (0xc5,0xd5,0xc4,0xcd,0xdd,0xd9,0xcc):
            C=Z=N=None;length=3 if op in (0xcd,0xdd,0xd9,0xcc) else 2
        elif op in (0x05,0x15,0x25,0x35,0x45,0x55,0x65,0x75,0xe5,0xf5,
                    0x0d,0x1d,0x19,0x2d,0x3d,0x39,0x4d,0x5d,0x59,0x6d,0x7d,0x79,0xed,0xfd,0xf9):
            length=3 if (op&15) in (9,13) else 2
            if (op&0xe0) in (0x60,0xe0):C=None
            A=Z=N=None
        elif op in (0x8a,0x68):A=Z=N=None
        elif op in (0x48,0xea):pass
        else:return
        todo.append((pc+length,calls,A,Y,C,Z,N,rec,ink,stores))
    if not ends:return
    values={(r,i) for r,i,_,_ in ends}
    if len(values)==1:
        r,i=next(iter(values))
        if r is not None and i is not None:
            return r,i,sorted({p for _,_,s,_ in ends for p in s}),all(advance for _,_,_,advance in ends)

