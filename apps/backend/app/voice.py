"""Push-to-talk speech transcription and local Windows speech output."""
from __future__ import annotations

import base64
import binascii
import os
import io
import wave
import subprocess
import threading
from urllib.request import Request, urlopen

from .providers import _get_key
from core.models.execution import model_request_slot

_MAX_AUDIO_BYTES = 8_000_000
_speech_lock = threading.RLock()
_speech_process: subprocess.Popen | None = None


def _decode_audio(audio_base64: str) -> bytes:
    if not isinstance(audio_base64, str) or len(audio_base64) > 11_000_000:
        raise ValueError("Audio payload is too large.")
    try:
        raw = base64.b64decode(audio_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Audio payload must be valid base64.") from exc
    if not 44 <= len(raw) <= _MAX_AUDIO_BYTES:
        raise ValueError("Audio must be between 44 bytes and 8 MB.")
    if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError("Only WAV audio is currently supported.")
    try:
        with wave.open(io.BytesIO(raw), "rb") as audio:
            duration = audio.getnframes() / max(audio.getframerate(), 1)
            if audio.getcomptype() != "NONE":
                raise ValueError("WAV audio must use uncompressed PCM.")
            if not 8000 <= audio.getframerate() <= 48000:
                raise ValueError("Audio sample rate must be between 8 kHz and 48 kHz.")
            if audio.getnchannels() not in {1, 2} or audio.getsampwidth() not in {1, 2, 3, 4}:
                raise ValueError("Audio must be mono/stereo PCM with a supported sample width.")
            if not 0 < duration <= 60:
                raise ValueError("Push-to-talk clips must be no longer than 60 seconds.")
    except (wave.Error, EOFError) as exc:
        raise ValueError("Audio WAV container is malformed or unsupported.") from exc
    return raw


def transcribe_audio(audio_base64: str, provider: str = "groq", slot: int = 1,
                     model: str = "whisper-large-v3-turbo", language: str | None = None) -> dict:
    """Transcribe a short user-recorded WAV clip; audio is not persisted locally."""
    if provider != "groq":
        raise ValueError("Speech transcription currently supports configured Groq Whisper only.")
    if model not in {"whisper-large-v3-turbo", "whisper-large-v3"}:
        raise ValueError("Unsupported transcription model.")
    if language is not None and (len(language) > 12 or not language.replace("-", "").isalpha()):
        raise ValueError("Language must be a short language code.")
    raw = _decode_audio(audio_base64)
    key = _get_key(provider, slot)
    boundary = "----AIArmyVoiceBoundary7MA4YWxkTrZu0gW"
    chunks = []
    fields = [("model", model.encode("utf-8")), ("response_format", b"json")]
    if language:
        fields.append(("language", language.encode("ascii")))
    for name, value in fields:
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
            value, b"\r\n",
        ])
    chunks.extend([
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="file"; filename="push-to-talk.wav"\r\n'.encode(),
        b"Content-Type: audio/wav\r\n\r\n", raw, b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ])
    request = Request(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        data=b"".join(chunks),
        headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with model_request_slot(45):
        with urlopen(request, timeout=45) as response:
            import json
            result = json.loads(response.read().decode("utf-8"))
    transcript = result.get("text")
    if not isinstance(transcript, str) or not transcript.strip():
        raise RuntimeError("Speech provider returned no transcript.")
    return {"text": transcript.strip()[:8000], "provider": provider, "model": model,
            "audio_saved": False, "requires_user_review": True}


def list_installed_voices() -> dict:
    """List installed Windows SAPI voices without installing or changing anything."""
    if os.name != "nt":
        raise RuntimeError("Installed speech voices are available on Windows only.")
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$items=@($s.GetInstalledVoices() | ForEach-Object { "
        "[PSCustomObject]@{name=$_.VoiceInfo.Name;gender=[string]$_.VoiceInfo.Gender;culture=$_.VoiceInfo.Culture.Name} "
        "}); $s.Dispose(); ConvertTo-Json -InputObject $items -Compress"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=10,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        raise RuntimeError("Could not enumerate installed Windows speech voices.")
    import json
    try:
        items = json.loads(result.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise RuntimeError("Windows speech voice list was not valid JSON.") from exc
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        raise RuntimeError("Windows speech voice list has an invalid shape.")
    return {"voices": [
        {"name": str(item.get("name", ""))[:100], "gender": str(item.get("gender", ""))[:20],
         "culture": str(item.get("culture", ""))[:20]}
        for item in items if isinstance(item, dict) and item.get("name")
    ], "preferred_gender": "Male when installed; otherwise Windows default."}


def speak_text(text: str, voice_name: str | None = None) -> dict:
    """Speak text locally with Windows SAPI; text is not sent to a hosted TTS service."""
    global _speech_process
    if os.name != "nt":
        raise RuntimeError("Local speech output currently requires Windows 10 or later.")
    if not isinstance(text, str) or not text.strip() or len(text) > 4000:
        raise ValueError("Speech text must contain 1-4000 characters.")
    if voice_name and (len(voice_name) > 80 or any(ord(ch) < 32 for ch in voice_name)):
        raise ValueError("Invalid voice name.")
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    voice_encoded = base64.b64encode((voice_name or "").encode("utf-8")).decode("ascii")
    script = (
        "$ErrorActionPreference='Stop'; "
        "$text=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" + encoded + "')); "
        "$voice=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" + voice_encoded + "')); "
        "Add-Type -AssemblyName System.Speech; "
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "if($voice){$v=$s.GetInstalledVoices() | Where-Object {$_.VoiceInfo.Name -eq $voice} | Select-Object -First 1; "
        "if(-not $v){throw 'Requested voice is not installed.'}; $s.SelectVoice($voice)} "
        "else {$m=$s.GetInstalledVoices() | Where-Object {$_.VoiceInfo.Gender -eq 'Male'} | Select-Object -First 1; "
        "if($m){$s.SelectVoice($m.VoiceInfo.Name)}}; "
        "$s.Speak($text); $s.Dispose()"
    )
    with _speech_lock:
        if _speech_process and _speech_process.poll() is None:
            raise RuntimeError("Speech output is already running.")
        _speech_process = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        process = _speech_process
    try:
        _, stderr = process.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        process.terminate()
        raise RuntimeError("Speech output exceeded the 60-second safety limit.")
    if process.returncode != 0:
        message = (stderr or b"").decode("utf-8", errors="replace")[:300]
        raise RuntimeError("Windows speech output failed: " + message)
    return {"spoken": True, "engine": "Windows SAPI", "local_only": True}


def stop_speech() -> dict:
    global _speech_process
    with _speech_lock:
        process = _speech_process
        if process and process.poll() is None:
            process.terminate()
            _speech_process = None
            return {"stopped": True}
        _speech_process = None
    return {"stopped": False, "message": "No speech output was running."}
