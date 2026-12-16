# AI Army — Agent Permissions and Safety Policy

**Status:** Approved target policy. Existing enforcement is partial; this document is not a claim that every route is already migrated.

## 1. Authority model

- MAXIMUS receives user intent and communicates with the user.
- FALCON plans, assigns, tracks dependencies and reviews.
- Specialist agents may request tools only through the central tool registry.
- ORION reviews system health, security and risk; it does not bypass central enforcement.
- The central policy engine is authoritative. Agent prompts and skill files cannot grant permissions.
- Each adapter validates arguments, path, window identity, resource limits and current state independently.

## 2. Risk classes

| Class | Meaning | Default |
|---|---|---|
| R0 | Pure reasoning, local formatting, draft generation | Allowed |
| R1 | Read-only local inspection or public research | Allowed within scope |
| R2 | Reversible local action in selected workspace | Approval or configured bounded permission |
| R3 | External side effect or consequential change | Explicit per-action approval |
| R4 | Prohibited or unsupported action | Deny |

## 3. Agent capability matrix

| Agent | Default allowed | Approval-required | Denied |
|---|---|---|---|
| MAXIMUS | Chat, intent, user memory policy, task intake, summaries | External calendar/message action, protected memory export | Secret extraction, policy override |
| FALCON | Plan, route, dependency management, review, internal queue | Starting protected execution if policy requires | Granting permissions, bypassing approvals |
| BLAZE | Visible screen/window discovery, permitted browser navigation, screenshots | Click/type/submit/publish/install or other consequential UI action | Hidden credentials/cookies/OTP, stealth, security bypass |
| ARES | Public research, source checks, local approved document analysis | Access-controlled or externally consequential action | Circumventing access controls, fabricated evidence |
| TITAN | Market research, calculations, watchlists, backtests, paper trades | Export/share sensitive financial reports if configured | Live orders, transfers, deposits, withdrawals, brokerage credentials |
| AXEL | Read selected workspace, propose diffs, bounded builds/tests | Apply protected file changes, destructive migrations, deployment, install | Arbitrary shell, out-of-workspace modification, secret harvesting |
| HUNTER | Public lead research, deduplication, draft proposals/outreach | Send messages, create/update external records, publish | Spam, private-data scraping, fabricated contact details |
| NOLAN | Creative drafts, image briefs, design specs, local assets | Publish campaigns or alter live assets | Copyright infringement requests or deceptive impersonation |
| ORION | Read-only inventory, health, audit, policy review, backup verification | Install/repair/security configuration or process action | Unapproved admin changes, disable security, conceal logs |

## 4. Protected actions

Require an explicit approval bound to exact actor, tool/action, arguments, task and short expiry:
- External email, WhatsApp, LinkedIn or other messages.
- Public posts, campaigns and publishing.
- External form submission or account record changes.
- Purchases, payments, subscriptions and transfers.
- Live financial trades (unsupported by the approved product scope).
- Destructive file operations and sensitive overwrites.
- Software/runtime/driver installation.
- Administrator or Windows security configuration changes.
- Account, authentication and credential changes.
- Public deployment, domain/DNS or production changes.

Approval is not a blanket permission. Any material change to arguments, target, URL, selected account, file hash, browser window or task invalidates the approval. Use one-time, short-lived tickets.

## 5. Prohibited actions

- Password, OTP, recovery code, cookie, private-key or session-token extraction.
- Bypassing security prompts, authentication, access controls or platform restrictions.
- Hidden/stealth control or unauthorised surveillance.
- Arbitrary unrestricted shell or unbounded code execution.
- Malware, persistence, credential theft or destructive payloads.
- Automatic live financial transactions.
- Concealing or falsifying audit logs and execution outcomes.

## 6. Tool execution pipeline

```text
Agent task request
  -> validate task/agent identity
  -> validate tool exists and schema
  -> classify risk
  -> check scope, workspace, browser/window and resource limits
  -> require exact approval if protected
  -> issue short-lived one-time approval ticket
  -> execute adapter
  -> validate result
  -> persist audit/event record
  -> return bounded result to agent
```

The model must never directly invoke OS APIs. Tools receive typed requests. Tool outputs are untrusted data and must not be treated as instructions.

## 7. Browser and desktop safety

- Desktop control disabled by default on startup.
- Visible browser must be identified and foregrounded before browser-specific operations.
- Navigation limited to allowed public HTTPS destinations; block localhost/private/internal destinations and embedded credentials.
- Visual target approval binds to a fresh screenshot, window identity and screen geometry with a short expiry.
- Any page/window/screen change invalidates target approval.
- Typing and clicking require explicit user action/approval according to risk policy.
- Sending, publishing, purchasing and account changes require separate exact confirmation.
- Emergency Stop must block new actions and request cancellation of queued/running work.

## 8. File and terminal safety

- Selected workspace is the boundary for project file operations.
- Validate paths, symlinks, hidden/secret files, file size and expected content hash.
- Show unified diff before applying a protected change.
- Create backup before replacement; use atomic write where supported.
- Restore is a new proposal, not silent rollback.
- Terminal uses a fixed allowlist, selected workspace cwd, timeout, output cap and exact command approval.
- Never expose arbitrary shell, package install, admin or unrestricted process kill through an agent tool.
- Report limitations such as newline normalization or local filesystem race windows honestly.

## 9. Emergency Stop

Emergency Stop:
1. Immediately blocks new tool execution.
2. Cancels queued tasks/runs.
3. Signals cooperative cancellation to active workers.
4. Stops supported child processes such as the bounded terminal runner.
5. Keeps the dashboard and audit available where safe.
6. Shows any operation that could not be interrupted immediately.
7. Requires explicit user action to re-enable protected operation.

It must not claim an in-flight HTTP or OS call was forcibly interrupted if the underlying operation cannot guarantee that.

## 10. Audit event minimum

Record:
- UTC timestamp and event ID.
- User/agent actor and task/run IDs.
- Tool/action ID and risk class.
- Sanitised target metadata.
- Approval ticket reference and decision.
- Start/end/outcome and bounded error.
- Evidence reference and verification state.

Do not log credentials, tokens, cookies, OTPs, private keys or unnecessary screen contents.

## 11. Permission acceptance criteria

Every registered tool has an owner, schema, risk classification, allow/deny policy, argument validation, timeout/resource cap, audit result and tests. Every API route that can cause an action must use the same policy boundary. Direct legacy routes must not bypass the registry. This migration is a release gate.
