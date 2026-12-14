# AI Army — Local PC Quick Start

## First run

1. Download or clone this repository to a folder on your Windows 10/11 PC.
2. Install Python 3.11 or newer and enable the Python Launcher (\`py\`).
3. Double-click \`START_AI_ARMY.bat\`.
4. The launcher creates a project-local \`.venv\`, installs backend requirements, starts the API and dashboard on loopback only, then opens the dashboard.
5. Open **AI Core & Settings**. Paste one Groq key into Groq Key Slot 1 and choose **Save securely**. The app sends it to the local backend, which stores it through the Windows OS credential vault via Python keyring.
6. Press **Test Groq**. A successful response confirms the local backend, saved credential, internet connection, model name and provider API are working together.
7. Select Groq and Key 1 in MAXIMUS Chat and send a short test message. Repeat for Gemini if desired.

## Stop

Double-click \`STOP_AI_ARMY.bat\`. This stops the services started by the launcher.

## Local addresses and security

- Dashboard: \`http://127.0.0.1:5500\`
- API: \`http://127.0.0.1:8000\`
- Both servers bind to \`127.0.0.1\`; they are not exposed to the local Wi-Fi network.
- The Vercel hosted preview is view-only for provider credentials and chat. Never paste secrets into the hosted preview.
- API keys are not written to this repository, browser local storage, or the dashboard source.
- Do not share screenshots that reveal API keys. The key input clears after a successful save.
- The first setup requires internet to install Python packages and contact the selected provider.
- The launcher is a local-browser milestone, not yet a packaged native desktop installer.

## Troubleshooting

- If Python is missing, install Python 3.11+ and enable the Python Launcher, then run the BAT file again.
- If port 8000 or 5500 is already in use, close the other service/application using that port and retry.
- Backend logs: \`data\\logs\\backend.err.log\` and \`data\\logs\\backend.out.log\`.
- Dashboard logs: \`data\\logs\\dashboard.err.log\` and \`data\\logs\\dashboard.out.log\`.
- If provider testing fails, verify the key in the provider dashboard, model availability, account limits and internet access. Never paste the key into chat or GitHub.
