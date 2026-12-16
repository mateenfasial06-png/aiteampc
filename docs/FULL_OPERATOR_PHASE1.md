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
- No autonomous AI action planner, application launcher, file editor, VS Code project workflow or browser automation is implemented yet.
- Screen capture is displayed in the local dashboard and is not uploaded by this feature.
- This is a first control primitive, not yet a full autonomous computer-use agent.

## Next phases

1. Enumerate installed applications, start-menu shortcuts, IDEs, runtimes and browser versions with a read-only inventory.
2. Add an allowlisted application launcher and active-window awareness.
3. Add VS Code workspace selection, project file reading/editing, terminal task execution and test verification.
4. Add browser control for user-authorized workflows and manual upload/deploy steps.
5. Add the agent planner that translates a natural-language task into observable, reversible desktop actions and verifies each step.

Do not enable public/LAN access. Keep the local backend on loopback.
