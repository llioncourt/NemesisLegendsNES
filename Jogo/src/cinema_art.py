"""Rebuild Nemesis 2 story screens from its SC2 patterns, text lists and animation commands."""
import struct

import numpy as np
from PIL import Image

from assets import sequel_readers
from planet_one import Planet


class StoryROM(Planet):
    def __init__(self):
        super().__init__()
        b,self.draw,self.title,self.vdp=sequel_readers()
        if bytes(b.ROM)!=self.rom:raise ValueError("Story reader cartridge")
        self.banks=[b.ventana_de(i) for i in range(16)]
        self.font=bytearray(16384)
        for band in (0,2048,4096):
            for bank,addr,dest,size in ((11,0xb7b4,0x2080,104),(11,0xb81c,0x2100,216),
                    (11,0xb7b4+32,0x2008,48),(11,0xb824,0x2038,208),
                    (9,0xaff8,0x2130,984),(12,0xbc09,0x2508,744),(12,0xbef1,0x2108,40)):
                self.font[band+dest:band+dest+size]=self.block(bank,addr,size)
            self.font[band+8:band+0x7f8]=bytes([0xf0])*0x7f0

    def text(self,vr,bank,addr):
        self.title.lista_vram(vr,self.banks[bank],addr)

    def picture(self,vr,bank,addr,dest,w):
        self.title.filas_a_vram(vr,self.banks[bank],addr,dest,w)

    def patterns(self,vr,bank,addr,*copies):
        self.vdp.lista_caracteres(vr,self.banks[bank],addr)
        for p,vertical in copies:self.vdp.copias(vr,self.banks[bank],p,vertical)

    def screen(self,vr):
        return self.draw.pinta([vr[i:i+32] for i in range(0x3800,0x3b00,32)],vr)

    def hangar(self,vr):
        self.patterns(vr,9,0xb3d0,(0xb3ea,False),(0xb3fb,True))
        self.vdp.rachas(vr,self.banks[12],0xa9ba,0x1800)

    def route(self,vr):
        self.patterns(vr,9,0xa214,(0xa228,False),(0xa22f,True))
        for band in (0,0x800):vr[band+0x170:band+0x178]=bytes(8)
        self.picture(vr,10,0xaf6d,0x3885,23)

    def chart_marks(self,vr,first,last,lit):
        for c,x,y in struct.iter_unpack('BBB',self.block(10,0xb0e1+3*first,3*(last-first))):
            vr[0x3800+y*32+x]=c
        for addr,dest in ((0xb13b,0x3925),(0xb142,0x398a),(0xb148,0x38d8)):
            self.picture(vr,10,addr if lit else 0xb14e,dest,5)

    def portrait(self,vr):
        self.patterns(vr,9,0xa143,(0xa15c,False))
        self.picture(vr,10,0xb06f,0x38e8,16)

    def alert_art(self,vr):
        for band in (0,0x800):
            vr[band+0x2500:band+0x2658]=self.font[0x2038:0x2190]
            vr[band+0x500:band+0x658]=bytes([0xf0])*0x158
        self.patterns(vr,12,0xa000,(0xa00d,False))
        vr[0xd00:0xe58]=bytes([0x80])*0x158
        self.picture(vr,14,0x91a8,0x38a7,18)

    def ram_image(self,addr):
        out=bytearray()
        while True:
            n=self.block(10,addr,1)[0];addr+=1
            if not n:return out
            if n&128:
                out.extend(self.block(10,addr,1)*(n&127));addr+=1
            else:
                out.extend(self.block(10,addr,n));addr+=n

    def pilot_frames(self):
        # p10:BF9E, BE31, BFAF. The two RAM images use different addressing
        # from the transparent pattern-map packets in the narrative.
        vr=self.font.copy();self.hangar(vr)
        background=self.ram_image(0xb461)
        pattern=bytearray(16384);self.picture(pattern,10,0xb586,0x3800,20)
        pilot=[pattern[0x3800+32*j:0x3814+32*j] for j in range(7)]
        if len(background)!=480:raise ValueError("Hangar backdrop packet")
        frames=[]
        for rows,eyes,kind in [(i,i//2&1,0) for i in range(8)]+[(7,0,1),(7,1,0),
                (7,1,2),(7,0,3),(7,0,2),(7,0,4)]:
            v=vr.copy();v[0x3820:0x3820+len(background)]=background
            for pos,code in ((0x39c1,0x48),(0x39c5,0x48),(0x39da,0x38),(0x39de,0x38)):
                v[pos]=code^eyes
            for j in range(rows):
                dest=0x3800+(16-rows+j)*32+6
                # The first six rows depict the original player ship. Its
                # Life Force equivalent is OAM; keep the launching platform.
                if j==6:
                    for x,c in enumerate(pilot[j]):
                        if c:v[dest+x]=c
            if kind==3:
                self.picture(v,10,0xb610,0x394a,4);self.picture(v,10,0xb621,0x3952,4)
            im=self.screen(v)
            if kind:
                many=kind in (2,3)
                for cx,ptr in ((112,0xb5ec if many else 0xb604),(144,0xb5f8 if many else 0xb60a)):
                    for dy,dx,code in struct.iter_unpack('bbB',self.block(10,ptr,12 if many else 6)):
                        base=0x1800+8*(code&252)
                        for side in range(2):
                            bits=np.unpackbits(np.array(v[base+16*side:base+16*side+16],np.uint8)).reshape(16,8)
                            mask=Image.fromarray(bits*255)
                            color=self.draw.PALETA[{1:7,2:9,3:10,4:6}[kind]]
                            im.paste(color,(cx+dx+8*side,121+dy,cx+dx+8*side+8,137+dy),mask)
            frames.append(im)
        return frames

    def japanese_intro(self,n):
        # Art and original nametable addresses shared by the two regional scripts.
        vr=self.font.copy()
        if n==1:
            self.patterns(vr,9,0xa16d,(0xa174,False),(0xa187,True))
            self.picture(vr,10,0xacab,0x3843,27)
        elif n in (2,6,7):
            self.patterns(vr,9,0xa18b,(0xa204,False))
            if n==2:self.picture(vr,10,0xadbd,0x3866,21)
            if n>=6:
                at=0xab02
                while self.banks[10](at):
                    src,dst=self.block(10,at,2);at+=2
                    glyph=vr[0x2800+src*8:0x2808+src*8]
                    for band in (0x800,0x1000):
                        vr[0x2000+band+dst*8:0x2008+band+dst*8]=glyph
                        vr[band+dst*8:band+dst*8+8]=bytes([0xf0])*8
        elif n==3:
            self.patterns(vr,12,0xb223)
            for p,a,w in ((0xae67,0x382e,14),(0xae96,0x3902,8),(0xaea8,0x394a,6)):
                self.picture(vr,10,p,a,w)
        elif n==4:
            self.patterns(vr,12,0xac44);self.picture(vr,10,0xafe6,0x3801,31)
        elif n in (5,8,9,10):
            self.route(vr)
            if n==5:
                at=0xab29
                while self.banks[10](at):
                    a,b=self.block(10,at,2);at+=2
                    for band in (0x800,0x1000):
                        vr[0x2000+band+8*b:0x2008+band+8*b]=self.font[0x2800+8*a:0x2808+8*a]
        elif n==11:
            self.hangar(vr);self.picture(vr,10,0xb586,0x3906,20)
        elif n==12:self.portrait(vr)
        addr=(0xa8b9,0xa933,0xa981,0xa9cd,0xaa0f,0xaa50,0xaab4,0xaad9,0xab2e,0xab72,0xabd1,0xac19,0xac70)[n]
        self.text(vr,10,addr)
        def image(v):
            im=self.screen(v)
            if n==4:
                px=np.array(im);area=px[4:51,42:194]
                area[(area.max(2)==area.min(2))&(area.max(2)>80)]=0;im=Image.fromarray(px)
            if n==11:im.paste((0,0,0),(44,55,212,112))
            return im
        result=[image(vr)]
        if n==2:
            for addr in (0xb0ab,0xb0b1):
                self.picture(vr,10,addr,0x38ec,4);result.append(image(vr))
        if n==5:
            self.picture(vr,10,0xafe3,0x38ac,9);result.append(image(vr))
        if n==12:
            # B0D5/B0DB address the inner pair of portrait rows first.
            # The caption at AC70 is written when both passes have finished.
            result=[]
            for step in range(5):
                v=vr.copy()
                if step<4:v[0x3a00:0x3b00]=bytes(256)
                for dy in range(4):
                    shade=min(4,max(0,step-(0 if dy in (1,2) else 2))*2)
                    if shade==0:
                        p=0x38e8+32*dy;v[p:p+16]=bytes(16)
                result.append(image(v))
        if n==7:
            tmp=vr.copy();tmp[0x3a00:0x3b00]=bytes(256);self.text(tmp,10,0xaab4)
            wall=bytearray(16384);self.picture(wall,10,0xaebd,0x3800,23)
            frames=[]
            for y in self.block(10,0xa352,11):
                v=tmp.copy()
                for dy in range(2):
                    for x in range(23):
                        c=wall[0x3800+32*(y+dy)+x]
                        if c:v[0x3845+32*(y+dy)+x]=c
                frames.append(image(v))
            result=frames+result
        if n in (8,9,10):
            a,b={8:(0,12),9:(12,30),10:(30,30)}[n]
            result=[]
            for last in range(a,b+1):
                v=vr.copy();self.chart_marks(v,0,last,bool(last&2));result.append(image(v))
            self.chart_marks(vr,0,b,True);result.append(image(vr))
        return result

    def message(self,art,packets):
        v=self.font.copy()
        if art=='alert':self.alert_art(v)
        elif art=='face':self.portrait(v)
        elif art=='hangar':
            self.hangar(v);self.picture(v,10,0xb586,0x3906,20)
        elif art=='chart':
            self.route(v);self.chart_marks(v,0,30,True)
        for bank,addr in packets:self.text(v,bank,addr)
        im=self.screen(v)
        if art=='hangar':im.paste((0,0,0),(44,55,212,112))
        return im

    def subtitles(self,art,packets,warning=False):
        """B9CF appends to the current picture; its null record clears rows 16–23."""
        vr=self.font.copy()
        if art=='alert':self.alert_art(vr)
        else:self.portrait(vr)
        frames=[]
        for ptr in packets:
            if ptr:self.text(vr,14,ptr)
            else:vr[0x3a00:0x3b00]=bytes(256)
            frames.append(self.screen(vr))
            if warning:
                lit=vr.copy();self.text(lit,14,0x94c4);frames.append(self.screen(lit))
        return frames

    def afterword(self):
        # The END/EXTEND screen uses the field font and keyboard prompts.
        # Keep the actual messages, with the two key names mapped to pad input.
        frames=[]
        for packet,prompt in ((0xb2af,'EXTEND  SELECT'),(0xb2ca,'PUSH A'),(0xb2db,''),(0xb2ee,'')):
            v=self.font.copy()
            self.text(v,3,0xb2af)
            v[0x3a20:0x3a40]=bytes(32)
            if packet!=0xb2af:self.text(v,3,packet)
            if prompt:
                v[0x3a20:0x3a40]=bytes(32)
                x=0x3a20+(32-len(prompt))//2
                v[x:x+len(prompt)]=bytes(ord(c)-ord('A')+7 if c!=' ' else 0 for c in prompt)
            frames.append(self.screen(v))
        return frames

    def captures(self):
        v=self.vdp.de_la_fase(8)
        # Use the actual native stop rather than the width of padding at the end of the map.
        stop=self.word(1,0x6986+6*8+4)
        grid=np.array(self.draw.filas_del_mapa(8),np.uint8)[:,stop-31:stop+1].copy()
        # The capture is played in the flight window; row 22 contains the
        # original meter. Its two highlighted tiles alternate every four ticks.
        meter=[0]*32
        def skin():
            return self.draw.pinta(grid.tolist()+[meter],v)
        frames=[skin()]
        for i in range(4):
            grid[9:11,12:16]=np.frombuffer(self.block(1,0x7738+8*i,8),np.uint8).reshape(2,4)
            frames.append(skin())
        for i in range(5):
            grid[8:12,16:20]=np.frombuffer(self.block(1,0x7758+16*i,16),np.uint8).reshape(4,4)
            frames.append(skin())
        grid[8:12,16:20]=np.frombuffer(self.block(1,0x7768,16),np.uint8).reshape(4,4)
        grid[15:20,4:28]=0
        for src,first in ((0xb7a4,0xbb),(0xb7b1,0x9b)):
            while (glyph:=self.block(11,src,1)[0]):
                p=0x3000+first*8
                v[p:p+8]=self.block(11,0xb81c+8*glyph,8);v[p-0x2000:p-0x1ff8]=bytes([0xf0])*8
                src+=1;first+=1
        grid[16,10:22]=list(self.block(1,0x7725,12));frames.append(skin())
        grid[18,12:19]=list(self.block(1,0x7731,7));frames.append(skin());grid[18,4:28]=0
        def badge(rank,code,x):
            n=self.block(1,0x77a8+rank,1)[0];p=self.word(14,0x9bd3+2*n)
            for i in range(8):
                a=0x3000+(code+i)*8
                edge=255 if n<=20 else 0
                v[a:a+8]=bytes([edge])+self.block(14,p+6*i,6)+bytes([edge])
                v[a-0x2000:a-0x1ff8]=bytes([0xa4])*8
            grid[18,x:x+8]=range(code,code+8)
        lit_frames=[]
        def weapon_frame(rank):
            slot=2*self.block(1,0x77ae+rank+1,1)[0]-1
            meter[slot:slot+2]=[11,12];frames.append(skin())
            meter[slot:slot+2]=[13,14];lit_frames.append(skin())
        for rank in range(7):
            meter[:]=[0]*32
            grid[18,4:28]=0;badge(rank,0x8b,12);weapon_frame(rank)
        for rank in range(6):
            meter[:]=[0]*32
            grid[18,4:28]=0;badge(rank,0x8b,7);weapon_frame(rank)
            previous_slot=2*self.block(1,0x77ae+rank+1,1)[0]-1
            meter[previous_slot:previous_slot+2]=[11,12]
            badge(rank+1,0x93,17);weapon_frame(rank+1)
        return frames+lit_frames

