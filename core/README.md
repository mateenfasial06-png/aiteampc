# Shared Core

The `core/` package is the product engine. The FastAPI app in `apps/backend/app/` remains the local HTTP/API adapter and existing Windows-specific modules remain platform adapters during the migration.

## Domains

- `agents/`: nine specialist definitions and role catalogue.
- `runtime/`: lifecycle, bounded workers, cancellation and shutdown.
- `orchestration/`: FALCON plans, dependencies, handoffs and run execution.
- `permissions/`: one fail-closed policy and approval decision point.
- `tools/`: capability catalogue and adapters for screen, desktop, browser, applications, files, terminal, research and audio.
- `memory/`: user, private-agent, shared-team, project and knowledge scopes.
- `events/`: internal event dispatch; durable records live in SQLite.
- `knowledge/`: source-aware local reference library.
- `scheduler/`: disabled-by-default internal scheduling.
- `monitoring/`: real health/resource snapshots and operational status.
- `recovery/`: backups, restart recovery and safe restore proposals.
- `voice/`: explicit-activation speech input and interruptible speech output.
- `projects/`: workspace selection, isolation and project context.

## Execution contract

Every model-generated action is an untrusted proposal. It must resolve to a registered tool/action, pass the agent's permission profile, pass global emergency-stop state, validate arguments and workspace/browser context, and obtain a fresh user approval when required. Only then may a platform adapter execute it. Results are bounded, persisted and returned to the task coordinator.

The initial implementation deliberately keeps the existing API stable while shared-core services are added. Existing modules are not considered fully migrated until the API routes call these shared services.
