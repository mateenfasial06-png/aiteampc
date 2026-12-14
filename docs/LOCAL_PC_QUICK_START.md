# AI Army — Local PC Quick Start

## One-time setup

1. Download the complete ZIP from the repository and extract it.
2. Open the extracted root folder (the folder containing main.py) in VS Code.
3. Install Python 3.11+ and the Microsoft Python extension in VS Code.
4. Open main.py. Use the Run Python File button, or press F5 and select “AI Army — Run main.py”.
5. On first run, main.py creates the local .venv and installs:
   - requirements.txt: backend packages and Windows speech output (pyttsx3).
   - requirements-voice.txt: speech recognition packages (faster-whisper and sounddevice).
6. Allow the install to finish. Do not close VS Code during installation.
7. The app starts the local API and dashboard and opens the dashboard in your browser.

## Every later launch

Open the same project folder and press F5 → “AI Army — Run main.py” (or Run Python File on main.py). Dependencies are checked using a local requirements fingerprint and are not reinstalled unless the files change.

## Voice notes

The speech modules are installed by setup. A speech recognition model is a separate model file and may need downloading on first use; it is not bundled into the GitHub ZIP. Available Windows offline voices depend on the voices installed in Windows. The current dashboard does not yet expose the completed voice interaction workflow; voice runtime integration is still in development.

## Configure AI

Open AI Core & Settings in the local dashboard. Enter a Groq API key in Slot 1 and choose Save securely, then test the connection. The key is stored using the OS credential vault; it is not saved in GitHub, browser local storage, or chat. Never paste keys into ChatGPT or commit them.

## Local addresses

- Dashboard: http://127.0.0.1:5500
- API health: http://127.0.0.1:8000/api/v1/health
- Logs: data/logs/backend.log and data/logs/dashboard.log

Both services bind to 127.0.0.1 and are not exposed to the local Wi-Fi network.

## Current limitations

This milestone provides one-file startup and dependency setup. The animated first-run wizard, preferred-name profile, automatic first-run PC scan, full software inventory, completed voice UI/agent voices, complete agent orchestration, PC operator and native desktop installer are still under development. The PC scanner collects a read-only hardware/OS snapshot plus up to 500 registered Windows applications (name, version and publisher only). Portable apps may be missed. It does not read personal files.
