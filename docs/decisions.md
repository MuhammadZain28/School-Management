# Architecture & Implementation Decisions

## D-001: Print Engine (Phase 0 Spike B)
- **Decision:** Use HTML/CSS print templates rendered via `window.print()` with `@page` sizing (`A4`, `A5`, `80mm`) and dedicated `/print/*` routes.
- **Rationale:** Matches `SYSTEM_DESIGN.md` D9 and section 8.6. Allows instant editing of receipt/invoice layouts, Office/Student copy dual layout, and full UTF-8 rendering in the Windows WebView2 (Chromium-based) Tauri webview without adding ReportLab or external PDF binaries.

## D-002: Database Testing Harness
- **Decision:** Tests use real PostgreSQL (preferring `TEST_DATABASE_URL` or local PostgreSQL test database `SchoolDB_test` when Docker/Testcontainers is unavailable, and Testcontainers when Docker is running). Never SQLite.
- **Rationale:** Guarantees full execution of PostgreSQL triggers (`guard_invoice_header`, `guard_invoice_items`, `forbid_delete`, `forbid_modification`), partial unique indexes, composite FKs, and `pg_advisory_xact_lock`.

## D-003: Desktop-Only Layout & React Router
- **Decision:** Use `react-router-dom` with desktop-only workspace layout (sidebar + fixed-width/fluid desktop content canvas, no mobile breakpoint complexity) per user instruction.
- **Rationale:** Matches the target desktop Tauri administration environment.
