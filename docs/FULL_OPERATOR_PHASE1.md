# Full Operator Mode — Phase 1

## What is implemented

The local Windows dashboard now has a **PC Operator** page with an opt-in desktop-control session.

- Screen capture to the local dashboard.
- Mouse movement, left/right click and double-click.
- Scroll up/down.
- English/ASCII keyboard typing.
- A restricted set of single keys and shortcuts.
- An explicit Enable / Disable control.
- Emergency Stop disables the desktop operator.
- PyAutoGUI failsafe remains enabled: moving the pointer to the top-left screen corner aborts an in-progress PyAutoGUI action.
- Backend binds to 127.0.0.1 only. No remote-control listener is opened.

The desktop operator is disabled every time the backend starts. The owner must enable it from the local PC Operator page. The hosted dashboard preview cannot control a PC.

## First run

1. Download the latest ZIP from the repository and extract it.
2. Open the project folder in VS Code.
3. Run `python main.py`.
4. On the dependency prompt, approve installation of the updated runtime requirements. PyAutoGUI is installed into the private `.venv`.
5. Open the local dashboard and choose **PC Operator**.
6. Choose **Enable full operator**, then **Capture screen**.
7. Test mouse movement on an empty area and type harmless text into Notepad before using a development project.
8. Use **Disable operator** or the global Emergency Stop whenever needed.

## Safety and limitations in Phase 1

- Use only on the user's own Windows PC and while the user is present.
- Keep password managers, banking sessions, OTP screens and private messages closed during screen capture and operation.
- This phase does not read passwords, browser cookies, OTPs or credential stores.
- Text typing currently accepts ASCII only. Unicode/Urdu typing is not implemented yet.
- No arbitrary shell or PowerShell command endpoint exists.
- No autonomous AI action planner, project file editor, terminal task runner or browser automation is implemented yet.
- A separate Universal Coding panel can discover supported IDEs/editors from PATH and Windows Start Menu shortcuts, then launch only a scanned editor. This is a limited allowlist, not a full inventory of every installed or portable app.
- Screen capture is displayed in the local dashboard and is not uploaded by this feature.
- This is a first control primitive, not yet a full autonomous computer-use agent.

## Universal coding editor milestone

The local dashboard now includes a **Scan coding apps** action. It checks known IDE/editor commands on PATH and matching Windows Start Menu shortcuts, including Visual Studio Code, Visual Studio, Cursor, Windsurf, JetBrains IDEs, Android Studio, Sublime Text, Notepad++, Zed, OpenCode CLI, Aider CLI and Claude Code CLI. The scanner is read-only. Launch is limited to an editor ID returned by the scanner; the API never accepts an arbitrary executable path or shell command. The owner confirms each launch in the dashboard.

The Project Manager page now opens a native Windows folder picker. After the owner selects a project folder, the dashboard can list a bounded file inventory and preview approved UTF-8 text files. The first phase is read-only: hidden/generated folders, symbolic links, `.env` files and secret-like files are blocked; previews are capped at 200 KB per file. The selected folder is held in memory and must be selected again after restarting the backend.

This first discovery pass may miss portable applications, custom installations without Start Menu shortcuts, and tools not in the allowlist. It does not claim to enumerate every application installed on Windows.

## Next phases

1. Expand read-only PC inventory for development runtimes, browsers and additional IDEs, while keeping a clear incomplete-inventory warning.
2. Add editor-neutral, user-approved code editing with backups and change review.
3. Add an allowlisted terminal task runner and test verification (not limited to VS Code).
4. Add visible browser control for user-authorized GitHub/Vercel workflows and manual upload/deploy steps; no app API tokens or connectors.
5. Add the agent planner that translates natural-language tasks into observable, reversible desktop actions and verifies each step.

Do not enable public/LAN access. Keep the local backend on loopback.
