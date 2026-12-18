
import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()

BASE_URL = os.getenv(
    "LLM_BASE_URL",
    "https://freellmapi-production-09711efb.up.railway.app/v1",
).rstrip("/")

MODEL = os.getenv("LLM_MODEL", "auto")
API_KEY = os.getenv("LLM_API_KEY", "").strip()

VERSION = "3.7.0"

TELUGU_SCRIPT = re.compile(r"[\u0C00-\u0C7F]")


# --------------------------------------------------
# ROMAN TELUGU TEXT PROTECTION
# --------------------------------------------------

def _has_telugu_script(value: str) -> bool:
    return bool(TELUGU_SCRIPT.search(value))


def _safe_visible_text(
    value: Any,
    replacement: str = "Mee business",
) -> str:
    """
    Prevent Telugu Unicode characters from appearing
    in visible video text.

    This does not transliterate Telugu script.
    If Telugu characters are detected, a safe replacement
    is used instead.
    """
    text = str(value or "").strip()

    if _has_telugu_script(text):
        return replacement

    return text


def _safe_input(value: str, replacement: str) -> str:
    text = str(value or "").strip()

    if _has_telugu_script(text):
        return replacement

    return text


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class StoryboardRequest(BaseModel):
    business_name: str = Field(min_length=2, max_length=100)
    business_type: str = Field(default="local business", max_length=120)
    product_or_service: str = Field(default="", max_length=300)
    target_customer: str = Field(default="local customers", max_length=200)
    customer_problem: str = Field(default="", max_length=400)
    key_benefit: str = Field(default="", max_length=400)
    offer: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=150)

    call_to_action: str = Field(
        default="Ippude sampradinchandi",
        max_length=150,
    )

    brand_color: str = Field(default="#2878A8", max_length=7)
    language: str = Field(default="te", max_length=8)
    reel_length_seconds: int = Field(default=55, ge=35, le=75)


# --------------------------------------------------
# PREPARE BUSINESS INFORMATION
# --------------------------------------------------

def _business_info(req: StoryboardRequest) -> dict[str, str]:

    return {
        "business_name": _safe_input(
            req.business_name,
            "Mee Business",
        ),
        "business_type": _safe_input(
            req.business_type,
            "Local business",
        ),
        "product": _safe_input(
            req.product_or_service,
            "Business services",
        ) or _safe_input(req.business_type, "Business services"),
        "target": _safe_input(
            req.target_customer,
            "Local customers",
        ),
        "problem": _safe_input(
            req.customer_problem,
            "Customers need a better solution",
        ),
        "benefit": _safe_input(
            req.key_benefit,
            "Simple and reliable service",
        ),
        "offer": _safe_input(
            req.offer,
            "",
        ),
        "location": _safe_input(
            req.location,
            "",
        ),
        "cta": _safe_input(
            req.call_to_action,
            "Ippude sampradinchandi",
        ),
    }


# --------------------------------------------------
# FALLBACK STORYBOARD
# --------------------------------------------------

def _fallback(req: StoryboardRequest) -> dict[str, Any]:

    info = _business_info(req)

    name = info["business_name"]
    product = info["product"]
    business_type = info["business_type"]
    problem = info["problem"]
    benefit = info["benefit"]
    offer = info["offer"]
    place = info["location"]
    cta = info["cta"]

    location_text = f" in {place}" if place else ""

    scenes = [
        {
            "id": "scene_01",
            "type": "hook",
            "duration_seconds": 9,
            "purpose": "Grab attention with a relatable customer moment",
            "visual_prompt": (
                f"Create a detailed photorealistic editorial photograph showing a customer "
                f"discovering a need related to {product}. "
                f"Show an expressive face, natural body language, "
                f"a detailed environment{location_text}. "
                "Use an attractive foreground and background."
            ),
            "presenter_action": "presenter_turns_toward_customer_and_points",
            "camera": "slow_push_in",
            "transition": "whip_pan",
            "dialogue_te": (
                f"Mee business gurinchi customers ki telusa? "
                f"{name} tho parichayam avvandi!"
            ),
            "dialogue_voice_te": f"మీ వ్యాపారం గురించి కస్టమర్లకు తెలుసా? {name} తో పరిచయం అవ్వండి!",
            "subtitle_te": f"{name} - Mee avasaraniki oka manchi choice",
            "board": {
                "headline": name,
                "elements": [
                    {"text": business_type},
                    {"text": product},
                ],
            },
        },
        {
            "id": "scene_02",
            "type": "problem",
            "duration_seconds": 11,
            "purpose": "Show the customer's problem clearly",
            "visual_prompt": (
                f"Show a customer experiencing this problem: {problem}. "
                "Use a different composition from the opening scene. "
                "Show expressive emotions, natural gestures, "
                "and a detailed everyday environment."
            ),
            "presenter_action": "presenter_explains_with_open_hand",
            "camera": "pan_right",
            "transition": "whip_pan",
            "dialogue_te": (
                "Mee customers ee samasyani edurkontunnara? "
                f"{problem}"
            ),
            "dialogue_voice_te": f"మీ కస్టమర్లు ఈ సమస్యను ఎదుర్కొంటున్నారా? {problem}",
            "subtitle_te": problem,
            "board": {
                "headline": "Mee customers samasya",
                "elements": [
                    {"text": problem},
                ],
            },
        },
        {
            "id": "scene_03",
            "type": "solution",
            "duration_seconds": 12,
            "purpose": "Introduce the business as the solution",
            "visual_prompt": (
                f"Create a visually rich cinematic photographic reveal of {name}. "
                f"Show {product} in a believable business environment"
                f"{location_text}. "
                "Use a fresh camera composition, clear foreground, "
                "and expressive presenter gesture."
            ),
            "presenter_action": "presenter_points_to_business",
            "camera": "gentle_push_in",
            "transition": "match_cut",
            "dialogue_te": (
                f"Ee samasyaki oka manchi solution - {name}. "
                f"Meeku andinche service: {product}."
            ),
            "dialogue_voice_te": f"ఈ సమస్యకు ఒక మంచి పరిష్కారం {name}. మీకు అందించే సేవ: {product}.",
            "subtitle_te": f"{name} - Mee kosam oka solution",
            "board": {
                "headline": "Mee solution",
                "elements": [
                    {"text": name},
                    {"text": product},
                ],
            },
        },
        {
            "id": "scene_04",
            "type": "benefit",
            "duration_seconds": 12,
            "purpose": "Show a concrete customer benefit or offer",
            "visual_prompt": (
                f"Show a happy customer receiving {product}. "
                f"Visually communicate this benefit: {benefit}. "
                "Use a distinct environment, expressive characters, "
                "and a positive atmosphere. "
                "Do not show unsupported claims or fake statistics."
            ),
            "presenter_action": "presenter_smiles_and_gestures_to_benefit",
            "camera": "subtle_camera_drift",
            "transition": "match_cut",
            "dialogue_te": (
                f"{benefit}. "
                + (f"{offer}." if offer else "Mee avasaraniki tagina service.")
            ),
            "dialogue_voice_te": f"{benefit}. " + (f"{offer}." if offer else "మీ అవసరానికి తగిన సేవ."),
            "subtitle_te": benefit,
            "board": {
                "headline": "Meeku kalige prayojanam",
                "elements": (
                    [{"text": benefit}]
                    + ([{"text": offer}] if offer else [])
                ),
            },
        },
        {
            "id": "scene_05",
            "type": "cta",
            "duration_seconds": 9,
            "purpose": "Finish with a clear next step",
            "visual_prompt": (
                f"Create a bright, polished photorealistic closing scene "
                f"featuring {name}. "
                "The presenter confidently invites the viewer to act. "
                "Use a clean professional business backdrop, "
                "strong visual hierarchy, and an attractive end card."
            ),
            "presenter_action": "presenter_invites_viewer",
            "camera": "slow_push_in",
            "transition": "cinematic_fade",
            "dialogue_te": f"{cta}! {name} ni ippude sampradinchandi.",
            "dialogue_voice_te": f"{cta}! {name} ను ఇప్పుడే సంప్రదించండి.",
            "subtitle_te": cta,
            "board": {
                "headline": name,
                "elements": [
                    {"text": cta},
                ],
            },
        },
    ]

    # Native Telugu captions are intentionally shorter than narration.
    native_captions = [
        "మీ వ్యాపారాన్ని పరిచయం చేయండి",
        "కస్టమర్ల సమస్యను అర్థం చేసుకోండి",
        "మీకు సరైన పరిష్కారం",
        "సులభమైన అనుభవం",
        "ఈరోజే సంప్రదించండి",
    ]
    for scene, caption in zip(scenes, native_captions):
        scene["subtitle_native_te"] = caption

    return {
        "version": VERSION,
        "style": "photo_led_cinematic",
        "format": "1080x1920",
        "fps": 30,
        "project": {
            "business_name": name,
            "business_type": business_type,
            "product_or_service": product,
            "target_customer": info["target"],
        },
        "branding": {
            "brand_color": req.brand_color,
            "cta": cta,
            "text_color": "#FFFFFF",
        },
        "presenter": {
            "id": "main_presenter",
            "consistent": True,
        },
        "scenes": scenes,
    }


# --------------------------------------------------
# JSON EXTRACTION
# --------------------------------------------------

def _extract_json(text: str) -> dict[str, Any]:

    if not isinstance(text, str):
        raise ValueError("Model response content is not text")

    cleaned = text.strip()

    if not cleaned:
        raise ValueError("Model returned empty content")

    cleaned = re.sub(
        r"^\s*```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    cleaned = re.sub(r"\s*```\s*$", "", cleaned)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = None

    if data is None:

        start = cleaned.find("{")

        if start < 0:
            raise ValueError(
                "No JSON object found in model response: "
                + cleaned[:1200]
            )

        depth = 0
        in_string = False
        escaped = False
        end = -1

        for index in range(start, len(cleaned)):

            char = cleaned[index]

            if in_string:

                if escaped:
                    escaped = False

                elif char == "\\":
                    escaped = True

                elif char == '"':
                    in_string = False

                continue

            if char == '"':
                in_string = True

            elif char == "{":
                depth += 1

            elif char == "}":
                depth -= 1

                if depth == 0:
                    end = index
                    break

        if end < 0:
            raise ValueError(
                "Incomplete JSON object in model response: "
                + cleaned[:1200]
            )

        try:
            data = json.loads(cleaned[start:end + 1])

        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON returned by model: {exc}. "
                f"Response: {cleaned[:1200]}"
            )

    if isinstance(data, str):

        if data.strip() == cleaned:
            raise ValueError("Model returned a JSON string, not an object")

        return _extract_json(data)

    if not isinstance(data, dict):
        raise ValueError(
            f"Expected JSON object, received {type(data).__name__}"
        )

    if isinstance(data.get("storyboard"), dict):
        return data["storyboard"]

    if isinstance(data.get("data"), dict):

        nested = data["data"]

        if isinstance(nested.get("storyboard"), dict):
            return nested["storyboard"]

        if isinstance(nested.get("scenes"), list):
            return nested

    return data


# --------------------------------------------------
# NORMALISE AI STORYBOARD
# --------------------------------------------------

def _normalise(
    data: dict[str, Any],
    req: StoryboardRequest,
) -> dict[str, Any]:

    scenes = data.get("scenes")

    if not isinstance(scenes, list):
        raise ValueError("AI response does not contain a scenes list")

    if len(scenes) != 5:
        raise ValueError("AI storyboard must contain exactly five scenes")

    expected_types = [
        "hook",
        "problem",
        "solution",
        "benefit",
        "cta",
    ]

    clean_scenes = []

    for index, scene in enumerate(scenes):

        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index + 1} is invalid")

        board = scene.get("board")

        if not isinstance(board, dict):
            board = {}

        elements = board.get("elements", [])

        if not isinstance(elements, list):
            elements = []

        try:
            duration = float(scene.get("duration_seconds", 5))
        except (ValueError, TypeError):
            duration = 5

        duration = max(7, min(15, duration))

        clean_elements = []

        for item in elements[:4]:

            if isinstance(item, dict):
                raw_text = item.get("text", "")
            else:
                raw_text = item

            clean_elements.append({
                "text": _safe_visible_text(
                    raw_text,
                    "Mee kosam",
                ),
            })

        dialogue = _safe_visible_text(
            scene.get("dialogue_te", ""),
            "Mee business tho munduku vellandi!",
        )
        dialogue_voice = str(scene.get("dialogue_voice_te") or "").strip()
        if not _has_telugu_script(dialogue_voice):
            dialogue_voice = ""

        subtitle = _safe_visible_text(
            scene.get("subtitle_te", "") or dialogue,
            "Mee business tho munduku vellandi!",
        )
        subtitle_native = str(scene.get("subtitle_native_te") or "").strip()
        if not _has_telugu_script(subtitle_native):
            subtitle_native = ""

        headline = _safe_visible_text(
            board.get("headline", ""),
            "Mee Business",
        )

        clean_scenes.append({
            "id": f"scene_{index + 1:02d}",
            "type": expected_types[index],
            "duration_seconds": duration,
            "purpose": str(scene.get("purpose") or ""),
            "visual_prompt": str(scene.get("visual_prompt") or ""),
            "presenter_action": str(
                scene.get("presenter_action")
                or "presenter_explains"
            ),
            "camera": str(
                scene.get("camera") or "slow_push_in"
            ),
            "transition": str(
                scene.get("transition") or "whip_pan"
            ),
            "dialogue_te": dialogue,
            "dialogue_voice_te": dialogue_voice,
            "subtitle_te": subtitle,
            "subtitle_native_te": subtitle_native,
            "board": {
                "headline": headline,
                "elements": clean_elements,
            },
        })

    target_total = int(req.reel_length_seconds)
    raw_total = sum(item["duration_seconds"] for item in clean_scenes) or 1
    for item in clean_scenes:
        item["duration_seconds"] = max(
            7, min(15, round(item["duration_seconds"] * target_total / raw_total))
        )

    info = _business_info(req)

    return {
        "version": VERSION,
        "target_duration_seconds": target_total,
        "style": "photo_led_cinematic",
        "format": "1080x1920",
        "fps": 30,
        "project": {
            "business_name": info["business_name"],
            "business_type": info["business_type"],
            "product_or_service": info["product"],
            "target_customer": info["target"],
        },
        "branding": {
            "brand_color": req.brand_color,
            "cta": info["cta"],
            "text_color": "#FFFFFF",
        },
        "presenter": {
            "id": "main_presenter",
            "consistent": True,
        },
        "scenes": clean_scenes,
    }


# --------------------------------------------------
# FREE LLM API REQUEST
# --------------------------------------------------

def _ask_model(req: StoryboardRequest) -> dict[str, Any]:

    info = _business_info(req)

    prompt = f"""
You are an expert advertising creative director,
professional commercial film director, and Roman Telugu scriptwriter.

Create EXACTLY FIVE scenes in this order:

1. hook
2. problem
3. solution
4. benefit
5. cta

LANGUAGE REQUIREMENTS - VERY IMPORTANT:

- All dialogue_te must be natural Roman Telugu for visible text.
- All dialogue_voice_te must contain the same spoken narration in natural Telugu Unicode script, not transliteration, for the Telugu neural voice.
- All subtitle_te must be natural Roman Telugu.
- Every scene must also include subtitle_native_te: a short, accurate Telugu Unicode caption (not the full spoken paragraph), ideally 3–8 words.
- Keep subtitle_native_te faithful to the scene's spoken Telugu line; do not invent new claims.
- All board.headline text must be natural Roman Telugu.
- All board.elements text must be natural Roman Telugu.
- Use English letters only for all visible video text.
- NEVER use Telugu Unicode script characters.
- Do not use Telugu script even for names or headings.
- Keep visual_prompt in English.
- Keep purpose and presenter_action in English.
- Use conversational Telugu written using English letters.
- Keep sentences conversational, natural, and easy to pronounce.
- Write a complete 50-60 second promotional narration, not a 15-second teaser.
- Use natural pauses between ideas and do not rush the spoken lines.

Roman Telugu examples:

"Mee business ni online lo grow cheyyandi!"
"Customers ki ippudu oka manchi solution undi."
"Mana service tho mee pani easy avuthundi."
"Ippude mammalni sampradinchandi."

CINEMATIC PHOTO STORY REQUIREMENTS:

- Use real-world photorealistic commercial photography, never cartoon/vector art.
- Create a polished professional business advertisement.
- Use authentic people, real locations, natural expressions, documentary-style commercial photography.
- Do not use a recurring cartoon presenter. Prioritize real customers, staff, products and locations.
- Give every scene a different composition.
- Show clear character actions and emotions.
- Describe a cinematic live-action shot with subject, environment, lighting, lens, composition and movement; never design a slide.
- Use interesting foreground and background details.
- Use a strong visual focal point in every scene.
- Avoid repeating the same layout in every scene.
- Make the visuals suitable for a vertical mobile video.
- Do not invent business claims, prices, statistics, or guarantees.

SCENE DIRECTION:

HOOK:
Create an attention-grabbing opening.
Show a relatable customer situation.

PROBLEM:
Show the customer's real problem.
Use a different environment and composition.

SOLUTION:
Introduce the business as a possible solution.
Show the product or service clearly.

BENEFIT:
Show a believable customer benefit.
Use positive expressions and a distinct composition.

CTA:
Create an attractive final advertisement scene.
Make the next action clear.

PRESENTER ACTION:

Use meaningful actions such as:
- presenter_turns_toward_customer_and_points
- presenter_explains_with_open_hand
- presenter_points_to_business
- presenter_smiles_and_gestures_to_benefit
- presenter_invites_viewer

CAMERA:

Use suitable camera directions such as:
- slow_push_in
- pan_right
- gentle_push_in
- subtle_camera_drift
- slow_pull_out

TRANSITIONS:

Use film-style transitions such as:
- whip_pan
- whip_pan
- match_cut
- match_cut
- cinematic_fade

OUTPUT REQUIREMENTS:

- Return one valid JSON object only.
- Do not use Markdown code fences.
- Do not write explanations before or after JSON.
- Include exactly five scenes.
- Every scene must include all required fields.
- Aim for a total reel length of {req.reel_length_seconds} seconds.
- Give each scene enough time for complete spoken narration, normally 8-14 seconds.
- Each duration must be between 7 and 15 seconds.
- Board elements must be short.
- Keep all visible text in Roman Telugu.
- Do not put Telugu-script text anywhere in the JSON.

JSON STRUCTURE:

{{
  "scenes": [
    {{
      "id": "scene_01",
      "type": "hook",
      "duration_seconds": 4,
      "purpose": "Grab attention with a relatable customer moment",
      "visual_prompt": "Detailed English illustration description",
      "presenter_action": "presenter_turns_toward_customer_and_points",
      "camera": "slow_push_in",
      "transition": "whip_pan",
      "dialogue_te": "Mee business ni customers ki parichayam cheyyandi!",
      "subtitle_te": "Mee business - Mee success",
      "subtitle_native_te": "మీ వ్యాపారాన్ని పరిచయం చేయండి",
      "board": {{
        "headline": "Mee Business",
        "elements": [
          {{"text": "Manchi service"}},
          {{"text": "Mee kosam"}}
        ]
      }}
    }}
  ]
}}

BUSINESS INFORMATION:

Business name: {info["business_name"]}
Business type: {info["business_type"]}
Product or service: {info["product"]}
Target customer: {info["target"]}
Customer problem: {info["problem"]}
Main benefit: {info["benefit"]}
Offer: {info["offer"]}
Location: {info["location"]}
Call to action: {info["cta"]}

Language: Roman Telugu
Visible text alphabet: English letters only
Visual style: Illustrated storytelling
Video format: 1080x1920 vertical advertisement
Target reel duration: {req.reel_length_seconds} seconds
"""

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional Roman Telugu advertising "
                    "scriptwriter and storyboard director. "
                    "All visible text must use Roman Telugu with English "
                    "letters only. The dialogue_voice_te field must use "
                    "native Telugu Unicode script for speech synthesis. "
                    "Return valid JSON only."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "temperature": 0.7,
    }

    encoded_payload = json.dumps(
        payload,
        ensure_ascii=False,
    ).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"

    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=encoded_payload,
        headers=headers,
        method="POST",
    )

    with urllib.request.urlopen(
        request,
        timeout=60,
    ) as response:

        response_text = response.read().decode(
            "utf-8",
            errors="replace",
        )

    result = json.loads(response_text)

    if not isinstance(result, dict):
        raise ValueError("FreeLLMAPI returned an invalid response")

    choices = result.get("choices")

    if not isinstance(choices, list) or not choices:
        raise ValueError(
            "FreeLLMAPI response has no choices: "
            + response_text[:1000]
        )

    first_choice = choices[0]

    if not isinstance(first_choice, dict):
        raise ValueError("Invalid model choice format")

    message = first_choice.get("message", {})

    if not isinstance(message, dict):
        raise ValueError("Model response has no valid message")

    content = message.get("content")

    if isinstance(content, list):

        content = "".join(
            str(part.get("text", ""))
            for part in content
            if isinstance(part, dict)
        )

    if not isinstance(content, str) or not content.strip():
        raise ValueError(
            "Model returned empty content. "
            f"Response: {str(message)[:1000]}"
        )

    return _extract_json(content)


# --------------------------------------------------
# STORYBOARD API ENDPOINT
# --------------------------------------------------

@router.post("/storyboard")
def create_storyboard(req: StoryboardRequest):

    try:

        generated = _ask_model(req)
        storyboard = _normalise(generated, req)

        return {
            "ok": True,
            "source": "ai",
            "storyboard": storyboard,
        }

    except urllib.error.HTTPError as exc:

        error_body = exc.read().decode(
            "utf-8",
            errors="replace",
        )[:1000]

        return {
            "ok": True,
            "source": "fallback",
            "warning": (
                f"FreeLLMAPI HTTP {exc.code}: {error_body}"
            ),
            "storyboard": _fallback(req),
        }

    except urllib.error.URLError as exc:

        return {
            "ok": True,
            "source": "fallback",
            "warning": (
                f"FreeLLMAPI connection error: {str(exc)[:500]}"
            ),
            "storyboard": _fallback(req),
        }

    except Exception as exc:

        return {
            "ok": True,
            "source": "fallback",
            "warning": (
                f"{type(exc).__name__}: {str(exc)[:1200]}"
            ),
            "storyboard": _fallback(req),
        }
