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
    # Native-style calendar: the heatmap is static and every cell reflects GitHub.
    w,h=1440,432
    bg=(42,32,65); ink=(248,242,255); muted=(201,186,225)
    colors=[(63,49,87),(105,76,151),(147,105,203),(183,140,237),(222,191,255)]
    days=snapshot["days"]; start=dt.date.fromisoformat(days[0]["date"])
    sunday=start-dt.timedelta(days=(start.weekday()+1)%7)
    cells=[]
    for day in days:
        offset=(dt.date.fromisoformat(day["date"])-sunday).days
        cells.append((offset//7,offset%7,day))
    cols=max(x for x,y,d in cells)+1
    step=24; ystep=29; size=20; left=104; top=143
    # Subtle lavender gradient inside a truly transparent rounded card.
    base=Image.new("RGB",(w,h),bg)
    d=ImageDraw.Draw(base)
    for y in range(h):
        t=y/(h-1)
        c=tuple(round(a+(b-a)*t) for a,b in zip((54,40,83),(34,27,53)))
        d.line((0,y,w-1,y),fill=c)
    d.rounded_rectangle((1,1,w-2,h-2),radius=35,outline=(117,91,153),width=2)
    d.line((42,94,w-43,94),fill=(82,64,114),width=1)
    d.line((42,356,w-43,356),fill=(82,64,114),width=1)
    total=sum(a["count"] for a in days)
    active=sum(a["count"]>0 for a in days)
    d.text((43,35),f"{total:,} contributions in the last year",font=font(34,True),fill=ink)
    d.text((w-44,42),f"{active} active days",font=font(24),fill=muted,anchor="ra")
    last_label=-10
    for col,row,day in cells:
        x=left+col*step; y=top+row*ystep
        d.rounded_rectangle((x,y,x+size-1,y+size-1),radius=4,fill=colors[day["level"]])
        date=dt.date.fromisoformat(day["date"])
        if date.day==1 and col-last_label>=2:
            d.text((x,111),date.strftime("%b"),font=font(21),fill=muted)
            last_label=col
    for row,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        d.text((left-17,top+row*ystep-1),label,font=font(21),fill=muted,anchor="ra")
    d.text((43,379),"MTSK",font=font(29,True),fill=ink)
    d.text((w-294,383),"Less",font=font(22),fill=muted)
    for i,c in enumerate(colors):
        x=w-231+i*27
        d.rounded_rectangle((x,386,x+19,405),radius=4,fill=c)
    d.text((w-83,383),"More",font=font(22),fill=muted)
    # Signature launch, curved survey of real activity, then a lower-lane return.
    dock=(166,393)
    last_x=left+(cols-1)*step+size/2
    outbound=[dock,(166,352),(113,310),(left+10,top+3*ystep+10)]
    targets=[(left+c*step+size/2,top+r*ystep+size/2,v)
             for c,r,v in cells if v["count"]>0]
    for col in range(cols):
        week=[(r,v) for c,r,v in cells if c==col and v["count"]>0]
        x=left+col*step+size/2
        if week:
            # All sparse active dates are visited; busy weeks use their strongest days.
            selected=sorted(week,key=lambda a:(-a[1]["count"],a[0]))[:2]
            for r,v in sorted(selected):
                outbound.append((x,top+r*ystep+size/2))
        elif col%5==2:
            outbound.append((x,top+3*ystep+size/2+38*math.sin(col*.37)))
    outbound += [(last_x+23,top+3*ystep+10),(last_x+34,top+5*ystep+10)]
    returning=[outbound[-1],(last_x+13,343),(last_x-45,345),
               (last_x*.72,345),(last_x*.45,345),(255,345),(190,356),
               (166,376),dock]
    def make_path(route):
        def curve(i,t):
            p0=route[max(0,i-1)];p1=route[i];p2=route[i+1];p3=route[min(len(route)-1,i+2)]
            return tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-e)*t*t+(-a+3*b-3*c+e)*t*t*t)
                         for a,b,c,e in zip(p0,p1,p2,p3))
        path=[curve(i,j/48) for i in range(len(route)-1) for j in range(48)]+[route[-1]]
        # Keep the flight inside the card, away from header and legend.
        path=[(max(102,min(w-36,x)),max(140,min(393,y))) for x,y in path]
        lengths=[0.]
        for a,b in zip(path,path[1:]):lengths.append(lengths[-1]+math.dist(a,b))
        import bisect
        def at(t):
            u=max(0,min(1,t))*lengths[-1]
            k=max(1,min(len(path)-1,bisect.bisect_left(lengths,u)))
            f=(u-lengths[k-1])/max(.00001,lengths[k]-lengths[k-1])
            return tuple(a+(b-a)*f for a,b in zip(path[k-1],path[k]))
        return at
    fly=make_path(outbound); home=make_path(returning)
    def pos(t):
        t=max(0,min(1,t))
        if t<.68:
            u=t/.68
            # Gentle acceleration out of the signature; cruise at steady speed.
            u=(u*u/.10 if u<.05 else u-.025)/.975
            return fly(u)
        u=(t-.68)/.32
        # Brake smoothly into the signature at the end of the return.
        u=1-(1-u)**2/(.10*.975) if u>.95 else u/.975
        return home(u)
    # Supersampled original rocket artwork: nose, canopy, fins, exhaust and highlights.
    def ship(angle,phase,fade):
        sprite=Image.new("RGBA",(192,128)); q=ImageDraw.Draw(sprite)
        a=int(255*fade); flame=20+round(9*math.sin(phase*math.tau))
        q.polygon([(55,52),(55-flame*2,64),(55,76)],fill=(255,137,49,a))
        q.polygon([(53,56),(53-flame,64),(53,72)],fill=(255,226,131,a))
        q.polygon([(84,51),(61,30),(57,53),(71,64)],fill=(89,142,178,a))
        q.polygon([(84,77),(61,98),(57,75),(71,64)],fill=(89,142,178,a))
        q.polygon([(60,49),(108,43),(144,64),(108,85),(60,79)],fill=(211,225,239,a),outline=(95,120,145,a),width=3)
        q.polygon([(65,50),(106,46),(138,64),(101,55)],fill=(246,250,255,a))
        q.ellipse((104,53,126,75),fill=(28,90,139,a),outline=(149,222,245,a),width=3)
        q.ellipse((110,55,117,62),fill=(223,247,255,a))
        q.rectangle((55,56,64,72),fill=(107,136,161,a))
        sprite=sprite.rotate(-angle, resample=Image.Resampling.BICUBIC,expand=True)
        return sprite.resize((max(1,sprite.width//4),max(1,sprite.height//4)),Image.Resampling.LANCZOS)
    n=350; delay=40; frames=[]
    positions=[pos(k/(n-1)) for k in range(n)]
    # Each cell emits a short, softly expanding ring only after a genuine flyby.
    last_hit={}
    for k in range(n):
        t=k/(n-1); fade=min(1,k/12,(n-1-k)/12)
        x,y=positions[k]; xa,ya=positions[max(0,k-2)]; xx,yy=positions[min(n-1,k+2)]
        angle=math.degrees(math.atan2(yy-ya,xx-xa))
        im=base.copy()
        fx=Image.new("RGBA",(w,h)); draw=ImageDraw.Draw(fx)
        # A restrained signature beacon, with no additional text.
        dock_strength=max(0,1-min(k,n-1-k)/25)
        if dock_strength:
            r=6+5*(1-dock_strength)
            draw.ellipse((dock[0]-r,dock[1]-r,dock[0]+r,dock[1]+r),
                         outline=(219,183,255,round(125*dock_strength)),width=2)
        for j in range(13,0,-1):
            if k<j or fade<=0:continue
            px,py=positions[k-j]; strength=(14-j)/14*fade
            r=1+1.5*strength
            draw.ellipse((px-r,py-r,px+r,py+r),fill=(213,174,255,round(140*strength)))
        for cx,cy,day in targets:
            key=day["date"]
            dist=math.hypot(cx-x,cy-y)
            # Only outbound survey triggers pulses; the return is clean.
            if t<.68 and dist<22 and k-last_hit.get(key,-100)>25:
                last_hit[key]=k
            age=k-last_hit.get(key,-100)
            if 0<=age<23:
                strength=(1-age/23)**1.6
                r=min(12+age*.55,cy-137,351-cy)
                draw.rounded_rectangle((cx-11,cy-11,cx+11,cy+11),radius=5,
                                       outline=(248,229,255,round(210*strength)),width=2)
                if r>12:
                    draw.ellipse((cx-r,cy-r,cx+r,cy+r),
                                 outline=(217,181,255,round(115*strength)),width=1)
        im=Image.alpha_composite(im.convert("RGBA"),fx).convert("RGB")
        if fade>0:
            sprite=ship(angle,k/9,fade)
            im.paste(sprite,(round(x-sprite.width/2),round(y-sprite.height/2)),sprite)
        frames.append(im)
    sheet=Image.new("RGB",(w,h*14))
    for i in range(14):sheet.paste(frames[i*25],(0,i*h))
    palette=sheet.quantize(colors=255,method=Image.Quantize.MEDIANCUT)
    # Reserve index 255 for transparent corners, with no solid matte.
    pal=palette.getpalette()
    pal=(pal+[0]*768)[:768]
    pal[765:768]=[0,255,0]
    palette.putpalette(pal)
    outside=Image.new("L",(w,h),255)
    ImageDraw.Draw(outside).rounded_rectangle((0,0,w-1,h-1),radius=36,fill=0)
    q=[]
    for im in frames:
        frame=im.quantize(palette=palette,dither=Image.Dither.NONE)
        assert frame.histogram()[255]==0
        frame.paste(255,mask=outside)
        q.append(frame)
    out.mkdir(parents=True,exist_ok=True);path=out/"contribution-arcade.gif"
    q[0].save(path,save_all=True,append_images=q[1:],duration=delay,loop=0,optimize=False,disposal=1,transparency=255)
    with Image.open(path) as check:
        assert check.size==(w,h) and check.info["loop"]==0
        assert check.n_frames>=n-10
        assert check.convert("RGBA").getpixel((0,0))[3]==0
        assert check.convert("RGBA").getpixel((w//2,h//2))[3]==255
        duration=0
        for i in range(check.n_frames):check.seek(i);duration+=check.info.get("duration",0)
        assert duration==n*delay
    (out/"calendar.json").write_text(json.dumps(snapshot,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
    print(f"Rendered {len(days)} days, {total} contributions, {active} active days; {path.stat().st_size} bytes",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--user",default="mtsk-studio")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();snapshot=fetch(args.user);snapshot["renderer_version"]=5
    old=args.out/"calendar.json"
    if old.exists() and (args.out/"contribution-arcade.gif").exists() and json.loads(old.read_text(encoding="utf-8"))==snapshot:
        print("Calendar unchanged; no update needed.")
    else:render(snapshot,args.out)
