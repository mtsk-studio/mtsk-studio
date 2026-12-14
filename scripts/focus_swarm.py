"""Render the approved My Focus table with a single cursor acting as the swarm dock."""
from pathlib import Path
import math
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops

ROOT=Path(__file__).resolve().parents[1]
W,H=1200,426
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
    d.line((28,64,1172,64),fill=(43,54,66),width=1)
    stamp(im,main,*dock)
# Each row keeps its purpose visible while two cursors trace and type the tools.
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
arrows = [cursor(c,23) for c in accents]
for name, description, stack in rows:
    assert labels.getlength(name)<322
    assert max(body.getlength(description), tools.getlength(stack))<745

def state(t):
    im = Image.new("RGBA",(W,H))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((9,1,W-10,H-2),radius=24,fill=BG,outline=(49,62,76),width=2)
    heading(im)
    agents = []
    for i,(name,description,stack) in enumerate(rows):
        y = 79+i*112
        c = accents[i]
        local = t-i*.32
        phase = ease(local/.9) * (1-ease((local-3.25)/.8))
        edge = tuple(round(v) for v in mix((55,68,82),c,.55*phase))
        d.rounded_rectangle((28,y,1172,y+100),radius=15,fill=fills[i],outline=edge,width=2)
        d.rounded_rectangle((45,y+26,49,y+74),radius=2,fill=c)
        d.text((68,y+48),name,font=labels,fill=c,anchor="lm")
        d.line((395,y+17,395,y+83),fill=(68,79,94),width=2)
        d.text((422,y+28),description,font=body,fill=(233,238,245),anchor="lm")
        # Keep a muted guide under the typing pass so no frame loses information.
        ty = y+68
        d.text((422,ty),stack,font=tools,fill=(149,165,182),anchor="lm")
        q = clamp((local-.95)/2.15)
        shown = stack if local<0 or local>=3.1 else stack[:round(len(stack)*q)]
        color = tuple(round(v) for v in mix(c,(149,165,182),ease(local/.92))) if 0<=local<.95 else c
        if 0<=local<.95:
            shown = stack
        d.text((422,ty),shown,font=tools,fill=color,anchor="lm")
        if 0 < local < 4.05:
            for k in range(2):
                start = (422,ty-10) if k else (54,y+14)
                end = (422+tools.getlength(stack)+6,ty-10) if k else (370,y+14)
                if local<.95:
                    f = ease(local/.95)
                    x,h = mix(dock,start,f)
                    h -= 35*math.sin(math.pi*f)
                elif local<3.1:
                    if k:
                        x = 425+tools.getlength(shown)
                        d.line((x,ty-10,x,ty+14),fill=c,width=2)
                        continue
                    x,h = mix(start,end,ease(q))
                    d.line((54,h,x,h),fill=c,width=2)
                else:
                    f = ease((local-3.1)/.95)
                    x,h = mix(end,dock,f)
                    h -= 54*math.sin(math.pi*f)
                agents.append((arrows[i] if k else sprites[2*i+1],x,h))
    for sprite,x,y in agents:
        stamp(im,sprite,x,y)
    stamp(im,main,*dock)
    return im

def main_render():
    out = ROOT/"assets"/"my-focus-swarm-v3.webp"
    frames = [state(-1)] + [state(i/25) for i in range(1,118)]
    frames[0].save(out,save_all=True,append_images=frames[1:],duration=[5500]+[40]*117,
                   loop=0,lossless=True,method=3,background=(0,0,0,0))
    with Image.open(out) as check:
        assert check.n_frames>110 and check.info["loop"]==0
        for i in range(check.n_frames):
            check.seek(i)
            check.load()
            assert check.size==(W,H) and check.getpixel((0,0))[3]==0
        print(check.n_frames, out.stat().st_size)

if __name__=="__main__":
    main_render()
