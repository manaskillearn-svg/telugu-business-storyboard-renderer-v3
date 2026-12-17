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

# Keep storyboard_engine.py in the same folder as this file.
from storyboard_engine import router as storyboard_router

BASE = Path(__file__).parent
VIDEOS = Path(os.getenv("VIDEO_DIR", str(BASE / "videos")))
VIDEOS.mkdir(parents=True, exist_ok=True)
PRESENTER_PATH = BASE / "assets" / "presenter.png"

W, H, FPS = 1080, 1920, 30
VERSION = "3.3.0"
KEY = os.getenv("RENDERER_API_KEY", "").strip()
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTeluguUI-Regular.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if Path(p).exists()), FONT_CANDIDATES[0])

app = FastAPI(title="Telugu Business Storyboard Renderer", version=VERSION)
app.mount("/videos", StaticFiles(directory=str(VIDEOS)), name="videos")
app.include_router(storyboard_router)


class Body(BaseModel):
    storyboard: dict[str, Any]


def font(size: int):
    # Prefer RAQM for Telugu shaping; retry the same font without RAQM if unavailable.
    try:
        return ImageFont.truetype(FONT_PATH, size, layout_engine=ImageFont.Layout.RAQM)
    except Exception:
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except Exception:
            return ImageFont.load_default()


def color(value, default=(35, 110, 155)):
    try:
        value = str(value).lstrip("#")
        if len(value) != 6:
            return default
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return default


def call(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if proc.returncode:
        raise RuntimeError((proc.stderr or proc.stdout)[-2500:])


def wrap_lines(draw, text, selected_font, max_width, max_lines=3):
    words = str(text or "").split()
    lines, line = [], ""
    for word in words:
        candidate = (line + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=selected_font)[2] <= max_width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines[:max_lines]


def centered(draw, text, y, selected_font, fill, max_width=850):
    for line in wrap_lines(draw, text, selected_font, max_width):
        bounds = draw.textbbox((0, 0), line, font=selected_font)
        x = (W - (bounds[2] - bounds[0])) // 2
        draw.text((x, y), line, font=selected_font, fill=fill)
        y += (bounds[3] - bounds[1]) + 14


def presenter_fallback(draw, cx, cy, accent):
    skin, dark = (235, 184, 147), (42, 48, 59)
    draw.line((cx - 20, cy + 180, cx - 30, cy + 280), fill=dark, width=22)
    draw.line((cx + 20, cy + 180, cx + 30, cy + 280), fill=dark, width=22)
    draw.rounded_rectangle((cx - 55, cy + 35, cx + 55, cy + 205), radius=30, fill=accent)
    draw.line((cx - 45, cy + 75, cx - 95, cy + 150), fill=skin, width=22)
    draw.line((cx + 45, cy + 75, cx + 100, cy + 125), fill=skin, width=22)
    draw.ellipse((cx - 55, cy - 85, cx + 55, cy + 35), fill=skin, outline=dark, width=3)
    draw.pieslice((cx - 58, cy - 95, cx + 58, cy + 25), 180, 355, fill=dark)


def paste_presenter(canvas, draw, brand):
    """Place transparent presenter in a dedicated left column."""
    if not PRESENTER_PATH.exists():
        presenter_fallback(draw, 165, 1110, brand)
        return
    try:
        character = Image.open(PRESENTER_PATH).convert("RGBA")
        bbox = character.getchannel("A").getbbox()
        if bbox:
            character = character.crop(bbox)
        max_w, max_h = 300, 820
        scale = min(max_w / character.width, max_h / character.height)
        new_size = (max(1, int(character.width * scale)), max(1, int(character.height * scale)))
        character = character.resize(new_size, Image.Resampling.LANCZOS)
        x = 12
        y = 650 + max(0, (max_h - character.height) // 2)
        canvas.alpha_composite(character, (x, y))
    except Exception:
        presenter_fallback(draw, 165, 1110, brand)


def draw_scene(data, scene, index, total, output_path):
    brand = color(data.get("branding", {}).get("brand_color", "#2878A8"))
    tint = [(241, 245, 248), (237, 244, 249), (244, 243, 238),
            (238, 246, 244), (245, 241, 247)][index % 5]
    canvas = Image.new("RGBA", (W, H), tint + (255,))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 1270, W, H), fill=(224, 232, 238, 255))
    draw.ellipse((790, 100, 1240, 550),
                 fill=tuple(min(255, c + 65) for c in brand) + (255,))

    project = data.get("project", {})
    business = str(project.get("business_name", "మీ వ్యాపారం"))
    draw.rounded_rectangle((55, 50, 1025, 145), radius=28, fill="white")
    draw.text((90, 78), business[:35], font=font(34), fill=(35, 45, 58))

    draw.rounded_rectangle((345, 285, 1025, 1190), radius=38,
                           fill="white", outline=(205, 216, 225), width=5)
    draw.rounded_rectangle((375, 320, 995, 410), radius=24, fill=brand)
    centered(draw, f"SCENE {index + 1} / {total}", 345, font(30), "white", 570)

    board = scene.get("board", {})
    headline = board.get("headline") or scene.get("purpose", "")
    centered(draw, headline, 475, font(48), (32, 44, 58), 560)
    y = 700
    for item in board.get("elements", [])[:4]:
        text = item.get("text", "") if isinstance(item, dict) else str(item)
        draw.rounded_rectangle((390, y, 970, y + 82), radius=18, fill=(241, 245, 248))
        draw.ellipse((412, y + 27, 440, y + 55), fill=brand)
        lines = wrap_lines(draw, text, font(26), 490, 2)
        line_y = y + (13 if len(lines) == 2 else 23)
        for line in lines:
            draw.text((458, line_y), line, font=font(26), fill=(42, 52, 65))
            line_y += 31
        y += 105

    paste_presenter(canvas, draw, brand)
    draw = ImageDraw.Draw(canvas)
    subtitle = scene.get("subtitle_te") or scene.get("dialogue_te", "")
    draw.rounded_rectangle((55, 1505, 1025, 1710), radius=30, fill=(24, 32, 44))
    centered(draw, subtitle, 1555, font(40), "white", 860)
    cta = data.get("branding", {}).get("cta", "మరిన్ని వివరాలకు సంప్రదించండి")
    draw.rounded_rectangle((120, 1760, 960, 1865), radius=30, fill=brand)
    centered(draw, cta, 1790, font(34),
             color(data.get("branding", {}).get("text_color", "#FFFFFF"), (255, 255, 255)), 760)
    canvas.convert("RGB").save(output_path, quality=95)


def render(data, work, output):
    scenes = data.get("scenes", [])
    if not 3 <= len(scenes) <= 10:
        raise ValueError("Provide 3 to 10 storyboard scenes.")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is missing.")

    clips, warnings = [], []
    for index, scene in enumerate(scenes):
        duration = max(2, min(15, float(scene.get("duration_seconds", 5))))
        png = work / f"scene_{index}.png"
        mp3 = work / f"scene_{index}.mp3"
        mp4 = work / f"scene_{index}.mp4"
        draw_scene(data, scene, index, len(scenes), png)

        has_voice = False
        try:
            dialogue = scene.get("dialogue_te")
            if dialogue:
                gTTS(text=dialogue, lang="te").save(str(mp3))
                has_voice = mp3.exists() and mp3.stat().st_size > 1000
        except Exception as exc:
            warnings.append(f"Scene {index + 1}: voiceover unavailable ({type(exc).__name__}); silent audio used.")

        frames = int(duration * FPS)
        video_filter = (f"scale=1200:2134,zoompan=z='min(zoom+0.0007,1.04)':"
                        f"d={frames}:s=1080x1920:fps={FPS},format=yuv420p")
        if has_voice:
            command = ["ffmpeg", "-y", "-loop", "1", "-i", str(png), "-i", str(mp3),
                       "-vf", video_filter, "-af", f"apad,atrim=0:{duration}",
                       "-t", str(duration), "-r", str(FPS), "-c:v", "libx264",
                       "-preset", "veryfast", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-shortest", str(mp4)]
        else:
            command = ["ffmpeg", "-y", "-loop", "1", "-i", str(png),
                       "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                       "-vf", video_filter, "-t", str(duration), "-r", str(FPS),
                       "-c:v", "libx264", "-preset", "veryfast",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(mp4)]
        call(command)
        clips.append(mp4)

    concat_file = work / "concat.txt"
    concat_file.write_text("".join(f"file '{clip}'\n" for clip in clips), encoding="utf-8")
    call(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
          "-c", "copy", "-movflags", "+faststart", str(output)])
    return warnings


@app.get("/")
def home():
    return {"service": "Telugu Business Storyboard Renderer", "version": VERSION, "docs": "/docs"}


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "telugu-business-storyboard-renderer",
        "version": VERSION,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "telugu_font": Path(FONT_PATH).exists(),
        "presenter_asset": PRESENTER_PATH.exists(),
        "storyboard_endpoint": True,
    }


@app.post("/render")
def create(body: Body, x_renderer_key: str | None = Header(default=None)):
    if KEY and x_renderer_key != KEY:
        raise HTTPException(401, "Invalid renderer key")
    data = body.storyboard
    if not data.get("project", {}).get("business_name"):
        raise HTTPException(422, "project.business_name is required")

    job_id = uuid.uuid4().hex
    work = Path("/tmp") / job_id
    work.mkdir(parents=True, exist_ok=True)
    output = VIDEOS / f"{job_id}.mp4"
    try:
        warnings = render(data, work, output)
        return {
            "ok": True,
            "job_id": job_id,
            "video_url": f"/videos/{job_id}.mp4",
            "warnings": warnings,
            "message": "Render complete. Review before publishing.",
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"{type(exc).__name__}: {str(exc)[-1200:]}")
