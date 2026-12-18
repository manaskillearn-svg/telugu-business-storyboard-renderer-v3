"""Automated post-render quality gates for publication-ready vertical reels.

These checks catch technical defects; they cannot judge whether the story, visuals,
pronunciation, factual claims or brand fit are compelling. Human approval remains
mandatory before a reel is posted publicly.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path


def _run(args, timeout=45):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "media audit failed")[-1200:])
    return (result.stdout or "") + "\n" + (result.stderr or "")


def has_telugu_script(value: str) -> bool:
    return any("\\u0c00" <= ch <= "\\u0c7f" for ch in str(value or ""))


def audit_publishability(path: Path, storyboard: dict) -> dict:
    """Return deterministic technical checks and a conservative ready flag."""
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    if not ffprobe or not ffmpeg:
        raise RuntimeError("ffprobe and ffmpeg are required for the publishability audit.")

    raw = _run([
        ffprobe, "-v", "error", "-show_entries",
        "format=duration,size:stream=codec_type,codec_name,width,height,avg_frame_rate,channels,sample_rate",
        "-of", "json", str(path)
    ])
    payload = json.loads(raw)
    streams = payload.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float((payload.get("format") or {}).get("duration") or 0)
    checks = {
        "portrait_9_16": bool(video and int(video.get("width", 0)) * 16 == int(video.get("height", 0)) * 9),
        "minimum_resolution_1080x1920": bool(video and int(video.get("width", 0)) >= 1080 and int(video.get("height", 0)) >= 1920),
        "video_codec_h264": bool(video and video.get("codec_name") == "h264"),
        "audio_track_present": bool(audio and audio.get("codec_name") == "aac"),
        "duration_15_to_60_seconds": 15 <= duration <= 60,
        "all_scenes_have_telugu_narration": bool(storyboard.get("scenes")) and all(
            any("\u0c00" <= ch <= "\u0c7f" for ch in str(scene.get("dialogue_voice_te") or ""))
            for scene in storyboard.get("scenes", [])
        ),
        "business_name_present": bool(str((storyboard.get("project") or {}).get("business_name") or "").strip()),
    }

    # Measure the encoded mix. Reject near-silent output and hard digital clipping.
    volume = _run([
        ffmpeg, "-hide_banner", "-i", str(path), "-vn", "-af", "volumedetect",
        "-f", "null", "-"
    ], timeout=90)
    mean_match = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?) dB", volume)
    peak_match = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?) dB", volume)
    mean_db = float(mean_match.group(1)) if mean_match else None
    peak_db = float(peak_match.group(1)) if peak_match else None
    checks["audio_not_near_silent"] = mean_db is not None and mean_db > -30.0
    checks["no_digital_clipping"] = peak_db is not None and peak_db < -0.05

    failed = [name for name, passed in checks.items() if not passed]
    return {
        "ready": not failed,
        "status": "ready_for_human_approval" if not failed else "needs_review",
        "checks": checks,
        "failed_checks": failed,
        "audio": {"mean_volume_db": mean_db, "peak_volume_db": peak_db},
        "duration_seconds": round(duration, 2),
        "human_review_required": True,
        "limitations": [
            "Automated checks cannot verify Telugu pronunciation or naturalness.",
            "Automated checks cannot judge visual storytelling, subtitle correctness, factual claims or brand accuracy.",
            "Listen to the complete reel and watch it once before publishing."
        ]
    }
