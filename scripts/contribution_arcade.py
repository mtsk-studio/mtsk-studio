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
    w,h=1440,310; bg=(7,13,20); line=(32,48,65); text=(235,242,249); muted=(117,143,160); cyan=(94,222,244)
    colors=[(23,35,47),(21,76,74),(24,133,115),(49,191,145),(135,240,175)]
    days=snapshot["days"]; start=dt.date.fromisoformat(days[0]["date"])
    sunday=start-dt.timedelta(days=(start.weekday()+1)%7)
    cells=[]
    for day in days:
        offset=(dt.date.fromisoformat(day["date"])-sunday).days
        cells.append((offset//7,offset%7,day))
    cols=max(x for x,y,d in cells)+1
    step=24; size=19; left=round((w-(cols-1)*step-size)/2); top=110
    base=Image.new("RGB",(w,h),bg);d=ImageDraw.Draw(base)
    d.rounded_rectangle((1,1,w-2,h-2),radius=22,outline=line,width=2)
    d.text((35,21),"CONTRIBUTION ARCADE",font=font(26,True),fill=text)
    d.text((37,58),"MTSK STUDIO  /  ACTIVITY FLIGHT LOG",font=font(13,mono=True),fill=cyan)
    total=sum(a["count"] for a in days); active=sum(a["count"]>0 for a in days)
    d.text((w-36,23),f"{total:,} CONTRIBUTIONS  |  {active} ACTIVE DAYS",font=font(18,True),fill=text,anchor="ra")
    d.text((w-36,59),f"{days[0]['date']}  -  {days[-1]['date']}  /  PUBLIC GITHUB ACTIVITY",font=font(12,mono=True),fill=muted,anchor="ra")
    d.line((35,85,w-36,85),fill=line)
    for col,row,day in cells:
        x=left+col*step;y=top+row*step
        d.rounded_rectangle((x,y,x+size-1,y+size-1),radius=3,fill=colors[day["level"]])
        if day["level"]>=3:d.line((x+4,y+2,x+size-5,y+2),fill=(107,218,165),width=1)
        date=dt.date.fromisoformat(day["date"])
        if date.day==1:
            d.text((x,92),date.strftime("%b").upper(),font=font(10,mono=True),fill=muted)
    for row,label in [(1,"M"),(3,"W"),(5,"F")]:
        d.text((left-13,top+row*step+3),label,font=font(10,mono=True),fill=muted,anchor="ra")
    d.line((35,285,w-36,285),fill=line)
    d.text((36,292),"FLIGHT MODE  /  SCANNING REAL CONTRIBUTIONS",font=font(11,mono=True),fill=muted)
    d.text((w-185,292),"LESS",font=font(10,mono=True),fill=muted)
    for i,col in enumerate(colors):d.rounded_rectangle((w-148+i*16,293,w-137+i*16,304),radius=2,fill=col)
    d.text((w-61,292),"MORE",font=font(10,mono=True),fill=muted)
    # Choose one authentic activity target per week. Empty weeks remain empty.
    route=[]
    for c in range(cols):
        week=[(y,day) for x,y,day in cells if x==c]
        y,day=max(week,key=lambda a:(a[1]["count"],-abs(a[0]-3)))
        route.append((left+c*step+size/2,top+y*step+size/2,day["level"]))
    # Ease each vertical transition without moving or changing the actual calendar cells.
    def pos(t):
        u=max(0,min(cols-1,t*(cols-1)));j=min(cols-2,int(u));a=u-j; b=a*a*(3-2*a)
        return route[j][0]+a*(route[j+1][0]-route[j][0]),route[j][1]+b*(route[j+1][1]-route[j][1])
    frames=[]; fps=20; n=240
    for k in range(n):
        phase=k/n; im=base.copy();draw=ImageDraw.Draw(im)
        # Fade in/out at the ends; no jump of a visible ship at the loop boundary.
        fade=min(1,k/8,(n-1-k)/8)
        progress=phase
        x,y=pos(progress)
        for j in range(9,0,-1):
            xx,yy=pos(max(0,progress-j*.0024));z=(10-j)/10*fade
            c=tuple(round(bg[i]+(cyan[i]-bg[i])*z*.65) for i in range(3))
            draw.ellipse((xx-2,yy-2,xx+2,yy+2),fill=c)
        # Pulse only on genuine nonzero days near the craft.
        for cx,cy,day in cells:
            if day["level"]==0:continue
            tx=left+cx*step+size/2;ty=top+cy*step+size/2
            dist=math.hypot(tx-x,ty-y)
            if dist<31:
                q=(1-dist/31)*fade; c=tuple(round(colors[day["level"]][i]+(cyan[i]-colors[day["level"]][i])*q) for i in range(3))
                draw.rounded_rectangle((tx-11,ty-11,tx+11,ty+11),radius=5,outline=c,width=2)
        if fade>0:
            # Original small pixel-styled spacecraft with silver body and cyan engine.
            def tint(c):return tuple(round(bg[i]+(c[i]-bg[i])*fade) for i in range(3))
            xx,yy=round(x),round(y)
            draw.polygon([(xx-14,yy-5),(xx-5,yy-3),(xx-5,yy+3),(xx-14,yy+5),(xx-11,yy)],fill=tint((65,177,244)))
            draw.polygon([(xx-7,yy-9),(xx+14,yy),(xx-7,yy+9),(xx-3,yy)],fill=tint((220,236,247)),outline=tint((71,114,150)))
            draw.rectangle((xx,yy-2,xx+4,yy+2),fill=tint((43,141,186)))
        frames.append(im)
    # Shared palette prevents flickering; GIF's restricted palette is fine for flat pixel art.
    sheet=Image.new("RGB",(w,h*12))
    for i in range(12):sheet.paste(frames[i*20],(0,i*h))
    palette=sheet.quantize(colors=256,method=Image.Quantize.MEDIANCUT)
    q=[im.quantize(palette=palette,dither=Image.Dither.NONE) for im in frames]
    out.mkdir(parents=True,exist_ok=True);path=out/"contribution-arcade.gif"
    q[0].save(path,save_all=True,append_images=q[1:],duration=50,loop=0,optimize=True,disposal=1)
    with Image.open(path) as check:
        assert check.size==(w,h) and check.info["loop"]==0
        assert check.n_frames>=230
        duration=0
        for i in range(check.n_frames):check.seek(i);duration+=check.info.get("duration",0)
        assert duration==n*50
    (out/"calendar.json").write_text(json.dumps(snapshot,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
    print(f"Rendered {len(days)} days, {total} contributions, {active} active days; {path.stat().st_size} bytes; sha256={hashlib.sha256(path.read_bytes()).hexdigest()}",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--user",default="mtsk-studio");parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args();snapshot=fetch(args.user)
    old=args.out/"calendar.json"
    if old.exists() and (args.out/"contribution-arcade.gif").exists() and json.loads(old.read_text(encoding="utf-8"))==snapshot:print("Public calendar unchanged; no update needed.")
    else:render(snapshot,args.out)
