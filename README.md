# Renderer v3 — first animation-engine prototype

A separate Railway service. Do not replace the working v2 renderer yet.

## Includes
- `app.py`: FastAPI storyboard renderer
- `requirements.txt`: Python dependencies
- `Dockerfile`: FFmpeg and Noto fonts
- `railway.toml`: Railway Docker deployment config
- `sample_request.json`: test body for `/docs`

## Features in this prototype
- 3–10 scenes from structured storyboard JSON
- Consistent simple original 2D cartoon presenter
- Illustrated studio and changing presentation board
- Telugu subtitle/dialogue text rendered on each scene
- Subtle zoom motion and MP4 concatenation
- gTTS Telugu narration attempt; falls back to silent audio with a warning

## Not implemented yet
AI-generated detailed character art, lip-sync, imported logo/photo assets, timed word-level captions, complex character gestures, music mixing and automatic storyboard generation. This is a prototype, not a finished production renderer.

## Deploy separately
1. Create a NEW GitHub repository named `telugu-business-storyboard-renderer-v3`.
2. Upload all files in this folder to the repository root.
3. Create a NEW Railway service from that repository. Do not alter v2.
4. Optionally set `RENDERER_API_KEY` to a new secret and `PUBLIC_BASE_URL` to the new Railway domain.
5. Deploy. Test `/health`, then `/docs`.
6. In `/docs`, open `POST /render`, click Try it out, and paste the contents of `sample_request.json` into the request body.
7. If API key protection is enabled, add header `x-renderer-key` with your secret.
8. Execute. The response gives `video_url`; open your Railway domain plus that path.

The renderer uses gTTS at request time, so Railway must have outbound internet access. Long renders may exceed request timeouts; keep the first test short.
