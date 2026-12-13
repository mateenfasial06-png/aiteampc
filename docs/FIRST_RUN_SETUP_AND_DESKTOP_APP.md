# AI Army — First-Run Setup and Desktop App Specification

## Product decision
AI Army will be delivered as a Windows desktop application, not as a public website that can remotely control the PC. The desktop app starts a local backend and opens the dashboard inside its own window. The backend remains bound to loopback and is not exposed to the LAN or internet by default.

## Target platforms
- Initial release: Windows 10/11, 64-bit.
- On first launch, detect Windows edition/build, architecture, CPU, RAM, GPU/VRAM where available, disk capacity, Python/runtime prerequisites, audio devices, and WebView runtime availability.
- Do not assume one PC's hardware profile applies to another PC. Run a fresh scan on every new installation/device.
- If the OS or hardware is unsupported, explain the limitation and do not install a model automatically.

## First-run wizard
1. Welcome: explain that AI Army runs locally on this PC and what data it can access.
2. Privacy and permissions: show read-only inventory scope separately from optional folder, browser, microphone, and desktop-control permissions.
3. PC capability scan: run the existing read-only scanner, show CPU/RAM/GPU/storage/Windows results, clearly label unavailable fields, and save a local device profile.
4. Compatibility report: recommend safe concurrency and a model class; do not download or install Ollama or a model until the user approves the selected option.
5. AI provider setup: allow optional Groq and Gemini keys to be entered directly in the desktop app. Provide four key slots per provider if configured. Mask values, validate without displaying them, and store them using Windows-protected local credential storage (DPAPI/Credential Manager). Never commit keys to Git or send them to ChatGPT.
6. Voice setup: enumerate installed Windows voices, let the user preview them, prefer a male-sounding voice where available, and let the user choose language/speed. No cloud voice is enabled by default.
7. Workspace setup: choose the local AI Army data/workspace folder; create database, logs, scan report, settings and memory folders. Keep these out of the Git repository.
8. Final review: show enabled permissions, provider status, voice selection, and startup behavior. Finish only after the user confirms.

## Subsequent launches
- Start the local backend automatically from the desktop app.
- Check the local health endpoint and show clear states: Starting, Ready, Needs setup, Provider unavailable, or Error.
- Open the dashboard in the desktop window; no manual localhost URL or browser tab should be required.
- Do not automatically rescan the entire device on every launch. Offer quick live resource refresh and a user-triggered full scan.
- Preserve the local device profile, tasks, memory, voice choice and credentials when the app is updated.
- A different PC gets its own fresh setup and local profile. No device scan or secrets are copied from another PC unless the user explicitly exports/imports an encrypted backup.

## Desktop packaging direction
- Keep the existing Python/FastAPI backend and HTML/CSS/JavaScript dashboard.
- Package a desktop shell that starts/stops the backend and hosts the dashboard locally. Preferred first implementation to evaluate: Python desktop shell using pywebview with the Windows WebView2 runtime, packaged for Windows; verify WebView2 availability during setup.
- Keep the backend bound to 127.0.0.1 and use a per-install local data directory. Add a random per-session local access token between desktop shell and backend before enabling privileged desktop operations.
- Installer must not require administrator privileges for ordinary user-level setup. Ask separately before any optional prerequisite installation or system-level change.
- Provide clean uninstall behavior; ask whether to retain or delete local user data.

## Dashboard animation and interaction direction
- Preserve the existing Hybrid Dark visual identity and responsive layout.
- Use restrained, lightweight motion: page fade/slide transitions, agent status pulse, scan progress, resource-meter transitions, message typing indicator, voice waveform while listening/speaking, and subtle success/error transitions.
- Use skeleton/loading states and explicit error states; never animate fake activity or show fabricated agent metrics.
- Respect Windows reduced-motion/accessibility preferences and provide a reduced-motion setting.
- Keep animations CSS-first and avoid heavy 3D effects or background video.

## First voice
- Use installed Windows offline speech voices first; no API key or internet is needed for the initial greeting.
- Enumerate actual installed voices and allow a preview. Prefer a male-sounding voice if one is available and suitable for the selected language. Do not hardcode a voice name because Windows editions/language packs differ.
- If no suitable male voice exists, explain that and offer the installed fallback or let the user add a voice later.
- Initial greeting after the user completes setup and presses Finish:

  "Assalam-o-Alaikum. Main MAXIMUS hoon, aapka personal AI assistant. AI Army setup complete ho gaya hai. Ab main aapke PC ki capabilities aur approved permissions ke mutabiq kaam karunga. Aapki ijazat ke baghair main koi important file delete, message send, ya system setting change nahi karunga."

- Test Urdu/Roman Urdu pronunciation on the actual installed voice. If pronunciation is poor, let the user choose an English greeting or a supported installed Urdu voice. Do not silently switch to a paid cloud voice.

## Security and consent
- Hardware inventory is read-only and excludes personal file contents.
- File access is off until the user chooses specific folders or a workspace.
- Microphone, camera, browser profiles, clipboard, and desktop control are separately permissioned.
- Never extract saved passwords, browser cookies, OTPs, private keys or hidden personal data.
- Destructive actions, software installation, external messages, public publishing, payments and financial actions require explicit confirmation.
- Show a persistent emergency-stop control and a local audit log.

## Current implementation status
This document is a design specification. The current repository does not yet contain the installer, desktop shell, first-run wizard, credential vault, voice engine, or the animation system described above. These must be implemented and tested before calling AI Army a downloadable desktop application.
