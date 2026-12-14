# PC Scanner Specification

## Purpose
Create a read-only Windows capability inventory so AI Army can size workloads to the actual PC instead of guessing.

## Consent and privacy
- The scanner is started only after the user explicitly approves a scan in the dashboard or local CLI.
- Default scope is hardware and operating-system inventory only.
- Never inspect personal documents, photos, browser profiles, saved passwords, private messages, or arbitrary home-directory contents.
- Never upload scan results. Store reports locally in the AI Army data directory.
- Show the categories being collected before scanning and provide a cancel action.
- Do not require administrator privileges for the basic scan. If a data point is unavailable, report it as unavailable.
- No stress tests, benchmarks, driver installs, registry edits, or system configuration changes.

## Inventory fields
1. OS: Windows edition/version/build, architecture, boot time.
2. CPU: processor name, physical/logical core counts, current utilization.
3. Memory: total, available, used, utilization.
4. GPU: adapter names and memory values when Windows exposes them; otherwise unavailable.
5. Storage: fixed drive mount, total and free capacity; no file listing.
6. Runtime: Python version and AI Army app version.
7. Power: battery presence/percentage and AC status when available.
8. Installed software: read standard Windows uninstall registry entries (name, version, publisher only), with a 500-entry cap; portable apps may be missing.
9. Sensors: temperature only when a reliable supported sensor source exists; never infer or fabricate.

## Capability report
Produce raw facts plus conservative recommendations for local model sizing and concurrency. The first release must label recommendations as estimates and must not run a benchmark automatically. Reserve operating-system memory and account for current load. A missing GPU or sensor reading must not be treated as zero.

## Output and retention
Write a timestamped JSON report under the app's local data directory. Exclude usernames, serial numbers, MAC addresses, install paths, registry identifiers, and personal file paths. The optional software catalogue contains only application names, versions and publishers. Keep only the latest report by default unless the user opts into history.

## Acceptance criteria
- No personal files are read.
- No network calls are made by the scanner.
- No commands are executed from model-generated text.
- Scanner is read-only and can be cancelled.
- Missing fields are represented as null with an explanatory availability note.
- The user sees the report before it is used to change workload limits.
