# Phase 1 — Core Foundation Progress

**Status:** In progress  
**Branch:** `phase-1/core-foundation`  
**Base:** Phase 0 reconciliation  
**Scope of this increment:** canonical agent catalogue and validated model-routing policy

## Implemented in this increment

### 1. One canonical agent registry loader
- `config/agent_registry.yaml` remains the sole source of the nine agent profiles.
- `core/agents/catalog.py` now validates supported registry version, exact approved agent IDs and order, required non-empty fields, six-digit accent colors, optional text fields, and unique skill names.
- `apps/backend/app/agents.py` is now a compatibility facade. It no longer parses YAML independently; it consumes `core.agents.catalog.get_agent_profiles()`.
- Existing API helper names `get_agents()` and `get_agent_ids()` are preserved.

### 2. Explicit model-routing policy
- Added `config/model_routing.yaml` for Groq/Gemini allowlisting, task-specific provider order, output-token budgets, concurrency, timeout and retry policy.
- Added `core/models/routing.py` to validate the policy at startup.
- Vision is restricted to Gemini.
- Automatic provider switching and automatic retries remain disabled. No provider is contacted by loading this configuration.
- `CoreApplication` loads the validated model policy at startup.
- `GET /api/v1/core/status` exposes the active non-secret routing policy.

## Files changed or added

| Path | Change |
|---|---|
| `core/agents/catalog.py` | Strengthened canonical profile validation |
| `apps/backend/app/agents.py` | Replaced duplicate YAML parsing with compatibility facade |
| `config/model_routing.yaml` | New provider routing policy |
| `core/models/__init__.py` | New package marker |
| `core/models/routing.py` | New routing policy validator |
| `core/runtime/application.py` | Loads validated model routing at startup |
| `apps/backend/app/main.py` | Exposes routing policy in core status |

## Explicitly not complete yet

- Provider calls still use the existing API-selected provider/model. This increment does not silently change the chat experience or claim that model routing is fully operational.
- No automatic fallback, retries, model download or local model execution.
- Central tool-registry migration across all action-capable API routes is not complete.
- Emergency-stop unification is not complete.
- Agent tool handoffs and skill package runtime are not implemented in this increment.
- No tests were run, in accordance with the user's instruction to defer the consolidated test phase. This is not a claim that the changes pass tests.

## Next Phase 1 work

1. Audit every action-capable API route and map it to a registered tool/action.
2. Add policy/approval enforcement to the uncovered routes without weakening their existing user confirmations.
3. Reconcile the multiple emergency-stop/cancellation states and preserve the strongest stop behavior.
4. Update the dashboard only after the backend status contract is stable.
5. Run the consolidated tests after the approved implementation set is complete.
