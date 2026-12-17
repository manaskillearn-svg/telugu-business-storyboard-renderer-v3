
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

VERSION = "3.3.1"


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
        default="మరిన్ని వివరాలకు సంప్రదించండి",
        max_length=150,
    )
    brand_color: str = Field(default="#2878A8", max_length=7)
    language: str = Field(default="te", max_length=8)


# --------------------------------------------------
# FALLBACK STORYBOARD
# --------------------------------------------------

def _fallback(req: StoryboardRequest) -> dict[str, Any]:
    name = req.business_name.strip()
    product = req.product_or_service.strip() or req.business_type
    problem = (
        req.customer_problem.strip()
        or "సరైన సేవను కనుగొనడంలో కస్టమర్ ఇబ్బంది పడుతున్నారు"
    )
    benefit = (
        req.key_benefit.strip()
        or "నమ్మకమైన సేవ, సులభమైన అనుభవం"
    )
    offer = req.offer.strip()
    place = (
        f" — {req.location.strip()}"
        if req.location.strip()
        else ""
    )

    scenes = [
        {
            "id": "scene_01",
            "type": "hook",
            "duration_seconds": 4,
            "purpose": "Grab attention with a relatable customer moment",
            "visual_prompt": (
                f"Illustrated customer noticing a need related to {product}. "
                f"Expressive face, detailed everyday environment{place}."
            ),
            "presenter_action": "presenter_turns_toward_customer_and_points",
            "camera": "slow_push_in",
            "transition": "quick_illustrated_reveal",
            "dialogue_te": f"{name} గురించి మీకు తెలుసా?",
            "subtitle_te": f"{name} — మీ అవసరానికి సరైన ఎంపిక",
            "board": {
                "headline": name,
                "elements": [
                    {"text": req.business_type},
                    {"text": product},
                ],
            },
        },
        {
            "id": "scene_02",
            "type": "problem",
            "duration_seconds": 5,
            "purpose": "Show the customer's problem clearly",
            "visual_prompt": (
                f"Illustrated customer experiencing this problem: {problem}. "
                "Detailed environment, expressive emotions, clear storytelling."
            ),
            "presenter_action": "presenter_explains_with_open_hand",
            "camera": "pan_right",
            "transition": "soft_wipe",
            "dialogue_te": problem,
            "subtitle_te": problem,
            "board": {
                "headline": "మీ సమస్య ఏమిటి?",
                "elements": [{"text": problem}],
            },
        },
        {
            "id": "scene_03",
            "type": "solution",
            "duration_seconds": 5,
            "purpose": "Introduce the business as the solution",
            "visual_prompt": (
                f"Warm illustrated reveal of {name}, showing {product} "
                f"in a believable business environment{place}."
            ),
            "presenter_action": "presenter_points_to_business",
            "camera": "gentle_push_in",
            "transition": "illustrated_pop",
            "dialogue_te": f"దీనికి పరిష్కారం — {name}.",
            "subtitle_te": f"పరిష్కారం: {name}",
            "board": {
                "headline": name,
                "elements": [
                    {"text": product},
                    {"text": req.location or "మీకు అందుబాటులో"},
                ],
            },
        },
        {
            "id": "scene_04",
            "type": "benefit",
            "duration_seconds": 5,
            "purpose": "Show a concrete customer benefit or offer",
            "visual_prompt": (
                f"Illustrated happy customer receiving {product}. "
                f"Show the benefit: {benefit}. "
                "Use a distinct composition and environment."
            ),
            "presenter_action": "presenter_smiles_and_gestures_to_benefit",
            "camera": "subtle_camera_drift",
            "transition": "match_cut",
            "dialogue_te": benefit + (f". {offer}" if offer else "."),
            "subtitle_te": benefit,
            "board": {
                "headline": "మీకు కలిగే ప్రయోజనం",
                "elements": (
                    [{"text": benefit}]
                    + ([{"text": offer}] if offer else [])
                ),
            },
        },
        {
            "id": "scene_05",
            "type": "cta",
            "duration_seconds": 4,
            "purpose": "Finish with a clear next step",
            "visual_prompt": (
                f"Bright illustrated closing scene featuring {name}. "
                "Presenter invites the viewer to take action. "
                "Clean professional business backdrop."
            ),
            "presenter_action": "presenter_invites_viewer",
            "camera": "slow_push_in",
            "transition": "clean_end_card",
            "dialogue_te": req.call_to_action,
            "subtitle_te": req.call_to_action,
            "board": {
                "headline": name,
                "elements": [
                    {"text": req.call_to_action},
                ],
            },
        },
    ]

    return {
        "version": VERSION,
        "style": "illustrated_storytelling",
        "format": "1080x1920",
        "fps": 30,
        "project": {
            "business_name": name,
            "business_type": req.business_type,
            "product_or_service": product,
            "target_customer": req.target_customer,
        },
        "branding": {
            "brand_color": req.brand_color,
            "cta": req.call_to_action,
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

    # Remove Markdown code fences.
    cleaned = re.sub(
        r"^\s*```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s*```\s*$", "", cleaned)

    # First attempt: entire response is JSON.
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = None

    # Second attempt: find a JSON object inside surrounding text.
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

    # Handle a JSON-encoded string containing another JSON object.
    if isinstance(data, str):
        if data.strip() == cleaned:
            raise ValueError("Model returned a JSON string, not an object")
        return _extract_json(data)

    if not isinstance(data, dict):
        raise ValueError(
            f"Expected JSON object, received {type(data).__name__}. "
            f"Response: {cleaned[:1200]}"
        )

    # Handle common wrapper formats.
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

    if not 3 <= len(scenes) <= 7:
        raise ValueError("AI storyboard must contain 3 to 7 scenes")

    clean_scenes = []

    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            continue

        board = scene.get("board")

        if not isinstance(board, dict):
            board = {
                "headline": str(scene.get("purpose", "")),
                "elements": [],
            }

        elements = board.get("elements", [])

        if not isinstance(elements, list):
            elements = []

        try:
            duration = float(scene.get("duration_seconds", 5))
        except (ValueError, TypeError):
            duration = 5

        duration = max(3, min(8, duration))

        clean_elements = []

        for item in elements[:4]:
            if isinstance(item, dict):
                clean_elements.append({
                    "text": str(item.get("text", "")),
                })
            else:
                clean_elements.append({
                    "text": str(item),
                })

        clean_scenes.append({
            "id": str(
                scene.get("id")
                or f"scene_{index + 1:02d}"
            ),
            "type": str(scene.get("type") or "story"),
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
                scene.get("transition") or "soft_wipe"
            ),
            "dialogue_te": str(
                scene.get("dialogue_te") or ""
            ),
            "subtitle_te": str(
                scene.get("subtitle_te")
                or scene.get("dialogue_te")
                or ""
            ),
            "board": {
                "headline": str(board.get("headline") or ""),
                "elements": clean_elements,
            },
        })

    if len(clean_scenes) < 3:
        raise ValueError(
            "AI storyboard contained fewer than 3 valid scenes"
        )

    return {
        "version": VERSION,
        "style": "illustrated_storytelling",
        "format": "1080x1920",
        "fps": 30,
        "project": {
            "business_name": req.business_name.strip(),
            "business_type": req.business_type,
            "product_or_service": (
                req.product_or_service or req.business_type
            ),
            "target_customer": req.target_customer,
        },
        "branding": {
            "brand_color": req.brand_color,
            "cta": req.call_to_action,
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

    prompt = f"""
You are directing a professional illustrated Telugu business advertisement.

Create EXACTLY FIVE scenes in this order:
1. hook
2. problem
3. solution
4. benefit
5. cta

OUTPUT REQUIREMENTS:
- Return one valid JSON object only.
- Do not use Markdown code fences.
- Do not write explanations before or after JSON.
- All dialogue_te and subtitle_te must be natural Telugu.
- Do not leave English sentences untranslated.
- Keep Telugu sentences short and conversational.
- Do not invent business claims, prices or guarantees.
- Use illustrated storytelling, not stick figures.
- Use expressive characters and detailed environments.
- Every scene must have a different composition.
- Maintain one consistent presenter character.
- Describe visual actions, not static presentation slides.
- Use clear, specific visual prompts.

JSON STRUCTURE:
{{
  "scenes": [
    {{
      "id": "scene_01",
      "type": "hook",
      "duration_seconds": 4,
      "purpose": "Scene purpose",
      "visual_prompt": "Detailed illustration description",
      "presenter_action": "presenter action",
      "camera": "slow_push_in",
      "transition": "quick_illustrated_reveal",
      "dialogue_te": "సహజమైన తెలుగు మాటలు",
      "subtitle_te": "తెలుగు సబ్‌టైటిల్",
      "board": {{
        "headline": "చిన్న శీర్షిక",
        "elements": [
          {{"text": "చిన్న వాక్యం"}}
        ]
      }}
    }}
  ]
}}

Each duration must be between 3 and 8 seconds.
Each scene must include all required fields.
Board elements must be short.

BUSINESS INFORMATION:
Business name: {req.business_name}
Business type: {req.business_type}
Product or service: {req.product_or_service}
Target customer: {req.target_customer}
Customer problem: {req.customer_problem}
Main benefit: {req.key_benefit}
Offer: {req.offer}
Location: {req.location}
Call to action: {req.call_to_action}

Language: Telugu
Visual style: Illustrated storytelling
Video format: 1080x1920 vertical advertisement
"""

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional Telugu advertising "
                    "scriptwriter and storyboard director. "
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
