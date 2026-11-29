"""Sprites used by the first Nemesis encounters, in the common flight CHR set."""
import numpy as np
from PIL import Image
from assets import BASE, RGB, cartridge, catalogue, packed_tile
from hashlib import sha256
from enemy_art import actor_picture, formation, video, book


def encounters(table, player_palette):
    row, raw = cartridge("NES","gradius")
    # Player groups 0/1 stay byte-for-byte from Life Force. The two other
    # groups are the left/right walker and jumper palettes of Gradius II.
    _,fc = video(3,0)
    palette = player_palette[:8]+bytes(fc[24:32])
    colors = RGB[np.frombuffer(palette,np.uint8)&63].astype(np.int32).reshape(4,4,3)
    pairs = {table[i:i+32]:i//32 for i in range(0,len(table),32)}
    poses, origins = [], []
    def append(asset, im=None):
        if im is None:
            path = BASE/asset["file"]
            if sha256(path.read_bytes()).hexdigest()!=asset["sha256"]:
                raise ValueError(path)
            im = Image.open(path).convert("RGBA")
        parts=asset.get("details",{}).get("parts_y_tile_attr_x",[])
        origin=asset.get("details",{}).get("origin",[0,0])
        priority={(y-origin[1],x-origin[0]):attr&32 for y,_,attr,x in parts}
        canvas = Image.new("RGBA",((im.width+7)//8*8,(im.height+15)//16*16))
        canvas.paste(im)
        pixels = np.asarray(canvas)
        pieces = []
        for y in range(0,im.height,16):
            for x in range(0,im.width,8):
                part = pixels[y:y+16,x:x+8]
                visible = part[:,:,3]!=0
                if not visible.any():
                    continue
                differences = part[:,:,:3].astype(np.int32)[:,:,None,None,:] - colors[None,None,:,1:,:]
                error = (differences**2*[3,5,2]).sum(axis=4)
                pal = int(error.min(axis=3)[visible].sum(axis=0).argmin())
                local = np.where(visible,1+error[:,:,pal,:].argmin(axis=2),0)
                for flag,shape in ((0,local),(64,local[:,::-1]),(128,local[::-1]),(192,local[::-1,::-1])):
                    pattern=packed_tile(shape[:8])+packed_tile(shape[8:])
                    if pattern in pairs:break
                else:
                    flag=0
                    pattern=packed_tile(local[:8])+packed_tile(local[8:])
                pair = pairs.setdefault(pattern,len(pairs))
                if pair>=128:
                    raise ValueError("Sprite pattern table full")
                pieces.append((y-im.height//2,2*pair+1,pal|flag|priority.get((y,x),0),x-im.width//2))
        poses.append(pieces)
        origins.append(asset["id"])

    def find(items, key):
        return next(a for a in items if a["id"].endswith("/"+key))
    for record in (8,9,10):
        append(*formation(3,record,0,1))
    for record in range(0x31,0x37):
        append(*formation(0x0c,record,0x22,3))
    for record in range(0x2c,0x30):
        append(*formation(0x10,record,0x23,3))
    shapes = catalogue(row,"cnrom")
    for rec in range(0x10,0x13):
        append(find(shapes,f"ficha-{rec:02x}-chr-0"))
    from option_art import option_frame,option_source
    cycle,_=option_source()
    append(*option_frame(0,cycle[0]))
    append(*option_frame(0,cycle[1]))
    for kind,rec in (("tiros",8),("tiros",10),("tiros",0x24)):
        append(next(a for a in shapes if a["category"]==kind and a["id"].endswith(f"/ficha-{rec:02x}-chr-0")))
    from moai_art import rings
    for asset,image in rings():append(asset,image)
    volcano=16+0xc4ee-0x8000
    if raw[volcano:volcano+5]!=bytes.fromhex("a9589d2c01"):raise ValueError("USA volcano metasprite selector")
    append(find(shapes,f"ficha-{raw[volcano+1]:02x}-chr-0"))
    bullet=find(catalogue(book().row,"bala-da-torreta"),"canhao-fase-2-s0000-a00")
    append(bullet,actor_picture(bullet,2,0))
    append(*option_frame(0,cycle[2]))
    for record in dict.fromkeys(cycle):append(*option_frame(1,record))
    return b"".join(pairs),poses,palette,origins
