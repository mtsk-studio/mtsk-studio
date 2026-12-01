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

def fetch(user, year=None):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}",user):raise ValueError("Invalid GitHub username")
    url=f"https://github.com/users/{user}/contributions"
    if year is not None:
        url+=f"?from={year}-01-01&to={year}-12-31"
    req=urllib.request.Request(url,headers={"User-Agent":"MTSK-Studio-contribution-arcade/1.0","Accept":"text/html"})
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

def fetch_lifetime(user, cached=None):
    # Use public contribution data, avoiding private information and double counting.
    snapshot=fetch(user)
    # Account creation is immutable. Reuse the previously validated public date
    # for this account so routine refreshes do not consume REST API rate limits.
    created=None
    if isinstance(cached,dict) and cached.get("user")==user:
        try:
            candidate=dt.date.fromisoformat(cached["account_created"])
            if candidate<=dt.date.today():
                created=candidate
        except (KeyError,TypeError,ValueError):
            pass
    if created is None:
        req=urllib.request.Request(f"https://api.github.com/users/{user}",
            headers={"User-Agent":"MTSK-Studio-contribution-arcade/1.0","Accept":"application/vnd.github+json"})
        with urllib.request.urlopen(req,timeout=30) as response:
            created=dt.date.fromisoformat(json.load(response)["created_at"][:10])
    first=dt.date.fromisoformat(snapshot["days"][0]["date"])
    previous={}
    for year in range(created.year,first.year+1):
        begin=max(created,dt.date(year,1,1))
        end=min(first-dt.timedelta(days=1),dt.date(year,12,31))
        if begin>end:continue
        historical=fetch(user,year)["days"]
        counts={dt.date.fromisoformat(x["date"]):x["count"] for x in historical}
        expected=[begin+dt.timedelta(days=i) for i in range((end-begin).days+1)]
        if not all(day in counts for day in expected):
            raise ValueError(f"Incomplete contribution history for {year}")
        previous[str(year)]=sum(counts[day] for day in expected)
    snapshot["historical_contributions"]=previous
    snapshot["account_created"]=created.isoformat()
    snapshot["lifetime_contributions"]=sum(previous.values())+sum(x["count"] for x in snapshot["days"])
    return snapshot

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
    total=snapshot["lifetime_contributions"]
    # Align the counter with the supplied MTSK wordmark (x=69..313).
    # Draw the characters once, then animate a clipped light sweep over the glyphs.
    label=f"{total:,} contributions"
    tw,th=320,90
    tx,ty=31,254
    fs=40
    while font(fs,True).getlength(label)>244:fs-=1
    tf=font(fs,True)
    glyph=Image.new("L",(tw,th))
    ImageDraw.Draw(glyph).text((tw/2,22),label,font=tf,fill=255,anchor="ma")
    bbox=glyph.getbbox()
    assert bbox and bbox[2]-bbox[0]<=246
    counter_tiles=[]
    for k in range(61):
        tile=Image.new("RGBA",(tw,th))
        shine=Image.new("RGBA",(tw,th))
        sd=ImageDraw.Draw(shine)
        center=-60+(tw+120)*k/60
        for x in range(tw):
            glint=math.exp(-((x-center)/19)**2)
            color=tuple(round(a+(b-a)*glint) for a,b in zip((212,196,238),(255,255,255)))
            sd.line((x,0,x,th),fill=(*color,255))
        shine.putalpha(glyph)
        tile.alpha_composite(shine)
        counter_tiles.append(tile)
    # Only the counter overlay changes; the original background remains intact.
    def counter_overlay(im,t):
        phase=t%5.0
        k=round(60*max(0,min(1,(phase-.7)/2.0)))
        im.alpha_composite(counter_tiles[k],(tx,ty))
        return im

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
    # Approved snake-style wraparound: bottom exit, top re-entry, lower-right exit,
    # left re-entry and docking. Each border crossing is fully clipped by the rim.
    def bezier(points,t):
        a,b,c,d=points
        v=1-t
        return tuple(v**3*a[i]+3*v*v*t*b[i]+3*v*t*t*c[i]+t**3*d[i] for i in (0,1))
    def arc_path(points):
        import bisect
        samples=[bezier(points,k/1200) for k in range(1201)]
        lengths=[0.]
        for a,b in zip(samples,samples[1:]):
            lengths.append(lengths[-1]+math.dist(a,b))
        def pos(u):
            u=max(0.,min(1.,u))
            target=u*lengths[-1]
            i=max(1,min(1200,bisect.bisect_left(lengths,target)))
            q=(target-lengths[i-1])/max(1e-9,lengths[i]-lengths[i-1])
            return tuple(a+(b-a)*q for a,b in zip(samples[i-1],samples[i]))
        return pos,lengths[-1]
    # Keep the horizontal start and bend progressively downward, like the preview.
    outbound,l1=arc_path([dock,(w*.26,86.),(w*.40,h*.30),(w*.48,h+100.)])
    # Advance horizontally while hidden, then emerge downwards from the top edge.
    second,l2=arc_path([(w*.60,-100.),(w*.60,178.),(w*.83,h*.87),(w+120.,h*.88)])
    arrival,l3=arc_path([(-120.,86.),(-30.,86.),(110.,86.),dock])
    def inbound(u):
        return arrival(1-(1-u)**2)
    # Test the topology and ensure that neither visible leg reverses or stops.
    assert outbound(0)==dock and outbound(1)[1]>h
    assert second(0)[1]<0 and second(1)[0]>w and second(1)[1]>h*.75
    assert inbound(0)[0]<0 and math.dist(inbound(1),dock)<1e-6
    for route in (outbound,second,inbound):
        assert all(math.dist(route(i/100),route((i+1)/100))>0 for i in range(100))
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
    def render_frame(u,engine=True,pos=outbound,returning=False,elapsed=0.):
        x,y=pos(u)
        xa,ya=pos(max(0,u-.002)); xb,yb=pos(min(1,u+.002))
        angle=math.degrees(math.atan2(yb-ya,xb-xa))
        light=Image.new("RGBA",(w,h)); l=ImageDraw.Draw(light)
        core=Image.new("RGBA",(w,h)); cdraw=ImageDraw.Draw(core)
        if engine:
            start=max(0,u-(.32 if not returning else .22))
            pts=[pos(start+(u-start)*i/100) for i in range(101)]
            for j in range(1,len(pts)):
                q=(j/100)**1.4
                # Drain the exhaust naturally when the rocket has crossed the rim,
                # and fade it during approach to the dock.
                if returning:q*=min(1,(1-u)/.20)
                else:q*=min(1,max(0,(1-u)/.09))
                seg=[pts[j-1],pts[j]]
                l.line(seg,fill=(175,32,255,round(215*q)),width=max(1,round(19*q)))
                cdraw.line(seg,fill=(233,128,255,round(220*q)),width=max(1,round(5*q)))
                cdraw.line(seg,fill=(255,237,255,round(245*q)),width=max(1,round(2*q)))
            rad=math.radians(angle); ex=x-42*math.cos(rad); ey=y-42*math.sin(rad)
            thrust=min(1,(1-u)/.20) if returning else 1
            l.ellipse((ex-17,ey-17,ex+17,ey+17),fill=(205,58,255,round(225*thrust)))
            cdraw.ellipse((ex-6,ey-6,ex+6,ey+6),fill=(255,228,255,round(245*thrust)))
        im=Image.alpha_composite(base,light.filter(ImageFilter.GaussianBlur(9)))
        im=Image.alpha_composite(im,light.filter(ImageFilter.GaussianBlur(3)))
        im=Image.alpha_composite(im,core)
        # A fully visible rocket, including while it moves under the right rim.
        sprite=ship.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
        sprite=sprite.resize((round(sprite.width*.36),round(sprite.height*.36)),Image.Resampling.LANCZOS)
        im.alpha_composite(sprite,(round(x-sprite.width/2),round(y-sprite.height/2)))
        im=Image.composite(im,base,inner)
        counter_overlay(im,elapsed)
        im.putalpha(card_alpha)
        return im
    frames=[render_frame(0,False)]; durations=[3000]
    # Approximately uniform cruise speed across both visible legs.
    speed=205.0
    for route,length in ((outbound,l1),(second,l2)):
        count=round(length/speed*1000/delay)
        for k in range(1,count+1):
            frames.append(render_frame(k/count,pos=route,elapsed=len(frames)*delay/1000)); durations.append(delay)
    # Re-enter from the left and brake into the dock, never pausing in the grid.
    count=round(l3/150*1000/delay)
    for k in range(1,count):
        frames.append(render_frame(k/count,pos=inbound,returning=True,elapsed=len(frames)*delay/1000)); durations.append(delay)
    print(f"Flight legs: {l1:.1f}px, {l2:.1f}px, return {l3:.1f}px; scheduled {sum(durations)}ms",flush=True)
    out.mkdir(parents=True,exist_ok=True)
    path=out/"contribution-arcade.webp"
    print("Encoding lossless native-resolution animation",flush=True)
    frames[0].save(path,save_all=True,append_images=frames[1:],duration=durations,loop=0,lossless=True,quality=30,method=1)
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
        assert total_ms==sum(durations) and len(holds)==1 and 3000<=holds[0]<=3040,(total_ms,holds)
        print(f"Published {check.n_frames} encoded frames, {w}x{h}, {total_ms}ms, holds={holds}, {path.stat().st_size} bytes",flush=True)
    (out/"calendar.json").write_text(json.dumps(snapshot,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
    print(f"Rendered {len(days)} real days, {total} contributions",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--user",default="mtsk-studio")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    old=args.out/"calendar.json"
    try:
        cached=json.loads(old.read_text(encoding="utf-8")) if old.exists() else None
    except (OSError,ValueError):
        cached=None
    snapshot=fetch_lifetime(args.user,cached);snapshot["renderer_version"]=13
    if (args.out/"contribution-arcade.webp").exists() and cached==snapshot:
        print("Calendar unchanged; no update needed.")
    else:render(snapshot,args.out)
