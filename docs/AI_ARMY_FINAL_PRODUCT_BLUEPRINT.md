# AI Army — Final Product and Interaction Blueprint

**Status:** Approved product direction and implementation specification. This document describes the target product; it is not a claim that every feature is already implemented.

## 1. Product promise

AI Army is a local-first, voice-first personal AI operating system for the user's Windows PC. The user downloads the repository, opens the project in VS Code, runs `python main.py`, completes a guided first-run setup, and then works with MAXIMUS through voice or text.

The application must be honest about capability: an agent is only shown as Working when a real task is running; integrations are only Connected after a successful connection check; hardware details are only shown when actually detected. No fake live metrics, fake agent activity, or simulated success.

## 2. First launch and simple start

Target first-run developer experience:
1. User downloads/clones the GitHub repository and opens its root folder in VS Code.
2. User runs `python main.py` from the VS Code terminal. A later packaged build may offer a desktop shortcut, but this is not required for the first developer release.
3. The bootstrap checks Python version, OS, architecture, required packages, local data directory, and whether the local service port is available. It must not silently install system software or require administrator access.
4. If prerequisites are missing, show one clear explanation and a safe command or guided install. Create a project virtual environment and install pinned requirements only after the user confirms or the setup policy explicitly allows the project-local install.
5. Start the local backend bound to 127.0.0.1 only, then open the first-run wizard in the desktop/webview window or local browser fallback.
6. Subsequent runs detect completed setup and open the MAXIMUS home directly. Setup can be reopened from Settings.

Do not require the user to remember multiple server commands. Do not expose the backend to the LAN or internet by default.

## 3. First-run wizard — exact conversation

The wizard is step-based, has progress indication, back/continue controls, clear skip options where safe, and spoken prompts when voice is available. All prompts remain visible as text as well.

### Screen A — Welcome
MAXIMUS says:
"Assalam-o-Alaikum. Main MAXIMUS hoon. Chaliye aapki AI Army ka setup shuru karte hain. Main aapko har step par guide karunga."

Show local-first privacy summary and Continue.

### Screen B — What should I call you?
Prompt: "Main aapko kya bulaun?"
- Text input and optional speech answer.
- Save preferred display name locally.
- Allow edit later.
- Never infer the name from Windows account or GitHub profile.

### Screen C — First AI provider
Prompt: "Ab apni Groq API key yahan enter karein. Ye key sirf is PC par secure local credential storage mein save hogi."
- Masked key field, show/hide control, Save and Test.
- Never echo the key in voice, logs, chat, crash reports, or UI after saving.
- Store in Windows Credential Manager/DPAPI-backed keyring where available.
- Never put real keys in .env committed to Git. If a local .env fallback is ever supported, it must be gitignored, permission-restricted where possible, and clearly explained; credential vault remains preferred.
- Allow Skip and continue in limited setup mode, but explain AI chat will not work until a provider is configured.
- Later, add optional Gemini and additional slots through Settings. Multiple keys are for redundancy, not quota multiplication or rate-limit evasion.

### Screen D — Permission choices
Separate permissions into clear scopes:
- Read-only hardware/software inventory.
- User-selected project/workspace folders.
- Browser automation.
- Microphone and speaker.
- Desktop/application control.
- External account integrations.
Default to minimum access. Explain and ask separately. Do not crawl personal file contents, browser passwords/cookies, OTPs, private keys, or unrelated folders.

### Screen E — First PC capability scan
Start only after user presses Scan. Provide real progress states and cancel option. Collect only supported metadata:
- Windows edition/build, architecture, CPU model/cores.
- Total/available RAM.
- GPU names and VRAM where reliably available.
- Disk volume capacity and free space.
- Python/runtime versions and relevant developer tools.
- Audio input/output device names and installed speech voices where supported.
- Display information and relevant runtime availability where supported.
- Installed application inventory only after a separately explained permission/choice; do not inspect application private data.
- Mark unavailable/permission-denied fields explicitly. Never invent temperatures, VRAM, installed software, or hardware capabilities.
Save report locally and provide a readable summary. Do not upload the scan.

### Screen F — Capability report and plan
MAXIMUS summarizes actual scan results, resource limits, missing prerequisites, model options, voice availability, and recommended next actions. It asks:
"Ye mera recommended setup plan hai. Kya main approved steps start karun?"
User may approve all safe project-local steps or approve individually. Installing models, software, drivers, changing Windows settings, or administrator actions always require separate approval.

### Screen G — Voice selection
- Enumerate voices actually installed on the PC.
- Prefer a suitable male-sounding voice where available; do not hardcode a voice name or guarantee gender/quality from metadata.
- Preview a short sample in selected language.
- Configure language, speed, and volume.
- Test Roman Urdu/Urdu pronunciation. Offer English or another installed language if pronunciation is poor.
- Offline installed Windows voice is the initial fallback; no paid/cloud voice silently enabled.
- Microphone permission must be explicitly granted. Provide text-only fallback.

### Screen H — Finish
Show the user's chosen name, provider test status, PC scan summary, selected voice, permissions, and local data folder.
On Finish, MAXIMUS says:
"Assalam-o-Alaikum. Main MAXIMUS hoon, aapka personal AI assistant. AI Army setup complete ho gaya hai. Ab main aapke PC ki capabilities aur approved permissions ke mutabiq kaam karunga. Aapki ijazat ke baghair main koi important file delete, message send, ya system setting change nahi karunga."

## 4. Main home and workspace

### Main home
- Quiet, uncluttered screen: animated MAXIMUS core/orb in the centre.
- No dashboard sidebar, cards, settings panels, or busy text on the default home.
- Minimal microphone/listening affordance and clear keyboard/text fallback; microphone activation must follow browser/OS permission rules.
- Small connection/health state may be revealed on demand, not as visual clutter.
- User says "Open workspace" or selects a workspace action to enter full workspace.

### Workspace
- Two primary panes: text conversation and voice conversation/control area.
- Agent/team dock near bottom centre: all nine agents visible, each with a distinct identity mark and accent colour. Selected agent grows slightly and receives a clear active outline.
- Selecting an agent opens that agent's own conversation and task history.
- Resource monitor and task progress are available in a compact status area.
- Workspace includes task list, approvals, files/project context, and activity history without overcrowding the main home.

## 5. Animation system — final motion language

Use CSS-first, GPU-friendly transforms and opacity. Avoid heavy 3D engines, WebGL scenes, video backgrounds, constant high-frequency effects, and animation that consumes CPU while idle. Default to subtle motion; user can set Motion: Full / Reduced / Off. Respect OS reduced-motion preference.

### MAXIMUS core
- Idle: slow, low-amplitude breathing glow; no rapid pulsing.
- Listening: ring expands gently in response to actual microphone/listening state; waveform reflects real audio level only if measured.
- Thinking: a few orbiting light particles or rotating segmented ring, low frame rate.
- Speaking: waveform/pulse synchronized to audio playback progress where supported; never animate when silent.
- Error/offline: calm amber/red state with concise explanation; no alarming flashing.

### Agents
- Idle: static identity mark with muted accent.
- Working: small animated progress arc/pulse only while a task is executing.
- Waiting for approval: amber outline and a still, readable approval marker.
- Completed: brief success sweep, then return to idle.
- Error: red status mark and retry/inspect action.
- Off: dimmed, no animation.
- Selected: icon grows approximately 1.1–1.2x with glow and focus outline; animate with short ease transition.
- Each agent has its own symbol, accent colour, voice preference, persona, skills and workspace.

### Workspace and controls
- Page/panel transition: 140–220 ms opacity + small translate.
- Message arrival: short fade/slide; typing indicator only while a real response is pending.
- Voice: listening/speaking visualizer tied to actual audio state; microphone denied/offline state shown plainly.
- Task queue: real progress only where measurable; otherwise use named states such as Queued, Running, Waiting, Completed, Failed.
- PC scan: determinate progress only if scanner exposes it; otherwise use honest indeterminate progress and stage labels.
- Resource meters: animate between actual sampled values; no fabricated numbers.
- Toasts: short entrance/exit, not blocking.
- Success/error: subtle border/icon transition; no celebratory loops.
- Loading skeletons only for real pending data.
- Keyboard focus and reduced-motion behavior must remain accessible.

## 6. Voice-first interaction contract

MAXIMUS supports both speech and text. Every spoken prompt is also visible in text; every answer can be spoken when TTS is available. The user can interrupt/cancel speech. If STT/TTS is unavailable, the system continues in text mode and explains why.

### Conversation behavior
1. Listen only after an explicit user activation or a clearly enabled wake/listening mode. Do not silently record continuously.
2. Transcribe the user's words and show the transcript for correction.
3. Detect intent and whether required information is missing.
4. If information is missing, ask one clear question at a time, speak it aloud, and show it on screen.
5. Summarize the task, target files/apps, boundaries, and expected result before meaningful execution.
6. For safe in-scope work, proceed within approved permissions and resource limits.
7. For protected actions, pause and ask for approval.
8. Report what actually changed, files/commit identifiers, test results, and any remaining failures.

### Example
User: "MAXIMUS, AI Army ka UI change karo."
MAXIMUS: "Bilkul. Aap kis hissa ko change karwana chahte hain — main home, agent dock, ya workspace?"
User: "Agent dock."
MAXIMUS: "Samajh gaya. Main pehle current code inspect karunga, phir proposed changes dikhaunga. Kya main AI Army project folder mein changes kar sakta hoon?"
User approves.
MAXIMUS/FALCON route the task to AXEL. AXEL inspects, edits, runs checks, and returns a diff and result. MAXIMUS reports honestly.

### Voice safety
- Never treat speech recognition uncertainty as confirmation for high-impact actions.
- Require explicit on-screen confirmation for sending messages, publishing, purchases, payments, deleting important files, installing software, changing system/security settings, or account permissions.
- Voice approval may be used only for low-risk actions with clear read-back; high-impact actions require an unambiguous confirmation step.
- No wake-word feature until privacy, false activation, and OS permission behavior are tested.

## 7. Nine agents and orchestration

All agents use male identities and male-sounding voices where suitable voices are available:
- MAXIMUS — Personal assistant and user-facing voice.
- FALCON — Task commander and verifier.
- BLAZE — Approved PC/browser operator.
- ARES — Research and fact checking.
- TITAN — Financial analysis only; no autonomous trades or transfers.
- AXEL — Coding, repository work, testing and debugging.
- HUNTER — Lead research and CRM preparation; external outreach requires approval.
- NOLAN — Design, creative and marketing.
- ORION — Integrations, setup and permission health.

Use one shared model/runtime where practical, with role-specific system instructions and scoped tools/memory. Do not start nine heavy models. FALCON uses a bounded task queue, timeouts, retry limits, concurrency controls and evidence-based verification. Agent profiles must not be presented as active LLM workers until their runtime exists.

## 8. PC operations and coding autonomy

The user can ask MAXIMUS to:
- Inspect and explain the approved project.
- Propose and implement UI/code changes in the selected workspace.
- Run tests, lint, syntax checks and builds.
- Create backups or version-control commits.
- Open VS Code or a chosen application when the OS automation layer is implemented and permission is granted.
- Inspect approved folders and files.
- Prepare plans for software installation or system configuration.

Before execution, show the target scope and impact. Keep edits inside the selected workspace by default. Create a diff/backup before modifying existing files. Run tests after changes. If tests fail, explain and offer safe repair; never hide a failure. Never silently modify the AI Army's own permission policy, secret storage, security controls, or emergency stop.

## 9. Data, memory, credentials and security

- Keep database, logs, scans, settings, memory and credentials in a local data directory outside tracked source files.
- Use SQLite with versioned migrations and backups.
- Memory is user-approved, editable, scoped, attributable, and deletable. Secrets and sensitive personal data must not be saved as ordinary memory.
- Use Windows Credential Manager/DPAPI-backed keyring for provider keys. Never show or log secrets.
- Keep backend bound to 127.0.0.1; add per-session local access token before privileged desktop operations.
- Add local audit trail for tool calls, file changes, approvals, and task outcomes.
- Emergency stop must stop queued/running automation and remain fail-closed.
- No remote PC control from the Android app is part of this release.

## 10. Implementation sequence and release gates

1. Build `main.py` bootstrap and first-run wizard; validate fresh install and repeat launch.
2. Complete secure profile, provider setup, local data directories, and migrations.
3. Expand read-only PC scanner and real hardware capability report.
4. Build MAXIMUS minimal home, animation state machine, workspace shell, and accessibility settings.
5. Implement STT/TTS adapters, voice selection, prompt read-aloud, transcript correction, and interruption.
6. Implement real MAXIMUS conversation history and FALCON task orchestration.
7. Connect all nine agent profiles to scoped prompts, tools, memory and task states.
8. Implement safe workspace file operations, code editing, test execution, diffs, backups and approval gates.
9. Add integrations one at a time through supported APIs/OAuth and explicit user authorization.
10. Add scheduling, reports, monitoring, backups and recovery.
11. Build Windows packaging only after developer-mode setup is reliable.
12. Run fresh-PC, permission, voice, accessibility, resource, security and end-to-end tests.

A milestone is complete only after tests and a reproducible run prove it. A design specification, CI pass, or hosted UI preview does not mean the feature is already operational.
