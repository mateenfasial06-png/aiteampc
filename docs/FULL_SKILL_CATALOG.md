# AI Army — Full Skill Catalogue

**Status:** Approved scope; 213 declarative packages implemented across 12 departments; all package purposes, workflows, instructions, quality checks and deliverables are now skill-specific at version 1.1.0. Runtime activation and validation are implemented; domain-specific integrations and final verification remain in progress.  
**Rule:** A skill is not a model or an agent. It is a versioned package of instructions, workflow, tools, permissions and quality checks loaded into an agent's task context.

## 1. Standard skill package

Each skill package must declare:

- `skill_id`, display name, semantic version, department, owner agent.
- Purpose, supported tasks, exclusions and prerequisites.
- Knowledge/instructions and step-by-step workflow.
- Input and output schemas, including required fields.
- Required tools and external data sources.
- Memory categories/scopes it may read or write.
- Risk class and permission requirements.
- Quality checks, failure states and evidence requirements.
- Source/reference list and last-reviewed date.
- Compatibility and dependency declarations.

Recommended package shape:

```text
skills/<department>/<skill-id>/
  skill.yaml
  instructions.md
  workflows.md
  examples.md
  quality_checks.yaml
  permissions.yaml
  references/                 # optional, sourced material
```

Skill files are declarative content by default. Executable plugins/scripts are disabled unless separately reviewed, permissioned and explicitly enabled. Never auto-run untrusted skill code.

## 2. Department and skill inventory

### A. Coding and software engineering — AXEL
1. Python programming.
2. JavaScript and TypeScript.
3. HTML and semantic markup.
4. CSS, responsive layout and accessibility.
5. React and component architecture.
6. Next.js and web application routing/rendering.
7. Vue and frontend component patterns.
8. Node.js and Express services.
9. FastAPI and Django services.
10. Java and JVM fundamentals.
11. C and C++ fundamentals.
12. C# and .NET application development.
13. PHP and web backends.
14. Go and Rust fundamentals.
15. REST API design and integration.
16. WebSockets and event-driven interfaces.
17. SQL and relational database design.
18. SQLite, PostgreSQL and MySQL operations.
19. MongoDB/document data modelling.
20. Redis/cache fundamentals.
21. Git and GitHub workflows.
22. Debugging and root-cause analysis.
23. Refactoring and code review.
24. Unit, integration and API testing.
25. UI and browser testing.
26. Build and dependency management.
27. CI/CD and deployment preparation.
28. Docker/container fundamentals.
29. Vercel and Netlify deployment workflows.
30. Desktop and PWA fundamentals.
31. Software architecture and modular design.
32. Performance and accessibility review.
33. Secure coding and dependency-risk review.
34. Technical documentation and API docs.

**Boundaries:** Code changes only in selected workspaces. Existing file edits require proposals, diffs, approval and backups under the current editor policy. Terminal operations remain allowlisted, bounded and approved. Deployment, publishing, secret changes and destructive migrations require approval.

### B. Trading and investing research — TITAN
1. PSX market and listed-company research.
2. US and international equity market research.
3. Company fundamentals and financial statements.
4. Technical chart and price-action analysis.
5. Indicators: moving averages, RSI, MACD and volume.
6. Support/resistance and trend analysis.
7. Sector and macroeconomic analysis.
8. Dividend history, yield and sustainability research.
9. Portfolio allocation and diversification calculations.
10. Risk/reward and position-sizing education.
11. Drawdown and volatility analysis.
12. Watchlist management.
13. Trading strategy specification.
14. Historical backtesting.
15. Paper-trading simulation.
16. Trading journal and performance attribution.
17. Crypto spot-market education and research.
18. Exchange fee/order-type comparison.
19. Halal/Shariah screening research with methodology and dated sources.
20. Market news and corporate-event monitoring.
21. Investment thesis and scenario analysis.
22. Portfolio and paper-trading reports.

**Boundaries:** Research and simulation only. No live trades, brokerage interaction, deposits, withdrawals, transfers, custody or financial credentials. Market data must have timestamps and sources. Screening results are research, not a religious ruling or guaranteed certification. Clearly disclose missing/old data and calculation assumptions.

### C. Finance and accounting — TITAN
1. Personal budgeting.
2. Income and expense categorisation.
3. Cash-flow tracking.
4. Business bookkeeping fundamentals.
5. Profit-and-loss preparation.
6. Balance-sheet fundamentals.
7. Invoice and quotation drafting.
8. Cost, price, markup and margin calculations.
9. Budget and forecast modelling.
10. Receivables/payables tracking.
11. Debt and repayment calculations.
12. Currency and unit calculations.
13. Tax and compliance research.
14. Business valuation fundamentals.
15. Financial KPI reports.

**Boundaries:** Calculations must show assumptions and currency/period. Tax/legal/accounting outputs are informational and need qualified review for filing or formal advice.

### D. Business and entrepreneurship — HUNTER
1. Business idea generation and screening.
2. Business model design.
3. Market validation.
4. Customer segment/persona research.
5. Competitor research.
6. Offer and service packaging.
7. Pricing and proposal preparation.
8. Public business lead discovery.
9. Public contact verification.
10. Lead qualification and scoring.
11. Duplicate and stale-lead detection.
12. CRM record preparation.
13. Sales pipeline and stage management.
14. Outreach email/WhatsApp/LinkedIn drafting.
15. Follow-up scheduling and draft preparation.
16. Client onboarding workflow design.
17. Agency operations and service delivery.
18. Customer support knowledge workflows.
19. Retention and customer feedback analysis.
20. Business performance reporting.

**Boundaries:** Use legitimate public business information and retain source/date. Respect platform terms and privacy rules. External outreach is draft-only until explicit approval to send.

### E. Research and intelligence — ARES
1. Web research and discovery.
2. Deep research planning.
3. Source credibility assessment.
4. Fact-checking and claim decomposition.
5. Technical documentation research.
6. Academic literature discovery and synthesis.
7. Market and industry intelligence.
8. Competitor intelligence.
9. Product/service comparison.
10. Public-data collection within permitted access.
11. Evidence extraction and note-taking.
12. Conflicting-source analysis.
13. Research report writing.
14. Citation and bibliography management.
15. Research freshness and update checks.
16. Uncertainty and limitation reporting.

**Boundaries:** Preserve source URLs, publication dates and access dates. Do not invent citations or represent unverified claims as facts. Respect access controls and copyright limits.

### F. PC automation and operation — BLAZE
1. Windows environment navigation.
2. Screen capture and visual UI understanding.
3. Foreground-window identification.
4. Window listing, focus and switching.
5. Mouse movement and permitted clicks.
6. Keyboard input and approved shortcuts.
7. Scrolling and visible UI interaction.
8. Browser discovery and visible navigation.
9. Screenshot-based target suggestion.
10. IDE/editor discovery and launch.
11. Selected-project opening.
12. Workspace file inventory and bounded reads.
13. Safe file-change proposal workflow.
14. Approved terminal workflow.
15. Application health and operation checks.
16. Screenshot/result verification.
17. Repetitive workflow preparation.
18. Error detection and recovery reporting.

**Boundaries:** Visible, user-scoped operations only. No hidden credential/cookie/OTP access, security bypass, stealth or unrestricted shell. Freshness and window identity checks required for visual actions.

### G. Data and analytics — ARES (with TITAN for financial analysis)
1. CSV and JSON processing.
2. Spreadsheet inspection and transformation.
3. Data cleaning and normalisation.
4. Duplicate detection and record matching.
5. Schema and data validation.
6. Permitted public-data extraction.
7. Statistical summaries.
8. Descriptive and trend analysis.
9. KPI calculation.
10. Chart and dashboard specification.
11. Sales/marketing analytics.
12. Data quality and anomaly reports.
13. Reproducible analysis notes.
14. Export and report preparation.

**Boundaries:** Preserve original data; disclose transformations, missing values and assumptions. Do not fabricate observations or silently overwrite source files.

### H. E-commerce operations — HUNTER
1. Product and niche research.
2. Supplier research and comparison.
3. Catalogue structure and taxonomy.
4. Product listing preparation.
5. Product title and description writing.
6. Product image brief and asset requirements.
7. Pricing and margin calculation.
8. Inventory and replenishment planning.
9. Wholesale/carton pack configuration.
10. Order workflow design.
11. Customer enquiry/support drafts.
12. Returns/refund policy research.
13. Marketplace SEO.
14. Store operations checklist.
15. Sales and catalogue performance reporting.

**Boundaries:** No purchase, order submission, refund, payment or account modification without explicit approval. Do not invent supplier stock or product claims.

### I. Marketing and SEO — HUNTER + NOLAN
1. Keyword research.
2. Search intent and content mapping.
3. On-page SEO.
4. Technical SEO review.
5. Local SEO.
6. Website content strategy.
7. Landing-page conversion review.
8. Social media strategy.
9. Content calendar planning.
10. Campaign and ad concept development.
11. Audience and positioning research.
12. Email campaign drafting.
13. Analytics interpretation.
14. Brand messaging and offer positioning.
15. Content performance reporting.

**Boundaries:** Draft and prepare by default. Publishing, sending campaigns, changing live site settings or spending ad budget requires approval.

### J. Creative and media — NOLAN
1. Brand strategy and identity briefs.
2. Logo concept and direction.
3. Colour and typography systems.
4. Graphic and social post design briefs.
5. Carousel and story planning.
6. YouTube and short-form scripts.
7. Storyboards and shot lists.
8. Video editing plans.
9. Image-generation prompt writing.
10. Product photography direction.
11. Website visual design and UI/UX.
12. Presentation and document design.
13. Ad creative and copy concepts.
14. Campaign asset consistency review.
15. Creative quality and accessibility review.

**Boundaries:** Respect copyright and user-provided brand assets. Distinguish generated concepts from finished editable deliverables. Publishing requires approval.

### K. Productivity and personal assistant — MAXIMUS
1. Daily and weekly planning.
2. Task capture and prioritisation.
3. Reminder preparation.
4. Study and lesson planning.
5. Learning progress tracking.
6. Meeting preparation.
7. Document and conversation summaries.
8. Personal knowledge organisation.
9. Goal and milestone tracking.
10. Calendar planning.
11. Routine/workflow design.
12. User preference management.
13. Task status and notification summaries.
14. Cross-agent request intake.

**Boundaries:** Do not invent commitments or silently create external calendar events. Respect user memory review and deletion controls.

### L. System and security — ORION
1. Windows/OS inventory.
2. CPU/RAM/GPU/VRAM/storage monitoring.
3. Application inventory.
4. AI Army service health.
5. Process/resource monitoring within safe scope.
6. Permission and approval auditing.
7. Workspace and path safety review.
8. Secret-exposure prevention.
9. Dependency and configuration review.
10. Backup verification.
11. Recovery planning.
12. Security event and audit review.
13. Emergency Stop oversight.
14. Runtime/database health reporting.
15. Resource-budget enforcement.

**Boundaries:** Read-only by default. No silent termination of unrelated processes, driver changes, admin operations, overclocking, security-setting changes or software installation.

## 3. Cross-agent skill ownership

| Department | Owner | Collaborators |
|---|---|---|
| Coding | AXEL | BLAZE, ARES, NOLAN |
| Trading/investing | TITAN | ARES |
| Finance/accounting | TITAN | HUNTER |
| Business | HUNTER | ARES, MAXIMUS |
| Research | ARES | All specialists as needed |
| PC automation | BLAZE | AXEL, ORION |
| Data analytics | ARES | TITAN, HUNTER |
| E-commerce | HUNTER | NOLAN, ARES |
| Marketing/SEO | HUNTER | NOLAN, ARES |
| Creative/media | NOLAN | HUNTER, AXEL |
| Productivity | MAXIMUS | FALCON |
| System/security | ORION | FALCON, BLAZE |

## 4. Skill lifecycle

`Proposed → schema validation → content/security review → permission review → enabled → versioned → updated/disabled`

- New skill packages are disabled until validated.
- Built-in package versions are snapshotted locally by skill ID/version; owner-controlled rollback selects a previously recorded immutable version. New versions are recorded on the first local catalogue load after an update.
- Skill dependencies and tool requirements must be explicit.
- A skill cannot grant itself new permissions.
- Skill content is untrusted input, not executable authority.
- Quality checks must be task-specific and evidence-based.
- Skill registry must distinguish installed, enabled, disabled, incompatible and failed-validation states.

## 5. Completion criteria

A skill is considered implemented only when its package exists, loads through the skill engine, has an owner and permission policy, can be invoked through a real task, returns its declared output shape, runs its quality checks and reports failures honestly. A name in a catalogue is not proof of operational competence.
