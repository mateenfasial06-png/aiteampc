# AI Army — Model and Resource Strategy

**Approved defaults:** Groq preferred hosted primary; Gemini supported secondary; optional local model only after hardware scan; one concurrent model task initially.

## 1. Model routing objectives

Select a model based on task capability, output requirements, context length, image/audio support, availability, privacy, latency, quota, cost and local resource headroom. Agent identity does not pin a dedicated model. The shared model manager selects an available route per task.

## 2. Provider roles

### Groq
Preferred hosted inference route when the configured model supports the task and the account quota/rate limits permit it. Use for text reasoning, planning, coding assistance and structured outputs as compatible with the chosen model.

### Gemini
Supported secondary provider and visual analysis route when the selected model/API supports image input and structured responses. Use as fallback or specialist route only when available and configured.

### Local model
Optional privacy/offline route. Do not pick a model size until a read-only hardware scan confirms CPU, RAM, GPU, VRAM, disk and runtime compatibility. Local inference may be disabled on low-resource hardware.

Provider names are routing preferences, not a promise of free quotas, availability, model capability or permanent API compatibility. Re-check provider model IDs and limits during implementation.

## 3. Task routing classes

| Task class | Preferred route | Fallback |
|---|---|---|
| Short conversation | Low-latency text model | Secondary hosted model |
| Complex planning | Strong structured-output model | Alternate provider; split task |
| Coding/reasoning | Best compatible coding/reasoning model | Secondary provider |
| Research synthesis | Model with adequate context; source evidence supplied | Split into bounded chunks |
| Screenshot vision | Gemini vision-capable model if configured | Human-readable screenshot/manual review |
| Structured extraction | Model with reliable schema output | Retry once with validation prompt, then fail |
| Sensitive local context | Local model if hardware supports | Ask user before sending to hosted provider |
| Offline task | Local model only | Explain unavailable if no local model |

## 4. Resource policy

- Default max concurrent model tasks: 1.
- Bounded queue and per-task token/context budgets.
- Explicit connect/read timeouts and limited retries.
- No unbounded recursive agent delegation.
- Each task has maximum steps, wall-clock duration and output size.
- Avoid loading multiple local models simultaneously.
- Monitor RAM, CPU, GPU/VRAM and disk before/while local inference.
- Pause or reject local inference when available memory is below configured safety headroom.
- No synthetic load tests or stress tests on the user's PC without permission.

## 5. Fallback and failure policy

1. Detect provider unavailable, quota/rate limit, timeout, invalid response or unsupported modality.
2. Retry only transient errors, with a small bounded count and backoff.
3. Check whether an alternate configured provider supports the same task and data classification.
4. Do not send sensitive content to another provider without an allowed privacy route.
5. Validate fallback output against the original output schema.
6. Preserve provider/model ID, latency, token usage when available, error and fallback reason.
7. If no compatible route remains, stop and report the limitation. Never fabricate a completed result.

## 6. Credentials and privacy

- Store API keys in Windows Credential Manager/keyring.
- Never commit keys to Git, YAML, SQLite, logs or memory.
- Redact provider errors that echo secret material.
- User must configure providers explicitly.
- Clearly indicate when task content is sent to a hosted model.
- Local-first memory does not mean model inference is local; hosted inference sends request content to that provider.

## 7. Hardware discovery before local model selection

Read-only scan:
- Windows edition/build and architecture.
- CPU model, core/thread counts and supported instruction sets where safely available.
- Total/available RAM.
- GPU model, dedicated/shared VRAM and driver details.
- Free disk and target model storage.
- Existing Python/runtime and supported acceleration.
- Current resource headroom.

Only after scan compare compatible model sizes/quantisations and speech engines. No automatic installation or Windows setting change.

## 8. Voice model strategy

Voice remains push-to-talk by default. Evaluate STT/TTS after hardware scan and current compatibility checks. Prefer a suitable male-sounding voice when available, but always provide text input/output fallback. Microphone activation must be visible and user-initiated. Speech playback must be interruptible where the selected engine permits.

## 9. Acceptance criteria

Model manager is complete when provider configuration is validated, secrets are stored securely, routing is explainable, fallback is bounded, structured outputs are validated, privacy constraints are enforced, resource budgets are measured and provider failures are reported honestly.
