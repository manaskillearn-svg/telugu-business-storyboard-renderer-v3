# Telugu Business Storyboard Renderer v3

FastAPI service that turns a structured Telugu business storyboard into a vertical MP4 reel.

> **Production note:** the renderer is asynchronous. A successful `POST /render` means the job was queued, not that the MP4 is ready. Poll the returned status URL and inspect the final media metadata before publishing.

## Current capabilities

- Vertical 1080×1920 video pipeline with FFmpeg.
- Storyboard-driven scenes (3–10 scenes per render).
- Telugu-native neural narration through Edge TTS (default voice: `te-IN-MohanNeural`).
- Narration is intentionally strict: each scene must include `dialogue_voice_te` containing native Telugu-script text. If it is missing, the renderer fails instead of silently substituting a different voice.
- Retry handling for transient neural TTS failures (up to four attempts per scene).
- Telugu font detection and native Telugu-script subtitles, with Roman Telugu fallback.
- Topic-aware illustrated business visuals, real FFmpeg xfade scene transitions (wipe, smooth wipe, circle reveal, dissolve and fade), animated camera movement, ambient depth accents, and a held closing frame to preserve narration duration.
- Voice-only Telugu mix with presence EQ, light compression, loudness normalization, and no automatically added background music. Narration is never silently cut to fit a scene; an overlong spoken line fails with a clear correction message.
- MP4 integrity validation with ffprobe before a job is marked completed.
- Optional API-key protection via `RENDERER_API_KEY`.

This is a custom illustrated renderer with 2.5D-style camera treatment, not true 3D/photorealistic generated footage or a human voice actor. Native Telugu captions are rendered separately from Roman Telugu on-screen text. Telugu narration is synthetic Edge TTS (`te-IN-MohanNeural` by default). Visual quality depends on the storyboard and the current scene-art library; every generated reel still needs human review before publishing.

## API

Base URL: your Railway service domain.

### `GET /`

Returns service name, version, and docs path.

### `GET /health`

Check service readiness. A healthy response should report `ok: true`, `ffmpeg: true`, and `telugu_font: true`.

### `POST /storyboard`

Generates a storyboard from the business details accepted by the storyboard endpoint. Inspect `/docs` for the exact request schema deployed with the service.

### `POST /render`

Submit a storyboard. The request body must wrap the storyboard in a `storyboard` property:

```json
{
  "storyboard": {
    "project": {
      "business_name": "Example Kirana Store"
    },
    "branding": {
      "brand_color": "#2878A8",
      "text_color": "#FFFFFF",
      "cta": "ఈరోజే మా షాప్‌ను సందర్శించండి"
    },
    "scenes": [
      {
        "type": "hook",
        "purpose": "Hook",
        "duration_seconds": 5,
        "dialogue_te": "మీ ఇంటి సరుకులన్నీ ఒకే చోట కావాలా?",
        "dialogue_voice_te": "మీ ఇంటి సరుకులన్నీ ఒకే చోట కావాలా?",
        "subtitle_te": "మీ ఇంటి సరుకులన్నీ ఒకే చోట కావాలా?",
        "board": {
          "headline": "మీకు కావాల్సినవన్నీ ఒకే చోట",
          "elements": [{"kind": "bullet", "text": "నాణ్యమైన సరుకులు"}]
        }
      },
      {
        "type": "solution",
        "purpose": "Solution",
        "duration_seconds": 5,
        "dialogue_te": "రోజువారీ అవసరాలకు మంచి ఎంపికలు మా దగ్గర ఉన్నాయి.",
        "dialogue_voice_te": "రోజువారీ అవసరాలకు మంచి ఎంపికలు మా దగ్గర ఉన్నాయి.",
        "subtitle_te": "రోజువారీ అవసరాలకు మంచి ఎంపికలు మా దగ్గర ఉన్నాయి.",
        "board": {
          "headline": "రోజువారీ అవసరాలకు",
          "elements": [{"kind": "bullet", "text": "సులభమైన షాపింగ్"}]
        }
      },
      {
        "type": "cta",
        "purpose": "CTA",
        "duration_seconds": 5,
        "dialogue_te": "ఈరోజే మా షాప్‌ను సందర్శించండి.",
        "dialogue_voice_te": "ఈరోజే మా షాప్‌ను సందర్శించండి.",
        "subtitle_te": "ఈరోజే మా షాప్‌ను సందర్శించండి.",
        "board": {
          "headline": "ఈరోజే రండి",
          "elements": [{"kind": "bullet", "text": "మీకు స్వాగతం"}]
        }
      }
    ]
  }
}
```

If `RENDERER_API_KEY` is configured, send it in the `x-renderer-key` header. The endpoint returns HTTP 202 with a `job_id` and `status_url`.

### `GET /status/{job_id}`

Poll this endpoint until `status` is `completed` or `failed`.

- `completed`: inspect `video_url`, `media`, and `warnings`.
- `failed`: inspect `error`; do not publish the job.
- A completed result includes MP4 metadata such as duration, file size, codecs, and frame dimensions.

The final MP4 is served from `/videos/{job_id}.mp4`.

## Reliable operation

1. Check `/health` after deployment.
2. Submit one short test reel first.
3. Poll the job status; do not treat the initial 202 response as render success.
4. Confirm the result is `completed` and the MP4 has both video and audio streams.
5. Listen to the entire narration and check for unwanted audio before publishing.
6. Only then run a batch of topics.

### Railway deployment constraint

The current job queue and live job-state dictionary are process-local. Keep the Railway service at **one replica** unless the queue/state layer is moved to shared infrastructure. The generated MP4s and job JSON records are written under the configured video directory (default: `/app/videos` in the container setup).

## Local checks

```bash
python -m compileall -q app.py storyboard_engine.py
pytest -q
```

See `/docs` on the deployed service for the exact OpenAPI schema of the running revision.
