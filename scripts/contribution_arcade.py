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
    w,h=1600,392
    # Use the exact user-supplied artwork, including its MTSK wordmark.
    artwork=Image.open(Path(__file__).resolve().parents[1]/"assets/contribution-background.png").convert("RGB")
    sw,sh=artwork.size
    base=artwork.crop((0,round(sh*.103),sw,round(sh*.846))).resize((w,h),Image.Resampling.LANCZOS)
    d=ImageDraw.Draw(base)
    days=snapshot["days"]; start=dt.date.fromisoformat(days[0]["date"])
    sunday=start-dt.timedelta(days=(start.weekday()+1)%7)
    cells=[]
    for day in days:
        offset=(dt.date.fromisoformat(day["date"])-sunday).days
        cells.append((offset//7,offset%7,day))
    cols=max(c for c,r,v in cells)+1
    left=302; top=100; step=23.4; ystep=29; size=18
    colors=[(35,21,66),(89,37,150),(132,57,202),(181,99,244),(232,172,255)]
    ink=(249,239,255); muted=(208,192,230)
    total=sum(v["count"] for v in days)
    d.text((left,29),f"{total:,} contributions in the last year",font=font(25,True),fill=ink)
    d.text((w-53,33),f"{sum(v['count']>0 for v in days)} active days",font=font(19),fill=muted,anchor="ra")
    coords={}
    last_label=-10
    for c,r,v in cells:
        x=round(left+c*step); y=top+r*ystep
        coords[c,r]=(x+size/2,y+size/2,v)
        d.rounded_rectangle((x,y,x+size-1,y+size-1),radius=5,fill=colors[v["level"]])
        if v["count"]:
            d.rounded_rectangle((x,y,x+size-1,y+size-1),radius=5,outline=(232,172,255),width=1)
        date=dt.date.fromisoformat(v["date"])
        if date.day==1 and c-last_label>=2:
            d.text((x,72),date.strftime("%b"),font=font(20),fill=ink)
            last_label=c
    for r,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        d.text((left-18,top+r*ystep-2),label,font=font(20),fill=ink,anchor="ra")
    # Permanent data legend; decorative scans never change calendar.json or the real total.
    d.text((left,329),"Real GitHub activity",font=font(18,True),fill=ink)
    d.text((w-281,329),"Less",font=font(17),fill=ink)
    for i,c in enumerate(colors):
        x=w-231+i*27
        d.rounded_rectangle((x,330,x+19,349),radius=4,fill=c)
    d.text((w-86,329),"More",font=font(17),fill=ink)
    # Reference-inspired clusters. These are explicitly labeled decorative light effects.
    pattern={
       9:[(2,.8),(3,1),(4,.72)],10:[(3,.43),(4,.35)],11:[(2,.35),(3,1),(4,.55),(5,.45)],
       13:[(3,.28),(4,.35),(5,.68)],14:[(3,.8),(4,.75),(5,.45)],
       24:[(3,.35),(4,.6),(5,.43)],25:[(2,.7),(3,.92),(4,.64),(5,.43)],
       26:[(2,.35),(3,.55),(4,.55),(5,.45)],27:[(2,.7),(3,.9),(4,.65),(5,.6)],
       30:[(3,.55),(4,.75),(5,.35)],31:[(2,.65),(3,.75),(4,.8),(5,.4)],
       32:[(3,.45),(4,.6),(5,.62)],33:[(3,.66),(4,.85),(5,.55)],
       45:[(2,.72),(3,.65),(4,.5),(5,.43)],46:[(2,.95),(3,1),(4,.9),(5,.45)],
       47:[(2,.4),(3,.75),(4,.55),(5,.42)]}
    # One calm crest and trough, then an elegant upward exit. No zigzag or return flight.
    def pos(u):
        return (left-20+(w-76-(left-20))*u, 177-55*math.sin(2*math.pi*u+.25))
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
    n=400; delay=40
    frames=[]
    # Motion lasts 11 seconds, followed by a short clean real-data display.
    for k in range(n):
        sec=k*delay/1000
        im=base.copy()
        u=max(0,min(1,(sec-.55)/10.6))
        flying=.55<sec<11.15
        fade=min(1,max(0,(sec-.55)/.35),max(0,(11.15-sec)/.5))
        light=Image.new("RGBA",(w,h)); l=ImageDraw.Draw(light)
        core=Image.new("RGBA",(w,h)); cdraw=ImageDraw.Draw(core)
        visible_scan=False
        # Each cluster glows for 2.6 seconds as the rocket passes, then disappears.
        for col,rows in pattern.items():
            trigger=.55+10.6*(left+col*step-(left-20))/(w-76-(left-20))
            age=sec-trigger
            if 0<age<2.6:
                visible_scan=True
                strength=min(1,age/.3,(2.6-age)/.6)
                for row,amp in rows:
                    item=coords.get((col,row))
                    if item is None:continue
                    cx,cy,day=item; s=amp*strength
                    l.rounded_rectangle((cx-11,cy-11,cx+11,cy+11),radius=5,fill=(190,42,255,round(180*s)))
                    # Hollow scanner outlines on non-contribution days; real data fill remains visible.
                    cdraw.rounded_rectangle((cx-8,cy-8,cx+8,cy+8),radius=4,
                        outline=(224,132,255,round(245*s)),width=2)
                    if day["count"]:
                        cdraw.rounded_rectangle((cx-7,cy-7,cx+7,cy+7),radius=3,fill=(245,203,255,round(130*s)))
        if flying:
            x,y=pos(u); xa,ya=pos(max(0,u-.003)); xb,yb=pos(min(1,u+.003))
            angle=math.degrees(math.atan2(yb-ya,xb-xa))
            # Long continuous curved plasma ribbon, brightest at the spacecraft.
            start=max(0,u-.58)
            pts=[pos(start+(u-start)*i/150) for i in range(151)]
            for j in range(1,len(pts)):
                q=(j/150)**1.35*fade
                seg=[pts[j-1],pts[j]]
                l.line(seg,fill=(173,28,255,round(240*q)),width=max(1,round(19*q)))
                cdraw.line(seg,fill=(235,125,255,round(235*q)),width=max(1,round(5*q)))
                cdraw.line(seg,fill=(255,233,255,round(240*q)),width=max(1,round(2*q)))
            # Compact hot exhaust flare, following the curve tangent.
            rad=math.radians(angle); ex=x-32*math.cos(rad); ey=y-32*math.sin(rad)
            l.ellipse((ex-18,ey-18,ex+18,ey+18),fill=(204,50,255,round(240*fade)))
            cdraw.ellipse((ex-6,ey-6,ex+6,ey+6),fill=(255,225,255,round(245*fade)))
        if visible_scan:
            cdraw.text((left+245,329),"NEON SCAN  ·  visual effect",font=font(17,True),fill=(231,191,255,255))
        im=Image.alpha_composite(im.convert("RGBA"),light.filter(ImageFilter.GaussianBlur(9)))
        im=Image.alpha_composite(im,light.filter(ImageFilter.GaussianBlur(3)))
        im=Image.alpha_composite(im,core)
        if flying:
            sprite=ship.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
            sprite=sprite.resize((round(sprite.width*.29),round(sprite.height*.29)),Image.Resampling.LANCZOS)
            if fade<1:sprite.putalpha(sprite.getchannel("A").point(lambda v:round(v*fade)))
            im.alpha_composite(sprite,(round(x-sprite.width/2),round(y-sprite.height/2)))
        frames.append(im.convert("RGB"))
    out.mkdir(parents=True,exist_ok=True)
    path=out/"contribution-arcade.webp"
    frames[0].save(path,save_all=True,append_images=frames[1:],duration=delay,loop=0,quality=91,method=4,minimize_size=True)
    with Image.open(path) as check:
        assert check.size==(w,h) and check.info["loop"]==0
        assert check.n_frames>200
        check.seek(check.n_frames//2)
        check.load()
        print(f"Published {check.n_frames} encoded frames, {w}x{h}, {path.stat().st_size} bytes")
    (out/"calendar.json").write_text(json.dumps(snapshot,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
    print(f"Rendered {len(days)} real days, {total} contributions",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--user",default="mtsk-studio")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();snapshot=fetch(args.user);snapshot["renderer_version"]=6
    old=args.out/"calendar.json"
    if old.exists() and (args.out/"contribution-arcade.webp").exists() and json.loads(old.read_text(encoding="utf-8"))==snapshot:
        print("Calendar unchanged; no update needed.")
    else:render(snapshot,args.out)
