"""Select native CHR windows for reconstructed art, with a measured pixel error."""
from functools import lru_cache
import numpy as np
from assets import RGB, encode_background

def unpack(patterns):
    raw=np.frombuffer(b''.join(patterns),np.uint8).reshape(-1,16)
    return (np.unpackbits(raw[:,:8],axis=1)+2*np.unpackbits(raw[:,8:],axis=1)).astype(np.uint8)


class NativePictures:
    def __init__(self,atlas):
        self.atlas=atlas
        self.pages=np.asarray([unpack(row) for row in atlas.pages])
        self.available=np.ones((len(atlas.pages),64),bool)
        for i,free in enumerate(atlas.free):
            for j in free:self.available[i,j]=False

    def band(self,grid,sheet,allowance):
        ids,counts=np.unique(grid,return_counts=True)
        pats=[sheet[16*int(i):16*(int(i)+1)] for i in ids]
        # Compare the entire eight-by-eight tile including its contour. The
        # four colour indices distinguish edges, solid paint and transparency.
        target=unpack(pats)
        size=len(pats)
        candidates=self.pages.reshape(-1,64)
        # A squared pixel metric represented as the symmetric differences of
        # three thresholds; GEMM stays small for an eight-row raster band.
        def indicators(p):
            return np.concatenate((p!=0,p==1,p==2,p==3),axis=1)
        x=indicators(target).astype(np.float32)
        y=indicators(candidates).astype(np.float32)
        x[:,:64]*=2
        y[:,:64]*=2
        costs=(np.sum(x*x,axis=1)[:,None]+np.sum(y*y,axis=1)[None,:]-2*(x@y.T)).astype(np.int16)
        costs=costs.reshape(size,-1,64)
        costs[:,~self.available]=30000
        best_tile=costs.argmin(axis=2)
        best=np.take_along_axis(costs,best_tile[:,:,None],axis=2)[:,:,0]
        allowance=min(allowance,sum(map(len,self.atlas.free)))
        regs=[];error=np.full(size,30000,np.int16)
        free_count=np.array([len(s) for s in self.atlas.free])
        for pos in range(4):
            trial=np.minimum(error[:,None],best)*counts[:,None]
            # Free slots can be allocated exactly to the most expensive tiles.
            if allowance:
                ordered=np.sort(trial,axis=0)[::-1]
                prefix=np.vstack((np.zeros((1,len(free_count)),np.int64),np.cumsum(ordered,axis=0)))
                n=np.minimum(size,np.minimum(allowance,free_count+sum(free_count[r] for r in regs)))
                score=trial.sum(axis=0)-prefix[n,np.arange(len(n))]
            else:score=trial.sum(axis=0)
            if regs:score[regs]=np.iinfo(np.int64).max
            choice=int(score.argmin());regs.append(choice)
            error=np.minimum(error,best[:,choice])
        indices=best[:,regs].argmin(axis=1)
        physical=np.asarray(regs)[indices]
        names=(64*indices+best_tile[np.arange(size),physical]).astype(np.uint8)
        improvement=error.astype(np.int64)*counts
        for j in np.argsort(-improvement,kind='stable')[:allowance]:
            if not improvement[j]:break
            reg=next((i for i,p in enumerate(regs) if self.atlas.free[p]),None)
            if reg is None:break
            p=regs[reg];slot=min(self.atlas.free[p]);self.atlas.free[p].remove(slot)
            self.atlas.pages[p][slot]=pats[j]
            loc=1024*p+16*slot;self.atlas.cart[loc:loc+16]=pats[j]
            self.pages[p,slot]=target[j];self.available[p,slot]=True
            names[j]=64*reg+slot;error[j]=0
        lookup=np.zeros(int(ids[-1])+1,np.uint8);lookup[ids]=names
        mapped=lookup[grid]
        rendered=self.pages[np.asarray(regs)[mapped//64],mapped%64]
        wanted=target[np.searchsorted(ids,grid)]
        # Report actual equal pixels rather than the weighted selection cost.
        return mapped,regs,int(np.count_nonzero(rendered!=wanted))

    def picture(self,image,rows_per_band,allowance):
        grid,attrs,sheet,ink=encode_background(image,max_tiles=None)
        mapped=np.zeros_like(grid,dtype=np.uint8);regs=[];different=0
        cuts=list(range(0,len(grid),rows_per_band))
        for i,y in enumerate(cuts):
            ix=slice(y,y+rows_per_band)
            native,deck,n=self.band(grid[ix],sheet,allowance//len(cuts)+(i<allowance%len(cuts)))
            mapped[ix]=native;regs.append(deck);different+=n
        return mapped,attrs,ink,regs,different
