"""Blocos de nomes RLE2 e composição das três faixas do modo SCREEN 2."""
import numpy as np
from PIL import Image

def rle2(v,addr):
    out=[]
    while v(addr):
        op=v(addr);addr+=1;n=op&63;kind=op>>6
        if kind==3:
            n=n or 256
            out.extend(v(addr+j) for j in range(n));addr+=n
        else:
            first=v(addr);addr+=1
            step=(0,1,-1)[kind]
            out.extend((first+step*j)&255 for j in range(n or 256))
    return bytes(out)
def render_screen(mem,nt,pal):
    names=np.asarray(nt,dtype=np.int32).reshape(24,32)
    pat=np.frombuffer(mem,np.uint8)
    loc=(np.arange(24)//8)[:,None,None]*2048+names[:,:,None]*8+np.arange(8)
    draw=np.unpackbits(pat[8192+loc][:,:,:,None],axis=-1)
    colour=pat[loc][:,:,:,None]
    pixels=np.where(draw!=0,colour>>4,colour&15)
    return Image.fromarray(pal[pixels].transpose(0,2,1,3,4).reshape(192,256,3))
def put_rect(arr,stride,dest,w,h,stream):
    assert len(stream)>=w*h
    for y in range(h):
        o=dest+stride*y;arr[o:o+w]=stream[w*y:w*(y+1)]
