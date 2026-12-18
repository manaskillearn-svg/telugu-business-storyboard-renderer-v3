import os
import sys
import uuid
import shutil
import subprocess
import math
import json
import urllib.parse
import urllib.request
import hashlib
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image, ImageDraw, ImageFont
from gtts import gTTS
import edge_tts

from storyboard_engine import router as storyboard_router
from publishability import audit_publishability

BASE = Path(__file__).parent
VIDEOS = Path(os.getenv("VIDEO_DIR", str(BASE / "videos")))
VIDEOS.mkdir(parents=True, exist_ok=True)
JOBS_DIR = VIDEOS / "jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)
PRESENTER_PATH = BASE / "assets" / "presenter.png"

W, H, FPS = 1080, 1920, 30
VERSION = "3.21.2"
KEY = os.getenv("RENDERER_API_KEY", "").strip()
TTS_LANG = os.getenv("TTS_LANG", "te").strip() or "te"
TTS_VOICE = os.getenv("TTS_VOICE", "te-IN-MohanNeural").strip() or "te-IN-MohanNeural"
TRANSITION_SECONDS = max(0.15, min(0.8, float(os.getenv("TRANSITION_SECONDS", "0.45"))))

LATIN_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
TELUGU_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTeluguUI-Regular.ttf",
]
FONT_PATH = next((p for p in LATIN_FONTS if Path(p).exists()), None)
TELUGU_FONT_PATH = next((p for p in TELUGU_FONTS if Path(p).exists()), None)

app = FastAPI(title="Telugu Business Storyboard Renderer", version=VERSION)
app.mount("/videos", StaticFiles(directory=str(VIDEOS)), name="videos")
app.include_router(storyboard_router)


class Body(BaseModel):
    storyboard: dict[str, Any]


def roman_only(value: Any) -> str:
    """Remove Telugu-script characters. This does not translate English to Roman Telugu."""
    text = str(value or "")
    return "".join(" " if "\u0c00" <= ch <= "\u0c7f" else ch for ch in text).strip()


def font(size: int):
    if FONT_PATH:
        try:
            return ImageFont.truetype(FONT_PATH, size, layout_engine=ImageFont.Layout.RAQM)
        except Exception:
            try:
                return ImageFont.truetype(FONT_PATH, size)
            except Exception:
                pass
    return ImageFont.load_default()

def subtitle_font(size: int):
    """Load a Telugu-capable font for native-script captions."""
    path = TELUGU_FONT_PATH or FONT_PATH
    if path:
        try:
            return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
        except Exception:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def wrap_preserve_script(d, text, f, width, limit=3):
    """Wrap subtitle text without stripping Telugu Unicode characters."""
    words = str(text or "").split()
    lines, line = [], ""
    for word in words:
        candidate = (line + " " + word).strip()
        if d.textbbox((0, 0), candidate, font=f)[2] <= width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines[:limit]


def centered_preserve_script(d, text, y, f, fill, width=850, limit=3):
    lines = wrap_preserve_script(d, text, f, width, limit)
    line_heights = []
    for line in lines:
        box = d.textbbox((0, 0), line, font=f)
        line_heights.append(max(1, box[3] - box[1]))
    total_height = sum(line_heights) + max(0, len(lines) - 1) * 10
    current_y = y - total_height // 2
    for line, height in zip(lines, line_heights):
        box = d.textbbox((0, 0), line, font=f)
        x = (W - (box[2] - box[0])) // 2
        d.text((x, current_y), line, font=f, fill=fill)
        current_y += height + 10


def rgb(value, default=(35, 110, 155)):
    try:
        s = str(value).strip().lstrip("#")
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) if len(s) == 6 else default
    except Exception:
        return default


def rounded(d, box, radius, fill, outline=None, width=2):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def wrap(d, text, f, width, limit=3):
    words = roman_only(text).split()
    lines, line = [], ""
    for word in words:
        test = (line + " " + word).strip()
        if d.textbbox((0, 0), test, font=f)[2] <= width:
            line = test
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines[:limit]


def centered(d, text, y, f, fill, width=850):
    for line in wrap(d, text, f, width):
        b = d.textbbox((0, 0), line, font=f)
        d.text(((W - (b[2] - b[0])) // 2, y), line, font=f, fill=fill)
        y += b[3] - b[1] + 12


def gradient(top, bottom):
    im = Image.new("RGB", (W, H))
    p = im.load()
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        for x in range(W):
            p[x, y] = c
    return im.convert("RGBA")


# ---------------- Character animation ----------------
# Procedural vector presenter replaces the old static PNG in the composition.
# Different poses are used per scene, with a small looping body/arm movement.
POSES = {
    "hook": "wave",
    "problem": "thinking",
    "solution": "point",
    "benefit": "celebrate",
    "cta": "wave",
    "general": "point",
}


def draw_character(frame, pose, phase):
    """Polished original flat-vector business host with blazer, shirt and expressive gestures."""
    d = ImageDraw.Draw(frame, "RGBA")
    x = 210
    bob = int(4 * math.sin(phase))
    y = 205 + bob
    skin = (232, 184, 151, 255)
    outline = (28, 43, 61, 255)
    blazer = (36, 76, 112, 255)
    shirt = (246, 249, 250, 255)
    accent = (226, 164, 91, 255)
    swing = int(18 * math.sin(phase))
    d.line((x-28,y+365,x-42,y+490),fill=outline,width=24)
    d.line((x+28,y+365,x+42,y+490),fill=outline,width=24)
    d.line((x-42,y+490,x-83,y+495),fill=outline,width=25)
    d.line((x+42,y+490,x+82,y+495),fill=outline,width=25)
    rounded(d,(x-28,y+125,x+28,y+195),12,skin)
    rounded(d,(x-72,y+160,x+72,y+390),30,blazer,outline,4)
    d.polygon([(x-35,y+160),(x,y+205),(x+35,y+160),(x+19,y+300),(x-19,y+300)],fill=shirt)
    d.polygon([(x-13,y+190),(x+13,y+190),(x+7,y+315),(x,y+332),(x-7,y+315)],fill=accent)
    d.polygon([(x-66,y+165),(x-28,y+205),(x-46,y+280),(x-78,y+220)],fill=(48,91,130,255))
    d.polygon([(x+66,y+165),(x+28,y+205),(x+46,y+280),(x+78,y+220)],fill=(48,91,130,255))
    if pose == "wave":
        d.line((x+58,y+195,x+112+swing//2,y+112),fill=blazer,width=31)
        d.line((x+112+swing//2,y+112,x+128+swing,y+35),fill=skin,width=23)
        d.ellipse((x+115+swing,y+12,x+145+swing,y+48),fill=skin)
        d.line((x-58,y+195,x-105,y+300),fill=blazer,width=30)
    elif pose == "thinking":
        d.line((x+58,y+195,x+95,y+120),fill=blazer,width=31)
        d.line((x+95,y+120,x+60,y+70),fill=skin,width=23)
        d.ellipse((x+46,y+48,x+76,y+80),fill=skin)
        d.line((x-58,y+195,x-105,y+300),fill=blazer,width=30)
    elif pose == "point":
        d.line((x+58,y+195,x+137,y+130+swing//3),fill=blazer,width=31)
        d.line((x+137,y+130+swing//3,x+208,y+130+swing//3),fill=skin,width=22)
        d.ellipse((x+198,y+116+swing//3,x+225,y+143+swing//3),fill=skin)
        d.line((x-58,y+195,x-105,y+300),fill=blazer,width=30)
    elif pose == "celebrate":
        d.line((x-58,y+195,x-112,y+85),fill=blazer,width=31)
        d.line((x+58,y+195,x+112,y+85),fill=blazer,width=31)
        d.ellipse((x-128,y+60,x-98,y+92),fill=skin)
        d.ellipse((x+98,y+60,x+128,y+92),fill=skin)
    else:
        d.line((x-58,y+195,x-105,y+300),fill=blazer,width=30)
        d.line((x+58,y+195,x+105,y+300),fill=blazer,width=30)
    d.ellipse((x-65,y+8,x+65,y+165),fill=skin,outline=outline,width=4)
    d.pieslice((x-69,y-12,x+69,y+150),180,360,fill=(35,39,48,255))
    d.polygon([(x-62,y+45),(x-48,y+4),(x-5,y-9),(x+42,y+5),(x+65,y+48),(x+36,y+31),(x+4,y+22),(x-27,y+35)],fill=(35,39,48,255))
    d.line((x-27,y+69,x-10,y+65),fill=outline,width=4)
    d.line((x+10,y+65,x+27,y+69),fill=outline,width=4)
    d.ellipse((x-22,y+76,x-10,y+88),fill=outline)
    d.ellipse((x+10,y+76,x+22,y+88),fill=outline)
    d.arc((x-22,y+91,x+22,y+127),8,172,fill=(130,67,58,255),width=4)
    d.ellipse((x+42,y+230,x+55,y+243),fill=accent)


def make_presenter_gif(path: Path, scene_type: str):
    pose = POSES.get(scene_type, "point")
    frames = []
    # Eight distinct animation phases create a short looping gesture.
    for i in range(8):
        frame = Image.new("RGBA", (420, 740), (0, 0, 0, 0))
        draw_character(frame, pose, (i / 8) * math.tau)
        frames.append(frame.convert("P", palette=Image.Palette.ADAPTIVE, colors=255))
    frames[0].save(
        path, save_all=True, append_images=frames[1:], duration=100,
        loop=0, disposal=2, transparency=0, optimize=True
    )


# ---------------- Scene artwork (no embedded presenter) ----------------
def city(d, brand):
    d.rectangle((0, 1120, W, 1450), fill=(19, 38, 59, 255))
    buildings = [(20,690,180,1130),(195,560,360,1130),(380,760,540,1130),(560,620,740,1130),(760,720,930,1130),(950,590,1080,1130)]
    for i, b in enumerate(buildings):
        rounded(d, b, 12, (29+i*4, 55+i*3, 78+i*2, 255))
        x1,y1,x2,y2 = b
        for yy in range(y1+35, y2-25, 65):
            for xx in range(x1+20, x2-12, 45):
                rounded(d, (xx,yy,xx+18,yy+28), 4, (250,192,99,220))
    d.arc((360,770,720,1160), 180, 360, fill=(236,199,142,255), width=20)
    d.line((0,1400,W,1400), fill=(*brand,255), width=8)


def desk(d, brand):
    d.rectangle((0,1190,W,1480), fill=(91,62,57,255))
    rounded(d,(280,770,825,1195),25,(28,36,48,255),outline=(220,230,235,255),width=8)
    rounded(d,(315,810,790,1135),10,(102,166,183,255))
    d.line((340,1080,760,850), fill=(230,248,245,190), width=9)
    d.polygon([(220,1195),(875,1195),(955,1260),(145,1260)], fill=(185,194,198,255))
    rounded(d,(55,1020,250,1160),12,(244,211,132,255))
    rounded(d,(830,1030,1030,1170),12,(190,129,128,255))
    for x,y in [(115,420),(805,450),(540,300)]:
        d.ellipse((x-65,y-65,x+65,y+65), fill=(255,255,255,240), outline=(*brand,255), width=7)
        centered(d,"?",y-55,font(82),brand,120)


def studio(d, brand):
    rounded(d,(65,350,1015,1330),42,(240,250,248,245))
    rounded(d,(110,405,970,550),26,(*brand,255))
    centered(d,"NERCHUKO  •  ABHYASINCHU  •  EDUGUDAM",450,font(34),"white",790)
    tiles=[(95,650,490,900),(590,650,985,900),(95,970,490,1220),(590,970,985,1220)]
    labels=["NERCHUKO","SRUSHTINCHU","EDUGUDAM","NIRMANINCHU"]
    colors=[(76,153,170,255),(112,135,190,255),(104,166,132,255),(205,148,88,255)]
    for b,label,c in zip(tiles,labels,colors):
        rounded(d,b,28,c)
        x1,y1,x2,y2=b
        d.ellipse((x1+30,y1+45,x1+140,y1+155), fill=(255,255,255,90))
        d.text((x1+155,y1+90),label,font=font(31),fill="white")


def success(d, brand):
    rounded(d,(95,420,985,1200),42,(238,248,242,255))
    rounded(d,(140,470,940,1080),24,(27,47,57,255))
    base=980
    for i,h in enumerate([150,230,315,410,500]):
        x=235+i*130
        c=tuple(min(255,v+i*12) for v in brand)
        rounded(d,(x,base-h,x+75,base),12,(*c,255))
    pts=[(250,800),(400,730),(530,680),(660,570),(810,510)]
    d.line(pts,fill=(255,211,115,255),width=14)
    for x,y in pts:
        d.ellipse((x-12,y-12,x+12,y+12),fill="white")
    d.polygon([(110,1090),(970,1090),(1040,1175),(40,1175)],fill=(185,203,199,255))
    d.ellipse((790,280,1000,490),fill=(255,216,113,255))
    d.text((835,305),"✓",font=font(120),fill=(35,92,75))


def _business_monogram(name):
    words = [part for part in str(name or "").strip().split() if part]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (words[0][:2] if words else "BR").upper()


def cta_art(d, brand, business_name="Your Business", product=""):
    for r in (450,350,250):
        d.ellipse((540-r,580-r,540+r,580+r),outline=(*tuple(min(255,c+60) for c in brand),220),width=12)
    rounded(d,(90,350,990,1320),65,(255,255,255,240))
    d.ellipse((385,470,695,780),fill=(*brand,255))
    mark = _business_monogram(business_name)
    centered(d,mark,555,font(112),"white",260)
    centered(d,business_name,900,font(62),(35,65,85),800)
    if product:
        centered(d,product,1010,font(30),(75,88,98),760)


def _draw_person(d, cx, cy, scale, brand, pose="neutral"):
    """Reusable clean vector customer silhouette; deliberately not a mascot."""
    r = int(43 * scale)
    skin = (232, 184, 151, 255)
    d.ellipse((cx-r, cy-r*2, cx+r, cy), fill=skin)
    d.rounded_rectangle((cx-int(76*scale), cy, cx+int(76*scale), cy+int(210*scale)),
                        radius=int(35*scale), fill=(*brand, 255))
    if pose == "worried":
        d.arc((cx-r//2, cy-r, cx+r//2, cy-r//3), 195, 345, fill=(65,45,45,255), width=max(3,int(5*scale)))
        d.line((cx-int(25*scale),cy+int(50*scale),cx-int(5*scale),cy+int(65*scale)),fill=(255,255,255,220),width=max(3,int(7*scale)))
    elif pose == "happy":
        d.arc((cx-int(25*scale), cy-r, cx+int(25*scale), cy-r//3), 10, 170, fill=(90,45,40,255), width=max(3,int(5*scale)))
    d.line((cx-int(35*scale),cy+int(205*scale),cx-int(52*scale),cy+int(320*scale)),fill=(24,39,55,255),width=max(8,int(23*scale)))
    d.line((cx+int(35*scale),cy+int(205*scale),cx+int(52*scale),cy+int(320*scale)),fill=(24,39,55,255),width=max(8,int(23*scale)))


def _draw_business_object(d, kind, brand, scene_type):
    """Topic-aware hero illustrations built from clean shapes, not decorative pseudo-copy."""
    white=(248,250,252,255); ink=(24,39,56,255); gold=(245,190,92,255)
    # Large stage-specific focal point, with a different silhouette for each industry.
    if kind == "food":
        d.rounded_rectangle((245,820,835,1100),radius=55,fill=(245,247,241,255),outline=ink,width=12)
        d.ellipse((330,640,750,1010),fill=(255,255,255,255),outline=ink,width=12)
        d.ellipse((390,700,690,950),fill=(94,145,82,255))
        d.ellipse((470,745,610,885),fill=(211,91,67,255))
        for x,y in [(435,770),(635,820),(520,900)]:
            d.ellipse((x-25,y-25,x+25,y+25),fill=gold)
        d.line((760,650,880,1050),fill=(210,220,225,255),width=18)
    elif kind == "education":
        d.rounded_rectangle((250,610,830,1050),radius=30,fill=ink,outline=white,width=14)
        d.rounded_rectangle((285,645,795,1000),radius=18,fill=(105,185,194,255))
        d.polygon([(350,900),(450,780),(540,855),(680,700)],fill=(255,255,255,220))
        d.line((350,900,450,780,540,855,680,700),fill=gold,width=18)
        for x in (390,530,670):
            d.ellipse((x-18,920,x+18,956),fill=white)
        d.rounded_rectangle((470,1050,610,1120),radius=15,fill=(190,200,207,255))
    elif kind == "retail":
        d.rounded_rectangle((270,600,810,1110),radius=35,fill=(249,245,236,255),outline=ink,width=12)
        d.rectangle((270,700,810,820),fill=(*brand,255))
        for x,c in [(340,(226,105,95,255)),(500,(91,154,180,255)),(660,(220,174,88,255))]:
            d.rounded_rectangle((x,850,x+115,1030),radius=20,fill=c)
            d.arc((x+15,820,x+100,930),180,360,fill=ink,width=10)
        d.line((230,1115,850,1115),fill=ink,width=16)
    elif kind == "salon":
        d.rounded_rectangle((300,570,780,1130),radius=50,fill=(235,229,220,255),outline=ink,width=12)
        d.ellipse((410,650,670,910),fill=(232,184,151,255),outline=ink,width=10)
        d.pieslice((395,625,685,925),180,350,fill=(45,42,46,255))
        d.rounded_rectangle((390,900,690,1060),radius=45,fill=(*brand,255))
        d.line((710,700,850,560),fill=(210,220,225,255),width=22)
        d.ellipse((815,525,875,585),fill=gold)
    elif kind == "agriculture":
        d.rectangle((0,1000,W,1350),fill=(77,139,83,255))
        for x in range(120,1050,160):
            d.line((x,1200,x+35,780),fill=(61,111,65,255),width=18)
            d.ellipse((x-65,760,x+15,900),fill=(126,184,93,255))
            d.ellipse((x+10,850,x+95,990),fill=(145,197,105,255))
        d.ellipse((700,470,940,710),fill=gold)
        d.arc((80,820,520,1220),180,360,fill=(228,190,112,255),width=20)
    elif kind == "fitness":
        d.rounded_rectangle((260,650,820,1080),radius=45,fill=(29,43,59,255))
        d.line((340,850,740,850),fill=white,width=30)
        for x in (360,720):
            d.rounded_rectangle((x-45,740,x+45,960),radius=18,fill=(*brand,255))
        d.ellipse((420,560,660,800),outline=gold,width=22)
    elif kind == "technology":
        d.rounded_rectangle((230,620,850,1080),radius=38,fill=(24,37,55,255),outline=white,width=14)
        d.rounded_rectangle((270,660,810,1030),radius=20,fill=(100,174,190,255))
        d.line((330,940,450,830,550,890,720,740),fill=gold,width=20)
        d.ellipse((690,710,750,770),fill=white)
        d.rounded_rectangle((470,1080,610,1150),radius=14,fill=(190,201,208,255))
    else:
        d.rounded_rectangle((280,650,800,1100),radius=55,fill=white,outline=ink,width=12)
        d.ellipse((430,760,650,980),fill=(*brand,255))
        d.line((470,870,535,935,650,800),fill=white,width=24)


def scene_art(canvas, scene, index, brand, data):
    """Layered, topic-aware illustrated sets with distinct story compositions."""
    d = ImageDraw.Draw(canvas, "RGBA")
    typ = str(scene.get("type", "")).lower()
    prompt = str(scene.get("visual_prompt", "")).lower()
    project = data.get("project", {}) or {}
    industry = " ".join(str(project.get(k, "")) for k in ("business_type", "product_or_service", "business_name")).lower()
    words = industry + " " + prompt
    if any(k in words for k in ("restaurant", "food", "cafe", "coffee", "bakery", "hotel", "tiffin", "meal")): kind = "food"
    elif any(k in words for k in ("school", "course", "learn", "student", "training", "education", "tuition", "skill")): kind = "education"
    elif any(k in words for k in ("shop", "store", "retail", "product", "fashion", "clothing", "market", "ecommerce", "e-commerce")): kind = "retail"
    elif any(k in words for k in ("salon", "beauty", "hair", "spa", "makeup")): kind = "salon"
    elif any(k in words for k in ("farm", "agri", "crop", "farmer", "organic", "dairy")): kind = "agriculture"
    elif any(k in words for k in ("gym", "fitness", "yoga", "workout", "health club")): kind = "fitness"
    elif any(k in words for k in ("software", "app", "tech", "digital", "website", "ai", "computer")): kind = "technology"
    else: kind = "service"

    # Environment layers: distant silhouettes, mid-ground set pieces and a foreground floor.
    # This creates readable depth before the hero illustration is drawn.
    d.ellipse((90, 470, 990, 1380), fill=(255, 255, 255, 17))
    d.ellipse((180, 590, 900, 1270), outline=(255, 255, 255, 35), width=5)
    d.rectangle((0, 1190, W, 1420), fill=(4, 13, 27, 65))
    d.line((0, 1190, W, 1190), fill=(*brand, 115), width=5)
    for x in (70, 1010):
        d.ellipse((x-90, 360, x+90, 540), fill=(*brand, 30))
    # Context props make the business category legible at a glance.
    if kind == "food":
        rounded(d, (670, 720, 1010, 1100), 36, (247, 225, 192, 235), outline=(255,255,255,180), width=6)
        rounded(d, (715, 780, 965, 1015), 24, (118, 69, 48, 255))
        d.ellipse((745, 800, 935, 990), fill=(242, 198, 111, 255))
        d.ellipse((785, 830, 895, 940), fill=(95, 142, 83, 255))
        d.line((840, 820, 870, 910), fill=(255,255,255,190), width=8)
        d.rectangle((640, 1100, 1040, 1140), fill=(226, 179, 116, 255))
    elif kind == "education":
        rounded(d, (650, 560, 1015, 1060), 28, (26, 49, 68, 240), outline=(255,255,255,170), width=6)
        rounded(d, (690, 600, 975, 880), 12, (65, 111, 119, 255))
        d.line((725, 690, 920, 690), fill=(250,250,245,220), width=10)
        d.line((725, 750, 880, 750), fill=(250,250,245,190), width=8)
        d.line((725, 810, 900, 810), fill=(250,250,245,190), width=8)
        for j in range(3):
            rounded(d, (700+j*92, 930, 775+j*92, 1035), 10, (214, 164+j*12, 91, 255))
    elif kind == "retail":
        rounded(d, (660, 520, 1030, 1110), 28, (246, 248, 250, 235), outline=(255,255,255,180), width=6)
        for yy in (700, 890, 1070):
            d.rectangle((690, yy, 1000, yy+15), fill=(107, 79, 61, 255))
        for xx, cc in ((715,(225,112,112,255)),(805,(103,157,188,255)),(895,(224,183,102,255))):
            rounded(d,(xx,610,xx+62,690),14,cc)
            rounded(d,(xx,800,xx+62,875),14,cc)
            rounded(d,(xx,970,xx+62,1050),14,cc)
    elif kind == "technology":
        rounded(d, (650, 550, 1020, 1080), 32, (14, 28, 45, 245), outline=(255,255,255,175), width=6)
        rounded(d, (685, 590, 985, 1000), 16, (40, 82, 105, 255))
        for j, h in enumerate((120, 205, 270, 185)):
            rounded(d, (715+j*62, 940-h, 750+j*62, 940), 8, (*brand, 255))
        d.line((710, 780, 790, 710, 860, 750, 950, 650), fill=(255,211,115,255), width=10)
    elif kind == "agriculture":
        for x, h in ((690,230),(800,320),(910,250)):
            d.line((x, 1150, x-35, 1150-h), fill=(93,173,111,255), width=14)
            d.ellipse((x-75, 830-h//3, x-5, 930-h//3), fill=(117,190,104,220))
            d.ellipse((x+5, 900-h//2, x+80, 1000-h//2), fill=(141,201,113,220))
    elif kind == "fitness":
        rounded(d, (700, 620, 1000, 1040), 34, (25, 43, 61, 225), outline=(255,255,255,170), width=6)
        d.line((750, 770, 950, 770), fill=(222,230,235,255), width=22)
        for x in (745, 945):
            rounded(d,(x-24,690,x+24,850),12,(224,164,89,255))
        d.ellipse((810, 860, 900, 950), outline=(255,211,115,255), width=16)
    else:
        rounded(d, (700, 630, 1010, 1050), 30, (242,247,250,225), outline=(255,255,255,170), width=6)
        d.line((745, 760, 950, 760), fill=(*brand,255), width=12)
        d.line((745, 820, 910, 820), fill=(110,130,145,220), width=9)
        d.line((745, 880, 930, 880), fill=(110,130,145,180), width=9)

    # Distinct story beat: show a need, then a response, then a positive outcome.
    if typ == "hook":
        _draw_person(d, 300, 760, 1.02, brand, "worried")
        _draw_business_object(d, kind, brand, typ)
        rounded(d, (660, 440, 980, 590), 30, (255,255,255,245), outline=(*brand,255), width=5)
        d.ellipse((690, 485, 745, 540), fill=(225,93,80,255))
        d.line((718, 495, 718, 523), fill="white", width=8)
        d.ellipse((713, 530, 723, 540), fill="white")
    elif typ == "problem":
        _draw_person(d, 270, 760, 1.0, brand, "worried")
        _draw_business_object(d, kind, brand, typ)
        for x,y in ((760,430),(900,560),(730,700)):
            d.ellipse((x-34,y-34,x+34,y+34), fill=(238,112,99,235))
            d.line((x-13,y-13,x+13,y+13), fill="white", width=8)
            d.line((x+13,y-13,x-13,y+13), fill="white", width=8)
    elif typ == "solution":
        _draw_business_object(d, kind, brand, typ)
        _draw_person(d, 300, 760, 0.92, brand, "happy")
        d.ellipse((770, 440, 950, 620), fill=(*brand,230))
        d.line((815, 530, 860, 575, 915, 490), fill="white", width=18)
    elif typ == "benefit":
        _draw_business_object(d, kind, brand, typ)
        _draw_person(d, 300, 760, 0.92, brand, "happy")
        d.ellipse((770, 420, 1000, 650), fill=(250,204,110,245))
        d.line((825, 535, 875, 585, 960, 475), fill=(40,92,68,255), width=24)
        for x,h in ((650,140),(760,230),(870,330)):
            rounded(d,(x,1190-h,x+72,1190),18,(*brand,220))
    else:
        business_name = str(project.get("business_name") or "Your Business").strip()
        product = str(project.get("product_or_service") or "").strip()
        for r in (390,300,210):
            d.ellipse((540-r, 800-r, 540+r, 800+r), outline=(*brand,130), width=12)
        rounded(d,(220,520,860,1190),54,(255,255,255,248),outline=(*brand,255),width=8)
        d.ellipse((415,610,665,860),fill=(*brand,255))
        centered(d,_business_monogram(business_name),685,font(105),"white",210)
        centered(d,business_name,925,font(48),(35,65,85,255),560)
        if product:
            centered(d,product,1025,font(27),(75,88,98,255),540)

def _photo_query(data, scene):
    project = data.get("project", {}) or {}
    industry = str(project.get("business_type") or project.get("product_or_service") or "small business").lower()
    typ = str(scene.get("type", "business")).lower()
    if any(k in industry for k in ("cafe", "coffee", "restaurant", "food", "bakery")):
        terms = {"hook":"cafe", "problem":"coffee shop customer", "solution":"coffee", "benefit":"coffee cup", "cta":"cafe interior"}
    elif any(k in industry for k in ("fashion", "clothing", "retail", "shop", "store")):
        terms = {"hook":"clothing store", "problem":"shopping customer", "solution":"clothing shop", "benefit":"fashion retail", "cta":"boutique storefront"}
    elif any(k in industry for k in ("salon", "beauty", "hair")):
        terms = {"hook":"hair salon", "problem":"hairdresser customer", "solution":"beauty salon", "benefit":"hair styling", "cta":"salon interior"}
    elif any(k in industry for k in ("school", "education", "training", "course")):
        terms = {"hook":"classroom students", "problem":"student studying", "solution":"teacher classroom", "benefit":"students learning", "cta":"modern classroom"}
    elif any(k in industry for k in ("farm", "agri", "crop", "dairy")):
        terms = {"hook":"farmer field", "problem":"agriculture farming", "solution":"crop farming", "benefit":"harvest agriculture", "cta":"green farm"}
    else:
        terms = {"hook":"small business owner", "problem":"customer service", "solution":"professional service", "benefit":"happy customer", "cta":"business storefront"}
    return terms.get(typ, "small business")


def _download_commons_photo(query, cache_dir, scene_type):
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / (hashlib.sha256((query + scene_type).encode()).hexdigest()[:18] + '.jpg')
    if target.exists() and target.stat().st_size > 12000: return target
    params = {'action':'query','format':'json','generator':'search','gsrsearch': query,'gsrnamespace':'6','gsrlimit':'8','prop':'imageinfo','iiprop':'url|size|mime','iiurlwidth':'1400'}
    url = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(params)
    try:
        req = urllib.request.Request(url, headers={'User-Agent':'ManaSkillTeluguReelRenderer/3.21'})
        with urllib.request.urlopen(req, timeout=7) as response: payload = json.loads(response.read(1500000).decode('utf-8'))
        pages = list((payload.get('query', {}).get('pages') or {}).values())
        if not pages:
            print('PHOTO_ASSET_NO_RESULTS scene=' + scene_type + ' query=' + query[:120], flush=True)
            return None
        pages.sort(key=lambda p: (p.get('imageinfo',[{}])[0].get('width',0) < 900, -p.get('imageinfo',[{}])[0].get('width',0)))
        for page in pages:
            info = (page.get('imageinfo') or [{}])[0]
            image_url = info.get('thumburl') or info.get('url')
            if not image_url or not info.get('mime','').startswith('image/'): continue
            req = urllib.request.Request(image_url, headers={'User-Agent':'ManaSkillTeluguReelRenderer/3.21'})
            with urllib.request.urlopen(req, timeout=10) as response: raw = response.read(8000001)
            if len(raw) > 8000000: continue
            temp = target.with_suffix('.download'); temp.write_bytes(raw)
            try:
                with Image.open(temp) as im: im.convert('RGB').save(target, 'JPEG', quality=91, optimize=True)
                temp.unlink(missing_ok=True)
                if target.stat().st_size > 12000:
                    print('PHOTO_ASSET_OK scene=' + scene_type + ' file=' + page.get('title',''), flush=True); return target
            except Exception: temp.unlink(missing_ok=True)
    except Exception as exc: print('PHOTO_ASSET_FALLBACK scene=' + scene_type + ' reason=' + str(exc)[:180], flush=True)
    return None

def _photo_canvas(data, scene, path, fallback):
    photo = _download_commons_photo(_photo_query(data, scene), path.parent / 'photo_assets', str(scene.get('type','scene')))
    if not photo: return fallback
    try:
        with Image.open(photo) as source:
            source = source.convert('RGB'); sw, sh = source.size
            scale = max(1120 / sw, 1980 / sh)
            source = source.resize((int(sw*scale), int(sh*scale)), Image.Resampling.LANCZOS)
            left=max(0,(source.width-1120)//2); top=max(0,(source.height-1980)//2)
            source=source.crop((left,top,left+1120,top+1980)).convert('RGBA')
        source=Image.alpha_composite(source, Image.new('RGBA',source.size,(5,13,25,48)))
        overlay=Image.new('RGBA',source.size,(0,0,0,0)); od=ImageDraw.Draw(overlay)
        for y in range(1980):
            alpha=int(18+165*max(0,(y-850)/1130)**1.25)
            od.line((0,y,1120,y),fill=(3,10,20,alpha))
        return Image.alpha_composite(source,overlay).resize((W,H),Image.Resampling.LANCZOS)
    except Exception as exc: print('PHOTO_COMPOSE_FALLBACK ' + str(exc)[:160],flush=True); return fallback

def draw_scene(data, scene, index, total, path):
    """Premium, mascot-free scene layout with one clear message hierarchy."""
    brand = rgb(data.get("branding", {}).get("brand_color", "#2878A8"))
    typ = str(scene.get("type", "general")).lower()
    palettes = {
        "hook": ((9, 24, 48), (28, 83, 119)),
        "problem": ((39, 31, 55), (103, 58, 76)),
        "solution": ((10, 59, 72), (36, 124, 132)),
        "benefit": ((22, 65, 53), (84, 139, 94)),
        "cta": ((12, 39, 72), (42, 105, 148)),
    }
    fallback = gradient(*palettes.get(typ, ((22, 39, 59), (65, 101, 125))))
    canvas = _photo_canvas(data, scene, path, fallback)
    d = ImageDraw.Draw(canvas, "RGBA")
    d.rectangle((0, 0, W, 16), fill=(*brand, 255))

    # Header and progress marker.
    rounded(d, (48, 42, 1032, 132), 26, (5, 15, 29, 205))
    business = roman_only(data.get("project", {}).get("business_name", "Mana Skill"))[:32]
    d.text((82, 65), business, font=font(36), fill="white")
    rounded(d, (850, 65, 998, 111), 16, (*brand, 255))
    d.text((871, 72), f"{index+1:02d} / {total:02d}", font=font(23), fill="white")

    board = scene.get("board", {}) or {}
    headline = roman_only(board.get("headline") or scene.get("purpose") or "")
    # One headline panel; no competing right-column stack.
    rounded(d, (64, 190, 1016, 445), 34, (5, 17, 31, 222), outline=(*brand, 230), width=3)
    lines = wrap(d, headline, font(52), 850, 3) if headline else []
    yy = 242 if len(lines) == 1 else 215
    for line in lines:
        b = d.textbbox((0, 0), line, font=font(52))
        d.text(((W-(b[2]-b[0]))//2, yy), line, font=font(52), fill="white")
        yy += 66

    # Compact supporting points in one aligned row, maximum two.
    elements = []
    for item in (board.get("elements", []) or [])[:2]:
        label = roman_only(item.get("text", "") if isinstance(item, dict) else item)
        if label:
            elements.append(label)
    if elements:
        card_y = 1290
        card_w = 440 if len(elements) == 2 else 900
        gap = 24
        total_w = len(elements) * card_w + (len(elements)-1) * gap
        x0 = (W-total_w)//2
        for n, label in enumerate(elements):
            x = x0 + n*(card_w+gap)
            rounded(d, (x, card_y, x+card_w, card_y+112), 24, (247, 250, 252, 245))
            d.ellipse((x+22, card_y+39, x+54, card_y+71), fill=(*brand, 255))
            lines = wrap(d, label, font(25), card_w-100, 2)
            ty = card_y + (22 if len(lines)>1 else 40)
            for line in lines:
                d.text((x+76, ty), line, font=font(25), fill=(24, 42, 57, 255))
                ty += 34

    # Subtitle band appears once, with generous safe margins.
    # Prefer native Telugu captions when supplied; keep Roman Telugu as a safe fallback.
    subtitle_native = str(scene.get("subtitle_native_te") or "").strip()
    if any(0x0C00 <= ord(ch) <= 0x0C7F for ch in subtitle_native):
        subtitle = subtitle_native
        caption_font = subtitle_font(43)
        caption_draw = centered_preserve_script
    else:
        subtitle = roman_only(scene.get("subtitle_te") or scene.get("dialogue_te") or "")
        caption_font = font(40)
        caption_draw = centered
    rounded(d, (64, 1460, 1016, 1665), 30, (4, 14, 26, 232))
    caption_draw(d, subtitle, 1560, caption_font, "white", 850)

    # Exactly one CTA, only on the final scene.
    if typ == "cta":
        cta = roman_only(data.get("branding", {}).get("cta", "Ippude modalu pettandi"))
        rounded(d, (160, 1730, 920, 1855), 32, (*brand, 255))
        centered(d, cta, 1770, font(36), rgb(data.get("branding", {}).get("text_color", "#FFFFFF"), (255,255,255)), 690)
    canvas.convert("RGB").save(path, quality=95)


def camera_filter(scene, frames):
    """Cinematic 2.5D camera pass with animated push/pull, lateral drift,
    depth cues, restrained light sweeps and crisp output.

    This deliberately avoids zoompan and expensive full-frame 3D transforms:
    the source artwork is overscanned, then a frame-evaluated crop simulates
    a moving camera while keeping the 1080x1920 encode bounded.
    """
    duration = max(1.0, frames / FPS)
    camera = str(scene.get("camera", "slow_push_in")).lower()
    scene_type = str(scene.get("type", "general")).lower()
    if camera in ("pull_back", "slow_pull_out", "dolly_out"):
        zoom = "1.125-0.045*n/(30*%.3f)" % duration
    elif camera in ("drift_left", "pan_left"):
        zoom = "1.095+0.018*n/(30*%.3f)" % duration
    elif camera in ("drift_right", "pan_right"):
        zoom = "1.095+0.018*n/(30*%.3f)" % duration
    else:
        zoom = "1.085+0.045*n/(30*%.3f)" % duration

    scale = (
        "scale=w='trunc(iw*(%s)/2)*2':h='trunc(ih*(%s)/2)*2':eval=frame:flags=bilinear"
        % (zoom, zoom)
    )
    if camera in ("drift_left", "pan_left"):
        x_expr = "(iw-ow)*(0.58-0.16*n/(30*%.3f))" % duration
    elif camera in ("drift_right", "pan_right"):
        x_expr = "(iw-ow)*(0.26+0.16*n/(30*%.3f))" % duration
    else:
        x_expr = "(iw-ow)*(0.50+0.10*sin(n/(30*%.3f)*0.55))" % duration
    y_expr = "(ih-oh)*(0.50+0.07*sin(n/(30*%.3f)*0.42))" % duration

    # Floating dust/glint layers provide depth without noisy decorative clutter.
    overlays = (
        "drawbox=x='mod(t*115+130,1180)-40':y='430+26*sin(t*1.3)':w=5:h=5:color=0xD8F2FF@0.62:t=fill,"
        "drawbox=x='mod(t*78+760,1180)-40':y='1050+32*cos(t*1.1)':w=4:h=4:color=0xFFFFFF@0.48:t=fill,"
        "drawbox=x='mod(t*48+420,1180)-40':y='760+22*sin(t*0.8)':w=3:h=3:color=0xFFD58A@0.42:t=fill,"
    )
    if scene_type == "hook":
        overlays += "drawbox=x='mod(t*260,1500)-180':y=300:w=3:h=1320:color=0xFFFFFF@0.10:t=fill,"
    elif scene_type == "solution":
        overlays += "drawbox=x='mod(t*190+300,1500)-180':y=260:w=4:h=1380:color=0x9EF3E5@0.12:t=fill,"
    elif scene_type == "cta":
        overlays += "drawbox=x='mod(t*150+180,1500)-180':y=250:w=3:h=1400:color=0xFFE3A0@0.16:t=fill,"

    return (
        f"{scale},crop={W}:{H}:x='{x_expr}':y='{y_expr}',"
        f"fps={FPS},eq=contrast=1.07:saturation=1.16:brightness=0.006,vignette=PI/5,"
        "unsharp=5:5:0.35:5:5:0.0,"
        f"{overlays}format=yuv420p"
    )

def call(cmd, timeout=60):
    print("FFMPEG_START " + " ".join(str(x) for x in cmd[-8:]), flush=True)
    try:
        p = subprocess.run(
            cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as exc:
        print(f"FFMPEG_TIMEOUT after={timeout}s", flush=True)
        raise RuntimeError(f"FFmpeg encode exceeded {timeout} seconds and was stopped.") from exc
    if p.returncode:
        raise RuntimeError(f"FFmpeg exited with code {p.returncode}: " + (p.stderr or p.stdout or "FFmpeg failed")[-3500:])
    print("FFMPEG_DONE " + str(cmd[-1]), flush=True)

def join_with_transitions(clips, durations, output, warnings, scenes=None):
    """Join scenes pairwise to cap peak memory during 1080x1920 xfade.

    The previous implementation decoded every scene at once in one large
    filter graph. Pairwise compositing keeps at most two 1080x1920 inputs open,
    standardizes audio before concatenation, and preserves narration order.
    """
    if not clips:
        raise ValueError("No scene clips were provided for concatenation.")
    if len(clips) == 1:
        call(["ffmpeg", "-y", "-i", str(clips[0]), "-c", "copy",
              "-movflags", "+faststart", str(output)])
        return

    transition_names = {
        "quick_illustrated_reveal": "wipeleft",
        "soft_wipe": "smoothleft",
        "illustrated_pop": "circleopen",
        "match_cut": "dissolve",
        "clean_end_card": "fade",
        "fade": "fade",
        "wipeleft": "wipeleft",
        "smoothleft": "smoothleft",
        "dissolve": "dissolve",
    }
    transition_seconds = max(0.25, min(0.55, float(os.getenv("TRANSITION_SECONDS", "0.42"))))
    current = clips[0]
    elapsed = float(durations[0])

    for i in range(1, len(clips)):
        scene = (scenes or [])[i - 1] if scenes and i - 1 < len(scenes) else {}
        requested = str(scene.get("transition", "fade")).lower()
        transition = transition_names.get(requested, "fade")
        offset = max(0.05, elapsed - transition_seconds)
        next_output = output if i == len(clips) - 1 else clips[0].parent / f"transition_{i}.mp4"

        graph = [
            f"[0:v]settb=AVTB,setpts=PTS-STARTPTS,fps={FPS},format=yuv420p[v0]",
            f"[1:v]settb=AVTB,setpts=PTS-STARTPTS,fps={FPS},format=yuv420p[v1]",
            f"[v0][v1]xfade=transition={transition}:duration={transition_seconds:.3f}:offset={offset:.3f}[vx]",
            "[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a0]",
            "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a1]",
            "[a0][a1]concat=n=2:v=0:a=1[aout]",
            f"[vx]tpad=stop_mode=clone:stop_duration={transition_seconds:.3f}[vfinal]",
        ]
        cmd = [
            "ffmpeg", "-y", "-filter_complex_threads", "1", "-threads", "1",
            "-i", str(current), "-i", str(clips[i]),
            "-filter_complex", ";".join(graph),
            "-map", "[vfinal]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
            "-threads", "1", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", str(next_output),
        ]
        print(f"TRANSITION_PAIR_START pair={i}/{len(clips)-1} type={transition}", flush=True)
        call(cmd, timeout=300)
        current = next_output
        elapsed += float(durations[i])

    if current != output:
        current.replace(output)


def _probe_audio_seconds(path: Path) -> float:
    """Return decoded speech duration so narration is not cut off."""
    probe = shutil.which("ffprobe")
    if not probe or not path.exists():
        return 0.0
    result = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, timeout=30
    )
    try:
        return max(0.0, float(result.stdout.strip()))
    except (TypeError, ValueError):
        return 0.0



def _save_neural_voice(text: str, path: Path, scene_type: str):
    """Generate the required Telugu neural voice, retrying transient WebSocket failures."""
    rates = {"hook": "+0%", "problem": "-5%", "solution": "-3%", "benefit": "-2%", "cta": "-3%"}
    command = [
        sys.executable, "-m", "edge_tts",
        "--voice", TTS_VOICE,
        "--text", text,
        "--write-media", str(path),
        f"--rate={rates.get(scene_type, '+0%')}",
        "--pitch", "+0Hz",
        "--volume", "+0%",
    ]
    print(f"NEURAL_TTS_START voice={TTS_VOICE} scene={scene_type}", flush=True)
    last_error = "edge-tts did not complete"
    # Edge TTS uses a remote WebSocket. Temporary disconnects are common enough
    # that one failure must not discard the entire multi-scene render.
    for attempt in range(1, 5):
        path.unlink(missing_ok=True)
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=60, check=False
            )
            if result.returncode == 0 and path.exists() and path.stat().st_size > 1000:
                print(
                    f"NEURAL_TTS_OK scene={scene_type} attempt={attempt} bytes={path.stat().st_size}",
                    flush=True,
                )
                return
            last_error = (result.stderr or result.stdout or "edge-tts returned no usable audio")[-900:]
        except subprocess.TimeoutExpired as exc:
            last_error = f"edge-tts timed out after 60 seconds: {str(exc)[:300]}"
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {str(exc)[:500]}"
        path.unlink(missing_ok=True)
        print(
            f"NEURAL_TTS_RETRY scene={scene_type} attempt={attempt}/4 error={last_error[-350:]}",
            flush=True,
        )
        if attempt < 4:
            import time
            time.sleep(1.5 * (2 ** (attempt - 1)))
    raise RuntimeError(f"Telugu neural TTS failed after 4 attempts: {last_error[-700:]}")


def _generate_voice(scene: dict[str, Any], mp3: Path) -> tuple[bool, str | None]:
    native_text = str(scene.get("dialogue_voice_te") or "").strip()
    if native_text and any(0x0C00 <= ord(ch) <= 0x0C7F for ch in native_text):
        _save_neural_voice(native_text, mp3, str(scene.get("type", "general")).lower())
        return True, None
    raise RuntimeError("Native Telugu narration text is missing; refusing to substitute non-neural speech.")


def render(data, work, output):
    scenes = data.get("scenes", [])
    if not 3 <= len(scenes) <= 10:
        raise ValueError("Provide 3 to 10 storyboard scenes.")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is missing.")
    clips, durations, warnings = [], [], []
    for i, scene in enumerate(scenes):
        duration = max(2, min(15, float(scene.get("duration_seconds", 9))))
        png = work / f"scene_{i}.png"
        mp3 = work / f"scene_{i}.mp3"
        mp4 = work / f"scene_{i}.mp4"
        draw_scene(data, scene, i, len(scenes), png)
        voice = False
        try:
            voice, voice_note = _generate_voice(scene, mp3)
            if voice_note:
                warnings.append(f"Scene {i+1}: {voice_note}")
            if voice:
                speech_seconds = _probe_audio_seconds(mp3)
                required_seconds = speech_seconds + 0.85
                # Never silently trim a long Telugu sentence to fit a scene.
                if required_seconds > 15.0:
                    raise RuntimeError(
                        f"Telugu narration is too long for the 15-second scene limit "
                        f"({speech_seconds:.2f}s speech). Shorten the spoken line or "
                        f"split it across scenes; audio will not be cut."
                    )
                duration = max(duration, required_seconds)
        except Exception as exc:
            raise RuntimeError(f"Scene {i+1}: required male Telugu neural voice failed ({type(exc).__name__}): {str(exc)[:300]}") from exc
        frames = max(1, int(duration * FPS))
        vf = camera_filter(scene, frames)
        fade_out = max(0.0, duration - 0.18)
        visual_fade = "format=yuv420p"
        audio_fade = (
            "highpass=f=85,lowpass=f=11500,"
            "equalizer=f=220:t=q:w=1.0:g=-1.5,"
            "equalizer=f=3200:t=q:w=1.0:g=1.2,"
            "acompressor=threshold=-18dB:ratio=2.0:attack=18:release=140:makeup=1.4,"
            "loudnorm=I=-16:TP=-1.5:LRA=11,"
            f"afade=t=in:st=0:d=0.12,afade=t=out:st={fade_out:.3f}:d=0.22"
        )
        if voice:
            cmd = [
                "ffmpeg", "-y", "-threads", "2", "-framerate", str(FPS), "-loop", "1", "-i", str(png), "-i", str(mp3),
                "-vf", f"{vf},{visual_fade}", "-map", "0:v", "-map", "1:a",
                "-af", f"{audio_fade},apad,atrim=0:{duration}", "-t", str(duration),
                "-r", str(FPS), "-frames:v", str(frames), "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                "-shortest", str(mp4)
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-threads", "2", "-framerate", str(FPS), "-loop", "1", "-i", str(png),
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", f"{vf},{visual_fade}", "-map", "0:v", "-map", "1:a",
                "-af", audio_fade, "-t", str(duration), "-r", str(FPS),
                "-frames:v", str(frames), "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", str(mp4)
            ]
        call(cmd)
        clips.append(mp4)
        durations.append(duration)
    join_with_transitions(clips, durations, output, warnings, scenes)
    return warnings


@app.get("/")
def home():
    return {"service":"Telugu Business Storyboard Renderer","version":VERSION,"docs":"/docs"}


@app.get("/health")
def health():
    return {
        "ok":True,
        "service":"telugu-business-storyboard-renderer",
        "version":VERSION,
        "ffmpeg":bool(shutil.which("ffmpeg")),
        "telugu_font":bool(TELUGU_FONT_PATH),
        "roman_font":bool(FONT_PATH),
        "presenter_asset":PRESENTER_PATH.exists(),
        "procedural_presenter":False,
        "mascot_free_visuals":True,
        "cinematic_transitions":True,
        "voice_processing":True,
        "camera_motion":True,
        "storyboard_endpoint":True
    }


# In-process background queue: return the job ID immediately so the
# Railway HTTP proxy does not have to wait for the full FFmpeg render.
# Keep this service to one replica; job state is held in memory.
JOB_POOL = ThreadPoolExecutor(max_workers=max(1, min(2, int(os.getenv("JOB_WORKERS", "1")))))
JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = Lock()


def save_job(job: str, state: dict[str, Any]):
    target = JOBS_DIR / f"{job}.json"
    temp = JOBS_DIR / f"{job}.json.tmp"
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    temp.replace(target)


def validate_mp4(path: Path, expected_seconds: float | None = None):
    if not path.exists() or path.stat().st_size < 20000:
        raise RuntimeError("FFmpeg output is missing or too small.")
    probe = shutil.which("ffprobe")
    if not probe:
        raise RuntimeError("ffprobe is missing; cannot verify generated MP4.")
    result = subprocess.run(
        [probe, "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,codec_name,width,height",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30
    )
    if result.returncode:
        raise RuntimeError("Generated MP4 failed ffprobe validation: " + (result.stderr or "")[-800:])
    meta = json.loads(result.stdout or "{}")
    streams = meta.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(meta.get("format", {}).get("duration") or 0)
    if not video or not audio or duration < 2:
        raise RuntimeError("Generated MP4 is incomplete: video/audio stream or duration is missing.")
    if expected_seconds and duration < expected_seconds * 0.65:
        raise RuntimeError(f"Generated MP4 is too short ({duration:.1f}s; expected about {expected_seconds:.1f}s).")
    return {"duration_seconds": round(duration, 2), "bytes": path.stat().st_size,
            "video_codec": video.get("codec_name"), "width": video.get("width"),
            "height": video.get("height"), "audio_codec": audio.get("codec_name")}


def run_render_job(job: str, data: dict[str, Any], work: Path, output: Path):
    state = {"job_id": job, "status": "processing", "video_url": None, "warnings": []}
    try:
        with JOBS_LOCK:
            JOBS[job] = dict(state)
        save_job(job, state)
        expected = sum(max(2, min(15, float(s.get("duration_seconds", 5)))) for s in data.get("scenes", []))
        temp_output = output.with_name(output.stem + ".rendering.mp4")
        warnings = render(data, work, temp_output)
        media = validate_mp4(temp_output, expected)
        publishability = audit_publishability(temp_output, data)
        temp_output.replace(output)
        state.update({"status": "completed", "video_url": f"/videos/{job}.mp4",
                      "warnings": warnings, "media": media, "publishability": publishability,
                      "message": ("Render complete; automated publishability checks passed. Human approval is still required."
                                  if publishability.get("ready") else
                                  "Render complete; quality checks require human review before publishing.")})
        save_job(job, state)
        with JOBS_LOCK:
            JOBS[job] = dict(state)
    except Exception as exc:
        print(f"RENDER_JOB_FAILED {job}: {type(exc).__name__}: {str(exc)[-4000:]}", flush=True)
        state.update({"status": "failed", "error": f"{type(exc).__name__}: {str(exc)[-4000:]}"})
        save_job(job, state)
        with JOBS_LOCK:
            JOBS[job] = dict(state)
    finally:
        shutil.rmtree(work, ignore_errors=True)


@app.post("/render", status_code=202)
def create(body:Body,x_renderer_key:str|None=Header(default=None)):
    if KEY and x_renderer_key!=KEY:
        raise HTTPException(401,"Invalid renderer key")
    data=body.storyboard
    if not data.get("project",{}).get("business_name"):
        raise HTTPException(422,"project.business_name is required")
    scenes=data.get("scenes",[])
    if not isinstance(scenes,list) or not 3<=len(scenes)<=10:
        raise HTTPException(422,"Provide 3 to 10 storyboard scenes.")
    job=uuid.uuid4().hex
    work=Path("/tmp")/job
    work.mkdir(parents=True,exist_ok=True)
    output=VIDEOS/f"{job}.mp4"
    with JOBS_LOCK:
        JOBS[job] = {
            "job_id": job,
            "status": "queued",
            "video_url": None,
            "warnings": []
        }
        save_job(job, dict(JOBS[job]))
    try:
        JOB_POOL.submit(run_render_job,job,data,work,output)
    except Exception as exc:
        with JOBS_LOCK:
            JOBS[job].update({
                "status": "failed",
                "error": f"Could not queue render: {type(exc).__name__}: {str(exc)}"
            })
        raise HTTPException(503,"Render queue is unavailable.")
    return {
        "ok":True,
        "job_id":job,
        "status":"queued",
        "status_url":f"/status/{job}",
        "message":"Render queued. Check the status endpoint for completion."
    }


@app.get("/status/{job_id}")
def render_status(job_id: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if job is None:
        record = JOBS_DIR / f"{job_id}.json"
        if record.exists():
            try:
                job = json.loads(record.read_text(encoding="utf-8"))
            except Exception:
                raise HTTPException(500, "Saved render status is unreadable.")
        else:
            video = VIDEOS / f"{job_id}.mp4"
            if video.exists():
                try:
                    media = validate_mp4(video)
                    job = {"job_id": job_id, "status": "completed",
                           "video_url": f"/videos/{job_id}.mp4", "media": media,
                           "warnings": [], "message": "Recovered completed MP4 after restart."}
                except Exception as exc:
                    job = {"job_id": job_id, "status": "failed", "error": str(exc)}
            else:
                raise HTTPException(404, "Render job not found.")
        if job.get("status") in ("queued", "processing"):
            video = VIDEOS / f"{job_id}.mp4"
            if video.exists():
                try:
                    media = validate_mp4(video)
                    job.update({"status": "completed", "video_url": f"/videos/{job_id}.mp4",
                                "media": media, "message": "Recovered completed MP4 after restart."})
                except Exception:
                    job.update({"status": "failed", "error": "Render was interrupted by a service restart."})
            else:
                job.update({"status": "failed", "error": "Render was interrupted by a service restart; no valid MP4 was found."})
            save_job(job_id, job)
        with JOBS_LOCK:
            JOBS[job_id] = dict(job)
    return dict(job)


# One-time authenticated batch trigger for rendering sample business reels.
def _batch_scene(kind, duration, purpose, visual, roman, telugu, headline, items):
    return {
        "type": kind, "duration_seconds": duration, "purpose": purpose,
        "visual_prompt": visual, "presenter_action": "presenter_explains_with_open_hand",
        "camera": "slow_push_in" if kind in ("hook", "cta") else "gentle_push_in",
        "transition": {"hook":"quick_illustrated_reveal","problem":"soft_wipe","solution":"illustrated_pop","benefit":"match_cut","cta":"clean_end_card"}[kind],
        "dialogue_te": roman, "dialogue_voice_te": telugu, "subtitle_te": roman,
        "board": {"headline": headline, "elements": [{"text": x} for x in items]},
    }


def _batch_storyboard(name, business_type, product, customer, color, scenes):
    return {
        "version": VERSION, "style": "illustrated_storytelling", "format": "1080x1920", "fps": 30,
        "project": {"business_name": name, "business_type": business_type,
                    "product_or_service": product, "target_customer": customer},
        "branding": {"brand_color": color, "cta": "Ippude sampradinchandi", "text_color": "#FFFFFF"},
        "presenter": {"id": "main_presenter", "consistent": True},
        "scenes": scenes,
    }


BATCH_JOBS = {
    "cafe": {
        "id": "v3161-topic-batch-cafe-20261217",
        "data": _batch_storyboard("Mana Cafe", "restaurant", "Fresh coffee, tea and snacks",
            "College students and local families", "#A65B35", [
            _batch_scene("hook",9,"Invite nearby customers into a welcoming cafe","Warm Indian cafe, barista preparing steaming filter coffee, inviting counter and customers entering","Coffee break kosam manchi place kosam chustunnara? Mana Cafe ki randi!","కాఫీ తాగడానికి మంచి ప్రదేశం కోసం చూస్తున్నారా? మన కేఫ్‌కు రండి!","Mee coffee break ki perfect place",["Fresh coffee","Cozy cafe"]),
            _batch_scene("problem",11,"Show the need for a comfortable break","Tired student and office worker on a crowded street noticing a calm cafe","Busy day madhyalo konchem relax avvali anipistunda? Bayata rush nundi break teesukondi.","బిజీ రోజులో కాస్త విశ్రాంతి కావాలనిపిస్తోందా? బయట రద్దీ నుంచి చిన్న విరామం తీసుకోండి.","A small break matters",["Relax","Refresh"]),
            _batch_scene("solution",11,"Show coffee and snacks prepared fresh","Barista pouring hot filter coffee and serving fresh snacks on a clean table, detailed cafe interior","Mana Cafe lo coffee, tea mariyu tasty snacks tho mee break ni enjoy cheyyandi.","మన కేఫ్‌లో కాఫీ, టీ మరియు రుచికరమైన స్నాక్స్‌తో మీ విరామాన్ని ఆస్వాదించండి.","Coffee and snacks",["Coffee","Tea","Snacks"]),
            _batch_scene("benefit",12,"Show a friendly place to meet and recharge","Two college friends chatting over coffee at a bright table, relaxed expressions, welcoming cafe","Friends tho kalavadaniki, konchem work cheyadaniki, leda peaceful ga time spend cheyadaniki idi manchi place.","స్నేహితులతో కలవడానికి, కొంచెం పని చేసుకోవడానికి లేదా ప్రశాంతంగా సమయం గడపడానికి ఇది మంచి ప్రదేశం.","Your friendly neighbourhood cafe",["Meet friends","Take a break"]),
            _batch_scene("cta",10,"Invite viewers to visit","Polished cafe closing shot with coffee cup, snack plate, warm signage and inviting entrance","Ee roje Mana Cafe ni visit cheyyandi. Mee coffee break ni special ga marchukondi!","ఈరోజే మన కేఫ్‌ను సందర్శించండి. మీ కాఫీ విరామాన్ని ప్రత్యేకంగా మార్చుకోండి!","Visit Mana Cafe",["Come in today"]),
        ])
    },
    "academy": {
        "id": "v3161-topic-batch-academy-20261217",
        "data": _batch_storyboard("Mana Academy", "education", "MPC subject coaching and study guidance",
            "Intermediate students and parents", "#256F9A", [
            _batch_scene("hook",9,"Address students who want structured study support","Intermediate student studying MPC books with a supportive mentor in a bright classroom","Intermediate subjects ni confidence tho nerchukovalani anukuntunnara? Mana Academy ni parichayam chesukondi.","ఇంటర్మీడియట్ సబ్జెక్టులను నమ్మకంగా నేర్చుకోవాలనుకుంటున్నారా? మన అకాడమీని పరిచయం చేసుకోండి!","Build your study confidence",["MPC guidance","Student support"]),
            _batch_scene("problem",11,"Show common study challenges","Student overwhelmed by maths physics chemistry notes while teacher helps organise a study plan","Maths, Physics, Chemistry topics ardham chesukovadam konnisarlu kastam avuthundi. Proper guidance mukhyam.","గణితం, భౌతికశాస్త్రం, రసాయనశాస్త్రం అర్థం చేసుకోవడం కొన్నిసార్లు కష్టమవుతుంది. సరైన మార్గదర్శకం ముఖ్యం.","Study challenges are real",["Doubts","Study planning"]),
            _batch_scene("solution",11,"Show guided lessons and doubt clearing","Teacher explaining algebra and physics diagram on classroom board as students ask questions","Mana Academy lo subject concepts, practice mariyu doubts clarification pai focus chestam.","మన అకాడమీలో సబ్జెక్ట్ భావనలు, సాధన మరియు సందేహాల నివృత్తిపై దృష్టి పెడతాం.","Learn step by step",["Concept clarity","Practice","Doubt support"]),
            _batch_scene("benefit",12,"Show consistent study habits","Student following a weekly timetable, solving practice questions, teacher giving feedback","Regular practice mariyu clear study plan tho mee preparation ni better ga organise chesukovachu.","నిరంతర సాధన మరియు స్పష్టమైన చదువు ప్రణాళికతో మీ సన్నద్ధతను మెరుగ్గా నిర్వహించుకోవచ్చు.","A stronger study routine",["Plan","Practice","Progress"]),
            _batch_scene("cta",10,"Invite students and parents to enquire","Confident student speaking with teacher at academy entrance and welcoming classroom","Course details mariyu timings kosam Mana Academy ni sampradinchandi. Mee learning journey ni start cheyyandi!","కోర్సు వివరాలు మరియు సమయాల కోసం మన అకాడమీని సంప్రదించండి. మీ అభ్యాస ప్రయాణాన్ని ప్రారంభించండి!","Talk to Mana Academy",["Enquire today"]),
        ])
    },
    "fashion": {
        "id": "v3161-topic-batch-fashion-20261217",
        "data": _batch_storyboard("Siri Fashion Studio", "retail clothing boutique", "Sarees, ethnic wear and custom styling",
            "Women and families shopping for occasions", "#8B4F7D", [
            _batch_scene("hook",9,"Catch attention with occasion wear discovery","Indian woman browsing elegant sarees in boutique with vibrant textile displays and magenta gold palette","Special occasion kosam beautiful outfit kosam search chestunnara? Siri Fashion Studio ki welcome!","ప్రత్యేక సందర్భం కోసం అందమైన దుస్తులు వెతుకుతున్నారా? సిరి ఫ్యాషన్ స్టూడియోకు స్వాగతం!","Find your occasion style",["Sarees","Ethnic wear"]),
            _batch_scene("problem",11,"Show difficulty choosing the right outfit","Customer comparing outfits and colours for family celebration as stylist listens","Function ki outfit select cheyadam lo confusion vastunda? Mee style mariyu comfort rendu important.","ఫంక్షన్‌కు దుస్తులు ఎంచుకోవడంలో సందేహంగా ఉందా? మీ స్టైల్ మరియు సౌకర్యం రెండూ ముఖ్యం.","Style should feel like you",["Colour choices","Comfort"]),
            _batch_scene("solution",11,"Show boutique collection and styling help","Beautiful saree racks, folded ethnic wear, stylist helping customer choose fabric and colour","Siri Fashion Studio lo sarees, ethnic wear mariyu mee choice ki tagina styling options chudandi.","సిరి ఫ్యాషన్ స్టూడియోలో చీరలు, ఎత్నిక్ దుస్తులు మరియు మీ అభిరుచికి తగిన స్టైలింగ్ ఎంపికలు చూడండి.","Explore the collection",["Sarees","Ethnic styles","Styling"]),
            _batch_scene("benefit",12,"Show customer feeling confident in chosen outfit","Happy customer admiring her selected outfit in boutique mirror, family member smiling","Mee occasion ki suit ayye look ni choose chesukondi. Mee personal style ni confidence tho express cheyyandi.","మీ సందర్భానికి సరిపోయే రూపాన్ని ఎంచుకోండి. మీ వ్యక్తిగత శైలిని ఆత్మవిశ్వాసంతో వ్యక్తపరచండి.","Your style, your choice",["Personal style","Occasion ready"]),
            _batch_scene("cta",10,"Invite customers to browse the store","Polished boutique end card with elegant saree display, shopping bags and welcoming studio entrance","Mee next shopping kosam Siri Fashion Studio ni visit cheyyandi. Collection chudataniki ee roje randi!","మీ తదుపరి షాపింగ్ కోసం సిరి ఫ్యాషన్ స్టూడియోను సందర్శించండి. కలెక్షన్ చూడటానికి ఈరోజే రండి!","Visit Siri Fashion Studio",["Explore today"]),
        ])
    },
}


@app.post("/internal/topic-batch-trigger")
def trigger_topic_batch(token: str):
    expected = os.getenv("DEMO_BATCH_TOKEN", "")
    if not expected or token != expected:
        raise HTTPException(403, "Forbidden")
    queued = []
    for topic, item in BATCH_JOBS.items():
        job = item["id"]
        output = VIDEOS / f"{job}.mp4"
        with JOBS_LOCK:
            existing = JOBS.get(job)
            if existing and existing.get("status") in ("queued", "processing", "completed"):
                queued.append({"topic": topic, "job_id": job, "status": existing.get("status")})
                continue
            JOBS[job] = {"job_id": job, "status": "queued", "video_url": None, "warnings": []}
            save_job(job, dict(JOBS[job]))
        work = Path("/tmp") / job
        work.mkdir(parents=True, exist_ok=True)
        JOB_POOL.submit(run_render_job, job, item["data"], work, output)
        queued.append({"topic": topic, "job_id": job, "status": "queued"})
    return {"ok": True, "jobs": queued}


@app.get("/internal/topic-batch-status")
def topic_batch_status(token: str):
    expected = os.getenv("DEMO_BATCH_TOKEN", "")
    if not expected or token != expected:
        raise HTTPException(403, "Forbidden")
    items = []
    for topic, item in BATCH_JOBS.items():
        job = item["id"]
        with JOBS_LOCK:
            state = JOBS.get(job)
        if state is None:
            record = JOBS_DIR / f"{job}.json"
            if record.exists():
                try:
                    state = json.loads(record.read_text(encoding="utf-8"))
                except Exception:
                    state = {"status": "unknown"}
            else:
                state = {"status": "not_started"}
        items.append({"topic": topic, "job_id": job, "status": state.get("status"),
                      "video_url": (f"/videos/{job}.mp4" if state.get("status") == "completed" else None),
                      "media": state.get("media"), "warnings": state.get("warnings", []),
                      "error": state.get("error")})
    complete = all(x["status"] == "completed" for x in items)
    failed = any(x["status"] == "failed" for x in items)
    return {"all_completed": complete, "any_failed": failed, "jobs": items}