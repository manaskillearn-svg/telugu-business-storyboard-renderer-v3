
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

MODEL = os.getenv("LLM_MODEL", "freellmapi/auto")
API_KEY = os.getenv("LLM_API_KEY", "").strip()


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


def _fallback(req: StoryboardRequest) -> dict[str, Any]:
    name = req.business_name.strip()
    product = req.product_or_service.strip() or req.business_type
    problem = (
        req.customer_problem.strip()
        or "సరైన సేవను కనుగొనడంలో కస్టమర్ ఇబ్బంది పడుతున్నారు"
    )
    benefit = req.key_benefit.strip() or "నమ్మకమైన సేవ, సులభమైన అనుభవం"
    offer = req.offer.strip()
    place = f" — {req.location.strip()}" if req.location.strip() else ""

    scenes = [
        {
            "id": "scene_01",
            "type": "hook",
            "duration_seconds": 4,
            "purpose": "Grab attention with a relatable customer moment",
            "visual_prompt": (
                f"Illustrated local customer noticing a need related to "
                f"{product}; expressive face, clear shop environment{place}"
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
                f"Illustrated customer experiencing this problem: {problem}; "
                "detailed everyday setting, readable visual storytelling"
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
                f"in a believable business environment{place}"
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
                f"Illustrated happy customer receiving {product}; "
                f"show the benefit: {benefit}; "
                "use a distinct scene composition"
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
                f"Bright illustrated closing scene featuring {name}, "
                "presenter inviting the viewer to take action, "
                "clean business backdrop"
            ),
            "presenter_action": "presenter_invites_viewer",
            "camera": "slow_push_in",
            "transition": "clean_end_card",
            "dialogue_te": req.call_to_action,
            "subtitle_te": req.call_to_action,
            "board": {
                "headline": name,
                "elements": [{"text": req.call_to_action}],
            },
        },
    ]

    return {
        "version": "3.3.0",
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


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")

        if start < 0 or end <= start:
            raise ValueError("Model did not return a JSON object")

        data = json.loads(cleaned[start:end + 1])

    if not isinstance(data, dict):
        raise ValueError("Storyboard must be a JSON object")

    return data


def _normalise(
    data: dict[str, Any],
    req: StoryboardRequest,
) -> dict[str, Any]:
    scenes = data.get("scenes")

    if not isinstance(scenes, list) or not 3 <= len(scenes) <= 7:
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

        clean_scenes.append({
            "id": str(scene.get("id") or f"scene_{index + 1:02d}"),
            "type": str(scene.get("type") or "story"),
            "duration_seconds": max(3, min(8, duration)),
            "purpose": str(scene.get("purpose") or ""),
            "visual_prompt": str(scene.get("visual_prompt") or ""),
            "presenter_action": str(
                scene.get("presenter_action") or "presenter_explains"
            ),
            "camera": str(scene.get("camera") or "slow_push_in"),
            "transition": str(scene.get("transition") or "soft_wipe"),
            "dialogue_te": str(scene.get("dialogue_te") or ""),
            "subtitle_te": str(
                scene.get("subtitle_te")
                or scene.get("dialogue_te")
                or ""
            ),
            "board": {
                "headline": str(board.get("headline") or ""),
                "elements": [
                    {
                        "text": (
                            str(item.get("text", ""))
                            if isinstance(item, dict)
                            else str(item)
                        )
                    }
                    for item in elements[:4]
                ],
            },
        })

    if len(clean_scenes) < 3:
        raise ValueError(
            "AI storyboard contained fewer than 3 valid scenes"
        )

    return {
        "version": "3.3.0",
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


def _ask_model(req: StoryboardRequest) -> dict[str, Any]:
    prompt = f"""
Create a polished Telugu vertical business advertisement storyboard.

Return ONLY valid JSON. No markdown and no explanation.

Use exactly 5 scenes in this order:
hook, problem, solution, benefit, cta.

The visual direction is illustrated storytelling:
- Expressive illustrated people.
- Specific business environments.
- Distinct compositions and actions in every scene.
- Consistent main presenter.
- No stick figures.
- Do not describe a static slide deck.

Write natural, concise Telugu dialogue_te and subtitle_te.

Make each scene render-compatible and include:
id, type, duration_seconds, purpose, visual_prompt,
presenter_action, camera, transition, dialogue_te,
subtitle_te, board: {{headline, elements:[{{text}}]}}.

Each duration must be 3 to 8 seconds.
Keep board elements short.

Business details:
Business: {req.business_name}
Type: {req.business_type}
Product/service: {req.product_or_service}
Target customer: {req.target_customer}
Customer problem: {req.customer_problem}
Main benefit: {req.key_benefit}
Offer: {req.offer}
Location: {req.location}
Call to action: {req.call_to_action}
"""

    payload = json.dumps({
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an expert Telugu ad scriptwriter "
                    "and storyboard director. Output valid JSON only."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "temperature": 0.7,
    }).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
    }

    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"

    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=payload,
        headers=headers,
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.loads(response.read().decode("utf-8"))

    content = result["choices"][0]["message"]["content"]

    if isinstance(content, list):
        content = "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict)
        )

    return _extract_json(str(content))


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

    except Exception as exc:
        return {
            "ok": True,
            "source": "fallback",
            "warning": (
                f"{type(exc).__name__}: {str(exc)[:500]}"
            ),
            "storyboard": _fallback(req),
        }
