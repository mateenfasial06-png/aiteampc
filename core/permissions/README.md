# Permissions and approvals

`PolicyEngine` enforces a fail-closed agent allowlist and global Emergency Stop. `ApprovalGate` issues short-lived, single-use tickets bound to the exact tool name, action, arguments, agent and task. The approval ticket must be issued only by an authenticated UI/API handler after an explicit user decision.

Do not pass a boolean such as `approved=True` from model output. Do not reuse a ticket after one execution attempt. External sends, publishing, purchases, account/security changes, installs, destructive edits and financial operations remain protected; prohibited credential extraction and security bypass remain denied.
