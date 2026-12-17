
import os
import uuid
import shutil
import subprocess
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image, ImageDraw, ImageFont
from gtts import gTTS

from storyboard_engine import router as storyboard_router


BASE = Path(__file__).parent
VIDEOS = Path(os.getenv("VIDEO_DIR", str(BASE / "videos")))
VIDEOS.mkdir(parents=True, exist_ok=True)

PRESENTER_PATH = BASE / "assets" / "presenter.png"

W, H, FPS = 1080, 1920, 30
VERSION = "3.3.3"

KEY = os.getenv("RENDERER_API_KEY", "").strip()

FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTeluguUI-Regular.ttf",
]

FONT_PATH = next((p for p in FONTS if Path(p).exists()), FONTS[0])

app = FastAPI(
    title="Telugu Business Storyboard Renderer",
    version=VERSION
)

app.mount(
    "/videos",
    StaticFiles(directory=str(VIDEOS)),
    name="videos"
)

app.include_router(storyboard_router)


class Body(BaseModel):
    storyboard: dict[str, Any]


def font(size):
    try:
        return ImageFont.truetype(
            FONT_PATH,
            size,
            layout_engine=ImageFont.Layout.RAQM
        )
    except Exception:
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except Exception:
            return ImageFont.load_default()


def rgb(value, default=(35, 110, 155)):
    try:
        s = str(value).strip().lstrip("#")
        return (
            tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
            if len(s) == 6 else default
        )
    except Exception:
        return default


def rounded(d, box, radius, fill, outline=None, width=2):
    d.rounded_rectangle(
        box,
        radius=radius,
        fill=fill,
        outline=outline,
        width=width
    )


def wrap(d, text, f, width, limit=3):
    words = str(text or "").split()
    lines = []
    line = ""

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
        d.text(
            ((W - (b[2] - b[0])) // 2, y),
            line,
            font=f,
            fill=fill
        )
        y += b[3] - b[1] + 12


def gradient(top, bottom):
    im = Image.new("RGB", (W, H))
    p = im.load()

    for y in range(H):
        t = y / (H - 1)
        c = tuple(
            int(top[i] * (1 - t) + bottom[i] * t)
            for i in range(3)
        )

        for x in range(W):
            p[x, y] = c

    return im.convert("RGBA")


def student(
    d,
    x,
    y,
    scale=1.0,
    shirt=(229, 151, 91, 255),
    pose="normal"
):
    s = scale
    skin = (232, 183, 145, 255)
    dark = (38, 45, 57, 255)
    w = max(8, int(20 * s))

    d.line(
        (x - 28*s, y + 155*s, x - 42*s, y + 260*s),
        fill=dark,
        width=w
    )

    d.line(
        (x + 28*s, y + 155*s, x + 42*s, y + 260*s),
        fill=dark,
        width=w
    )

    rounded(
        d,
        (x - 62*s, y + 28*s, x + 62*s, y + 185*s),
        int(24*s),
        shirt
    )

    if pose == "up":
        d.line(
            (x - 45*s, y + 60*s, x - 112*s, y - 35*s),
            fill=skin,
            width=w
        )
        d.line(
            (x + 45*s, y + 60*s, x + 112*s, y - 35*s),
            fill=skin,
            width=w
        )

    elif pose == "point":
        d.line(
            (x + 45*s, y + 60*s, x + 120*s, y - 5*s),
            fill=skin,
            width=w
        )
        d.line(
            (x - 45*s, y + 60*s, x - 95*s, y + 130*s),
            fill=skin,
            width=w
        )

    else:
        d.line(
            (x - 45*s, y + 60*s, x - 100*s, y + 135*s),
            fill=skin,
            width=w
        )
        d.line(
            (x + 45*s, y + 60*s, x + 100*s, y + 135*s),
            fill=skin,
            width=w
        )

    d.ellipse(
        (x - 54*s, y - 95*s, x + 54*s, y + 35*s),
        fill=skin,
        outline=dark,
        width=max(2, int(3*s))
    )

    d.pieslice(
        (x - 57*s, y - 110*s, x + 57*s, y + 25*s),
        180,
        355,
        fill=dark
    )

    d.ellipse(
        (x - 20*s, y - 35*s, x - 10*s, y - 25*s),
        fill=dark
    )

    d.ellipse(
        (x + 10*s, y - 35*s, x + 20*s, y - 25*s),
        fill=dark
    )

    d.arc(
        (x - 18*s, y - 14*s, x + 18*s, y + 12*s),
        5,
        170,
        fill=(120, 55, 48, 255),
        width=max(2, int(3*s))
    )


def city(d, brand):
    d.rectangle(
        (0, 1120, W, 1450),
        fill=(19, 38, 59, 255)
    )

    buildings = [
        (20, 690, 180, 1130),
        (195, 560, 360, 1130),
        (380, 760, 540, 1130),
        (560, 620, 740, 1130),
        (760, 720, 930, 1130),
        (950, 590, 1080, 1130)
    ]

    for i, b in enumerate(buildings):
        rounded(
            d,
            b,
            12,
            (29 + i*4, 55 + i*3, 78 + i*2, 255)
        )

        x1, y1, x2, y2 = b

        for yy in range(y1 + 35, y2 - 25, 65):
            for xx in range(x1 + 20, x2 - 12, 45):
                rounded(
                    d,
                    (xx, yy, xx + 18, yy + 28),
                    4,
                    (250, 192, 99, 220)
                )

    d.arc(
        (360, 770, 720, 1160),
        180,
        360,
        fill=(236, 199, 142, 255),
        width=20
    )

    d.line(
        (0, 1400, W, 1400),
        fill=(*brand, 255),
        width=8
    )


def desk(d, brand):
    d.rectangle(
        (0, 1190, W, 1480),
        fill=(91, 62, 57, 255)
    )

    rounded(
        d,
        (280, 770, 825, 1195),
        25,
        (28, 36, 48, 255),
        outline=(220, 230, 235, 255),
        width=8
    )

    rounded(
        d,
        (315, 810, 790, 1135),
        10,
        (102, 166, 183, 255)
    )

    d.line(
        (340, 1080, 760, 850),
        fill=(230, 248, 245, 190),
        width=9
    )

    d.polygon(
        [(220, 1195), (875, 1195), (955, 1260), (145, 1260)],
        fill=(185, 194, 198, 255)
    )

    rounded(
        d,
        (55, 1020, 250, 1160),
        12,
        (244, 211, 132, 255)
    )

    rounded(
        d,
        (830, 1030, 1030, 1170),
        12,
        (190, 129, 128, 255)
    )

    for x, y in [(115, 420), (805, 450), (540, 300)]:
        d.ellipse(
            (x - 65, y - 65, x + 65, y + 65),
            fill=(255, 255, 255, 240),
            outline=(*brand, 255),
            width=7
        )

        centered(d, "?", y - 55, font(82), brand, 120)


def studio(d, brand):
    rounded(
        d,
        (65, 350, 1015, 1330),
        42,
        (240, 250, 248, 245)
    )

    rounded(
        d,
        (110, 405, 970, 550),
        26,
        (*brand, 255)
    )

    centered(
        d,
        "LEARN  •  PRACTICE  •  GROW",
        450,
        font(38),
        "white",
        790
    )

    tiles = [
        (95, 650, 490, 900),
        (590, 650, 985, 900),
        (95, 970, 490, 1220),
        (590, 970, 985, 1220)
    ]

    labels = ["LEARN", "CREATE", "GROW", "BUILD"]

    colors = [
        (76, 153, 170, 255),
        (112, 135, 190, 255),
        (104, 166, 132, 255),
        (205, 148, 88, 255)
    ]

    for b, label, c in zip(tiles, labels, colors):
        rounded(d, b, 28, c)

        x1, y1, x2, y2 = b

        d.ellipse(
            (x1 + 30, y1 + 45, x1 + 140, y1 + 155),
            fill=(255, 255, 255, 90)
        )

        d.text(
            (x1 + 165, y1 + 90),
            label,
            font=font(42),
            fill="white"
        )


def success(d, brand):
    rounded(
        d,
        (95, 420, 985, 1200),
        42,
        (238, 248, 242, 255)
    )

    rounded(
        d,
        (140, 470, 940, 1080),
        24,
        (27, 47, 57, 255)
    )

    base = 980

    for i, h in enumerate([150, 230, 315, 410, 500]):
        x = 235 + i*130

        rounded(
            d,
            (x, base-h, x+75, base),
            12,
            (*tuple(min(255, c+i*12) for c in brand), 255)
        )

    pts = [
        (250, 800),
        (400, 730),
        (530, 680),
        (660, 570),
        (810, 510)
    ]

    d.line(
        pts,
        fill=(255, 211, 115, 255),
        width=14
    )

    for x, y in pts:
        d.ellipse(
            (x-12, y-12, x+12, y+12),
            fill="white"
        )

    d.polygon(
        [(110, 1090), (970, 1090), (1040, 1175), (40, 1175)],
        fill=(185, 203, 199, 255)
    )

    d.ellipse(
        (790, 280, 1000, 490),
        fill=(255, 216, 113, 255)
    )

    d.text(
        (835, 305),
        "✓",
        font=font(120),
        fill=(35, 92, 75)
    )


def cta_art(d, brand):
    for r in (450, 350, 250):
        d.ellipse(
            (540-r, 580-r, 540+r, 580+r),
            outline=(*tuple(min(255, c+60) for c in brand), 220),
            width=12
        )

    rounded(
        d,
        (90, 350, 990, 1320),
        65,
        (255, 255, 255, 240)
    )

    d.ellipse(
        (385, 470, 695, 780),
        fill=(*brand, 255)
    )

    d.text(
        (445, 505),
        "MS",
        font=font(125),
        fill="white"
    )

    centered(
        d,
        "MANA SKILL",
        850,
        font(76),
        (35, 65, 85),
        800
    )

    centered(
        d,
        "YOUR NEXT STEP STARTS HERE",
        990,
        font(32),
        (65, 80, 90),
        800
    )


def scene_art(canvas, scene, index, brand):
    d = ImageDraw.Draw(canvas, "RGBA")

    typ = str(scene.get("type", "")).lower()
    prompt = str(scene.get("visual_prompt", "")).lower()

    if typ == "hook" or any(
        k in prompt for k in ("street", "hyderabad", "city")
    ):
        city(d, brand)
        student(d, 245, 990, .9, (232, 148, 82, 255))

        rounded(
            d,
            (345, 1080, 430, 1235),
            14,
            (24, 35, 49, 255),
            outline="white",
            width=5
        )

        rounded(
            d,
            (355, 1095, 420, 1215),
            8,
            (95, 180, 194, 255)
        )

    elif typ == "problem" or any(
        k in prompt for k in ("messy", "confus", "question", "desk")
    ):
        desk(d, brand)
        student(d, 170, 930, .78, (157, 124, 184, 255))

    elif typ == "solution" or any(
        k in prompt for k in ("studio", "module", "course", "screen")
    ):
        studio(d, brand)
        student(d, 175, 1010, .68, (229, 151, 91, 255), "point")

    elif typ == "benefit" or any(
        k in prompt for k in ("confident", "analytics", "success", "e-commerce")
    ):
        success(d, brand)
        student(d, 170, 1040, .68, (87, 155, 125, 255), "up")

    elif typ == "cta":
        cta_art(d, brand)
        student(d, 170, 1040, .68, (229, 151, 91, 255), "point")

    else:
        (desk if index % 2 else studio)(d, brand)
        student(d, 170, 1030, .7, (229, 151, 91, 255), "point")

    return d


def paste_presenter(canvas, d, brand, typ):
    if PRESENTER_PATH.exists():
        try:
            ch = Image.open(PRESENTER_PATH).convert("RGBA")

            box = ch.getchannel("A").getbbox()

            if box:
                ch = ch.crop(box)

            scale = min(390 / ch.width, 900 / ch.height)

            ch = ch.resize(
                (
                    max(1, int(ch.width * scale)),
                    max(1, int(ch.height * scale))
                ),
                Image.Resampling.LANCZOS
            )

            canvas.alpha_composite(
                ch,
                (28, 570 + max(0, (900 - ch.height) // 2))
            )

            return

        except Exception:
            pass

    student(
        d,
        165,
        1040,
        1.0,
        (*brand, 255),
        "up" if typ in ("benefit", "cta") else "point"
    )


def draw_scene(data, scene, index, total, path):
    brand = rgb(
        data.get("branding", {}).get("brand_color", "#2878A8")
    )

    typ = str(scene.get("type", "general")).lower()

    palettes = {
        "hook": ((13, 30, 58), (37, 91, 128)),
        "problem": ((46, 42, 66), (111, 73, 91)),
        "solution": ((17, 74, 91), (45, 133, 139)),
        "benefit": ((30, 76, 67), (110, 157, 111)),
        "cta": ((20, 55, 90), (65, 130, 165))
    }

    top, bottom = palettes.get(
        typ,
        ((28, 48, 70), (75, 110, 130))
    )

    canvas = gradient(top, bottom)
    d = ImageDraw.Draw(canvas, "RGBA")

    for i in range(16):
        x = 50 + (i*173 + (index+1)*97) % 970
        y = 180 + (i*251 + (index+1)*131) % 1250

        d.ellipse(
            (x-6, y-6, x+6, y+6),
            fill=(*tuple(min(255, c+65) for c in brand), 130)
        )

    scene_art(canvas, scene, index, brand)

    d = ImageDraw.Draw(canvas, "RGBA")

    rounded(
        d,
        (42, 42, 1038, 145),
        28,
        (10, 20, 34, 205)
    )

    business = str(
        data.get("project", {}).get("business_name", "Mana Skill")
    )[:36]

    d.text(
        (78, 70),
        business,
        font=font(38),
        fill="white"
    )

    rounded(
        d,
        (835, 65, 1000, 122),
        18,
        (*brand, 255)
    )

    d.text(
        (855, 76),
        f"{index+1:02d}/{total:02d}",
        font=font(28),
        fill="white"
    )

    paste_presenter(canvas, d, brand, typ)

    d = ImageDraw.Draw(canvas, "RGBA")

    board = scene.get("board", {}) or {}

    headline = str(
        board.get("headline") or scene.get("purpose") or ""
    )

    if headline:
        rounded(
            d,
            (480, 300, 1030, 485),
            30,
            (8, 20, 35, 205),
            outline=(*brand, 255),
            width=4
        )

        centered(
            d,
            headline,
            350,
            font(46),
            "white",
            490
        )

    y = 525

    for item in (board.get("elements", []) or [])[:3]:
        label = (
            item.get("text", "")
            if isinstance(item, dict)
            else str(item)
        )

        if not label:
            continue

        rounded(
            d,
            (510, y, 1015, y+100),
            22,
            (255, 255, 255, 235)
        )

        d.ellipse(
            (535, y+34, 565, y+64),
            fill=(*brand, 255)
        )

        lines = wrap(d, label, font(29), 405, 2)
        ty = y + (16 if len(lines) > 1 else 30)

        for line in lines:
            d.text(
                (590, ty),
                line,
                font=font(29),
                fill=(27, 42, 55, 255)
            )
            ty += 36

        y += 115

    subtitle = str(
        scene.get("subtitle_te") or scene.get("dialogue_te") or ""
    )

    rounded(
        d,
        (55, 1485, 1025, 1685),
        30,
        (8, 17, 29, 225)
    )

    centered(
        d,
        subtitle,
        1535,
        font(42),
        "white",
        880
    )

    cta = str(
        data.get("branding", {}).get(
            "cta",
            "మరిన్ని వివరాలకు సంప్రదించండి"
        )
    )

    rounded(
        d,
        (135, 1740, 945, 1855),
        28,
        (*brand, 255)
    )

    centered(
        d,
        cta,
        1775,
        font(34),
        rgb(
            data.get("branding", {}).get("text_color", "#FFFFFF"),
            (255, 255, 255)
        ),
        740
    )

    canvas.convert("RGB").save(path, quality=95)


def camera_filter(scene, frames):
    direction = str(
        scene.get("camera", "slow_push_in")
    ).lower()

    denominator = max(frames - 1, 1)

    if direction in ("slow_pan_right", "pan_right"):
        z = "min(zoom+0.00035,1.035)"
        x = f"'(iw-iw/zoom)*on/{denominator}'"

    elif direction in ("slow_pan_left", "pan_left"):
        z = "min(zoom+0.00035,1.035)"
        x = f"'(iw-iw/zoom)*(1-on/{denominator})'"

    elif direction in ("wide_shot", "static_center"):
        z = "1.0"
        x = "'(iw-iw/zoom)/2'"

    elif direction in ("medium_close_up", "slow_pull_out"):
        z = "if(eq(on,0),1.045,max(zoom-0.00035,1.0))"
        x = "'(iw-iw/zoom)/2'"

    else:
        z = "min(zoom+0.00055,1.05)"
        x = "'(iw-iw/zoom)/2'"

    y = "'(ih-ih/zoom)/2'"

    return (
        f"scale=1200:2134,"
        f"zoompan=z='{z}':x={x}:y={y}:"
        f"d={frames}:s=1080x1920:fps={FPS},"
        f"format=yuv420p"
    )


def call(cmd):
    p = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=900
    )

    if p.returncode:
        raise RuntimeError(
            (p.stderr or p.stdout)[-2500:]
        )


def render(data, work, output):
    scenes = data.get("scenes", [])

    if not 3 <= len(scenes) <= 10:
        raise ValueError(
            "Provide 3 to 10 storyboard scenes."
        )

    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is missing.")

    clips = []
    warnings = []

    for i, scene in enumerate(scenes):
        duration = max(
            2,
            min(15, float(scene.get("duration_seconds", 5)))
        )

        png = work / f"scene_{i}.png"
        mp3 = work / f"scene_{i}.mp3"
        mp4 = work / f"scene_{i}.mp4"

        draw_scene(
            data,
            scene,
            i,
            len(scenes),
            png
        )

        voice = False

        try:
            dialogue = scene.get("dialogue_te")

            if dialogue:
                gTTS(
                    text=dialogue,
                    lang="te"
                ).save(str(mp3))

                voice = (
                    mp3.exists()
                    and mp3.stat().st_size > 1000
                )

        except Exception as exc:
            warnings.append(
                f"Scene {i+1}: voiceover unavailable "
                f"({type(exc).__name__}); silent audio used."
            )

        frames = max(1, int(duration * FPS))
        vf = camera_filter(scene, frames)

        if voice:
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1",
                "-i", str(png),
                "-i", str(mp3),
                "-vf", vf,
                "-af", f"apad,atrim=0:{duration}",
                "-t", str(duration),
                "-r", str(FPS),
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-shortest",
                str(mp4)
            ]

        else:
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1",
                "-i", str(png),
                "-f", "lavfi",
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", vf,
                "-t", str(duration),
                "-r", str(FPS),
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-shortest",
                str(mp4)
            ]

        call(cmd)
        clips.append(mp4)

    concat = work / "concat.txt"

    concat.write_text(
        "".join(f"file '{p}'\n" for p in clips),
        encoding="utf-8"
    )

    call([
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat),
        "-c", "copy",
        "-movflags", "+faststart",
        str(output)
    ])

    return warnings


@app.get("/")
def home():
    return {
        "service": "Telugu Business Storyboard Renderer",
        "version": VERSION,
        "docs": "/docs"
    }


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "telugu-business-storyboard-renderer",
        "version": VERSION,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "telugu_font": Path(FONT_PATH).exists(),
        "presenter_asset": PRESENTER_PATH.exists(),
        "storyboard_endpoint": True
    }


@app.post("/render")
def create(
    body: Body,
    x_renderer_key: str | None = Header(default=None)
):
    if KEY and x_renderer_key != KEY:
        raise HTTPException(
            401,
            "Invalid renderer key"
        )

    data = body.storyboard

    if not data.get("project", {}).get("business_name"):
        raise HTTPException(
            422,
            "project.business_name is required"
        )

    job = uuid.uuid4().hex
    work = Path("/tmp") / job
    work.mkdir(parents=True, exist_ok=True)

    output = VIDEOS / f"{job}.mp4"

    try:
        warnings = render(data, work, output)

        return {
            "ok": True,
            "job_id": job,
            "video_url": f"/videos/{job}.mp4",
            "warnings": warnings,
            "message": "Render complete. Review before publishing."
        }

    except ValueError as exc:
        raise HTTPException(422, str(exc))

    except Exception as exc:
        raise HTTPException(
            500,
            f"{type(exc).__name__}: {str(exc)[-1200:]}"
        )
