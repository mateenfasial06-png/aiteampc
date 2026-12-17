from __future__ import annotations

import json
from urllib.request import Request, urlopen

import keyring
from core.models.routing import resolve_model_route
from core.models.execution import model_request_slot

SERVICE = "AIArmy.Local.ProviderKeys"
PROVIDERS = {"groq", "gemini"}

def _account(provider: str, slot: int) -> str:
    if provider not in PROVIDERS:
        raise ValueError("Provider must be groq or gemini.")
    if slot not in range(1, 5):
        raise ValueError("Key slot must be between 1 and 4.")
    return f"{provider}.slot{slot}"

def save_provider_key(provider: str, slot: int, api_key: str) -> None:
    value = api_key.strip()
    if not value:
        raise ValueError("API key cannot be blank.")
    keyring.set_password(SERVICE, _account(provider, slot), value)

def _get_key(provider: str, slot: int) -> str:
    value = keyring.get_password(SERVICE, _account(provider, slot))
    if not value:
        raise ValueError(f"No {provider} key is saved in slot {slot}.")
    return value

def provider_status(provider: str) -> dict:
    slots = {str(n): bool(keyring.get_password(SERVICE, _account(provider, n))) for n in range(1, 5)}
    return {"provider": provider, "configured": sum(slots.values()), "slots": slots}

def _request(url: str, headers: dict, body: dict, timeout: int = 35) -> dict:
    request = Request(url, data=json.dumps(body).encode("utf-8"), headers={**headers, "Content-Type": "application/json"}, method="POST")
    with model_request_slot(timeout):
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

def _reply(
    provider: str,
    key: str,
    model: str,
    message: str,
    system: str | None = None,
    history: list[dict[str, str]] | None = None,
    max_output_tokens: int = 4096,
    timeout: int = 35,
) -> str:
    system = system or "You are a helpful assistant in the AI Army. Be truthful and ask before external actions."
    history = history or []
    if provider == "groq":
        messages = [{"role": "system", "content": system}]
        messages.extend(
            {"role": item["role"], "content": item["content"]}
            for item in history if item.get("role") in {"user", "assistant"}
        )
        messages.append({"role": "user", "content": message})
        data = _request(
            "https://api.groq.com/openai/v1/chat/completions",
            {"Authorization": f"Bearer {key}"},
            {"model": model, "messages": messages, "temperature": 0.4, "max_tokens": max_output_tokens},
            timeout=timeout,
        )
        return data["choices"][0]["message"]["content"]
    if provider == "gemini":
        contents = [
            {
                "role": "user" if item["role"] == "user" else "model",
                "parts": [{"text": item["content"]}],
            }
            for item in history if item.get("role") in {"user", "assistant"}
        ]
        contents.append({"role": "user", "parts": [{"text": message}]})
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        data = _request(
            url, {},
            {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
             "generationConfig": {"maxOutputTokens": max_output_tokens}},
            timeout=timeout,
        )
        return data["candidates"][0]["content"]["parts"][0]["text"]
    raise ValueError("Provider must be groq or gemini.")


def analyze_image(provider: str, slot: int, model: str, prompt: str, image_base64: str) -> str:
    """Analyze a user-captured image with Gemini vision; never performs desktop actions."""
    import base64
    import binascii

    if provider != "gemini":
        raise ValueError("Visual screenshot analysis currently requires Gemini.")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2000:
        raise ValueError("Analysis prompt must contain 1-2000 characters.")
    if not isinstance(image_base64, str) or len(image_base64) > 8_000_000:
        raise ValueError("Screenshot payload is too large.")
    try:
        raw = base64.b64decode(image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Screenshot is not valid base64.") from exc
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Only PNG screenshots are accepted.")
    if len(raw) > 5_000_000:
        raise ValueError("Screenshot must be 5 MB or smaller.")

    route = resolve_model_route("vision", provider)
    key = _get_key("gemini", slot)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    instruction = (
        "You are a visual UI observer. Analyze only the supplied screenshot. "
        "Return concise JSON with keys summary and targets. targets must be an array "
        "of at most 12 objects with label, purpose, x_percent and y_percent. "
        "Coordinates are percentages from the top-left of the full image. "
        "Only identify clearly visible controls; if uncertain, omit them. "
        "Never infer hidden page content, credentials, passwords, OTPs, or private data. "
        "Do not instruct automatic actions. The user must verify every target."
    )
    data = _request(url, {}, {
        "systemInstruction": {"parts": [{"text": instruction}]},
        "contents": [{"role": "user", "parts": [
            {"text": prompt.strip()},
            {"inline_data": {"mime_type": "image/png", "data": image_base64}},
        ]}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json",
                             "maxOutputTokens": route["max_output_tokens"]},
    }, timeout=route["timeout_seconds"])
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("targets", []), list):
            raise ValueError("Invalid visual analysis structure.")
        targets = []
        for item in parsed.get("targets", [])[:12]:
            if not isinstance(item, dict):
                continue
            label = str(item.get("label", "")).strip()[:80]
            purpose = str(item.get("purpose", "")).strip()[:160]
            try:
                x = float(item.get("x_percent"))
                y = float(item.get("y_percent"))
            except (TypeError, ValueError):
                continue
            if label and 0 <= x <= 100 and 0 <= y <= 100:
                targets.append({
                    "label": label, "purpose": purpose,
                    "x_percent": round(x, 2), "y_percent": round(y, 2),
                })
        return json.dumps({
            "summary": str(parsed.get("summary", "Visual page analysis completed."))[:1000],
            "targets": targets,
        }, ensure_ascii=False)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError("Gemini did not return valid structured visual targets.") from exc


def test_provider(provider: str, model: str, slot: int = 1) -> dict:
    route = resolve_model_route("conversation", provider)
    reply = _reply(
        provider, _get_key(provider, slot), model,
        "Reply with exactly: AI Army connection test successful.",
        max_output_tokens=route["max_output_tokens"], timeout=route["timeout_seconds"],
    )
    return {"ok": True, "message": reply[:180]}

def chat_completion(
    provider: str,
    slot: int,
    model: str,
    message: str,
    agent_id: str,
    skill_context: str | None = None,
    history: list[dict[str, str]] | None = None,
    task_type: str = "conversation",
) -> str:
    route = resolve_model_route(task_type, provider)
    system = skill_context or f"You are {agent_id.upper()}, a specialist in the AI Army. Respect approval boundaries."
    return _reply(
        provider, _get_key(provider, slot), model, message, system, history,
        max_output_tokens=route["max_output_tokens"], timeout=route["timeout_seconds"],
    )
