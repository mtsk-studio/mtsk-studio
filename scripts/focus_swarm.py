"""Render the approved My Focus table with a single cursor acting as the swarm dock."""
from pathlib import Path
import math
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops

ROOT=Path(__file__).resolve().parents[1]
W,H=1200,386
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
rows=[('Area','What I explore'),('Intelligent applications','AI-assisted workflows, automation and useful mobile experiences'),('Software engineering','Android apps, desktop utilities and developer tools'),('Interactive worlds','Games, procedural generation, real-time graphics and cinematic experiments')]
ys=[84,140,211,282,352];xs=[28,367,1172]
fills=[[(27,53,65),(28,48,66)],[(20,37,46),(21,35,46)],[(37,37,29),(35,35,30)],[(34,34,55),(32,35,56)]]
accents=[(166,227,239),(119,201,191),(235,191,105),(185,170,246)]
mask=Image.new('L',(W,H));ImageDraw.Draw(mask).rounded_rectangle((28,84,1172,352),radius=19,fill=255)
fnt=[[font(25,True),font(25,True)]]+[[font(22,True),font(21)] for _ in range(3)]
# Each agent constructs one cell, then types that cell's text.
def state(t):
    im=Image.new('RGBA',(W,H),(0,0,0,0));heading(im)
    layer=Image.new('RGBA',(W,H));d=ImageDraw.Draw(layer);agents=[]
    if t<0: t=99
    for i in range(8):
        r,c=divmod(i,2);x0,x1=xs[c],xs[c+1];y0,y1=ys[r],ys[r+1]
        launch=.12+i*.055;arrival=launch+.85;build=arrival+1.12;type_start=build+.18
        type_end=type_start+1.30+len(rows[r][c])*.008
        ret=type_end+.24;done=ret+.85
        origin=dock;target=(x0+2,y0+2)
        if t>=arrival:
            q=ease((t-arrival)/(build-arrival))
            xx=x0+(x1-x0)*q;yy=y0+(y1-y0)*q
            d.rectangle((x0,y0,xx,yy),fill=(*fills[r][c],255),outline=(82,97,113,255),width=2)
            if r and c==0 and q>.95:d.rounded_rectangle((35,y0+18,39,y1-18),radius=2,fill=(*accents[r],255))
        if t>=type_start:
            label=rows[r][c];q=clamp((t-type_start)/(type_end-type_start));n=round(len(label)*q)
            shown=label[:n];f=fnt[r][c];tx=x0+21;ty=(y0+y1)/2
            color=accents[r] if r==0 or c==0 else (224,231,239)
            # Fit the full string to the fixed table column, with no line wrapping.
            while f.getlength(label)>x1-tx-20:f=font(f.size-1,r==0 or c==0)
            d.text((tx,ty),shown,font=f,fill=(*color,255),anchor='lm')
            if q<1:
                caret=tx+f.getlength(shown)+2
                if int(t*7)%2==0:d.line((caret,ty-12,caret,ty+12),fill=(*PALETTE[i],255),width=2)
        if launch<=t<done:
            if t<arrival:
                q=ease((t-launch)/(arrival-launch));px,py=mix(origin,target,q);py-=22*math.sin(math.pi*q)
            elif t<build:
                q=ease((t-arrival)/(build-arrival));px,py=x0+(x1-x0)*q,y0+(y1-y0)*q
            elif t<type_start:
                q=ease((t-build)/(type_start-build));px,py=mix((x1,y1),(x0+21,(y0+y1)/2),q)
            elif t<type_end:
                f=fnt[r][c];label=rows[r][c]
                while f.getlength(label)>x1-x0-41:f=font(f.size-1,r==0 or c==0)
                q=clamp((t-type_start)/(type_end-type_start));px=x0+21+f.getlength(label[:round(len(label)*q)]);py=(y0+y1)/2
                # Use a genuine text caret while typing; arrow returns during travel.
                agents.append(('caret',i,px,py));continue
            elif t<ret: px,py=x1-21,(y0+y1)/2
            else:
                q=ease((t-ret)/(done-ret));px,py=mix((x1-21,(y0+y1)/2),origin,q);py-=20*math.sin(math.pi*q)
            agents.append(('arrow',i,px,py))
    # Clip table fill to one continuous rounded outline.
    layer.putalpha(ImageChops.multiply(layer.getchannel('A'),mask))
    im.alpha_composite(layer)
    d=ImageDraw.Draw(im)
    if t>=max(.12+i*.055+.85+1.12 for i in range(8)):
        d.rounded_rectangle((28,84,1172,352),radius=19,outline=(101,120,136),width=2)
        d.line((29,140,1171,140),fill=(108,165,175),width=2)
        d.line((367,85,367,351),fill=(82,97,113),width=2)
        for y in (211,282):d.line((29,y,1171,y),fill=(75,92,105),width=2)
    for kind,i,x,y in agents:
        if kind=='arrow':stamp(im,sprites[i],x,y)
        else:
            c=PALETTE[i];d=ImageDraw.Draw(im)
            d.line((x,y-11,x,y+11),fill=c,width=2)
            d.line((x-4,y-11,x+4,y-11),fill=c,width=2)
            d.line((x-4,y+11,x+4,y+11),fill=c,width=2)
    stamp(im,main,*dock)
    return im

def main_render():
    out=ROOT/'assets';out.mkdir(exist_ok=True)
    final=state(99)
    final.save(out/'my-focus-swarm-static.png')
    # No opaque background, including around the heading and the table.
    # Start with the dock, build immediately, and hold the complete table for 5s.
    frames=[state(i/20) for i in range(118)]
    durations=[50]*len(frames)
    frames.append(final);durations.append(5000)
    # Fade only the table contents, not the original cursor/heading.
    blank=Image.new('RGBA',(W,H),(0,0,0,0));heading(blank)
    for i in range(1,9):
        frames.append(Image.blend(final,blank,i/8));durations.append(50)
    path=out/'my-focus-swarm-v2.gif'
    # GIF is directly supported by GitHub viewers; reserve index 255 for transparency.
    gif=[]
    for frame in frames:
        alpha=frame.getchannel('A')
        pal=frame.convert('RGB').quantize(colors=255,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
        pal.paste(255,mask=alpha.point(lambda a:255 if a<96 else 0))
        pal.info['transparency']=255
        gif.append(pal)
    gif[0].save(path,save_all=True,append_images=gif[1:],duration=durations,loop=0,transparency=255,disposal=2,optimize=False)
    with Image.open(path) as check:
        total=0;holds=[];distinct=set()
        for i in range(check.n_frames):
            check.seek(i);check.load();v=check.info['duration'];total+=v
            if v>=1000:holds.append(v)
            rgba=check.convert('RGBA')
            assert rgba.getpixel((0,0))[3]==0 and rgba.getpixel((W-1,H-1))[3]==0
            if i%10==0:distinct.add(rgba.tobytes())
        assert check.size==(W,H) and check.info['loop']==0 and max(holds)>=5000 and len(distinct)>=8
        print('Transparent GIF:',check.n_frames,'frames',total,'ms; holds',holds,'bytes',path.stat().st_size,flush=True)
    state(3.45).save(out.parent/'focus-build-check.png')
if __name__=='__main__':main_render()
