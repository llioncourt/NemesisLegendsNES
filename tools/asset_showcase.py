"""Pranchas do catálogo. Cada imagem vem de um asset extraído anteriormente."""
from PIL import Image,ImageDraw,ImageFont
from asset_rom import *
from common import corpus as inventario_regional

def run():
    rs=inventario_regional()
    def choose(platform,game,fragment=""):
        r=next(r for r in rs if r["platform"]==platform and r["game"]==game and fragment in r["name"])
        return base(r)/"AssetsROM"/r["id"]
    mg=choose("MSX","gradius");mg2=choose("MSX","gradius2")
    ng=choose("NES","gradius","USA");ng2=choose("NES","gradius2");lf=choose("NES","salamander","USA")
    jp=choose("NES","salamander","Japan")
    dest=ROOT/"Comparacao"
    def font(n):
        try:return ImageFont.truetype("segoeui.ttf",n)
        except OSError:return ImageFont.load_default(size=n)
    dark="#10151e";cell="#090b10";fg="#f2f6fa";muted="#b1c4d4"
    canvas=Image.new("RGB",(936,602),dark);d=ImageDraw.Draw(canvas)
    def fit(path,left,top,width,height,zoom):
        with Image.open(path) as fi:
            im=fi.convert("RGBA")
            if im.getchannel("A").getextrema()[0]==0:
                bbox=im.getbbox()
                if bbox:im=im.crop(bbox)
            factor=min(width/im.width,height/im.height,zoom)
            if factor>=1:factor=max(1,int(factor))
            out=im.resize((round(im.width*factor),round(im.height*factor)),Image.Resampling.NEAREST)
            canvas.paste(out,(left+(width-out.width)//2,top+(height-out.height)//2),out)
    d.text((18,10),"Gradius e Salamander",font=font(28),fill=fg)
    d.text((18,48),"Imagens remontadas dos cartuchos",font=font(16),fill=muted)
    rows=[(mg2/"cenas/historia-03-en.png","Gradius 2 · MSX","Fuga de Sard"),
          (lf/"telas/titulo.png","Life Force · NES americano","Tela de título"),
          (jp/"telas/titulo.png","Salamander · Famicom","Tela de título"),
          (mg2/"chefes/tipo-1-fase-1.png","Gradius 2 · MSX","Corpo, barreira e núcleo do chefe"),
          (ng2/"cenas/credito-03.png","Gradius II · Famicom","Créditos de som"),
          (None,"Gradius · MSX e NES","Nave em voo reto")]
    for i,(path,name,subtitle) in enumerate(rows):
        l=12+308*(i%3);t=81+258*(i//3)
        d.rectangle((l,t,l+299,t+247),fill=cell)
        if i<5:fit(path,l+5,t+4,289,188,5)
        else:
            fit(mg/"naves/normal-0.png",l+6,t+10,140,169,6)
            fit(ng/"naves/ficha-01-chr-0.png",l+151,t+10,140,169,6)
            d.text((l+51,t+161),"MSX",font=font(13),fill=muted)
            d.text((l+200,t+161),"NES",font=font(13),fill=muted)
        d.text((l+8,t+196),name,font=font(16),fill=fg)
        d.text((l+8,t+221),subtitle,font=font(14),fill=muted)
    out=io.BytesIO();canvas.save(out,"PNG");write(dest/"assets-remontados.png",out.getvalue())

    # O mesmo aumento mantém as diferenças de tamanho dos objetos entre cartuchos.
    roles=(("Nave",mg/"naves/normal-0.png",ng/"naves/ficha-01-chr-0.png"),
           ("Tiro frontal",mg/"tiros/normal-1.png",ng/"tiros/ficha-06-chr-0.png"),
           ("Double",mg/"tiros/double.png",ng/"tiros/ficha-24-chr-0.png"),
           ("Míssil",mg/"tiros/missil-queda-0.png",ng/"tiros/ficha-0a-chr-0.png"),
           ("Option",mg/"satelites/option-00.png",ng/"satelites/ficha-04-chr-0.png"))
    canvas=Image.new("RGB",(908,354),dark);d=ImageDraw.Draw(canvas)
    d.text((18,12),"Gradius",font=font(28),fill=fg)
    d.text((18,54),"Nave e armamento dos dois cartuchos em escala de 4×",font=font(17),fill=muted)
    d.text((15,158),"MSX",font=font(17),fill=fg);d.text((15,258),"NES",font=font(17),fill=fg)
    for i,(name,top,bottom) in enumerate(roles):
        left=72+i*166
        d.text((left+8,102),name,font=font(17),fill=fg)
        for j,path in enumerate((top,bottom)):
            y=132+j*98;d.rectangle((left,y,left+157,y+89),fill=cell)
            with Image.open(path) as fi:
                im=fi.convert("RGBA")
                if im.getchannel("A").getextrema()[0]==0 and im.getbbox():im=im.crop(im.getbbox())
                im=im.resize((im.width*4,im.height*4),Image.Resampling.NEAREST)
                canvas.paste(im,(left+(158-im.width)//2,y+(90-im.height)//2),im)
    out=io.BytesIO();canvas.save(out,"PNG");write(dest/"gradius-armas-msx-nes.png",out.getvalue())

    canvas=Image.new("RGB",(684,306),dark);d=ImageDraw.Draw(canvas)
    d.text((16,9),"Faísca de impacto",font=font(26),fill=fg)
    d.text((17,45),"Quatro quadros, na ordem gravada em cada cartucho",font=font(16),fill=muted)
    d.text((16,118),"Gradius 2",font=font(16),fill=fg);d.text((16,142),"MSX",font=font(15),fill=muted)
    d.text((16,215),"Gradius",font=font(16),fill=fg);d.text((16,239),"NES",font=font(15),fill=muted)
    for i in range(4):
        x=127+136*i
        d.text((x+12,76),f"Quadro {i+1}",font=font(14),fill=muted)
        for j,path in enumerate((mg2/"efeitos"/f"impacto-33-{i+1}.png",ng/"metasprites"/f"ficha-{0x29+i:02x}-chr-0.png")):
            y=100+96*j;d.rectangle((x,y,x+125,y+85),fill=cell)
            with Image.open(path) as original:
                im=original.convert("RGBA")
                im=im.crop(im.getbbox());im=im.resize((im.width*4,im.height*4),Image.Resampling.NEAREST)
                canvas.paste(im,(x+(126-im.width)//2,y+(86-im.height)//2),im)
    out=io.BytesIO();canvas.save(out,"PNG");write(dest/"impacto-msx-nes.png",out.getvalue())

    ms = choose("MSX","salamander")
    canvas = Image.new("RGB",(954,412),dark)
    d = ImageDraw.Draw(canvas)
    d.text((16,10),"Salamander",font=font(28),fill=fg)
    d.text((17,51),"Naves em voo reto nos cartuchos do MSX e do Famicom",font=font(17),fill=muted)
    columns = (
        ("MSX · jogador 1", ms/"naves/postura-00.png", ms/"naves/postura-07.png"),
        ("MSX · jogador 2", ms/"naves/postura-j2-00.png", ms/"naves/postura-j2-07.png"),
        ("MSX · combinada", ms/"naves/combinada-horizontal-reto.png", ms/"naves/combinada-vertical-reto.png"),
        ("NES · jogador 1", jp/"naves/j1-horizontal-reto-a.png", jp/"naves/j1-vertical-reto-a.png"),
        ("NES · jogador 2", jp/"naves/j2-horizontal-reto-a.png", jp/"naves/j2-vertical-reto-a.png"),
    )
    d.text((10,174),"Horizontal",font=font(15),fill=fg)
    d.text((10,318),"Vertical",font=font(15),fill=fg)
    for i,(label,side,top) in enumerate(columns):
        x = 92+172*i
        d.text((x+4,88),label,font=font(16),fill=fg)
        for j,path in enumerate((side,top)):
            y = 122+140*j
            d.rectangle((x,y,x+163,y+128),fill=cell)
            fit(path,x+2,y+2,160,124,4)
    out=io.BytesIO();canvas.save(out,"PNG");write(dest/"salamander-naves-msx-nes.png",out.getvalue())

    names=choose("MSX","nemesis3")/"hud"
    canvas=Image.new("RGB",(804,532),dark)
    d=ImageDraw.Draw(canvas)
    d.text((12,10),"Nemesis 3  ·  MSX", fill=fg,font=font(23))
    for i in range(36):
        x=10+(i//12)*265
        y=52+(i%12)*39
        d.text((x,y+4),str(i).zfill(2),fill=muted,font=font(13))
        with Image.open(names/f"nome-da-arma-{i:02d}.png") as original:
            im=original.convert("RGBA").resize((216,24),Image.Resampling.NEAREST)
            canvas.paste(im,(x+27,y),im)
    out=io.BytesIO();canvas.save(out,"PNG");write(dest/"nemesis3-equipamentos.png",out.getvalue())

if __name__=="__main__":run()
