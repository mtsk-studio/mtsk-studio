"""Render the public GitHub contribution calendar as an original arcade loop."""
import argparse, datetime as dt, hashlib, json, math, os, re, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.days={}; self.tips={}; self.tip=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("td","rect") and "data-date" in a and "data-level" in a:
            self.days[a["data-date"]]=(int(a["data-level"]),a.get("id",""),a.get("data-count"))
        if tag=="tool-tip" and "for" in a:
            self.tip=a["for"]; self.tips[self.tip]=""
    def handle_data(self,data):
        if self.tip is not None: self.tips[self.tip]+=data
    def handle_endtag(self,tag):
        if tag=="tool-tip":self.tip=None

def fetch(user):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}",user):raise ValueError("Invalid GitHub username")
    req=urllib.request.Request(f"https://github.com/users/{user}/contributions",headers={"User-Agent":"MTSK-Studio-contribution-arcade/1.0","Accept":"text/html"})
    with urllib.request.urlopen(req,timeout=40) as response:html=response.read(2_000_000).decode("utf-8")
    c=Calendar();c.feed(html)
    if not 350<=len(c.days)<=380:raise ValueError(f"Unexpected calendar size {len(c.days)}")
    result=[]
    for day,(level,key,count) in sorted(c.days.items()):
        assert 0<=level<=4
        if count is None:
            tip=c.tips.get(key,"").strip()
            m=re.search(r"^\s*([\d,]+)\s+contribution",tip,re.I)
            if m:count=int(m.group(1).replace(",",""))
            elif re.match(r"^No contributions?",tip,re.I):count=0
            else:raise ValueError(f"Missing public contribution count for {day}: {tip!r}")
        count=int(count)
        if count<0 or (count==0)!=(level==0):raise ValueError("Invalid count or activity level")
        result.append({"date":day,"count":count,"level":level})
    dates=[dt.date.fromisoformat(x["date"]) for x in result]
    assert all((b-a).days==1 for a,b in zip(dates,dates[1:]))
    return {"user":user,"days":result}

def font(n,bold=False,mono=False):
    names=(["C:/Windows/Fonts/consola.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"] if mono else
           ["C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for f in names:
        if Path(f).exists():return ImageFont.truetype(f,n)
    return ImageFont.load_default(size=n)

def render(snapshot,out):
    from PIL import ImageFilter, ImageChops
    # Crop only the unused exterior; the artwork remains at its native pixel scale.
    artwork=Image.open(Path(__file__).resolve().parents[1]/"assets/contribution-dock-background.png").convert("RGBA")
    assert artwork.size==(2172,724)
    base=artwork.crop((9,173,2163,545))
    w,h=base.size
    def rounded_mask(inset,radius):
        m=Image.new("L",(w*2,h*2),0)
        ImageDraw.Draw(m).rounded_rectangle((2*inset,2*inset,2*(w-1-inset),2*(h-1-inset)),radius=radius*2,fill=255)
        return m.resize((w,h),Image.Resampling.LANCZOS)
    card_alpha=rounded_mask(0,68)
    # This inner clipping surface keeps the original neon rim in front of the ship.
    inner=rounded_mask(5,63)
    base.putalpha(card_alpha)
    d=ImageDraw.Draw(base)
    days=snapshot["days"]; start=dt.date.fromisoformat(days[0]["date"])
    sunday=start-dt.timedelta(days=(start.weekday()+1)%7)
    cells=[]
    for day in days:
        offset=(dt.date.fromisoformat(day["date"])-sunday).days
        cells.append((offset//7,offset%7,day))
    cols=max(c for c,r,v in cells)+1
    left=414; top=85; step=(w-68-left)/(cols-1); ystep=32; size=28
    assert step>=size+2
    colors=[(38,24,70),(93,39,158),(143,57,218),(190,103,246),(238,182,255)]
    ink=(246,239,255); muted=(203,187,225)
    total=sum(v["count"] for v in days)
    d.text((w-55,321),f"{total:,} contributions in the last year",font=font(20),fill=muted,anchor="ra")
    coords={}; last_label=-10
    # High-resolution, antialiased circular cells, all backed by authentic daily data.
    dot_cache={}
    for level,color in enumerate(colors):
        dot=Image.new("RGBA",(size*4,size*4))
        dd=ImageDraw.Draw(dot)
        dd.ellipse((0,0,size*4-1,size*4-1),fill=(*color,255))
        dot_cache[level]=dot.resize((size,size),Image.Resampling.LANCZOS)
    for c,r,v in cells:
        x=round(left+c*step); y=top+r*ystep
        coords[c,r]=(x+size/2,y+size/2,v)
        base.alpha_composite(dot_cache[v["level"]],(x,y))
        date=dt.date.fromisoformat(v["date"])
        if date.day==1 and c-last_label>=2:
            d.text((x+size/2,46),date.strftime("%b"),font=font(23),fill=ink,anchor="ma")
            last_label=c
    for r,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        d.text((left-24,top+r*ystep+size/2),label,font=font(23),fill=ink,anchor="rm")
    assert len(coords)==len(days)
    dock=(190.,86.)
    mid_col=cols//2
    mx,my,_=coords[mid_col,4]
    stop=(mx,my)
    exitpoint=(w+115.,111.)
    # Two joined, gently curved legs; a stationary hold at the middle calendar cell.
    def pos(u):
        if u<=.5:
            t=u*2; a,b=dock,stop
        else:
            t=(u-.5)*2; a,b=stop,exitpoint
        # Smooth vertical slope across the two legs, without extra oscillation.
        y=t*t*(3-2*t)
        return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*y)
    # Procedural metallic spacecraft; layered gradients, fins, porthole and exhaust.
    def craft():
        sw,sh=420,260
        s=Image.new("RGBA",(sw,sh)); q=ImageDraw.Draw(s)
        q.polygon([(147,105),(75,45),(48,61),(100,118),(154,133)],fill=(99,72,145,255))
        q.polygon([(147,105),(75,45),(66,66),(111,119)],fill=(234,219,255,255))
        q.polygon([(147,155),(75,215),(48,199),(100,142),(154,127)],fill=(94,67,137,255))
        q.polygon([(147,155),(75,215),(66,194),(111,141)],fill=(203,173,245,255))
        mask=Image.new("L",(sw,sh)); m=ImageDraw.Draw(mask)
        # Main fuselage curves to a rounded, pointed nose.
        m.ellipse((87,83,342,177),fill=255)
        m.polygon([(225,83),(299,94),(365,130),(299,166),(225,177)],fill=255)
        body=Image.new("RGBA",(sw,sh)); b=ImageDraw.Draw(body)
        for y in range(83,178):
            v=(y-83)/94
            shine=math.exp(-((v-.25)/.19)**2)
            shade=.68+.32*math.sin(math.pi*v)
            c=tuple(min(255,round(a*shade+shine*k)) for a,k in zip((190,166,224),(65,85,31)))
            b.line((0,y,sw,y),fill=(*c,255))
        s.alpha_composite(Image.composite(body,Image.new("RGBA",(sw,sh)),mask))
        q=ImageDraw.Draw(s)
        q.arc((87,83,342,177),182,350,fill=(250,232,255,255),width=3)
        q.rounded_rectangle((75,112,105,148),radius=7,fill=(113,88,156,255),outline=(222,198,255,255),width=3)
        q.ellipse((257,104,304,151),fill=(235,211,255,255))
        q.ellipse((263,110,298,145),fill=(34,17,78,255),outline=(113,61,194,255),width=3)
        q.ellipse((269,114,280,122),fill=(224,188,255,255))
        q.line((122,152,221,162),fill=(120,90,170,255),width=3)
        return s
    ship=craft()
    delay=40
    def render_frame(u,engine=True):
        x,y=pos(u)
        xa,ya=pos(max(0,u-.002)); xb,yb=pos(min(1,u+.002))
        angle=math.degrees(math.atan2(yb-ya,xb-xa))
        light=Image.new("RGBA",(w,h)); l=ImageDraw.Draw(light)
        core=Image.new("RGBA",(w,h)); cdraw=ImageDraw.Draw(core)
        if engine:
            start=max(0,u-.34)
            pts=[pos(start+(u-start)*i/100) for i in range(101)]
            for j in range(1,len(pts)):
                q=(j/100)**1.4
                seg=[pts[j-1],pts[j]]
                l.line(seg,fill=(175,32,255,round(215*q)),width=max(1,round(19*q)))
                cdraw.line(seg,fill=(233,128,255,round(220*q)),width=max(1,round(5*q)))
                cdraw.line(seg,fill=(255,237,255,round(245*q)),width=max(1,round(2*q)))
            rad=math.radians(angle); ex=x-42*math.cos(rad); ey=y-42*math.sin(rad)
            l.ellipse((ex-17,ey-17,ex+17,ey+17),fill=(205,58,255,225))
            cdraw.ellipse((ex-6,ey-6,ex+6,ey+6),fill=(255,228,255,245))
        im=Image.alpha_composite(base,light.filter(ImageFilter.GaussianBlur(9)))
        im=Image.alpha_composite(im,light.filter(ImageFilter.GaussianBlur(3)))
        im=Image.alpha_composite(im,core)
        # A fully visible rocket, including while it moves under the right rim.
        sprite=ship.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
        sprite=sprite.resize((round(sprite.width*.36),round(sprite.height*.36)),Image.Resampling.LANCZOS)
        im.alpha_composite(sprite,(round(x-sprite.width/2),round(y-sprite.height/2)))
        im=Image.composite(im,base,inner)
        im.putalpha(card_alpha)
        return im
    frames=[render_frame(0,False)]; durations=[2500]
    for k in range(1,151):
        u=.5*k/150
        frames.append(render_frame(u)); durations.append(delay)
    # Hover above a calendar cell for 2.5 seconds. No fake contribution glow.
    frames.append(render_frame(.5,False)); durations.append(2500)
    for k in range(1,151):
        u=.5+.5*k/150
        frames.append(render_frame(u)); durations.append(delay)
    # The craft has completely crossed the border before returning to the dock.
    frames.append(base.copy()); durations.append(160)
    out.mkdir(parents=True,exist_ok=True)
    path=out/"contribution-arcade.webp"
    print("Encoding lossless native-resolution animation",flush=True)
    frames[0].save(path,save_all=True,append_images=frames[1:],duration=durations,loop=0,lossless=True,quality=85,method=3)
    with Image.open(path) as check:
        assert check.size==(w,h) and check.info["loop"]==0
        assert check.convert("RGBA").getpixel((0,0))[3]==0
        assert check.convert("RGBA").getpixel((w//2,h//2))[3]==255
        assert check.n_frames>200
        total_ms=0; holds=[]
        for i in range(check.n_frames):
            check.seek(i);check.load()
            dur=check.info["duration"];total_ms+=dur
            if dur>=2400:holds.append(dur)
        assert total_ms==sum(durations) and len(holds)>=2,(total_ms,holds)
        print(f"Published {check.n_frames} encoded frames, {w}x{h}, {total_ms}ms, holds={holds}, {path.stat().st_size} bytes",flush=True)
    (out/"calendar.json").write_text(json.dumps(snapshot,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
    print(f"Rendered {len(days)} real days, {total} contributions",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--user",default="mtsk-studio")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();snapshot=fetch(args.user);snapshot["renderer_version"]=8
    old=args.out/"calendar.json"
    if old.exists() and (args.out/"contribution-arcade.webp").exists() and json.loads(old.read_text(encoding="utf-8"))==snapshot:
        print("Calendar unchanged; no update needed.")
    else:render(snapshot,args.out)
