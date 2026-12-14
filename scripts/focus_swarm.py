"""Render the approved My Focus table with a single cursor acting as the swarm dock."""
from pathlib import Path
import math
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops

ROOT=Path(__file__).resolve().parents[1]
W,H=1216,450
BG=(13,17,23)
PALETTE=[(0,237,244),(160,245,55),(255,218,57),(255,151,55),(177,80,249),(250,75,171),(35,150,255),(96,231,187)]
# Silhouette traced from the actual approved cyan cursor, including the concave rear and rounded tips.
OUTLINE=[(.111,0),(.063,.013),(.032,.037),(.01,.07),(0,.11),(.014,.27),(.093,.86),(.103,.905),(.115,.932),(.153,.973),(.2,.995),(.26,.998),(.306,.985),(.349,.953),(.456,.785),(.492,.747),(.522,.725),(.571,.702),(.633,.687),(.724,.678),(.885,.672),(.929,.662),(.952,.65),(.982,.622),(.996,.593),(.998,.557),(.98,.513),(.938,.472),(.643,.28),(.234,.03),(.173,.005)]
def font(size,bold=False):
    for path in ([r'C:\Windows\Fonts\segoeuib.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if bold else [r'C:\Windows\Fonts\segoeui.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']):
        if Path(path).exists():return ImageFont.truetype(path,size)
    return ImageFont.load_default(size=size)
def clamp(x):return max(0,min(1,x))
def ease(x):x=clamp(x);return x*x*(3-2*x)
def mix(a,b,q):return tuple(x+(y-x)*q for x,y in zip(a,b))
def cursor(color,size):
    pad=9; ww=round(size*.84)
    mask=Image.new('L',((ww+2*pad)*4,(size+2*pad)*4))
    ImageDraw.Draw(mask).polygon([(round((pad+x*ww)*4),round((pad+y*size)*4)) for x,y in OUTLINE],fill=255)
    mask=mask.resize((ww+2*pad,size+2*pad),Image.Resampling.LANCZOS)
    im=Image.new('RGBA',mask.size)
    aura=Image.new('RGBA',mask.size,(*color,0));aura.putalpha(mask.filter(ImageFilter.GaussianBlur(4)).point(lambda a:round(a*.62)))
    im.alpha_composite(aura)
    body=Image.new('RGBA',mask.size,(*color,0));body.putalpha(mask)
    im.alpha_composite(body)
    return im
sprites=[cursor(c,22) for c in PALETTE]
main=cursor(PALETTE[0],34)
dock=(43,17)
def stamp(im,sprite,x,y):
    im.alpha_composite(sprite,(round(x-9),round(y-9)))
def heading(im):
    d=ImageDraw.Draw(im)
    d.text((89,12),'My Focus',font=font(32,True),fill=(234,239,247))
    stamp(im,main,*dock)
# Two cursors build each row from the cyan dock.
rows = [
    ("Interactive Worlds", "Games, procedural scenes and real-time graphics",
     "Three.js   /   WebGL   /   GLSL"),
    ("Desktop and Mobile", "Windows utilities and Android apps",
     "C#   /   .NET   /   Electron   ·   Kotlin   /   Jetpack Compose"),
    ("Automation", "Developer tools and AI-assisted workflows",
     "Python   /   GitHub Actions"),
]
accents = [(104,231,218), (255,202,111), (193,166,255)]
fills = [(17,34,42), (33,31,27), (27,26,45)]
labels, body, tools = font(27,True), font(26), font(23,True)
for name, description, stack in rows:
    assert labels.getlength(name)<322
    assert max(body.getlength(description), tools.getlength(stack))<745

def state(t):
    im = Image.new("RGBA", (W,H))
    heading(im)
    d = ImageDraw.Draw(im)
    agents = []
    # Split the perimeter at opposite corners. The two tips meet at bottom right.
    for k in (0,1):
        u = t-.04*k
        if u<=0:
            continue
        arc = [(34+22*math.cos(math.radians(a)),86+22*math.sin(math.radians(a)))
               for a in range(225,179 if k else 271,-3 if k else 3)]
        if u<.55:
            agents.append((sprites[6+k],*mix(dock,arc[0],ease(u/.55))))
            continue
        q = ease((u-.55)/1.85)
        cx,cy = (34,396) if k else (1166,86)
        def bend(x,y,angle):
            return x+22*math.cos(math.radians(angle)),y+22*math.sin(math.radians(angle))
        points = arc+[bend(cx,cy,180-a if k else 270+a) for a in range(0,91,3)]
        points += [bend(1166,396,90-a if k else a) for a in range(0,46,3)]
        remain = q*sum(math.dist(a,b) for a,b in zip(points,points[1:]))
        pos = points[0]
        for target in points[1:]:
            length = math.dist(pos,target)
            if not length:
                continue
            tip = mix(pos,target,min(1,remain/length))
            d.line((pos,tip),fill=(61,83,104),width=2)
            pos = tip
            remain -= length
            if remain<=0:
                break
        if u<3.35:
            f = ease((u-2.4)/.95)
            x,h = mix(pos,dock,f)
            agents.append((sprites[6+k],x,h-(50+k*80)*math.sin(math.pi*f)))
    for i,(name,desc,stack) in enumerate(rows):
        y = 79+112*i
        for col in (0,1):
            u = t-.18*i-.08*col-.24
            if u<=0:
                continue
            sprite = sprites[2*i+col]
            x,end = (400,1172) if col else (28,392)
            pos = (x,y)
            if u<.7:
                f = ease(u/.7)
                px,py = mix(dock,pos,f)
                agents.append((sprite,px,py-38*math.sin(math.pi*f)))
                continue
            # Drag out a new cell, keeping the pointer at the expanding corner.
            q = ease((u-.7)/1.08)
            right,bottom = mix(pos,(end,y+100),q)
            radius = min(14,int((bottom-y)/2))
            edge = tuple(round(v) for v in mix(accents[i],(59,76,91),ease((u-1.78)/.4)))
            d.rounded_rectangle((x,y,right,bottom),radius,fill=fills[i],outline=edge,width=2)
            if u<1.78:
                agents.append((sprite,right,bottom))
                continue
            lines = [(desc,body,y+28,(233,238,245),1.68),
                     (stack,tools,y+68,accents[i],1.75)] if col else [
                     (name,labels,y+48,accents[i],1.35)]
            px,py = end,y+100
            elapsed = u-1.78
            for line,face,cy,color,duration in lines:
                start = x+24
                if elapsed<.42:
                    px,py = mix((px,py),(start,cy-10),ease(elapsed/.42))
                    break
                elapsed -= .42
                n = round(len(line)*clamp(elapsed/duration))
                shown = line[:n]
                d.text((start,cy),shown,font=face,fill=color,anchor="lm")
                px,py = start+face.getlength(shown)+4,cy-10
                if elapsed<duration:
                    d.line((px,py,px,cy+14),fill=PALETTE[2*i+col],width=2)
                    break
                elapsed -= duration
            else:
                if elapsed>=.83:
                    continue
                f = ease(elapsed/.83)
                px,py = mix((px,py),dock,f)
                py -= 38*math.sin(math.pi*f)
            agents.append((sprite,px,py))
    for agent in agents:
        stamp(im,*agent)
    stamp(im,main,*dock)
    return im

def main_render():
    out = ROOT/"assets"/"my-focus-swarm-v4.webp"
    frames = [state(i/25) for i in range(192)]
    assert frames[0].crop((0,60,W,H)).getbbox() is None
    assert frames[-1].tobytes()==state(99).tobytes()
    durations = [40]*len(frames)
    durations[0] = 1600
    durations[-1] = 6200
    final = frames[-1]
    for i in range(1,11):
        frame = final.copy()
        alpha = frame.getchannel("A")
        alpha.paste(alpha.crop((0,60,W,H)).point(lambda a:round(a*(1-i/10))),(0,60))
        frame.putalpha(alpha)
        frames.append(frame)
        durations.append(40)
    frames[0].save(out,save_all=True,append_images=frames[1:],duration=durations,
                   loop=0,lossless=True,method=2,background=(0,0,0,0))
    with Image.open(out) as check:
        assert check.n_frames>170 and check.info["loop"]==0
        for i in range(check.n_frames):
            check.seek(i)
            check.load()
            assert check.size==(W,H) and check.getpixel((0,0))[3]==0
        print(check.n_frames, out.stat().st_size)

if __name__=="__main__":
    main_render()
