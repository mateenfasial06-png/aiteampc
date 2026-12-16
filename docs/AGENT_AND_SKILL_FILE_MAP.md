# AI Army — Agent, Skill and File Ownership Map

**Purpose:** Connect the approved architecture to repository files without creating duplicate modules.

## 1. Agent definition layout

Each of the nine agent directories contains:
- `profile.yaml`: ID, display identity, role, colour/avatar reference, owner skills, default model class, memory access and permitted tool IDs.
- `instructions.md`: mission, operating procedure, task workflow, handoff rules, output contract, quality criteria and exclusions.

Agent files are configuration/documentation loaded by the existing agent catalogue. Do not create a separate Python runtime per agent.

## 2. Ownership

| Agent folder | Skill departments | Core ownership |
|---|---|---|
| `agents/maximus/` | Productivity, user context | User intent, conversation, final response |
| `agents/falcon/` | Planning and coordination | Plans, dependencies, handoff, review |
| `agents/blaze/` | PC automation | Visible desktop/browser operations |
| `agents/ares/` | Research, data analytics | Sources, evidence, data quality |
| `agents/titan/` | Trading, finance | Analysis, risk and paper simulation |
| `agents/axel/` | Coding/software | Workspace engineering |
| `agents/hunter/` | Business, e-commerce, marketing | Public leads, sales and operations |
| `agents/nolan/` | Creative/media, brand design | Creative outputs |
| `agents/orion/` | System/security | Health, permissions oversight, audit, recovery |

## 3. Skill department layout

```text
skills/
  coding/
  trading/
  finance/
  business/
  research/
  automation/
  data/
  ecommerce/
  marketing/
  creative/
  productivity/
  security/
  system/
```

Each department contains one folder per independently loadable skill, using the standard package defined in FULL_SKILL_CATALOG.md. A department folder may contain a README/index but should not contain a second skill registry if the central registry already owns it.

## 4. Core module ownership

| Existing or target path | Responsibility | Reuse/migration rule |
|---|---|---|
| `core/contracts.py` | Shared task/tool/result contracts | Extend rather than duplicate backend schemas |
| `core/agents/catalog.py` | Agent profile catalogue | Load existing agent registry |
| `core/runtime/application.py` | Composition root | One shared core instance |
| `core/runtime/manager.py` | Bounded workers and lifecycle | Preserve cancellation/shutdown |
| `core/orchestration/router.py` | Routing | Coordinate with existing planner |
| `core/permissions/policy.py` | Central allow/deny policy | Single authority |
| `core/permissions/approvals.py` | Exact, expiring, single-use approvals | Reuse current approval ticket logic |
| `core/tools/registry.py` | Tool registration and execution | All action routes migrate here |
| `core/tools/windows_adapter.py` | Existing Windows/browser/file/terminal adapters | Reuse existing backend modules |
| `core/memory/scopes.py` | Five access scopes | Keep distinct from eight categories |
| `core/memory/store.py` | Scoped memory persistence | Reconcile existing SQLite tables |
| `core/knowledge/records.py` | Knowledge contracts | Extend with source/provenance |
| `core/scheduler/engine.py` | Scheduler contract/engine | Check existing scheduler before adding |
| `core/monitoring/health.py` | Health status | Reuse existing PC scanner/resource manager |
| `core/recovery/policy.py` | Recovery rules | Connect backup implementation |
| `core/projects/context.py` | Project context | Reuse existing workspace manager |
| `core/voice/contracts.py` | Voice contracts | Add engines only after hardware check |

## 5. Backend adapter ownership

The existing `apps/backend/app/` remains the platform/API adapter layer. Existing modules such as `providers.py`, `database.py`, `session_security.py`, `desktop_control.py`, `browser_operator.py`, `file_editor.py`, `workspace.py`, `development_tools.py`, `pc_scanner.py`, `orchestration.py` and `run_engine.py` must be inspected and reused. Do not create second versions under new names without a migration decision.

## 6. Local-only paths

Runtime state belongs under ignored local directories such as `data/`, `memory/local/`, `logs/` and `backups/`. These are not committed. Never place API keys, tokens, cookies, personal memory databases or user project contents in Git.
