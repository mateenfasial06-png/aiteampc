from __future__ import annotations

import app.providers as providers


def test_groq_chat_completion_sends_prior_turns(monkeypatch):
    captured = {}
    monkeypatch.setattr(providers, "_get_key", lambda provider, slot: "fake-key")

    def fake_request(url, headers, body):
        captured.update(url=url, headers=headers, body=body)
        return {"choices": [{"message": {"content": "next answer"}}]}

    monkeypatch.setattr(providers, "_request", fake_request)
    result = providers.chat_completion(
        "groq", 1, "test-model", "What next?", "maximus",
        skill_context="MAXIMUS system prompt",
        history=[
            {"role": "user", "content": "I have a project."},
            {"role": "assistant", "content": "Tell me more."},
        ],
    )
    assert result == "next answer"
    assert [item["role"] for item in captured["body"]["messages"]] == [
        "system", "user", "assistant", "user"
    ]
    assert captured["body"]["messages"][1]["content"] == "I have a project."
    assert captured["body"]["messages"][-1]["content"] == "What next?"


def test_gemini_chat_completion_maps_assistant_history_to_model_role(monkeypatch):
    captured = {}
    monkeypatch.setattr(providers, "_get_key", lambda provider, slot: "fake-key")

    def fake_request(url, headers, body):
        captured.update(url=url, headers=headers, body=body)
        return {"candidates": [{"content": {"parts": [{"text": "next answer"}]}}]}

    monkeypatch.setattr(providers, "_request", fake_request)
    result = providers.chat_completion(
        "gemini", 1, "test-model", "Continue.", "maximus",
        history=[
            {"role": "user", "content": "Hello."},
            {"role": "assistant", "content": "Hi."},
        ],
    )
    assert result == "next answer"
    assert [item["role"] for item in captured["body"]["contents"]] == [
        "user", "model", "user"
    ]
    assert captured["body"]["contents"][1]["parts"][0]["text"] == "Hi."
