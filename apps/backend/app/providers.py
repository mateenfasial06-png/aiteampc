from __future__ import annotations

import json
from urllib.request import Request, urlopen

import keyring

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

def _request(url: str, headers: dict, body: dict) -> dict:
    request = Request(url, data=json.dumps(body).encode("utf-8"), headers={**headers, "Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=35) as response:
        return json.loads(response.read().decode("utf-8"))

def _reply(provider: str, key: str, model: str, message: str, system: str | None = None) -> str:
    system = system or "You are a helpful assistant in the AI Army. Be truthful and ask before external actions."
    if provider == "groq":
        data = _request("https://api.groq.com/openai/v1/chat/completions", {"Authorization": f"Bearer {key}"}, {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": message}], "temperature": 0.4})
        return data["choices"][0]["message"]["content"]
    if provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        data = _request(url, {}, {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"parts": [{"text": message}]}]})
        return data["candidates"][0]["content"]["parts"][0]["text"]
    raise ValueError("Provider must be groq or gemini.")

def test_provider(provider: str, model: str, slot: int = 1) -> dict:
    reply = _reply(provider, _get_key(provider, slot), model, "Reply with exactly: AI Army connection test successful.")
    return {"ok": True, "message": reply[:180]}

def chat_completion(provider: str, slot: int, model: str, message: str, agent_id: str, skill_context: str | None = None) -> str:
    system = skill_context or f"You are {agent_id.upper()}, a specialist in the AI Army. Respect approval boundaries."
    return _reply(provider, _get_key(provider, slot), model, message, system)
