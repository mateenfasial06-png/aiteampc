# Resource Manager Specification

## Purpose
Protect responsiveness and prevent AI Army from overcommitting CPU, RAM, GPU memory, storage, or power.

## Core rules
- One shared model runtime serves the nine agent profiles; do not launch nine separate large models.
- Start with conservative concurrency and calculate limits from the latest PC scan plus live resource availability.
- Keep a configurable memory reserve for Windows and user applications. Never allocate all reported RAM to AI Army.
- Pause or defer new work when resources exceed configured limits; resume only after sustained recovery (hysteresis).
- Do not kill arbitrary user or Windows processes. Stop or pause only AI Army-owned jobs.
- No automatic stress tests, overclocking, undervolting, thermal changes, or power-plan changes.
- If temperature telemetry is unavailable, say so and avoid claiming thermal protection is active.

## Work classes
- Heavy: local model inference, large builds, video rendering.
- Medium: coding tasks, tests, indexing approved project files.
- Light: short research, queue management, reminders, small API calls.
- External actions (messages, publishing, purchases, financial activity) are governed by approval policy, not resource availability.

## Initial conservative policy
Until a scan has been reviewed:
- At most one heavy local inference.
- At most one medium build/test workload.
- At most two lightweight background jobs.
- No parallel model downloads or multiple model servers.
These are temporary guardrails, not a claim that every PC can sustain this load.

## Dynamic policy
The capability calculator must consider available RAM, logical CPU count, current CPU/RAM load, GPU memory if known, free disk reserve, battery/AC status, and sensor availability. If information is missing, choose the more conservative limit and explain why.

## Circuit breaker
- Stop scheduling new AI Army jobs when a hard resource threshold is crossed.
- Ask running AI Army jobs to pause/cancel safely.
- Require a cool-down interval and repeated healthy readings before resuming.
- Emergency Stop blocks new automation and stops queued AI Army work.
- Never terminate system processes or unrelated user applications.

## Acceptance criteria
- Every workload has a class, resource estimate, and owner.
- Resource limits are visible and explainable in the dashboard.
- The user can pause all AI Army workloads.
- Limits are persisted locally and are not silently raised after an update.
- Any proposed increase to concurrency is shown to the user for approval.
