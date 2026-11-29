"""Título internacional e abertura animada japonesa de Nemesis 3. Formatos p00:4CB1 e 55CD."""
import sys
import numpy as np
from asset_rom import *
from asset_msx_scenes import Reads

def run():
    r=next(z for z in corpus() if z["platform"]=="MSX" and z["game"]=="nemesis3")
    b=AssetBook(r,"titulo");sys.path.insert(0,str(ROOT/"vendor/msx-nemesis3/tools"))
    import bloques as B,vram as V,nave as N
    assert B.ROM==b.raw;rom=Reads(b.raw);rom.reset();B.ROM=rom
    v=B.ventana_de(30);v0=B.ventana_de(0);v20=B.ventana_de(20)
    pal=np.asarray(N.PALETA,np.uint8)
    from asset_msx_screen import rle2,render_screen,put_rect
    from functools import partial
    render=partial(render_screen,pal=pal)
    def menu(mem,nt):
        for addr,dest,n in ((0x6020,0x3008,80),(0x6070,0x3090,208),(0x6000,0x3058,24),(0x6190,0x3088,8)):
            mem[dest:dest+n]=bytes(v20(addr+j) for j in range(n))
        mem[0x1008:0x1160]=b"\xf0"*0x158
        a=0x479c
        for k in range(2):
            dest=v0.w(a)-0x3800;a+=2
            while v0(a)!=255:
                c=v0(a);a+=1
                if c==254:dest=v0.w(a)-0x3800;a+=2
                else:nt[dest]=c;dest+=1
            a+=1
    rom.reset();mem=bytearray(16384);nt=bytearray(768)
    V.lista_graficos(mem,(20,21,22),0xa906)
    blocks=rle2(v,0x887a);assert len(blocks)==240
    put_rect(nt,32,0x84,24,10,blocks)
    nt[0x4a:0x56]=bytes(v(0x89ca+j) for j in range(12))
    menu(mem,nt)
    b.add("telas","titulo-internacional","Nemesis 3 · título internacional",render(mem,np.frombuffer(nt,np.uint8)),rom.ranges(),role="screen.title")
    rom.reset();mem=bytearray(16384);buf=bytearray(22*64)
    V.lista_graficos(mem,(20,21,22),0xa8d8);V.copias(mem,B.ventana_de(22),0xa8f1)
    V.rachas(mem,B.ventana_de(22),0xaec6,0x1800)
    halves=[bytes(v(0x88c0+j) for j in range(32)),bytes(v(0x88e0+j) for j in range(42))]
    l,r=0xe0,0x135;images=[]
    def viewport():
        scan=bytearray(768)
        for y in range(22):scan[y*32:(y+1)*32]=buf[y*64:y*64+32]
        return np.frombuffer(scan,np.uint8)
    for i,step in enumerate([-4]*12+[4]*6):
        put_rect(buf,64,l,16,2,bytes(32));put_rect(buf,64,r,6,7,bytes(42))
        l+=step;r-=step
        put_rect(buf,64,l,16,2,halves[0]);put_rect(buf,64,r,6,7,halves[1])
        img=render(mem,viewport());images.append(img)
        b.add("cenas",f"titulo-ja-mov-{i+1:02d}",f"Gofer no Yabou · montagem do logotipo · quadro {i+1}",img,
              {**rom.ranges(),"layout_reader":0x882f,"name_buffer_offsets":[l,r]},role="scene.title.frame")
    stream=io.BytesIO();images[0].save(stream,"PNG",save_all=True,append_images=images[1:],duration=1000/60,loop=1)
    b.add("animacoes","titulo-japones-abertura","Gofer no Yabou · encontro das duas partes do logotipo",stream.getvalue(),rom.ranges(),
          extension="png",role="scene.title.animation",detail={"segment":"12 passos de aproximação seguidos por seis passos de retorno","frames":18})
    buf[0x10e]=0x0a
    put_rect(buf,64,0x34d,6,6,bytes(v(0x890a+j) for j in range(36)))
    for dest in (0x40,0x840):mem[dest:dest+0x130]=bytes([0xf0])*0x130
    graphics=v.w(0x866b);copies=v.w(0x866d)
    V.lista_graficos(mem,(20,21,22),graphics)
    V.copias(mem,B.ventana_de(22),copies)
    letters=rle2(v,0x893b);assert len(letters)==28*6
    attributes=bytes(v(0x89b2+j) for j in range(24))
    def with_sprites(nt,sprites=True):
        frame=render(mem,nt).convert("RGBA")
        if sprites:
            for k in range(20,-1,-4):
                y,x,tile,colour=attributes[k:k+4]
                y=(y+1)%256
                if y>223:y-=256
                if colour&128:x-=32
                if not colour&15:continue
                obj=tms_pose([(0,0,sprite16(mem,tile),colour)],N.PALETA)
                frame.paste(obj,(x,y),obj)
        return frame.convert("RGB")
    for i in range(14):
        for y in range(6):
            for col in (13-i,14+i):
                tile=letters[y*28+col]
                if tile:buf[0x1c2+y*64+col]=tile
        b.add("cenas",f"titulo-ja-letras-{i+1:02d}",f"Gofer no Yabou · revelação das letras · passo {i+1}",with_sprites(viewport(),i>=2),
              {**rom.ranges(),"column_reader_cpu":0x87a6,"sprite_attributes_cpu":0x89b2},role="scene.title.frame")
    mem[0x1520:0x1698]=bytes(0x178)
    lower=rle2(v,0x892e);assert len(lower)==50
    def lower_at(dest):
        buf[dest+14:dest+16]=lower[:2];put_rect(buf,64,dest+64,16,3,lower[2:])
    dest=0x488;lower_at(dest)
    for a in (0x86b2,0x86b6,0x86ba,0x86be):
        mask,first,count,end=(v(a+j) for j in range(4));assert end==0
        for third in range(3):
            if mask & (4>>third):
                start=third*0x800+first*8
                mem[start:start+count*8]=bytes([0x80])*count*8
    buf[0x4a:0x56]=bytes(v(0x89ca+j) for j in range(12))
    for i in range(6):
        put_rect(buf,64,dest,16,4,bytes(64));dest-=64;lower_at(dest)
        b.add("cenas",f"titulo-ja-subida-{i+1:02d}",f"Gofer no Yabou · subtítulo · passo {i+1}",with_sprites(viewport()),
              {**rom.ranges(),"subtitle_reader_cpu":0x8805,"buffer_offset":dest},role="scene.title.frame")
    nt=bytearray(viewport());menu(mem,nt)
    b.add("telas","titulo-japones","Gofer no Yabou · título japonês",with_sprites(np.frombuffer(nt,np.uint8)),rom.ranges(),
          role="screen.title",detail={"graphics_list_cpu":graphics,"copy_list_cpu":copies,"sprite_attributes_cpu":0x89b2})
    b.finish()

if __name__=="__main__":run()
