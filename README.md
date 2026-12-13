# AI Army

A hardware-aware personal AI operating system for Windows 10, built around nine coordinated assistant profiles.

## Project status

This repository currently contains the approved requirements baseline and initial project scaffold. The application is not yet implemented.

## Start here

- [Master requirements](AI_ARMY_MASTER_REQUIREMENTS.md)
- [Agent registry](config/agent_registry.yaml)
- [Permissions policy](config/permissions.yaml)
- [Environment template](.env.example)

## Safety

- Never commit API keys, passwords, OTPs, private keys, or access tokens.
- External messages, public publishing, software installation, destructive file operations, and financial actions require explicit user approval.
- The finance agent is analysis-only; it must not place trades or move funds.

## Development approach

1. Audit the target PC hardware and Windows build.
2. Select a compatible local model/runtime.
3. Build the dashboard and orchestration core.
4. Implement agent profiles, memory, approvals, integrations, tests, and monitoring.
5. Verify functionality and resource usage on the actual PC.

See the master requirements for the complete scope and acceptance criteria.
