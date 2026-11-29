"""Deduplicate twelve-byte scanlines of the native 96px background bosses."""
import numpy as np

def hull_table(name,frames,db):
    rows={}
    directory=[]
    for frame in frames:
        if frame.shape[1]!=96:raise ValueError(name)
        indices=[]
        for row in (frame!=0):
            mask=np.packbits(row.astype(np.uint8),bitorder="little").tobytes()
            indices.append(rows.setdefault(mask,len(rows)))
        directory.append(indices)
    if len(rows)>256:raise ValueError(("Hull scanlines",name,len(rows)))
    labels=[f"{name}_form_{i}" for i in range(len(directory))]
    masks=[f"{name}_row_{i}" for i in range(len(rows))]
    def pointers(prefix,names):
        return "".join(f"{prefix}_{p}:\n"+"".join(" db "+",".join(op+k for k in names[i:i+16])+"\n" for i in range(0,len(names),16)) for p,op in (("lo","<"),("hi",">")))
    return (pointers(name+"_form",labels)+pointers(name+"_ink",masks)
            +"".join(db(k,v) for k,v in zip(labels,directory))+"".join(db(k,v) for k,v in zip(masks,rows)))
