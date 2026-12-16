import os, uuid, shutil, subprocess
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image, ImageDraw, ImageFont
from gtts import gTTS

BASE=Path(__file__).parent
VIDEOS=Path(os.getenv("VIDEO_DIR", str(BASE/"videos"))); VIDEOS.mkdir(parents=True, exist_ok=True)
PRESENTER_PATH=BASE/"assets"/"presenter.png"
W,H=1080,1920
FPS=30
KEY=os.getenv("RENDERER_API_KEY","").strip()
FONT_PATH="/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"
app=FastAPI(title="Telugu Business Storyboard Renderer",version="3.1.0")
app.mount("/videos",StaticFiles(directory=str(VIDEOS)),name="videos")
class Body(BaseModel):
    storyboard: dict[str,Any]

def font(n):
    try: return ImageFont.truetype(FONT_PATH,n,layout_engine=ImageFont.Layout.RAQM)
    except: return ImageFont.load_default()

def color(s,default=(35,110,155)):
    try: return tuple(int(s.lstrip("#")[i:i+2],16) for i in (0,2,4))
    except: return default

def call(cmd):
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=900)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout)[-2500:])

def centered(d,txt,y,f,fill,maxw=850):
    words=str(txt or "").split(); lines=[]; line=""
    for word in words:
        t=(line+" "+word).strip()
        if d.textbbox((0,0),t,font=f)[2] <= maxw: line=t
        else:
            if line: lines.append(line)
            line=word
    if line: lines.append(line)
    for line in lines[:3]:
        b=d.textbbox((0,0),line,font=f); d.text(((W-(b[2]-b[0]))//2,y),line,font=f,fill=fill)
        y += (b[3]-b[1])+14

def presenter_fallback(d,cx,cy,accent):
    skin=(235,184,147); dark=(42,48,59)
    d.line((cx-25,cy+220,cx-40,cy+340),fill=dark,width=26)
    d.line((cx+25,cy+220,cx+42,cy+340),fill=dark,width=26)
    d.rounded_rectangle((cx-65,cy+320,cx-5,cy+355),radius=12,fill=dark)
    d.rounded_rectangle((cx+5,cy+320,cx+68,cy+355),radius=12,fill=dark)
    d.rounded_rectangle((cx-72,cy+65,cx+72,cy+255),radius=38,fill=accent)
    d.line((cx-60,cy+105,cx-120,cy+195),fill=skin,width=28)
    d.line((cx+60,cy+105,cx+118,cy+165),fill=skin,width=28)
    d.ellipse((cx-70,cy-90,cx+70,cy+65),fill=skin,outline=dark,width=4)
    d.pieslice((cx-74,cy-100,cx+74,cy+42),180,355,fill=dark)
    d.ellipse((cx-35,cy-8,cx-20,cy+8),fill=dark); d.ellipse((cx+20,cy-8,cx+35,cy+8),fill=dark)
    d.arc((cx-28,cy+5,cx+28,cy+45),5,175,fill=dark,width=4)

def draw_scene(data,scene,i,total,path):
    brand=color(data.get("branding",{}).get("brand_color","#2878A8"))
    # Subtle scene-to-scene background variation while preserving the brand palette.
    tint=[(241,245,248),(237,244,249),(244,243,238),(238,246,244),(245,241,247)][i%5]
    bg=Image.new("RGB",(W,H),tint); d=ImageDraw.Draw(bg)
    d.rectangle((0,1270,W,H),fill=(224,232,238))
    d.ellipse((760,130,1240,610),fill=tuple(min(255,x+65) for x in brand))
    business=data.get("project",{}).get("business_name","మీ వ్యాపారం")
    d.rounded_rectangle((55,50,1025,145),radius=28,fill="white")
    d.text((90,78),business[:35],font=font(34),fill=(35,45,58))
    d.rounded_rectangle((275,285,1010,1190),radius=38,fill="white",outline=(205,216,225),width=5)
    d.rounded_rectangle((310,320,975,410),radius=24,fill=brand)
    centered(d,f"SCENE {i+1} / {total}",345,font(30),"white",600)
    board=scene.get("board",{})
    centered(d,board.get("headline") or scene.get("purpose",""),475,font(54),(32,44,58),620)
    y=700
    for item in board.get("elements",[])[:4]:
        txt=item.get("text","") if isinstance(item,dict) else str(item)
        d.rounded_rectangle((345,y,940,y+82),radius=18,fill=(241,245,248))
        d.ellipse((370,y+27,398,y+55),fill=brand)
        centered(d,txt,y+23,font(28),(42,52,65),490); y+=105
    if PRESENTER_PATH.exists():
        try:
            character=Image.open(PRESENTER_PATH).convert("RGBA")
            bbox=character.getchannel("A").getbbox()
            if bbox: character=character.crop(bbox)
            target_h=850
            target_w=max(1,int(character.width*target_h/character.height))
            character=character.resize((target_w,target_h),Image.Resampling.LANCZOS)
            bg.paste(character,(-25,650),character)
        except Exception:
            presenter_fallback(d,180,1050,brand)
    else:
        presenter_fallback(d,180,1050,brand)
    d=ImageDraw.Draw(bg)
    sub=scene.get("subtitle_te") or scene.get("dialogue_te","")
    d.rounded_rectangle((55,1505,1025,1710),radius=30,fill=(24,32,44))
    centered(d,sub,1555,font(42),"white",860)
    cta=data.get("branding",{}).get("cta","మరిన్ని వివరాలకు సంప్రదించండి")
    d.rounded_rectangle((120,1760,960,1865),radius=30,fill=brand)
    centered(d,cta,1790,font(36),color(data.get("branding",{}).get("text_color","#FFFFFF"),(255,255,255)),760)
    bg.save(path)

def render(data,work,out):
    scenes=data.get("scenes",[])
    if not 3<=len(scenes)<=10: raise ValueError("Provide 3 to 10 storyboard scenes.")
    if not shutil.which("ffmpeg"): raise RuntimeError("FFmpeg is missing.")
    clips=[]; warnings=[]
    for i,s in enumerate(scenes):
        dur=max(2,min(15,float(s.get("duration_seconds",5))))
        png=work/f"s{i}.png"; mp3=work/f"s{i}.mp3"; mp4=work/f"s{i}.mp4"
        draw_scene(data,s,i,len(scenes),png)
        voice=False
        try:
            if s.get("dialogue_te"):
                gTTS(text=s["dialogue_te"],lang="te").save(str(mp3)); voice=mp3.exists() and mp3.stat().st_size>1000
        except Exception as e: warnings.append(f"Scene {i+1}: voiceover unavailable ({type(e).__name__}); silent audio used.")
        frames=int(dur*FPS)
        vf=f"scale=1200:2134,zoompan=z='min(zoom+0.0007,1.04)':d={frames}:s=1080x1920:fps={FPS},format=yuv420p"
        if voice:
            cmd=["ffmpeg","-y","-loop","1","-i",str(png),"-i",str(mp3),"-vf",vf,"-af",f"apad,atrim=0:{dur}","-t",str(dur),"-r",str(FPS),"-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-shortest",str(mp4)]
        else:
            cmd=["ffmpeg","-y","-loop","1","-i",str(png),"-f","lavfi","-i","anullsrc=channel_layout=stereo:sample_rate=44100","-vf",vf,"-t",str(dur),"-r",str(FPS),"-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-shortest",str(mp4)]
        call(cmd); clips.append(mp4)
    listing=work/"concat.txt"
    listing.write_text("".join(f"file '{p}'\n" for p in clips))
    call(["ffmpeg","-y","-f","concat","-safe","0","-i",str(listing),"-c","copy","-movflags","+faststart",str(out)])
    return warnings

@app.get("/")
def home(): return {"service":"Telugu Business Storyboard Renderer","version":"3.1.0","docs":"/docs"}
@app.get("/health")
def health(): return {"ok":True,"service":"telugu-business-storyboard-renderer","version":"3.1.0","ffmpeg":bool(shutil.which("ffmpeg")),"telugu_font":Path(FONT_PATH).exists(),"presenter_asset":PRESENTER_PATH.exists()}
@app.post("/render")
def create(body:Body,x_renderer_key:str|None=Header(default=None)):
    if KEY and x_renderer_key!=KEY: raise HTTPException(401,"Invalid renderer key")
    data=body.storyboard
    if not data.get("project",{}).get("business_name"): raise HTTPException(422,"project.business_name is required")
    job=uuid.uuid4().hex; work=Path("/tmp")/job; work.mkdir(parents=True,exist_ok=True)
    out=VIDEOS/f"{job}.mp4"
    try:
        warnings=render(data,work,out)
        return {"ok":True,"job_id":job,"video_url":f"/videos/{job}.mp4","warnings":warnings,"message":"Render complete. Review before publishing."}
    except ValueError as e: raise HTTPException(422,str(e))
    except Exception as e: raise HTTPException(500,f"{type(e).__name__}: {str(e)[-1200:]}")
