# AXEL GitHub Read-only Connection

This connection is configured from the AI Army dashboard on the user's own PC.

## Create a fine-grained token

1. In GitHub, open Settings → Developer settings → Personal access tokens → Fine-grained tokens.
2. Create a token limited to the specific repository AXEL should inspect.
3. Grant **Contents: Read-only** and **Metadata: Read-only** only.
4. Do not grant Contents: Read and write, Actions write, Administration, Secrets, or workflow permissions for this milestone.
5. Copy the token once. Do not paste it into ChatGPT, a source file, GitHub, or a chat message.

## Connect locally

1. Start AI Army with `python main.py`.
2. Open System Integrations → GitHub Read-only Access.
3. Paste the token into the password field and choose Save securely.
4. Choose Test connection. The UI should show the GitHub account login.
5. Enter an owner and repository and choose Inspect repository.

The token is stored through the operating-system credential vault via Python keyring. The dashboard does not store it in browser local storage. The local API only uses GitHub GET requests in this milestone.

## Current scope and limits

- Can test the GitHub identity and read repository metadata / directory listings.
- Cannot read file contents through this UI yet.
- Cannot create branches, edit files, commit, push, open pull requests, or change settings.
- The GitHub connection available inside ChatGPT is separate from this local PC connection.
- Keep the backend bound to localhost. Do not expose it to a LAN or public network.
