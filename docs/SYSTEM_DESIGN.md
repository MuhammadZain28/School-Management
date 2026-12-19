# School Management System — System Design

**Stack:** React + Tauri (desktop shell) · FastAPI (Python) · PostgreSQL
**Status:** Draft v1.2, aligned with the English fixed-command voice scope in the requirements
**Companion docs:** `AGENTs.md` (plan + rules), `docs/REQUIREMENTS.md` (functional scope), `docs/schema/0001_base_schema.sql` (base schema), `docs/FRONTEND_DESIGN_GUIDE.md` (visual reference)

---

## 1. Scope, scale and constraints

| Item        | Decision                                                                                                                              |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Users       | One local administrator account; no roles or multi-user account management                                                          |
| Data volume | ≤ 3,000 students, ≤ 60 teachers, ~10 years of history. Tiny for PostgreSQL; no caching, queues or read replicas needed                |
| Classes     | PlayGroup, Nursery, Prep, and Classes 1–10 by default; administrator-managed names and order; no sections                            |
| Currency    | Single currency (Rs.), 2 decimal places                                                                                               |
| Payments    | Full payment only; one payment per invoice                                                                                            |
| Deployment  | Local PC or restricted school LAN. Never exposed to the public internet in v1                                                         |
| Language    | English UI and fixed English voice commands; database text remains UTF-8 for names and other entered data                           |
| Voice       | Fixed English commands for supported navigation and form entry; consequential actions require explicit confirmation (section 15)     |

Out of scope for v1: multi-user accounts and roles, partial payments, refunds/credit notes, payroll, holidays calendar, SMS/WhatsApp, multi-school, open-ended conversational voice actions, and background/always-on listening. Additional fixed voice commands for other modules are enabled only when those workflows are implemented and explicitly registered.

---

## 2. Architecture

### 2.1 Component view

```
┌──────────────────────────── Desktop PC ────────────────────────────┐
│                                                                    │
│  ┌───────────────── Tauri app (Rust shell) ─────────────────┐      │
│  │  WebView: React + TypeScript (Vite)                       │      │
│  │    TanStack Query · React Router · React Hook Form + Zod  │      │
│  │    Print templates (A4/A5/80mm) via window.print()        │      │
│  │                                                           │      │
│  │  Rust: spawn/stop sidecar · pick free port · app data dir │      │
│  └──────────────┬──────────────────────────┬─────────────────┘      │
│                 │ HTTP/JSON (127.0.0.1)    │ spawn                  │
│                 ▼                          ▼                        │
│  ┌─────────────────────────────────────────────────────┐            │
│  │ FastAPI sidecar (PyInstaller binary)                │            │
│  │  routers → services (transactions) → SQLAlchemy     │            │
│  │  Alembic migrations run at startup                  │            │
│  └──────────────────────────┬──────────────────────────┘            │
│                             │ psycopg 3 (localhost:5432)            │
│                             ▼                                       │
│                    ┌────────────────┐        ┌──────────────────┐   │
│                    │  PostgreSQL 16 │──────▶ │ pg_dump backups  │   │
│                    └────────────────┘        └──────────────────┘   │
└────────────────────────────────────────────────────────────────────┘
```

### 2.2 Deployment modes

| Mode                       | Description                                                                                                                                      | When                                                                          |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| **A. Single PC (default)** | Tauri starts the FastAPI sidecar on a random loopback port; PostgreSQL runs locally                                                              | One front-desk computer                                                       |
| **B. LAN server**          | FastAPI + PostgreSQL on one server PC bound to the LAN interface; Tauri clients read `server_url` from their settings and do not start a sidecar | More than one desk. Requires an explicit opt-in and the warning in section 10 |

The frontend only ever talks to a configurable `API_BASE_URL`, so both modes use identical code.

### 2.3 Layering (backend)

```
HTTP request
  → router        (parse/validate with Pydantic, map to service call, map errors)
  → service       (business rules, ONE database transaction per call)
  → models        (SQLAlchemy 2.0 ORM / Core)
  → PostgreSQL    (constraints + triggers as the last line of defence)
```

Rules: routers contain no business logic; services never import FastAPI; services raise domain exceptions, never `HTTPException`; only services open transactions.

---

## 3. Key design decisions

| #   | Decision                                                                                                                                                                                                      | Reason                                                                                                     |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| D1  | Synchronous SQLAlchemy 2.0 + psycopg 3, plain `def` endpoints                                                                                                                                                 | Low concurrency; simpler transactions and tests than async; FastAPI runs them in a threadpool              |
| D2  | Alembic migrations are the schema source of truth; ORM models mirror them; CI runs `alembic check`                                                                                                            | Prevents drift between SQL and models                                                                      |
| D3  | **Server is authoritative for all money calculations.** The UI calls `/invoices/preview` and never re-implements the calculator                                                                               | One implementation, no float rounding bugs in JS                                                           |
| D4  | Money is `NUMERIC(…,2)` in DB, `Decimal` in Python, **string** in JSON and TypeScript                                                                                                                         | No floating point anywhere                                                                                 |
| D5  | Draft invoices may be saved and edited while draft; issuing validates and snapshots the invoice, after which it is immutable. Corrections = cancel + re-issue                                              | Supports invoice review and draft requirements without changing issued financial history                  |
| D6  | Invoice, receipt and admission numbers come from a gapless `number_sequences` table, allocated inside the creating transaction                                                                                | Printed slips need no gaps; rollback releases the number                                                   |
| D7  | Full payment is enforced by the database (composite FK on `(invoice_id, amount_paid)` → `(id, total_amount)`), not only by code                                                                               | Cannot be bypassed by a bug or script                                                                      |
| D8  | Wire format is `snake_case`; TypeScript types are generated from OpenAPI                                                                                                                                      | No mapping layer, no hand-written API types                                                                |
| D9  | Printing uses HTML/CSS print templates rendered in the webview                                                                                                                                                | Editable invoice formats without a PDF library; verified in a Phase 0 spike, with ReportLab as fallback    |
| D10 | Backend binds to `127.0.0.1` by default; a per-launch secret header ties the sidecar to the Tauri app                                                                                                         | Limits access to the local desktop app                                                                      |
| D11 | One `get_actor()` dependency resolves the active administrator session. Write services take an `ActionContext(actor, source, voice_command_id)`                                                              | Identifies the operator consistently and traces actions made by voice                                       |
| D12 | Voice recognition maps only to an explicit English command catalogue and predefined actions; no open-ended conversational or model-generated actions                                                        | Predictable behavior and a clear boundary for supported voice operations                                   |
| D13 | Voice may navigate and populate supported form fields, but consequential actions require explicit confirmation tied to that pending action                                                                  | Recognition errors must not submit or alter records without operator approval                               |
| D14 | Unknown, ambiguous, invalid, or low-confidence input asks for clarification or correction; it never triggers an approximate action                                                                            | Prevents unintended navigation, data entry, or writes                                                       |
| D15 | Microphone capture is user-activated, visibly indicated, immediately stoppable, and not continuous; audio is not retained unless separately approved                                                          | Makes voice activity observable and limits unnecessary audio collection                                     |
| D16 | Voice and mouse/keyboard interaction share the same forms, validation, and backend services; the GUI remains fully usable when recognition is unavailable                                                     | Avoids a second business-rule path and keeps voice optional                                                 |
| D17 | Each implemented voice command has an explicit mapping, validation, and automated test                                                                                                                      | Maintains a reviewable, bounded command surface                                                            |

---

## 4. Backend design

### 4.1 Modules

Each module folder contains `models.py`, `schemas.py`, `service.py`, `router.py` (and `calculator.py`/`queries.py` where noted).

| Module       | Responsibility                                                                                                                                                                                                           |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `academic`   | Academic years, set-current, classes, promotion                                                                                                                                                                          |
| `books`      | Books, packages, package items, package copy to a new year                                                                                                                                                               |
| `students`   | Admission, profiles, search, status, enrollments                                                                                                                                                                         |
| `teachers`   | Teacher records, teacher numbers                                                                                                                                                                                         |
| `fees`       | Fee types, invoice calculator (pure), invoice lifecycle, payments, receipts, monthly generation                                                                                                                          |
| `attendance` | Student and teacher attendance (shared logic, two tables)                                                                                                                                                                |
| `reports`    | Read-only queries for dashboard and reports (SQLAlchemy Core, no ORM entities)                                                                                                                                           |
| `settings`   | `app_settings`, number sequence config, backup trigger                                                                                                                                                                   |
| `voice`      | English fixed-command assistant: speech recognition, command registry, form-field interaction, confirmation state, and routing through existing modules (section 15)                                               |

### 4.2 Core package (`app/core`)

| File           | Purpose                                                                                                          |
| -------------- | ---------------------------------------------------------------------------------------------------------------- |
| `config.py`    | Pydantic settings: `DATABASE_URL`, `HOST`, `PORT`, `DATA_DIR`, `API_SECRET`, `CORS_ORIGINS`, `SCHOOL_TZ` default |
| `db.py`        | Engine, session factory, `unit_of_work()` context manager                                                        |
| `errors.py`    | `DomainError(code, message, details)` hierarchy, exception handlers, constraint-name → error-code map            |
| `money.py`     | `Money` helpers, `quantize_2dp()` (ROUND_HALF_UP), Pydantic serializer to string                                 |
| `sequences.py` | `next_number(session, key, today)`                                                                               |
| `clock.py`     | `today()`/`now()` injectable for tests, school timezone conversion                                               |
| `deps.py`      | `get_session`, `get_actor` (stub), `ActionContext`, `require_api_secret`                                         |

### 4.3 Transactions and concurrency

- One service call = one transaction (`with unit_of_work() as s:`); routers never commit.
- `pay_invoice`: `SELECT … FROM fee_invoices WHERE id=:id FOR UPDATE`, check status, insert payment, set status. A second click returns `409 INVOICE_ALREADY_PAID`.
- Sequences: `SELECT … FOR UPDATE` on the `number_sequences` row, increment, insert the document in the same transaction.
- Bulk jobs (monthly generation, promotion commit): `pg_advisory_xact_lock(<job key>)` so two clicks or two PCs cannot run the same job at once. Unique indexes remain the final guard.
- Isolation: default READ COMMITTED is sufficient given the explicit locks and constraints.

### 4.4 Error model

All errors return:

```json
{
  "code": "BOOK_DEDUCTION_EXCEEDS_PACKAGE",
  "message": "Excluded books (Rs. 1,200.00) exceed the package price (Rs. 1,000.00).",
  "details": { "package_price": "1000.00", "deductions": "1200.00" }
}
```

Validation failures (422) use `code: "VALIDATION_ERROR"` with `details.fields = [{path, message}]` so forms can attach messages to inputs.

Domain codes: `NO_CURRENT_ACADEMIC_YEAR`, `ENROLLMENT_NOT_ACTIVE`, `STUDENT_NOT_ACTIVE`, `MONTHLY_INVOICE_EXISTS`, `BOOK_NOT_IN_PACKAGE`, `BOOK_WRONG_CLASS`, `BOOK_DEDUCTION_EXCEEDS_PACKAGE`, `INVOICE_TOTAL_NOT_POSITIVE`, `INVOICE_NOT_PAYABLE`, `INVOICE_ALREADY_PAID`, `PAYMENT_AMOUNT_MISMATCH`, `INVOICE_IMMUTABLE`, `PROMOTION_TARGET_EXISTS`, `INVALID_STATUS_TRANSITION`, `NOT_FOUND`, `CONFLICT`.

Database constraint violations are translated by constraint name (for example `uq_monthly_student_invoice` → `MONTHLY_INVOICE_EXISTS`), so a race that slips past service checks still returns a clean error.

---

## 5. Database design

### 5.1 Entity overview

```
academic_years ──< student_enrollments >── students
                        │   └── classes ──< books ──< book_package_items >── book_packages >── academic_years
                        │                                                      │
                        ├──< student_attendance                                 │
                        └──< fee_invoices ──< fee_invoice_items ────────────────┘ (book_id / package_id)
                                  │                 └──< invoice_item_excluded_books   (new)
                                  └── payments (1:1, full amount)

teachers ──< teacher_attendance
voice_sessions ──< voice_commands ──< voice_turns      (fixed-command state; voice_command_id also on students, fee_invoices, payments, audit_log)
number_sequences · app_settings · audit_log · fee_types      (new / supporting)
```

### 5.2 Review of the base schema

The supplied schema is solid: normalized, with sensible CHECKs, partial unique indexes and composite FKs. Gaps found while mapping it to the requirements:

| #   | Finding                                                                                          | Impact                                                | Fix (migration `0002`)                                                                                    |
| --- | ------------------------------------------------------------------------------------------------ | ----------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| G1  | `book_package_items` has no `class_id`, so `uq_book_class` and `uq_package_class` are never used | A book from Class 7 could be put in a Class 5 package | Add `class_id` + composite FKs                                                                            |
| G2  | Invoice total is not stored; `payments.amount_paid` is not tied to it                            | "Full payment only" depends on application code       | Store `total_amount`; composite FK `payments(invoice_id, amount_paid)` → `fee_invoices(id, total_amount)` |
| G3  | Package exclusions (which books were left out, at what price) are not recorded                   | Cannot reprint or audit the book charge               | Add `invoice_item_excluded_books` and `fee_invoice_items.list_price`                                      |
| G4  | Issued invoices and payments are not protected from edits                                        | Violates "historical records must not change"         | Immutability triggers                                                                                     |
| G5  | No teacher identification number                                                                 | Required by section 3 of the requirements             | Add `teachers.teacher_no`                                                                                 |
| G6  | No storage for settings or number formats                                                        | Required by section 9                                 | Add `app_settings`, `number_sequences`                                                                    |
| G7  | Fee types are looked up by display name, which admins can edit                                   | Fragile business logic                                | Add immutable `fee_types.code`                                                                            |
| G8  | No distinction between admission and regular invoices                                            | Cannot enforce one admission invoice per enrollment   | Add `invoice_type`                                                                                        |
| G9  | `updated_at` is never refreshed                                                                  | Stale audit info                                      | `set_updated_at` trigger                                                                                  |
| G10 | No audit trail while there are no user accounts                                                  | Cancellations and promotions cannot be traced         | Add `audit_log`                                                                                           |

### 5.3 Migration `0002_amendments` (SQL)

Apply after `0001` (the base schema, unchanged). Tables are empty at this point, so `NOT NULL` additions are safe.

```sql
-- G7: stable fee type codes -------------------------------------------------
ALTER TABLE fee_types ADD COLUMN code VARCHAR(30);
UPDATE fee_types SET code = CASE name
    WHEN 'Admission Fee' THEN 'ADMISSION'
    WHEN 'Monthly Fee'   THEN 'MONTHLY'
    WHEN 'Paper Money'   THEN 'PAPER'
    WHEN 'Other Charges' THEN 'OTHER'
    WHEN 'Book Charges'  THEN 'BOOKS' END;
ALTER TABLE fee_types ALTER COLUMN code SET NOT NULL;
ALTER TABLE fee_types ADD CONSTRAINT uq_fee_type_code UNIQUE (code);

-- G5: teacher numbers -------------------------------------------------------
ALTER TABLE teachers ADD COLUMN teacher_no VARCHAR(50) NOT NULL;
ALTER TABLE teachers ADD CONSTRAINT uq_teacher_no UNIQUE (teacher_no);

-- G6: numbering and settings ------------------------------------------------
CREATE TABLE number_sequences (
    key         VARCHAR(30) PRIMARY KEY,           -- admission | invoice | receipt | teacher
    prefix      VARCHAR(20) NOT NULL DEFAULT '',
    padding     SMALLINT    NOT NULL DEFAULT 5 CHECK (padding BETWEEN 1 AND 12),
    next_value  BIGINT      NOT NULL DEFAULT 1 CHECK (next_value >= 1),
    include_year  BOOLEAN   NOT NULL DEFAULT FALSE, -- e.g. INV-2026-000123
    reset_yearly  BOOLEAN   NOT NULL DEFAULT FALSE,
    last_year   SMALLINT,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
INSERT INTO number_sequences (key, prefix, padding) VALUES
    ('admission', 'ADM-', 5), ('invoice', 'INV-', 6),
    ('receipt',   'RCT-', 6), ('teacher', 'TCH-', 4);

CREATE TABLE app_settings (
    key        VARCHAR(100) PRIMARY KEY,
    value      JSONB        NOT NULL,
    updated_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- G8 + G2: invoice type and stored total ------------------------------------
ALTER TABLE fee_invoices
    ADD COLUMN invoice_type  VARCHAR(20) NOT NULL DEFAULT 'regular',
    ADD COLUMN total_amount  NUMERIC(14,2),
    ADD COLUMN issued_at     TIMESTAMPTZ,
    ADD COLUMN paid_at       TIMESTAMPTZ,
    ADD COLUMN cancelled_at  TIMESTAMPTZ,
    ADD COLUMN cancel_reason TEXT;

ALTER TABLE fee_invoices
    ADD CONSTRAINT chk_invoice_type CHECK (invoice_type IN ('admission', 'regular')),
    ADD CONSTRAINT chk_total_positive CHECK (total_amount IS NULL OR total_amount > 0),
    ADD CONSTRAINT chk_issued_has_total CHECK (status = 'draft' OR total_amount IS NOT NULL),
    ADD CONSTRAINT chk_admission_no_month CHECK (invoice_type <> 'admission' OR billing_month IS NULL),
    ADD CONSTRAINT uq_invoice_total UNIQUE (id, total_amount);

CREATE UNIQUE INDEX uq_admission_invoice
    ON fee_invoices (enrollment_id)
    WHERE invoice_type = 'admission' AND status <> 'cancelled';

CREATE INDEX idx_invoices_outstanding
    ON fee_invoices (invoice_date) WHERE status = 'issued';

-- G2: payment must equal the invoice total (full payment only) ---------------
ALTER TABLE payments DROP CONSTRAINT fk_payment_invoice;
ALTER TABLE payments
    ADD CONSTRAINT fk_payment_invoice_total
    FOREIGN KEY (invoice_id, amount_paid)
    REFERENCES fee_invoices (id, total_amount);

-- G3: record package exclusions ---------------------------------------------
ALTER TABLE fee_invoice_items
    ADD COLUMN list_price NUMERIC(12,2),      -- package list price before deductions
    ADD CONSTRAINT chk_item_list_price CHECK (list_price IS NULL OR list_price >= unit_price);

CREATE TABLE invoice_item_excluded_books (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_item_id BIGINT       NOT NULL REFERENCES fee_invoice_items(id),
    book_id         BIGINT       NOT NULL REFERENCES books(id),
    book_name       VARCHAR(150) NOT NULL,                       -- snapshot
    deducted_amount NUMERIC(12,2) NOT NULL CHECK (deducted_amount >= 0), -- snapshot
    CONSTRAINT uq_excluded_item_book UNIQUE (invoice_item_id, book_id)
);
CREATE INDEX idx_excluded_books_item ON invoice_item_excluded_books (invoice_item_id);
CREATE INDEX idx_invoice_items_book    ON fee_invoice_items (book_id)    WHERE book_id IS NOT NULL;
CREATE INDEX idx_invoice_items_package ON fee_invoice_items (package_id) WHERE package_id IS NOT NULL;

-- G1: package items must match the package's class ---------------------------
ALTER TABLE book_package_items ADD COLUMN class_id SMALLINT NOT NULL;
ALTER TABLE book_package_items
    DROP CONSTRAINT fk_package_item_package,
    DROP CONSTRAINT fk_package_item_book,
    ADD CONSTRAINT fk_package_item_package
        FOREIGN KEY (package_id, class_id) REFERENCES book_packages (id, class_id),
    ADD CONSTRAINT fk_package_item_book
        FOREIGN KEY (book_id, class_id)    REFERENCES books (id, class_id);

-- G4: immutability and legal status transitions ------------------------------
CREATE FUNCTION guard_invoice_items() RETURNS trigger AS $$
DECLARE
    v_invoice_id BIGINT;
    v_status     TEXT;
BEGIN
    IF TG_OP = 'DELETE' THEN v_invoice_id := OLD.invoice_id;
    ELSE v_invoice_id := NEW.invoice_id; END IF;

    SELECT status INTO v_status FROM fee_invoices WHERE id = v_invoice_id;
    IF v_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'INVOICE_IMMUTABLE: items of a % invoice cannot change', v_status;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER trg_invoice_items_guard
BEFORE INSERT OR UPDATE OR DELETE ON fee_invoice_items
FOR EACH ROW EXECUTE FUNCTION guard_invoice_items();
-- Same pattern (joined through fee_invoice_items) for invoice_item_excluded_books.

CREATE FUNCTION guard_invoice_header() RETURNS trigger AS $$
BEGIN
    IF NOT (OLD.status = NEW.status
         OR (OLD.status = 'draft'  AND NEW.status = 'issued')
         OR (OLD.status = 'issued' AND NEW.status IN ('paid', 'cancelled'))) THEN
        RAISE EXCEPTION 'INVALID_STATUS_TRANSITION: % -> %', OLD.status, NEW.status;
    END IF;
    IF OLD.status <> 'draft' AND (
           NEW.invoice_no    IS DISTINCT FROM OLD.invoice_no
        OR NEW.student_id    IS DISTINCT FROM OLD.student_id
        OR NEW.enrollment_id IS DISTINCT FROM OLD.enrollment_id
        OR NEW.total_amount  IS DISTINCT FROM OLD.total_amount
        OR NEW.billing_month IS DISTINCT FROM OLD.billing_month
        OR NEW.billing_year  IS DISTINCT FROM OLD.billing_year) THEN
        RAISE EXCEPTION 'INVOICE_IMMUTABLE: issued invoice fields cannot change';
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER trg_invoice_header_guard
BEFORE UPDATE ON fee_invoices
FOR EACH ROW EXECUTE FUNCTION guard_invoice_header();

CREATE FUNCTION forbid_delete() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'Deleting from % is not allowed', TG_TABLE_NAME; END $$ LANGUAGE plpgsql;

CREATE FUNCTION forbid_modification() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION '% rows are immutable', TG_TABLE_NAME; END $$ LANGUAGE plpgsql;

CREATE TRIGGER trg_no_delete_invoices    BEFORE DELETE ON fee_invoices        FOR EACH ROW EXECUTE FUNCTION forbid_delete();
CREATE TRIGGER trg_no_delete_students    BEFORE DELETE ON students            FOR EACH ROW EXECUTE FUNCTION forbid_delete();
CREATE TRIGGER trg_no_delete_enrollments BEFORE DELETE ON student_enrollments FOR EACH ROW EXECUTE FUNCTION forbid_delete();
CREATE TRIGGER trg_payments_immutable    BEFORE UPDATE OR DELETE ON payments  FOR EACH ROW EXECUTE FUNCTION forbid_modification();

-- G9: updated_at --------------------------------------------------------------
CREATE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_students_updated BEFORE UPDATE ON students FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_teachers_updated BEFORE UPDATE ON teachers FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- G10: audit trail --------------------------------------------------------------
CREATE TABLE audit_log (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    action      VARCHAR(50) NOT NULL,        -- invoice.issue, invoice.cancel, payment.create, promotion.commit ...
    entity_type VARCHAR(50) NOT NULL,
    entity_id   BIGINT,
    details     JSONB NOT NULL DEFAULT '{}'
);
CREATE INDEX idx_audit_entity ON audit_log (entity_type, entity_id);
CREATE INDEX idx_audit_time   ON audit_log (occurred_at);
```

Notes:

- Invoice creation inserts a draft header and its items (and exclusions) in one transaction. Drafts may be reviewed and edited; issuing validates and snapshots the total. After issue, nothing about the invoice can change except its status (`issued → paid | cancelled`).
- Trigger errors surface to the API as `INVOICE_IMMUTABLE` / `INVALID_STATUS_TRANSITION` through the error map.
- Seed migrations insert PlayGroup, Nursery, Prep, Classes 1–10, fee types, sequences, and default settings. Migration 0006 adds class default fees and supports additional ordered classes.

### 5.4 Default `app_settings` keys

| Key                                  | Example value                                                                                    |
| ------------------------------------ | ------------------------------------------------------------------------------------------------ |
| `school.profile`                     | `{name, address, phone, email, logo_data_url}`                                                   |
| `school.timezone`                    | `"Asia/Karachi"`                                                                                 |
| `fees.default_due_days`              | `10`                                                                                             |
| `print.invoice`                      | `{paper: "A5", header_note, footer_note, copies: ["office","student"]}`                          |
| `print.receipt`                      | `{paper: "A5" or "80mm", footer_note}`                                                           |
| `attendance.count_late_as_present`   | `true`                                                                                           |
| `attendance.leave_counts_as_absence` | `true`                                                                                           |
| `attendance.allow_future_dates`      | `false`                                                                                          |
| `backup.folder`, `backup.keep_days`  | `"…"`, `30`                                                                                      |
| `voice`                                  | Voice assistant enablement and fixed-command settings; defaults in `0004_voice_assistant.sql`, described in section 15 |

Settings are validated by a typed Pydantic model on write; unknown keys are rejected.

---

### 5.5 Voice assistant schema (migration `0004_voice_assistant`)

Full SQL: `docs/schema/0004_voice_assistant.sql`. Apply after `0002`. The migration supports the English fixed-command workflow without storing recognized transcripts or audio:

| Change                                                     | Purpose                                                                                                            |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `voice_sessions`                                           | Session state and activity timestamps for explicitly activated voice interactions                                 |
| `voice_commands`                                           | Fixed command name from the initial allowlist, lifecycle state, expiry, and action-bound confirmation metadata; one open command per session |
| `voice_turns`                                              | Input mode and speech-recognition metadata only; recognized text and audio are not persisted by default            |
| `students`, `fee_invoices`, `payments`: `voice_command_id` | Traceability and exactly-once protection for voice-originated writes                                              |
| `audit_log.source`, `audit_log.voice_command_id`           | Marks actions as `ui`, `voice` or `system`; a CHECK ties voice audit entries to a command                          |
| `guard_invoice_header()` replaced                          | Keeps voice attribution immutable once an invoice leaves draft status                                              |
| `app_settings` key `voice`                                 | Disabled-by-default settings for fixed English commands and non-retention of audio                                |

---

## 6. Domain rules and workflows

### 6.1 Invoice calculator (pure function, `fees/calculator.py`)

Input: enrollment snapshot (id, class, monthly fee), flags for monthly fee (with month/year), paper money amount, custom charges, and one book selection. The calculator performs no I/O; the service loads data and passes it in.

Book selection is exactly one of:

- `none`
- `package`: `{package_id, excluded_book_ids[]}`
- `individual`: `{book_ids[]}`

Rules:

| Rule                    | Behavior                                                                                                                                                                                                                                                                                                                                                                                               |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| R1 Monthly fee          | Line = `enrollment.monthly_fee` (snapshot). Requires `billing_month`/`billing_year`. `billing_month` is set **only** when the invoice contains a monthly-fee line, otherwise a paper-money-only invoice would block that month's real monthly invoice                                                                                                                                                  |
| R2 Paper money          | Admin enters an amount > 0 per invoice (monthly, yearly or ad hoc)                                                                                                                                                                                                                                                                                                                                     |
| R3 Custom charges       | Free-text description, quantity, unit price, fee type `OTHER`                                                                                                                                                                                                                                                                                                                                          |
| R4 Package              | Package must be active, belong to the student's class and academic year. Excluded books must belong to the package. `deductions = Σ price of excluded books` at current prices. Require `deductions ≤ package_price`, else `BOOK_DEDUCTION_EXCEEDS_PACKAGE`. Line `unit_price = package_price − deductions`, `list_price = package_price`. One row per excluded book is stored with its price snapshot |
| R4a All books excluded  | Treated as `none`: no book line, no error                                                                                                                                                                                                                                                                                                                                                              |
| R4b Result is exactly 0 | Line omitted and warning `BOOK_CHARGE_ZERO` returned                                                                                                                                                                                                                                                                                                                                                   |
| R5 Individual books     | Each book must be active and belong to the student's class; no duplicates; one line per book at current price                                                                                                                                                                                                                                                                                          |
| R6 No double charging   | Package and individual selection are mutually exclusive in one invoice. Preview returns warning `BOOK_ALREADY_INVOICED` (non-blocking) when the same book is already on a non-cancelled invoice for this enrollment                                                                                                                                                                                    |
| R7 Totals               | `total = Σ quantity × unit_price`, must be > 0 (`INVOICE_TOTAL_NOT_POSITIVE`). Zero-value lines are rejected                                                                                                                                                                                                                                                                                           |
| R8 Eligibility          | Student `active` and enrollment `active`                                                                                                                                                                                                                                                                                                                                                               |
| R9 Due date             | `invoice_date + fees.default_due_days` unless the admin overrides                                                                                                                                                                                                                                                                                                                                      |

Worked example from the requirements (Class 5):

```
Package price                       1,800
Books: Math 400, English 350, Science 450, Urdu 300, Computer 500 (sum 2,000)
Exclude Math + English              − 750   → book charge 1,050
Monthly fee 2,000 + Paper money 500 + Books 1,050 = Rs. 3,550
```

(The 4,500 figure in the requirements is explicitly illustrative and uses the individual-price sum, not the package logic.)

### 6.2 Admission

`POST /students/admissions` (one transaction):

1. Require a current academic year.
2. Allocate `admission_no`.
3. Insert `students` (status `active`).
4. Insert `student_enrollments` for the current year with `class_id`, `monthly_fee`, `admission_fee`.
5. If the administrator selected an admission fee or books, create one `admission` invoice with the applicable `ADMISSION` and book/package lines, then issue it with an allocated invoice number. If no positive charge remains, do not create an invoice.
6. Return `{student, enrollment, invoice | null}`; when an invoice exists, the UI offers "Print fee slip" and "Collect now".

The selected class's monthly and admission fee defaults prefill editable form values for this new enrollment. Later changes to class defaults do not alter existing enrollments or invoices. Book/package selections use the current academic year's active options and the normal invoice calculator.

Payment happens through the normal fee collection flow.

### 6.3 Payment

`POST /invoices/{id}/payments` with `{payment_method, notes?}`; the amount is **not** trusted from the client, it is read from `invoice.total_amount` (the client may echo `amount_paid` and a mismatch returns `PAYMENT_AMOUNT_MISMATCH`, which protects against stale screens).

1. Lock the invoice row.
2. Status must be `issued`, else `INVOICE_ALREADY_PAID` / `INVOICE_NOT_PAYABLE`.
3. Allocate `receipt_no`.
4. Insert payment (DB re-checks amount = total).
5. Set invoice `paid`, `paid_at`.
6. Write an `audit_log` row.

### 6.4 Cancellation

`POST /invoices/{id}/cancel` with a mandatory `reason`. Allowed only for `issued` invoices. The invoice number is never reused. To correct an invoice: cancel, then create a new one. Paid invoices cannot be cancelled in v1 (a refund/credit-note design is future work).

### 6.5 Monthly generation

`POST /invoices/monthly/generate {month, year, class_ids?}` (+ `dry_run`)

- Takes an advisory lock.
- Selects `active` enrollments of the current year (student `active`, `monthly_fee > 0`, optional class filter) with no non-cancelled invoice for that month/year.
- Creates one **draft** invoice per eligible enrollment containing the Monthly Fee line, in one transaction per batch of 100 (so a failure does not roll back thousands of rows).
- Returns `{created, skipped_existing, skipped_zero_fee, invoice_ids}`; safe to re-run. The administrator reviews the drafts and issues them only after validation; a non-cancelled draft also prevents a duplicate for that enrollment and month.
- Extra charges (paper money, books) are added later through the invoice builder or by choosing "include" options in the generation dialog (paper money amount applied to all selected classes).

### 6.6 Student status

```
active ──▶ left        (enrollment → left; no more monthly invoices; old invoices stay payable)
active ──▶ graduated   (typically via promotion from the highest configured class; enrollment → completed)
left   ──▶ active      (reinstate; reuses the current-year enrollment or creates one with class + fees)
graduated: terminal
```

### 6.7 Promotion (academic year rollover)

1. Admin creates the next academic year and (optionally) copies book packages: `POST /book-packages/copy {from_year_id, to_year_id, price_adjustment?}`.
2. `GET /academic-years/{target}/promotion/preview?from={source}` returns every `active` enrollment of the source year with a proposed action: promote to the next configured class with a higher sort order; students in the highest configured sort order are proposed to graduate.
3. Admin overrides per student: `promote`, `repeat` (same class), `left`, `graduate`; may edit the new monthly fee (default = previous fee).
4. `POST /academic-years/{target}/promotion/commit` (advisory lock, one transaction):
   - Old enrollment → `promoted` | `left` | `completed`.
   - New enrollment in the target year (`admission_fee = 0`, fee carried over or edited).
   - `students.status` → `left`/`graduated` where applicable.
   - Students already enrolled in the target year are reported in `skipped`; nothing is overwritten.
5. `POST /academic-years/{id}/set-current` (separate, explicit): unset the old current year and set the new one in one transaction.

Past enrollments, invoices and attendance are never modified.

### 6.8 Attendance

- Roster = `active` enrollments of the selected class in the academic year containing the date, joined with existing marks.
- Save = `PUT` with the full roster, using `INSERT … ON CONFLICT (enrollment_id, attendance_date) DO UPDATE`. This satisfies "no duplicates" and "update when necessary" in one operation.
- UI default is "mark all present", then the clerk changes the exceptions.
- Teacher attendance works the same way with `teacher_id`.
- Percentage (configurable): `(present + late) / marked_days × 100`, where `marked_days` counts that person's own attendance rows, and `leave` counts as an absence by default. **Confirm the formula with the school** (open question Q1).

---

## 7. API design

Base path `/api/v1`. JSON only. Dates `YYYY-MM-DD`, timestamps ISO-8601 UTC, money as strings (`"1050.00"`). Lists return `{items, total, page, page_size}` (default 25, max 200). OpenAPI is exposed at `/openapi.json` and is the contract.

### 7.1 Endpoints

| Area | Endpoints |
| --- | --- |
| Voice | `POST /voice/turn` (audio turn), `POST /voice/commands/{id}/confirm` (action hash + explicit method), `POST /voice/commands/{id}/cancel`, `POST /voice/sessions/{id}/close`, `GET/PUT /settings/voice` |
| System | `GET /health` (app version, schema revision), `POST /system/backup`, `GET/PUT /settings`, `GET/PUT /settings/number-sequences` |
| Classes & years | `GET/POST /classes`, `PATCH /classes/{id}`, `GET/POST /academic-years`, `PATCH /academic-years/{id}`, `POST /academic-years/{id}/set-current`, promotion preview and commit endpoints |
| Books | `GET/POST /books`, `PATCH /books/{id}`, `GET/POST /book-packages`, `PATCH /book-packages/{id}`, `PUT /book-packages/{id}/items`, `POST /book-packages/copy`, `GET /classes/{id}/book-options?academic_year_id=` |
| Students | `POST /students/admissions`, `GET /students?q=&class_id=&status=`, `GET/PATCH /students/{id}`, `POST /students/{id}/status`, `GET /students/{id}/enrollments`, `PATCH /enrollments/{id}`, `GET /students/{id}/invoices`, `GET /students/{id}/attendance` |
| Teachers | `GET/POST /teachers`, `GET/PATCH /teachers/{id}`, `POST /teachers/{id}/status`, `GET /teachers/{id}/attendance` |
| Fees | `GET/POST/PATCH /fee-types`, `POST /invoices/preview`, `POST /invoices` (save draft), `PATCH /invoices/{id}` (draft only), `POST /invoices/{id}/issue`, invoice list/detail, cancel, payments, monthly generation, and payment list/detail |
| Attendance | `GET/PUT /attendance/students?class_id=&date=`, `GET/PUT /attendance/teachers?date=` |
| Reports | `GET /dashboard`, `GET /reports/fee-collection?granularity=daily\|monthly\|yearly&from=&to=`, `GET /reports/outstanding`, `GET /reports/attendance/students?scope=daily\|monthly\|class`, `GET /reports/attendance/teachers?scope=daily\|monthly`, `GET /reports/book-sales`, `GET /reports/admissions` (each supports `?format=csv`) |

### 7.2 Invoice request shape

```json
POST /api/v1/invoices/preview   (same calculation input as draft creation)
{
  "enrollment_id": 412,
  "monthly_fee": { "month": 11, "year": 2026 },
  "paper_money": "500.00",
  "custom_charges": [{ "description": "Picnic", "quantity": 1, "unit_price": "300.00" }],
  "books": { "mode": "package", "package_id": 7, "excluded_book_ids": [11, 12] },
  "due_date": null,
  "notes": null
}
```

Preview returns `{lines: [...], warnings: [...], total, book_breakdown: {list_price, exclusions[], final}}`. Draft creation persists the calculation inputs and snapshots in draft state. `POST /invoices/{id}/issue` revalidates the draft on the server, calculates and stores its authoritative total, and makes the invoice immutable.

### 7.3 Idempotency and double submit

- Invoice creation: protected by `uq_monthly_student_invoice` and `uq_admission_invoice`.
- Payment: row lock + `UNIQUE(invoice_id)`.
- Promotion/generation: advisory locks + unique indexes.
- The frontend also disables submit buttons while a mutation is pending.

---

## 8. Frontend design

### 8.1 Stack

React 18 + TypeScript (strict) · Vite · React Router · TanStack Query (server state) · TanStack Table · React Hook Form + Zod · Tailwind CSS + shadcn/ui (Radix) · `openapi-typescript` + `openapi-fetch` · Vitest + Testing Library · Playwright (against the Vite dev server with a real backend).

State rules: server data lives only in TanStack Query; local UI state in components; no global store unless a real need appears.

### 8.2 Structure

```
src/
  app/            router, providers, layout shell, error boundary
  features/
    dashboard/ students/ fees/ books/ teachers/ attendance/ academic/ reports/ settings/
      api.ts      thin wrappers + query keys
      components/ pages/ schemas.ts (Zod)
  components/     DataTable, MoneyText, MoneyInput, DatePicker, ConfirmDialog, EmptyState, ...
  lib/            api client, format (money/date), errors, tauri bridge
  print/          InvoiceSlip, Receipt, ReportSheet, print.css
```

### 8.3 Screens

| Screen         | Notes                                                                                                                                                                 |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Dashboard      | Cards (students, active, teachers, today's attendance, collection, outstanding), class distribution, monthly collection chart, admissions, book sales                 |
| Students       | Search-as-you-type list; Admission form with class fee defaults, optional admission-fee invoicing and package/individual book purchases; Profile tabs: Overview · Enrollments · Invoices · Attendance |
| Fees           | **Invoice builder**, **Collect payment** (search by invoice no, admission no or name), invoices list with status filters, monthly generation dialog, outstanding list |
| Books          | Books by class; Packages by class and year (price, member books, copy to next year)                                                                                   |
| Classes        | Ordered class list; create/edit class name, active status, monthly/admission fee defaults, and promotion order                                                           |
| Teachers       | List, form, profile with attendance history                                                                                                                           |
| Attendance     | Students (pick class + date, "mark all present", toggle exceptions, save); Teachers (same)                                                                            |
| Academic years | Years list, set current, promotion wizard (preview → adjust → commit → set current)                                                                                   |
| Reports        | Fee collection, outstanding, attendance, book sales, admissions; print and CSV                                                                                        |
| Settings       | School profile, numbering, fee types, print formats, backup, voice assistant                                                                                          |
| Assistant      | Voice controls for the fixed English command catalogue, visible recognized text, form-field prompts, and action-specific confirmation; see section 15                       |

### 8.4 Invoice builder behavior

- Left: student summary and charge toggles (Monthly fee with month picker, Paper money amount, custom charges).
- Books card: radio `None / Course package / Individual books`. For a package: show the package price and each book with a checkbox (all checked by default); unchecked books are exclusions.
- Right: live summary from `POST /invoices/preview`, debounced 250 ms, shows lines, deductions, warnings, and total. Saving a draft and issuing are separate actions; issuing is disabled while the preview has errors or is stale.
- After draft save, show the editable draft. After issue, navigate to the immutable invoice with "Print slip" and "Collect payment" actions.
- The client never computes totals; it only formats the strings returned by the server.

### 8.5 Error handling

A single `ApiError` type carries `code`, `message`, `details`. `VALIDATION_ERROR` maps to form fields; other codes show a toast using a code → friendly message table. Connection failure shows a full-screen "Backend not reachable" panel with retry and a link to logs.

### 8.6 Printing

Dedicated routes (`/print/invoice/:id`, `/print/receipt/:id`, `/print/report/...`) render only the document. `@page` size and margins come from print settings (A4, A5, or 80 mm). Fee slips can print "Office copy / Student copy" on one sheet. Use an appropriate Unicode font fallback for stored names; do not add a font dependency unless required by the supported data and design guide. **Phase 0 spike** verifies `window.print()` in the Tauri webview on the target OS; fallback is server-side PDF via ReportLab.

---

## 9. Tauri shell

- Tauri 2. Commands exposed to the UI: `get_backend_url`, `get_app_info`, `open_backup_folder`. Nothing else.
- Sidecar: PyInstaller output copied to `src-tauri/binaries/school-api-<target-triple>[.exe]` and declared in `externalBin`. Started with `tauri-plugin-shell`.
- Startup sequence: pick free port → generate random `API_SECRET` → spawn sidecar with env → poll `/health` (splash screen, 30 s timeout) → expose URL to the UI → on window close, terminate the sidecar.
- Capabilities: minimal; shell permission scoped to the single sidecar; no broad filesystem scope.
- CSP: `default-src 'self'; connect-src 'self' http://127.0.0.1:*; img-src 'self' data:; style-src 'self' 'unsafe-inline'`.
- CORS origins allowed by the backend: `tauri://localhost`, `http://tauri.localhost`, and `http://localhost:1420` in dev.
- Data directory (logs, backups, config): platform app-data folder returned by Tauri and passed to the sidecar.
- Microphone: request permission only when voice input is activated; explain permission failures and leave mouse/keyboard operation available. Any platform-specific capture implementation must preserve visible activation and immediate stop behavior.
- Known cost: a PyInstaller `--onefile` binary unpacks on start (a few seconds). Use the splash screen, or `--onedir` bundled as a resource if startup time is a problem.

---

## 10. Security and administrator access

1. Default bind is `127.0.0.1`; the port is random.
2. Protected `/api/v1` operations require an active administrator bearer session. Authentication setup, login, and status endpoints are limited by `X-App-Secret` when the sidecar secret is configured.
3. First run requires setting a password for the single fixed `admin` account. Passwords are stored as salted PBKDF2 hashes; opaque session tokens are stored as hashes and expire after 12 hours.
4. Mode B (LAN) is opt-in via config, displays a persistent network-access notice, requires firewall rules limiting access to the school LAN, and logs client IPs.
5. Database user used at runtime has no DDL rights (migrations use a separate owner role).
6. DB-level immutability (section 5.3) protects financial history even from bugs.
7. `audit_log` records sensitive operations.
8. All SQL is parameterized (SQLAlchemy); no string-built queries.
9. Backups contain personal data of minors: stored in a folder chosen by the school; recommend disk encryption.
10. **Voice assistant:** only explicitly registered English commands are executable; recognized text is untrusted input, consequential actions require action-specific confirmation, and listening is user-activated (section 15).

---

## 11. Reporting definitions

| Report                                | Definition                                                                                                                               |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Fee collection (daily/monthly/yearly) | `SUM(payments.amount_paid)` grouped by `payment_date` converted to the school timezone (cash basis)                                      |
| Outstanding invoices                  | Invoices with `status = 'issued'`, with age in days, by student/class, total outstanding                                                 |
| Admission statistics                  | Count of students by `admission_date` (month/year) and class                                                                             |
| Book and package sales                | Invoice items with `book_id` or `package_id` on **paid** invoices, grouped by book/package and period; package sales show excluded books |
| Attendance reports                    | Daily: counts by status per class. Monthly: per student, with percentage using the section 6.8 formula                                   |
| Dashboard                             | Same queries limited to current day/month/year; all calculated in SQL, no caching                                                        |

All reports are read-only SQLAlchemy Core queries in `reports/queries.py`, tested with fixture data.

---

## 12. Operations

- **Migrations:** run at backend startup under an advisory lock, after an automatic `pg_dump` if pending migrations exist. A migration failure stops startup with a clear message.
- **Backups:** manual "Backup now" button plus a daily automatic backup (`pg_dump -Fc`) into the configured folder with `keep_days` retention. A `scripts/restore.py` and a written restore procedure are part of the deliverable. **Test restore before go-live.**
- **Logging:** structured JSON logs with rotation in the data directory; request id on every line; no sensitive data in logs.
- **Versioning:** `/health` returns `app_version` and `schema_revision`; the UI refuses to run against an incompatible backend.
- **Packaging:** Tauri bundler (MSI/NSIS on Windows). PostgreSQL is installed separately in v1 with a documented script. Phase 8 spike evaluates bundling an embedded PostgreSQL so non-technical staff get a single installer.
- **Updates:** manual installer upgrades in v1; migrations make the data upgrade automatic.
- **Voice state:** expire stale open commands and close inactive sessions. Do not retain recognized transcript text or audio by default.

---

## 13. Testing strategy

| Level       | Tooling                                                                                               | Focus                                                                                                                                                         |
| ----------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Unit        | pytest, Hypothesis                                                                                    | Invoice calculator (properties: total = Σ lines, book charge ≥ 0 and ≤ package price), sequence formatting, money helpers                                     |
| Integration | pytest + real PostgreSQL via Testcontainers (never SQLite)                                            | Services, constraints, triggers, migrations from empty DB, concurrency (two threads paying one invoice, two monthly generations)                              |
| API         | FastAPI TestClient                                                                                    | Contracts, error codes, validation mapping                                                                                                                    |
| Frontend    | Vitest + Testing Library                                                                              | Forms, invoice builder state, error mapping                                                                                                                   |
| E2E         | Playwright                                                                                            | Admission → invoice → payment → receipt; attendance; promotion                                                                                                |
| Static      | ruff, pyright (or mypy), ESLint, `tsc --noEmit`                                                       | CI gate                                                                                                                                                       |
| Schema      | `alembic check`, migration up/down smoke test                                                         | No drift                                                                                                                                                      |
| Voice       | pytest marker `voice`, fixed-command catalogue and synthetic input fixtures                         | Command/alias matching, field targeting, invalid and ambiguous input, confirmation/cancellation, stop behavior, and GUI fallback (section 15) |

Acceptance scenarios are listed in `AGENTs.md` (AT-01 …) and must exist as automated tests.

---

## 14. Risks and open questions

### Risks

| Risk                                                                                           | Mitigation                                                                                                                         |
| ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| WebView print differences across OSes                                                          | Phase 0 spike; ReportLab fallback                                                                                                  |
| PyInstaller sidecar startup time / antivirus false positives                                   | Splash screen; evaluate `--onedir`; sign the installer                                                                             |
| Installing PostgreSQL is hard for school staff                                                 | Install script now; embedded PostgreSQL spike in Phase 8                                                                           |
| Data loss on a single PC                                                                       | Automatic backups to a second location (USB/network share), restore drill                                                          |
| Mid-year fee change loses the earlier configured fee in the enrollment row                     | Invoices snapshot the fee, which is the historical record. If the school wants a fee-change timeline, add `enrollment_fee_history` |
| No auth on LAN                                                                                 | Mode B warnings, firewall guidance, auth seam ready                                                                                |
| Speech-recognition errors or unexpected phrases                                                | Fixed command registry, visible recognized text, clarification on uncertainty, confirmation for consequential actions, GUI fallback |

### Open questions for the school

| #   | Question                                                                                                                                                                                                          | Default assumed                                                          |
| --- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| Q1  | Attendance percentage: how do Late and Leave count?                                                                                                                                                               | Late = present, Leave = absence                                          |
| Q2  | Package discount: when books are excluded, the package discount stays attached to the remaining books (for example excluding 4 of 5 books can leave a charge lower than that book's own price). Is that intended? | Yes, as written in the requirements                                      |
| Q3  | Default invoice due date                                                                                                                                                                                          | 10 days after invoice date                                               |
| Q4  | Receipt/slip paper size                                                                                                                                                                                           | A5 (configurable, 80 mm option)                                          |
| Q5  | Admission number format                                                                                                                                                                                           | `ADM-00001` (configurable prefix, padding, year)                         |
| Q6  | Are Urdu names or print text needed in v1?                                                                                                                                                                        | Names stored as UTF-8 and printable; UI English only                     |
| Q7  | Is "Paper Money" a per-class standard amount, or typed per invoice?                                                                                                                                               | Typed per invoice; a per-class default can be added to settings later    |
| Q8  | Should a book bought individually be allowed again after a package purchase?                                                                                                                                      | Allowed with a non-blocking warning                                      |
| VQ1 | Which speech-recognition implementation is suitable for the deployment environment?                                                                                                                               | Select during implementation; it must meet the activation, privacy, and GUI-fallback requirements |

---

## 15. English fixed-command voice assistant

The voice assistant is an optional interaction method for the administrator, not an unrestricted conversational agent. The initial command catalogue is English and supports navigation, starting and controlling the admission form, selecting supported fields, entering values, reviewing/correcting data, and requesting help. Other module commands are added only after the target module exists and its commands are explicitly specified.

### 15.1 Operating rules

1. Match recognized speech against a fixed registry of commands and explicitly documented aliases. Each match maps to one predefined action; arbitrary conversation cannot create an action.
2. The administrator activates listening; the UI visibly indicates capture and provides an immediate stop control. Background/always-on listening is not permitted.
3. Show recognized text before consequential actions. Unknown, ambiguous, invalid, or uncertain speech prompts a repeat or correction; never guess or choose an approximate action.
4. Voice field entry writes only to the currently requested or explicitly selected field. It uses the same field validation as mouse/keyboard entry, and the operator may switch interaction methods without losing the form.
5. Voice can prepare a form but cannot submit it without explicit confirmation. Confirmation is bound to the exact pending action; "No" or cancel leaves it unexecuted.
6. The same backend validation, transaction, numbering, and domain services apply to voice-originated writes. No direct SQL or voice-only business rules.
7. Voice is optional. Speech-recognition failure must not prevent completing the workflow through the GUI.
8. Do not store audio. Do not persist recognized transcript text by default; show it in the active UI interaction only.

### 15.2 Initial command catalogue

The command registry shall implement the commands and behavior listed in `REQUIREMENTS.md` section 5.4. The initial scope includes:

| Command group | Examples | Behavior |
| --- | --- | --- |
| Navigation | "Open Dashboard", "Open Student Admission Page", "Open Reports Page" | Navigate to the named supported screen without clearing form data |
| Admission form | "Start New Admission", "Enter Student Name", "Enter Contact Number", "Select Class", "Enable Admission Fee Invoice", "Review Admission Form" | Start or review the form, request a field value, toggle the admission-invoice option, and populate only the requested field |
| Field control | "Next Field", "Previous Field", "Next", "Back", "Clear Current Field", "Correct Current Field" | Move focus or edit the selected field only; navigation stays within admission fields and stops at boundaries |
| Form lifecycle | "Save Admission Draft", "Submit Admission", "Confirm Admission", "Cancel Admission", "Clear Admission Form" | Save if drafts are supported; require explicit confirmation for submission and full-form clearing; cancellation has no write |
| General controls | "Repeat That", "Read Current Form", "Stop Listening", "Cancel Current Task", "Help" | Perform only the matching fixed control action |
| Class selection | "Select PlayGroup", "Select Nursery", "Select Prep", and "Select Class One" through "Select Class Ten" | Select only the matching seeded class; custom class names are not inferred |

Equivalent phrases may be added as aliases only when they map unambiguously to the same registered action. Voice must not clear form data merely by navigating or starting a navigation command. New-form start is explicit.

### 15.3 States and matching

The interaction moves through `idle`, `listening`, `recognizing`, `matching`, `executing`, `awaiting_input`, `awaiting_confirmation`, `completed`, and `error`. The UI visibly communicates the active state and offers stop/cancel controls.

The matcher separates commands from values according to the active state. A value is accepted only for the requested or explicitly selected field. Class and gender values must be among the supported options; amounts and dates use the existing field validation, and the date format is clearly displayed. Contact numbers are treated as text so leading zeroes and formatting are preserved. Low-confidence or ambiguous recognition is shown for correction and must not trigger a consequential action.

The application shall not submit an admission, issue an invoice, record a payment, cancel an invoice, clear a whole form, perform a bulk operation, or promote students without explicit confirmation. A confirmation authorizes only the pending operation presented to the administrator and expires with that pending command; an expired or changed action needs a new confirmation. Cancellation or "No" while confirmation is pending leaves data unchanged.

### 15.4 Integration and data

`app/modules/voice` owns speech-capture integration, the fixed command registry, command-state handling, and mapping to existing UI actions. It must not duplicate business logic. For writes, invoke the same existing services used by the GUI and preserve normal validation, transactions, numbering, audit entries, and database constraints.

The voice schema in `docs/schema/0004_voice_assistant.sql` stores session/command state and limited recognition metadata. It does not store raw audio or recognized transcript text by default. If a voice command creates a record, the existing service may record its originating `voice_command_id` in the audit trail and business row as described by the migration. Command history must not expose or retain more personal information than required for the active operation.

### 15.5 API shape

- `POST /voice/turn` accepts an audio turn from an activated capture and returns the recognized text, matched fixed command (if any), current state, and any field prompt or UI action. Audio and transcript text are transient request/response data, not persisted.
- `POST /voice/commands/{id}/confirm` requires the current `action_hash` and an explicit method (`voice` or `button`). A spoken "Confirm Admission" is routed through `/voice/turn` and can confirm only the matching pending admission action.
- `POST /voice/commands/{id}/cancel` cancels the named pending command; `POST /voice/sessions/{id}/close` ends the voice session.
- `GET/PUT /settings/voice` reads and validates the feature's enablement/settings. These settings cannot disable the required confirmation policy or enable unregistered commands.

OpenAPI is authoritative for request and response types; generate frontend API types from it rather than maintaining parallel types.

Speech-recognition adapters may be used where required by the target platform. Provider selection, cloud processing, language-model/NLU providers, TTS, Urdu command parsing, arbitrary query/report generation, and transcript/audio retention are not part of this design unless separately approved and added to `REQUIREMENTS.md`.

### 15.6 Frontend and accessibility

- Keep the panel and command catalogue in English and LTR, consistent with the rest of the interface.
- Provide a labelled microphone control, a clear listening indicator, keyboard-operable start/stop/cancel actions, and visible recognized text.
- Make correction possible by voice, mouse, or keyboard; preserve form state when navigating between input methods.
- Display the exact operation awaiting confirmation and provide clear confirm and cancel controls. Focus must remain visible and keyboard-operable.
- Keep the ordinary GUI usable and complete without microphone access or speech recognition.
- Follow `docs/FRONTEND_DESIGN_GUIDE.md` for the shared visual system; preserve accessibility and responsive behavior.

### 15.7 Security, privacy, and tests

- Speech is untrusted input. Only registered commands can be dispatched; recognized text cannot execute SQL or bypass server validation.
- Request microphone permission only when voice input is activated. Do not listen continuously, and stop capture immediately when asked.
- Audio and recognized transcript text are not persisted by default. Logs contain command identifiers and outcomes, not transcripts or field values.
- Test every supported command and alias, field targeting, invalid/uncertain values, ambiguous and unknown phrases, review/correction, confirmation/cancellation, microphone stop behavior, and graceful GUI fallback.
- Test that each consequential operation rejects missing, cancelled, stale, or mismatched confirmation and has no side effects when not confirmed.

### 15.8 Later module commands

Requirements section 5.8 permits additional fixed commands for attendance, invoicing, books, teacher attendance, reports, and related workflows once those modules and their context are available. Such commands remain disabled until implemented, must be explicitly listed in the command catalogue, and must follow the confirmation policy above. Because migration 0004 constrains persisted command names to the initial allowlist, adding persistent command names later requires a new migration; never edit an applied migration. No command may be added for an unsupported operation.