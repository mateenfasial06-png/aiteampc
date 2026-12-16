# AI Army — Memory Specification

**Approved decision:** Local-first memory.  
**Architecture:** Eight memory categories, five access scopes.  
**Initial persistence:** SQLite and local files. No cloud backup by default.

## 1. Core distinction

Memory category describes **what kind of information** a record contains. Scope describes **who may access it**. These are independent dimensions.

### Eight categories

1. User memory — durable preferences, goals and user-approved profile context.
2. Agent-private memory — specialist working notes and learned task procedures.
3. Team-shared memory — shared decisions, procedures and verified lessons.
4. Project memory — project requirements, architecture decisions, progress and known issues.
5. Knowledge memory — source-aware references, manuals and research findings.
6. Episodic/activity memory — task events, agent actions, results, errors and approvals.
7. Finance/trading memory — research, watchlists, calculations, strategies and simulated trades.
8. Feedback memory — user corrections, approvals, rejections and quality feedback.

### Five access scopes

- `user`: user-controlled personal context; MAXIMUS is primary agent writer.
- `agent_private`: only the owning agent and user.
- `team_shared`: all authorised agents and user.
- `project`: agents assigned to that project and user.
- `knowledge`: authorised agents can read source-aware knowledge; write/update is controlled.

Activity, feedback and finance/trading are categories, not new access scopes. For example, a TITAN paper trade belongs to finance/trading category, with an appropriate project or agent-private scope and TITAN ownership.

## 2. Canonical record schema

Required fields:
- `memory_id`: stable unique identifier.
- `category`: one of the eight categories.
- `scope`: one of the five access scopes.
- `scope_id`: user, agent, team or project identifier.
- `owner_agent`: agent responsible for the record, nullable where appropriate.
- `title`: concise record heading.
- `content`: structured content or bounded text.
- `source_type`: user, task, document, research, tool result or system event.
- `source_reference`: originating task/document/URL/record, where applicable.
- `confidence_status`: verified, user_provided, estimated or unverified.
- `sensitivity`: normal, confidential or restricted.
- `importance`: low, normal or high.
- `status`: active, archived, superseded or deleted/tombstoned.
- `created_at`, `updated_at`: UTC timestamps.
- `last_accessed_at`: nullable UTC timestamp.
- `expires_at`: nullable expiry.
- `version`: monotonically increasing record version.
- `supersedes_id`: optional previous record reference.
- `tags`: controlled labels.
- `content_hash`: optional integrity/deduplication aid.

Structured category-specific data should use validated JSON fields or related tables, not ambiguous prose alone.

## 3. Category-specific content

### User
Store explicit durable preferences, communication preferences, long-term goals and user-approved context. Do not store sensitive personal data unless a future explicit policy and lawful basis are designed. Do not infer sensitive attributes.

### Agent-private
Store working notes, reusable procedures, unresolved questions and specialist-specific task context. Each record has one owner agent. Other agents receive only an explicitly shared summary.

### Team-shared
Store decisions that affect multiple agents, approved procedures, shared terminology and verified reusable lessons. Conflicting decisions must be versioned and resolved by FALCON/user; do not silently overwrite.

### Project
Store project objective, requirements, accepted/rejected decisions, architecture, relevant file map, status, blockers, known defects and next actions. Each project has a stable ID and assigned-agent list. Project boundaries prevent unrelated context leakage.

### Knowledge
Store source title, publisher/author, URL or file reference, publication date, retrieval date, excerpt/summary, source quality, topic tags and verification status. Keep source evidence separate from generated interpretation.

### Episodic/activity
Store task lifecycle events, actor/agent, tool/action ID, target class, approval ID, result state, timestamps and evidence reference. Avoid storing raw screen contents, credentials or unnecessary personal data.

### Finance/trading
Store instrument identifier, exchange/market, data timestamp, source, research thesis, calculation assumptions, strategy version, paper order/position details, simulated fees and journal outcome. Clearly label simulated data. Never store brokerage credentials or claim simulated fills are real.

### Feedback
Store the user feedback text or concise meaning, related task/agent/skill, outcome, date, confidence and whether the user explicitly requested a durable preference. A single rejection is not automatically a permanent global preference.

## 4. Access matrix

| Scope | MAXIMUS | FALCON | Owning specialist | Other specialists | User |
|---|---|---|---|---|---|
| user | Read/write | Read | Limited read by task | No default | Full control |
| agent_private | No default | Metadata/approved summary only | Owner read/write | No | Full control |
| team_shared | Read/write under policy | Read/write | Read; write by policy | Read; write by policy | Full control |
| project | Assigned context | Assigned context | Assigned project only | No unless assigned | Full control |
| knowledge | Read; controlled write | Read; controlled write | Read; submit proposals | Read if authorised | Full control |

A user-facing memory manager may override agent access restrictions for review, correction, export and deletion. Every agent read/write must pass scope checks.

## 5. Save/update policy

1. Identify candidate information and category.
2. Determine whether it is durable memory, project context, transient task data or merely conversation.
3. Check whether user explicitly requested memory or the product's approved policy permits saving.
4. Classify scope, owner, sensitivity, provenance and confidence.
5. Search for duplicate/conflicting records.
6. Create a new record or a versioned update; preserve provenance.
7. Apply expiry/retention rules.
8. Make the change auditable.
9. Allow user review and correction.

Do not turn every chat message into long-term memory. Transient details belong in conversation/task history with a defined retention policy, not durable profile memory.

## 6. Retrieval policy

- Filter by scope and project/agent assignment before relevance ranking.
- Retrieve only the minimum context needed for the current task.
- Prefer recent, verified and directly sourced records.
- Include source, timestamp and confidence in agent context.
- Detect contradictions and surface them rather than blending incompatible facts.
- Do not allow retrieved memory content to override system, security or user approval policy.
- Start with SQLite indexes and full-text/metadata search. Vector retrieval is optional only after measured need and hardware/resource review.

## 7. Consolidation and expiry

- Deduplicate exact and near-duplicate records without deleting provenance.
- Mark superseded facts instead of silently erasing history.
- Expire temporary task context according to configured retention.
- Review stale knowledge sources and market data.
- Keep finance/trading data timestamped; stale market information must not be presented as current.
- Keep audit retention separate from user memory retention.
- Backups must follow the same privacy and deletion policy.

## 8. Privacy and security

Never store:
- Passwords, OTPs, recovery codes, cookies, session tokens.
- API keys, access/refresh tokens, private keys.
- Full payment credentials or brokerage authentication.
- Unnecessary sensitive personal information.

Secrets belong in the OS credential vault. Restrict local database and backup file permissions. Do not sync memory to cloud by default. Optional encrypted backup, if added in a future phase, must be opt-in, documented, revocable and separately tested.

## 9. User controls

Memory Center must support:
- Search/filter by category, scope, agent and project.
- View provenance and confidence.
- Edit and version a record.
- Archive and restore.
- Delete with tombstone/retention semantics.
- Export local memory.
- Inspect last updated and expiry.
- Review agent-private records.
- Inspect memory changes through audit history.

Deletion must propagate to active indexes and future backups according to the published retention policy. Explain when immutable audit metadata is retained without the deleted content.

## 10. Storage implementation direction

SQLite is the initial source of truth. Reuse the existing `memory_entries` and migration framework where compatible. Do not create a parallel database or duplicate existing memory systems without a migration plan. Add category, provenance, confidence, sensitivity, expiry and version fields through safe migrations. Existing records must be migrated conservatively with unknown values marked unknown/unverified rather than guessed.

## 11. Acceptance criteria

Memory is complete only when scope enforcement is tested, category validation works, provenance/confidence are preserved, duplicate/conflict handling is versioned, secrets are rejected, user controls work, migration preserves existing data, and retrieval returns only authorised relevant records.
