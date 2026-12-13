# Free-First AI API and Voice Plan

## Design principle
Local-first, optional cloud fallback, transparent usage limits. "Free" never means unlimited or guaranteed to remain free.

## Text intelligence
### Primary local option: Ollama
- Use a single local model endpoint shared by all nine agent profiles.
- No API key is required for local inference.
- Model size and quantization are selected only after the PC Scanner report is reviewed.
- Local inference is unavailable while the PC is off or the runtime is stopped.

### Optional cloud fallback: Gemini Developer API
- Use only models and quotas currently offered on the provider's free tier.
- Track requests, errors, rate limits, and estimated usage.
- Never send PC inventory, private files, credentials, or personal memory by default.
- Show a clear notice that free-tier data handling may differ from paid plans; user must review current provider terms before enabling.
- Handle quota exhaustion with backoff and local fallback; never silently switch to a paid tier.

## Speech input
- Preferred: local Faster-Whisper, initially CPU/int8 if hardware supports it.
- Test English, Urdu, and Roman Urdu recognition quality before selecting a default.
- Do not upload audio unless the user explicitly enables a cloud speech provider.

## Speech output
- First inspect available Windows offline voices and select a male-sounding voice where available.
- Evaluate a maintained local TTS engine (Piper successor project) only after checking current maintenance, Windows compatibility, model license, and voice license.
- Optional hosted fallback: ElevenLabs free plan, subject to current credit limits and account terms. Never represent it as unlimited.
- Each agent has a distinct speaking style; actual voice identity/selection depends on installed voice availability.

## Provider controls
- Settings page lists provider, local/cloud status, current quota/usage where exposed, last error, and fallback order.
- No automatic paid upgrade, billing activation, or subscription.
- Store API keys only in local environment/OS-protected credential storage; never commit them or request them in chat.
- Add timeout, retry with exponential backoff, rate-limit handling, and provider health checks.

## Implementation sequence
1. PC scan and resource profile.
2. Ollama adapter with model selection deferred until scan.
3. Provider usage and error ledger.
4. Local speech input prototype.
5. Windows voice output prototype.
6. Optional cloud providers only after explicit user authorization and terms review.
