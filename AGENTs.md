# AGENTs.md — School Management System

Instructions for AI coding agents and contributors. Read this file fully before changing anything.

- Product scope: [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md)
- Base database schema: [`docs/schema/0001_base_schema.sql`](docs/schema/0001_base_schema.sql)
- Voice assistant schema (migration 0004): [`docs/schema/0004_voice_assistant.sql`](docs/schema/0004_voice_assistant.sql); migration 0007 extends the fixed class-command allowlist for pre-primary levels; migration 0008 adds module-level commands (attendance, invoicing, reports, classes, academic years). The SQL for migration 0002 lives in `SYSTEM_DESIGN.md` section 5.3.
- Voice command reference: [`docs/VOICE_COMMANDS.md`](docs/VOICE_COMMANDS.md)
- Single-administrator authentication schema (migration 0005): [`docs/schema/0005_single_admin_auth.sql`](docs/schema/0005_single_admin_auth.sql).
- Architecture, schema amendments, API, workflows: [`docs/SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md)
- Frontend visual language and design reference: [`docs/FRONTEND_DESIGN_GUIDE.md`](docs/FRONTEND_DESIGN_GUIDE.md)

**Precedence if documents disagree:** `REQUIREMENTS.md` → `SYSTEM_DESIGN.md` → this file. If you find a conflict or an ambiguity that affects behavior, stop and ask; do not silently choose.

---

## Where to Start

Phases **1 through 7** and **9 through 10** (core backend, migrations `0001`–`0008`, desktop-only React Router frontend, form UX/RHF+Zod validation, print sheets, and fixed-command English Voice Assistant UI + backend) are implemented. **Start remaining work at Phase 8 (Hardening, Packaging, Playwright E2E, UAT) and Phase 11 (Voice Hardening & School Staff UAT)** in Section 12 below.

Quick startup commands:

```powershell
# 1. Start PostgreSQL & apply migrations
docker compose up -d db
cd backend; uv run alembic upgrade head; uv run alembic check

# 2. Run the FastAPI backend
cd backend; uv run uvicorn app.main:app --reload --port 8000

# 3. Run the desktop-only frontend (use npm in frontend/)
cd frontend; npm install; npm run dev

# 4. Run full backend + frontend verification
just check
```

---

## 1. Project snapshot

A desktop school administration app for **PlayGroup, Nursery, Prep, and Classes 1–10 by default**, with administrator-managed ordered classes and no sections: admission, fee invoicing and collection, teachers, books and course packages, student and teacher attendance, academic years and promotion, dashboard and reports.

| Layer                         | Technology                                                                                                                                                                                                                                  |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Desktop shell                 | Tauri 2 (Rust), launches the backend as a sidecar                                                                                                                                                                                           |
| Frontend                      | React 18, TypeScript (strict), Vite, TanStack Query, React Hook Form + Zod, Tailwind + shadcn/ui                                                                                                                                            |
| Backend                       | FastAPI, Python 3.12, SQLAlchemy 2.0 (sync), psycopg 3, Alembic, Pydantic v2                                                                                                                                                                |
| Database                      | PostgreSQL 16                                                                                                                                                                                                                               |
| Tooling                       | `uv`, ruff, pyright, pytest + Testcontainers, `pnpm`, ESLint, Vitest, Playwright                                                                                                                                                            |
| Voice assistant (added later) | Fixed-command English assistant for navigation and supported form entry. It does not interpret open-ended conversation or invent actions. Design in `SYSTEM_DESIGN.md` section 15; built in Phases 9 to 11 |

**Authentication:** require the single local `admin` account for school-management operations. Keep login simple: no multi-user accounts, roles, or permission-management screens. Passwords must remain hashed and protected API routes must enforce the administrator session.

---

## 2. Commands

Create these in Phase 0 and keep them working. Prefer the root `just` recipes.

```bash
# Root
just db-up                 # docker compose up -d db (dev PostgreSQL on :5432)
just check                 # lint + typecheck + all tests (run before every commit)

# Backend (cd backend)
uv sync
uv run alembic upgrade head
uv run alembic check                         # models must match migrations
uv run alembic revision -m "describe change" # NEVER edit an applied migration
uv run uvicorn app.main:app --reload --port 8000
uv run pytest -q                             # needs Docker for Testcontainers
uv run ruff check . && uv run ruff format --check .
uv run pyright

# Frontend (cd frontend)
pnpm install
pnpm gen:api               # regenerate TS types from http://127.0.0.1:8000/openapi.json
pnpm dev                   # Vite on :1420
pnpm tauri dev             # desktop app + sidecar
pnpm lint && pnpm typecheck && pnpm test
pnpm e2e                   # Playwright, needs backend + db running

# Voice (Phases 9+)
uv run pytest -q -m voice  # fixed-command matching, form entry and confirmation tests

# Packaging
just build-sidecar         # PyInstaller → frontend/src-tauri/binaries/school-api-<triple>
pnpm tauri build
```

---

## 3. Repository layout

```
.
├─ AGENTs.md
├─ docs/ (REQUIREMENTS.md, SYSTEM_DESIGN.md, FRONTEND_DESIGN_GUIDE.md, schema/)
├─ backend/
│  ├─ pyproject.toml, alembic.ini
│  ├─ migrations/versions/        0001_base_schema, 0002_amendments, 0003_seed, ...
│  ├─ app/
│  │  ├─ main.py
│  │  ├─ core/        config, db, errors, money, sequences, clock, deps
│  │  └─ modules/     academic | books | students | teachers | fees | attendance | reports | settings | voice
│  │       each: models.py schemas.py service.py router.py (+ calculator.py / queries.py)
│  └─ tests/          unit/ integration/ api/ voice/ (command catalogue and fixtures) conftest.py factories.py
├─ frontend/
│  ├─ src/ (app/, features/<module>/, components/, lib/, print/)
│  └─ src-tauri/ (tauri.conf.json, capabilities/, src/, binaries/)
├─ scripts/           build_sidecar, restore, seed helpers
└─ .github/workflows/ci.yml
```

---

## 4. Rules for the backend

1. **Layering:** router → service → models. Routers parse input and return output only. Services hold all business rules and own the transaction. Services never import FastAPI and never raise `HTTPException`; they raise `DomainError` subclasses with a stable `code`.
2. **One service call = one transaction** (`with unit_of_work()`). Never commit in a router.
3. **Money:** `Decimal` only, `NUMERIC(…,2)` in the database, strings in JSON. No `float` anywhere near money. Round with `ROUND_HALF_UP` to 2 places via `core/money.py`.
4. **The invoice calculator is a pure function** in `fees/calculator.py` and the only place totals are computed. Preview and create both call it.
5. **Numbers** (admission, invoice, receipt, teacher) come only from `core/sequences.py`, inside the creating transaction.
6. **No hard deletes** of students, enrollments, invoices, payments, attendance, teachers or books. Use status flags / `is_active`. Database triggers enforce this for financial and student records.
7. **Issued invoices are immutable.** Fix mistakes by cancel + re-issue. Never write code that updates an issued invoice's items or total.
8. **Snapshots:** invoice items store description, unit price and (for packages) list price and exclusions at issue time. Never re-derive historical amounts from current book or fee prices.
9. **Time:** store `TIMESTAMPTZ` in UTC; convert to the school timezone (`school.timezone`) only for date grouping and display. Use `core/clock.py`, not `datetime.now()`, so tests can control time.
10. **Concurrency:** `SELECT … FOR UPDATE` when changing an invoice; advisory locks for monthly generation and promotion.
11. **Error mapping:** database constraint names map to domain codes in `core/errors.py`. When you add a constraint that users can trigger, add its mapping and a test.
12. **Migrations:** Alembic is the schema source of truth. Hand-written SQL for constraints and triggers is fine inside migrations. ORM models must pass `alembic check`.
13. **Validation:** Pydantic schemas validate shape and ranges; services validate business rules. Both return field-level details for 422s.
14. **Logging:** structured logs, no personal data of students in log messages beyond ids.

## 4a. Rules for the voice assistant (`app/modules/voice`)

Read `docs/SYSTEM_DESIGN.md` section 15 before touching this module.

1. **Use a fixed command catalogue.** Speech recognition may match only documented commands and aliases to predefined navigation, form-control or field-entry actions. Do not add a language model, open-ended intent interpretation, or arbitrary action execution.
2. **Keep field entry scoped.** A spoken value may populate only the field explicitly requested or selected. Validate it with the same rules as mouse and keyboard entry; ask the user to repeat unclear or invalid values instead of guessing.
3. **Do not submit by implication.** Voice may populate a form, but admission submission, invoice issue, payment, invoice cancellation, bulk changes, promotion, and full-form clearing require an explicit confirmation for that pending action. Cancel/no while confirmation is pending must perform no action.
4. **Keep command matching unambiguous.** Unknown or ambiguous speech must not trigger an approximate or unrelated action. Show the recognized text and keep the user able to correct it with mouse or keyboard.
5. **Preserve the GUI path.** Voice operations use the existing form validation and business services; speech recognition must not bypass backend validation or create a separate write path.
6. **Protect microphone privacy.** Listen only after explicit activation, show a clear listening indicator, stop immediately on request, and do not record continuously. Do not retain audio unless a separately approved requirement permits it.
7. **Keep the interface usable without voice.** Speech-recognition failures must not block normal mouse and keyboard workflows.
8. Add or change commands only through an explicit catalogue entry, validation rules, and focused tests. Keep the catalogue limited to the supported actions in `SYSTEM_DESIGN.md` section 15.

## 5. Rules for the frontend

1. API types are **generated** (`pnpm gen:api`). Never hand-write API response types.
2. **Never compute money totals in the browser.** Use `/invoices/preview` and display the returned strings. Format with `lib/format.ts`.
3. Server state lives in TanStack Query only. Query keys are defined in each feature's `api.ts`. No optimistic updates for anything involving money.
4. Forms use React Hook Form + Zod; map `VALIDATION_ERROR` details onto fields; map other `code`s through the friendly-message table in `lib/errors.ts`.
5. Disable submit while a mutation is pending; show a clear success state with next actions (Print, Collect).
6. Print layouts live in `src/print/` and render only the document. They must work for A4, A5 and 80 mm via print settings.
7. Use logical CSS properties (`ms-*`, `me-*`, `ps-*`, `pe-*`). The application and English voice controls use LTR layout; preserve bidirectional isolation where user-entered names or other non-Latin text need it.
8. Accessibility baseline: labelled inputs, keyboard-operable tables and dialogs, visible focus. The fee desk workflow must be fully usable by keyboard.
9. Only call the backend through `lib/api`; never use `fetch` directly in components.
10. **Voice controls:** listen only while activated, show the recognized text and listening state, support immediate stop/cancel, and require explicit confirmation before consequential actions. Never infer confirmation from unrelated speech.
11. Follow [`docs/FRONTEND_DESIGN_GUIDE.md`](docs/FRONTEND_DESIGN_GUIDE.md) for visual styling. Reuse the existing theme tokens and component patterns; preserve routes, content, behavior, keyboard focus, and responsive usability. Do not add a styling system or dependency just for a visual change.

## 6. Rules for Tauri

- Expose only the commands `get_backend_url`, `get_app_info`, `open_backup_folder`. Adding a command or capability requires a note in the PR.
- The sidecar is the only shell permission. Keep the CSP from the design doc.
- The app must terminate the sidecar on exit and show a clear error if the backend cannot start.

---

## 7. Domain invariants (never break these)

1. A student has **at most one enrollment per academic year**; previous enrollments are never edited by promotion.
2. Only **one academic year is current** at a time.
3. A student has **one attendance record per date** (enforced by upsert + unique constraint). Same for teachers.
4. **One non-cancelled monthly invoice** per enrollment per month. `billing_month` is set only when the invoice contains a Monthly Fee line.
5. **One non-cancelled admission invoice** per enrollment.
6. An invoice is paid by **exactly one payment equal to its total** (database-enforced).
7. Package invoices: `final book charge = package_price − Σ price of excluded books`; deductions must not exceed the package price; excluding every book means no book line.
8. Books on an invoice and books in a package **belong to the student's class**.
9. Price or fee changes **never alter existing invoices**.
10. Invoice, receipt and admission numbers are **unique and never reused**, even for cancelled invoices.
11. Students with status `left` or `graduated` receive **no new monthly invoices** and cannot be marked in attendance.
12. Voice navigation and field entry never submit a form or write a record by themselves.
13. Admission submission, invoice issue, payment, invoice cancellation, bulk operations, promotion, and clearing a whole form require explicit confirmation tied to that pending action; cancel/no must leave it unexecuted.
14. A confirmation for one action must never authorize a different action; any material change to the pending action requires a new confirmation.
15. Voice-created records must use the same services and integrity rules as UI-created records; retain command attribution in the audit trail where supported.
16. The microphone is never continuously active, and audio is not retained unless separately approved.

---

## 8. Testing requirements

- Every service function that changes data has an **integration test against real PostgreSQL** (Testcontainers). Do not substitute SQLite.
- The calculator has unit tests plus Hypothesis property tests (total equals sum of lines; book charge between 0 and package price).
- Add a **concurrency test** for payment (two simultaneous payments → exactly one succeeds) and for monthly generation (two simultaneous runs → no duplicates).
- Every new constraint or trigger has a test that proves it rejects bad data.
- Frontend: component tests for forms and the invoice builder; Playwright for the main journeys.
- Bug fix = failing test first, then the fix.
- The acceptance scenarios in section 11 are mandatory automated tests.
- Voice: deterministic tests use pytest marker `voice` and need no network or language model. Cover each supported command and alias, correct field targeting, invalid/uncertain values, unknown and ambiguous commands, confirmation/cancellation, visible listening/stop behavior, and GUI fallback.

## 9. Workflow, commits, Definition of Done

- Small PRs, one concern each. Conventional commits (`feat(fees): …`, `fix(attendance): …`).
- Never change an applied migration; add a new one with a clear name.
- If you change an API schema, regenerate frontend types in the same PR.

A task is **done** when:

- [ ] Behavior matches REQUIREMENTS.md and the invariants above
- [ ] Tests added and passing (`just check` is green)
- [ ] `alembic check` passes and migrations apply on an empty database
- [ ] No new `any`, `# type: ignore` or lint suppressions without a comment explaining why
- [ ] Error cases return stable `code`s and the UI shows a helpful message
- [ ] Docs updated if behavior, API or schema changed
- [ ] Phase checklist below updated

## 10. Boundaries

**Always**

- Read the relevant section of `SYSTEM_DESIGN.md` before implementing a module.
- Run `just check` before finishing.
- Keep business logic in services and the calculator.

**Ask first**

- Changing the meaning of existing columns, invariants or invoice rules.
- Adding a runtime dependency (backend or frontend) or a Tauri capability.
- Anything that changes printed documents' legal content (receipt/invoice wording).
- Adding multi-user authentication, partial payments, refunds or payroll (out of v1 scope).
- Adding a speech-recognition provider that sends audio outside the local device, or changing voice-data retention.
- Changing which consequential voice actions require confirmation or how confirmation is bound to an action.

**Never**

- Use floats for money, or compute invoice totals on the client.
- Edit or delete issued invoices, payments or past enrollments.
- Bypass services from routers, or write raw SQL in routers.
- Edit an applied Alembic migration.
- Expose the backend on a non-loopback interface by default.
- Commit secrets, real student data or database dumps.
- Commit voice recordings or real student data in voice-command fixtures.
- Let speech recognition bypass the fixed command registry, select an approximate action, or satisfy confirmation without explicit operator input.

---

## 11. Acceptance scenarios (must be automated)

| ID    | Scenario                                                                                                                                                | Expected                                                                                                                                            |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| AT-01 | Class 5 package Rs. 1,800; books Math 400, English 350, Science 450, Urdu 300, Computer 500; exclude Math + English; monthly fee 2,000; paper money 500 | Book line 1,050 (list 1,800, two exclusions stored); invoice total **3,550**                                                                        |
| AT-02 | Same package, exclude all five books                                                                                                                    | No book line; total = 2,500; no error                                                                                                               |
| AT-03 | Package 1,000; books A 600, B 600, C 300; exclude A and B                                                                                               | `422 BOOK_DEDUCTION_EXCEEDS_PACKAGE`                                                                                                                |
| AT-04 | Exclude a book that is not in the package or belongs to another class                                                                                   | `BOOK_NOT_IN_PACKAGE` / `BOOK_WRONG_CLASS`                                                                                                          |
| AT-05 | Individual books Math + Urdu                                                                                                                            | Two lines at current prices; no package line                                                                                                        |
| AT-06 | Change Math price to 450 after AT-01 invoice is issued                                                                                                  | Existing invoice unchanged (exclusion snapshot still 400); a new invoice uses 450                                                                   |
| AT-07 | Admission with admission fee 5,000 and the admission-invoice option enabled                                                                              | Student, enrollment, unique `admission_no`, and issued admission invoice created atomically; when disabled, book purchases may still create a book-only invoice |
| AT-08 | Pay an issued invoice                                                                                                                                   | Payment with receipt number, invoice `paid`, amount equals total                                                                                    |
| AT-09 | Pay the same invoice twice, including simultaneously                                                                                                    | One success, others `INVOICE_ALREADY_PAID`                                                                                                          |
| AT-10 | Try to insert a payment with the wrong amount directly in SQL                                                                                           | Rejected by the database (composite FK)                                                                                                             |
| AT-11 | Update items or total of an issued invoice directly in SQL                                                                                              | Rejected (`INVOICE_IMMUTABLE`)                                                                                                                      |
| AT-12 | Generate November invoices twice                                                                                                                        | Second run creates 0, reports skipped; no duplicates; also safe when run concurrently                                                               |
| AT-13 | Cancel an issued invoice with a reason; then issue a new one                                                                                            | Old number retained and unusable; new unique number; monthly uniqueness allows the new invoice                                                      |
| AT-14 | Attendance saved twice for the same class and date with changes                                                                                         | One row per student per date, latest values kept                                                                                                    |
| AT-15 | Mark attendance for a `left` student                                                                                                                    | Rejected with `ENROLLMENT_NOT_ACTIVE`                                                                                                               |
| AT-16 | Promotion: Class 4 → 5, one repeater, one leaver, highest configured class student                                                                        | New enrollments created, old ones `promoted`/`left`/`completed`, highest-class student `graduated`; rerunning the commit skips already enrolled students |
| AT-17 | Set a new current academic year                                                                                                                         | Exactly one current year at all times                                                                                                               |
| AT-18 | Reports: daily/monthly/yearly collection, outstanding, book sales                                                                                       | Match fixture data computed independently                                                                                                           |
| AT-19 | Search students by name, father's name, contact number, admission number; filter by class/status                                                       | Correct, paginated results                                                                                                                        |
| AT-20 | Backup then restore into an empty database                                                                                                              | Row counts and a sample invoice match                                                                                                               |
| AT-21 | Say "Open Student Admission Page"                                                                                                                       | The admission page opens; existing form data is not cleared                                                                                         |
| AT-22 | Start a new admission and request a supported field                                                                                                     | The assistant prompts for that field and writes the recognized value only to that field                                                             |
| AT-23 | Select each supported class using its documented English command                                                                                        | PlayGroup, Nursery, Prep, and Classes 1–10 can be selected; unsupported values are rejected                                                         |
| AT-24 | Provide an invalid or unclear field value                                                                                                               | The assistant explains the problem and asks for a repeat; it does not guess or silently replace the value                                           |
| AT-25 | Review and correct a voice-entered admission using voice, mouse, and keyboard                                                                           | The displayed form reflects the correction and remains editable through all interaction methods                                                     |
| AT-26 | Say "Submit Admission" and decline or cancel the pending confirmation                                                                                  | No student, enrollment, or admission invoice is written                                                                                             |
| AT-27 | Confirm a valid admission once                                                                                                                          | Student and enrollment are saved atomically; admission-fee invoice generation follows the selected form option                                      |
| AT-28 | Request "Clear Admission Form"                                                                                                                         | The form is cleared only after explicit confirmation; cancelling preserves its values                                                               |
| AT-29 | Use an unknown or ambiguous phrase                                                                                                                     | No approximate or unrelated command runs; the assistant requests clarification                                                                      |
| AT-30 | Deliver a low-confidence recognition result for a consequential value                                                                                 | The recognized text is shown and repeated/corrected; no consequential action is submitted                                                           |
| AT-31 | Stop listening during capture                                                                                                                          | Microphone capture stops immediately and the interface visibly returns to a non-listening state                                                     |
| AT-32 | Speech recognition is unavailable                                                                                                                      | The UI reports the failure clearly; the administrator can finish the same workflow with mouse and keyboard                                          |
| AT-33 | Invoke a future invoice/payment voice command when its module is enabled                                                                                | It remains limited to an explicitly registered action and requires confirmation before issuing an invoice or recording payment                       |
| AT-34 | Create a class with default fees and a unique sort order; attempt a duplicate order                                                                      | Class is listed in order with the configured defaults; duplicate sort order is rejected                                                              |
| AT-35 | Admit a student with a book package and admission fee; repeat with an individual book only                                                               | One combined invoice contains the selected lines; book-only purchase omits the admission-fee line                                                     |

---

## 12. Implementation plan

Size key: **S** ≈ ≤ 1 day, **M** ≈ 2–4 days, **L** ≈ 1+ week (for one developer). Work in order; each phase ends with a demoable exit criterion. Tick items as they land.

### Phase 0 — Scaffolding and risk spikes (M)

- [x] P0.1 Monorepo, `just` recipes, `.editorconfig`, pre-commit (ruff, prettier), CI workflow running `just check`
- [x] P0.2 `docker-compose.yml` with PostgreSQL 16; Testcontainers fixture in `conftest.py`
- [x] P0.3 Backend skeleton: config, db, error handlers, `/health`, OpenAPI
- [x] P0.4 Frontend skeleton: Vite + Tailwind + UI components, React Router, API client generated from OpenAPI
- [x] P0.5 **Spike A:** Tauri starts a PyInstaller sidecar on a free port, passes `API_SECRET`, polls `/health`, terminates it on exit
- [x] P0.6 **Spike B:** print a sample A5 invoice from the Tauri webview on the target OS; record the decision (webview print vs ReportLab) in `docs/decisions.md`
- [x] P0.7 Copy requirements and base schema into `docs/`

**Exit:** the desktop window shows backend version and DB status from `/health`.

### Phase 1 — Foundation (M)

- [x] P1.1 Alembic `0001` = base schema verbatim; `0002` = amendments from the design doc; `0003` = idempotent seed (classes 1–10, fee types, sequences, default settings)
- [x] P1.2 ORM models for all tables; `alembic check` in CI
- [x] P1.3 `core`: money, clock, sequences (gapless, year reset), unit of work, error mapping, authenticated `get_actor`, `X-App-Secret` check
- [x] P1.4 Settings service + API (`app_settings`, number sequence config); typed settings model
- [x] P1.5 Academic years: CRUD, set-current (transactional), classes list and management
- [x] P1.6 Frontend shell: layout, navigation, error boundary, toasts, shared components (DataTable, MoneyText, MoneyInput, DatePicker, ConfirmDialog, empty states)
- [x] P1.7 Settings screens (school profile, number sequences, voice assistant, backup) and academic years screen

**Exit:** create an academic year, set it current, edit school profile; migration tests green.

### Phase 2 — Books and packages (M)

- [x] P2.1 Books CRUD (class, name, price, active)
- [x] P2.2 Packages per class and academic year, with items (`class_id` composite FKs), price updates
- [x] P2.3 Copy packages to a new academic year (optional price adjustment)
- [x] P2.4 `GET /classes/{id}/book-options` used by the invoice builder
- [x] P2.5 Frontend: books by class, package editor, package copy panel
- [x] P2.6 Tests: cross-class book in package is rejected by the database; price updates do not touch history

**Exit:** Class 5 books and package configured through the UI.

### Phase 3 — Teachers and students (L)

- [x] P3.1 Teachers: CRUD, `teacher_no` allocation, status, search; frontend list/form/profile + attendance history
- [x] P3.2 Students: profile CRUD, search by name/admission no/class, status transitions (`active → left/graduated`, reinstate)
- [x] P3.3 Enrollments: list history, edit monthly fee / class correction (audited)
- [x] P3.4 Interim admission endpoint (student + enrollment + `admission_no`) and admission form UI
- [x] P3.5 Student profile page with tabs (Overview, Enrollments, Invoices, Attendance)
- [x] P3.6 Tests: AT-19, status rules, one-enrollment-per-year constraint

**Exit:** admit students and teachers, search, and view profiles.

### Phase 4 — Fee invoicing and payments (L) — highest risk, most business value

- [x] P4.1 `calculator.py` pure function with all rules R1–R9; unit + property tests (AT-01…AT-06)
- [x] P4.2 Invoice service: preview, save/edit drafts, issue after validation with immutable snapshots, cancel, list/filter, detail
- [x] P4.3 Payment service and receipts (AT-08…AT-10), audit log entries
- [x] P4.4 Wire the **admission invoice** and book-purchase lines into the admission endpoint and form (AT-07)
- [x] P4.5 Monthly generation with dry run, advisory lock, batching (AT-12)
- [x] P4.6 Frontend **invoice builder** with live preview, package checklist and warnings
- [x] P4.7 Frontend **collect payment** desk (search by invoice no / admission no / name; keyboard-first), invoices list, outstanding list, monthly generation dialog with draft review before issue
- [x] P4.8 Print templates: fee slip (office/student copy) and receipt (`A4`/`A5`/`80mm`); print settings
- [x] P4.9 Student profile Invoices tab
- [x] P4.10 DB trigger tests (AT-10, AT-11), concurrency tests (AT-09, AT-12), cancel and re-issue (AT-13)

**Exit:** admit a student → issue invoice with a customized book package → collect payment → print receipt.

### Phase 5 — Attendance (M)

- [x] P5.1 Student attendance: roster endpoint, bulk upsert, history, validation (AT-14, AT-15)
- [x] P5.2 Teacher attendance: same pattern
- [x] P5.3 Percentage calculation per settings; class-wise summary
- [x] P5.4 Frontend attendance screens ("mark all present" + exceptions), history on profiles
- [x] P5.5 Daily and monthly attendance reports (screen, print, CSV)

**Exit:** a full day of attendance for a class can be marked and corrected; monthly report prints.

### Phase 6 — Academic year rollover and promotion (M)

- [x] P6.1 Promotion preview with proposed actions
- [x] P6.2 Promotion commit (advisory lock, atomic, skip already enrolled, graduation from the highest configured class) (AT-16)
- [x] P6.3 Set-current flow and package copy integration (AT-17)
- [x] P6.4 Frontend promotion wizard (preview → adjust → commit → set current)
- [ ] P6.5 Rehearsal on a seeded database with 500+ students; verify timing and results

**Exit:** a year rollover can be performed end to end without touching historical data.

### Phase 7 — Dashboard and reports (M)

- [x] P7.1 `reports/queries.py`: collection (daily/monthly/yearly), outstanding, admissions, book and package sales, class distribution
- [x] P7.2 Dashboard endpoint and screen
- [x] P7.3 Report screens with filters, print layout and CSV export (AT-18)
- [x] P7.4 Verify report totals against independent SQL in tests

**Exit:** dashboard and all listed reports match fixture data.

### Phase 8 — Hardening, packaging, handover (M–L)  ← START NEXT

- [ ] P8.1 Backup (button + daily job + retention), restore script, restore drill (AT-20)
- [ ] P8.2 Startup migration under advisory lock with automatic pre-migration backup
- [ ] P8.3 Mode B (LAN) option with warning banner and docs
- [ ] P8.4 UTF-8 name/print rendering check; verify non-Latin text does not break the English LTR interface
- [ ] P8.5 Installer: `npm run tauri build` (`pnpm tauri build`), signed if possible; evaluate embedded PostgreSQL bundling
- [ ] P8.6 Playwright E2E for the main journeys; performance check with a 3,000-student dataset
- [ ] P8.7 User guide for front-desk staff (admission, invoicing, collection, attendance, promotion, backup)
- [ ] P8.8 User acceptance testing with the school using the open questions in the design doc; update defaults

**Exit:** installable build, tested backup/restore, signed-off UAT.

### Phase 9: English voice foundation (M)

Starts after the admission form and its validation behavior are available. Voice remains a fixed-command interface; it is not an open-ended assistant.

- [x] P9.1 Implement the documented English command catalogue and explicit aliases for navigation, form start, field selection, value entry, review, correction, clearing, and help.
- [x] P9.2 Add speech capture that is activated only by the user, visibly indicates listening, can be stopped immediately, and does not retain audio.
- [x] P9.3 Match recognized text to exactly one registered command; unknown or ambiguous results ask for clarification and cause no action.
- [x] P9.4 Connect supported commands to the existing UI fields and validations. Only the currently requested or explicitly selected field may receive a value.
- [x] P9.5 Implement review, repeat, next/previous field, correct/clear field, cancel task, and confirmed full-form clearing.
- [x] P9.6 Require action-specific confirmation before admission submission; cancellation/no must leave all records unchanged.
- [x] P9.7 Cover command aliases, field targeting, invalid values, ambiguity, confirmation, stop/cancel, and unavailable-recognition fallback with deterministic tests.
- [x] P9.8 Add voice assistance for invoice, attendance, or other supported modules only after each corresponding workflow exists; register commands explicitly and require confirmation for consequential actions.

**Exit:** documented English commands can navigate to and complete supported admission fields; invalid/unknown speech is safe, submission is confirmed, and the complete GUI workflow remains available.

### Phase 10: Voice coverage for implemented modules (M)

- [x] P10.1 Add only approved fixed commands for modules already implemented, following the command registry and matching the existing GUI behavior.
- [x] P10.2 Add explicit voice confirmation before invoice issue, payment, invoice cancellation, bulk actions, or promotion; do not allow voice to invoke unsupported operations.
- [x] P10.3 Add tests proving commands cannot target an unintended field/action and that cancellation or stale confirmation has no side effects.
- [x] P10.4 Keep user-facing prompts and errors in English and show recognized speech so the operator can review and correct it.

**Exit:** each enabled command is documented, tested, validated through existing services, and does not change the supported product scope.

### Phase 11: Voice hardening and UAT (S–M)  ← VERIFY WITH SCHOOL STAFF

- [ ] P11.1 Verify microphone permission, visible listening state, immediate stop, no background capture, and no audio retention in Tauri desktop build.
- [ ] P11.2 Test recognition failure and low-confidence behavior in live microphone sessions; require repeat/correction rather than guessing.
- [ ] P11.3 Test explicit action confirmation, cancel/no behavior, and action-to-confirmation binding end-to-end across all desktop pages.
- [ ] P11.4 Run the supported English command catalogue with school staff and update only approved command aliases.

**Exit:** the voice assistant safely executes only documented commands while all tasks remain fully usable with mouse and keyboard.

### Dependency order

```
P0 → P1 → P2 ─┐
        └→ P3 ┴→ P4 → P5 → P6 → P7 → P8
```

(P5 can start in parallel with P4 once P3 is done.)

```
P3 (admission form) ─────────▶ P9 → P10 → P11
```

---

## 13. Open questions to resolve with the school

Defaults are listed in `docs/SYSTEM_DESIGN.md` section 14. Do not block on them: implement the default, keep it configurable, and flag any assumption in the PR.

1. Attendance percentage formula (Late and Leave handling).
2. Package discount behavior when most books are excluded.
3. Default invoice due date and paper size for slips and receipts.
4. Admission number format and whether numbers reset each year.
5. Whether Urdu text must appear on printed documents.
6. Whether paper money has a per-class default amount.
7. Voice recognition provider and deployment details, if these affect the selected speech-recognition implementation.
