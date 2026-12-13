# AI Army

A hardware-aware personal AI operating system for Windows 10, designed around nine coordinated male assistant profiles.

## Current project status

The repository contains:
- Approved master requirements and nine-agent registry.
- Responsive Hybrid Dark dashboard frontend preview.
- Local demo task interactions in the browser session.
- FastAPI backend foundation with SQLite task persistence, agent registry endpoint, health endpoint, and fail-closed emergency-stop state.
- Initial permissions policy and phased build roadmap.

The AI agents, model runtime, persistent memory, PC automation, voice, and third-party integrations are not yet implemented.

## Start here

- [Master requirements](AI_ARMY_MASTER_REQUIREMENTS.md)
- [Build roadmap](docs/BUILD_ROADMAP.md)
- [Dashboard preview](apps/dashboard/index.html)
- [Backend setup](apps/backend/README.md)
- [Agent registry](config/agent_registry.yaml)
- [Permissions policy](config/permissions.yaml)

## Safety

- Never commit API keys, passwords, OTPs, private keys, or access tokens.
- Backend binds to loopback only until authentication is implemented.
- External messages, public publishing, software installation, destructive file operations, and financial actions require explicit user approval.
- The finance agent is analysis-only; it must not place trades or move funds.
- Automation defaults to disabled; emergency stop defaults to active.

## Development sequence

1. Complete backend and dashboard foundation.
2. Audit the target PC hardware and Windows build.
3. Select and benchmark a compatible local model/runtime.
4. Implement orchestration, scoped memory, and agent capabilities.
5. Add approved integrations, voice, scheduling, monitoring, and backups.
6. Test security, resource use, recovery, and Windows operation.

See the master requirements and [build roadmap](docs/BUILD_ROADMAP.md) for scope and acceptance criteria.
