"""Schema amendments from SYSTEM_DESIGN.md section 5.3.

Revision ID: 0002_amendments
Revises: 0001_base_schema
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_amendments"
down_revision: str | Sequence[str] | None = "0001_base_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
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
    key           VARCHAR(30) PRIMARY KEY,
    prefix        VARCHAR(20) NOT NULL DEFAULT '',
    padding       SMALLINT    NOT NULL DEFAULT 5 CHECK (padding BETWEEN 1 AND 12),
    next_value    BIGINT      NOT NULL DEFAULT 1 CHECK (next_value >= 1),
    include_year  BOOLEAN     NOT NULL DEFAULT FALSE,
    reset_yearly  BOOLEAN     NOT NULL DEFAULT FALSE,
    last_year     SMALLINT,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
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
    ADD COLUMN list_price NUMERIC(12,2),
    ADD CONSTRAINT chk_item_list_price CHECK (list_price IS NULL OR list_price >= unit_price);

CREATE TABLE invoice_item_excluded_books (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_item_id BIGINT       NOT NULL REFERENCES fee_invoice_items(id),
    book_id         BIGINT       NOT NULL REFERENCES books(id),
    book_name       VARCHAR(150) NOT NULL,
    deducted_amount NUMERIC(12,2) NOT NULL CHECK (deducted_amount >= 0),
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

CREATE FUNCTION guard_invoice_item_excluded_books() RETURNS trigger AS $$
DECLARE
    v_item_id BIGINT;
    v_status  TEXT;
BEGIN
    IF TG_OP = 'DELETE' THEN v_item_id := OLD.invoice_item_id;
    ELSE v_item_id := NEW.invoice_item_id; END IF;

    SELECT fi.status INTO v_status
    FROM fee_invoice_items fii
    JOIN fee_invoices fi ON fi.id = fii.invoice_id
    WHERE fii.id = v_item_id;

    IF v_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'INVOICE_IMMUTABLE: exclusions of a % invoice cannot change', v_status;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER trg_invoice_excluded_books_guard
BEFORE INSERT OR UPDATE OR DELETE ON invoice_item_excluded_books
FOR EACH ROW EXECUTE FUNCTION guard_invoice_item_excluded_books();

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
    action      VARCHAR(50) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    entity_id   BIGINT,
    details     JSONB NOT NULL DEFAULT '{}'
);
CREATE INDEX idx_audit_entity ON audit_log (entity_type, entity_id);
CREATE INDEX idx_audit_time   ON audit_log (occurred_at);
        """
    )


def downgrade() -> None:
    op.execute(
        """
DROP TABLE IF EXISTS audit_log CASCADE;
DROP TRIGGER IF EXISTS trg_teachers_updated ON teachers;
DROP TRIGGER IF EXISTS trg_students_updated ON students;
DROP FUNCTION IF EXISTS set_updated_at();
DROP TRIGGER IF EXISTS trg_payments_immutable ON payments;
DROP TRIGGER IF EXISTS trg_no_delete_enrollments ON student_enrollments;
DROP TRIGGER IF EXISTS trg_no_delete_students ON students;
DROP TRIGGER IF EXISTS trg_no_delete_invoices ON fee_invoices;
DROP FUNCTION IF EXISTS forbid_modification();
DROP FUNCTION IF EXISTS forbid_delete();
DROP TRIGGER IF EXISTS trg_invoice_header_guard ON fee_invoices;
DROP FUNCTION IF EXISTS guard_invoice_header();
DROP TRIGGER IF EXISTS trg_invoice_excluded_books_guard ON invoice_item_excluded_books;
DROP FUNCTION IF EXISTS guard_invoice_item_excluded_books();
DROP TRIGGER IF EXISTS trg_invoice_items_guard ON fee_invoice_items;
DROP FUNCTION IF EXISTS guard_invoice_items();
ALTER TABLE book_package_items DROP CONSTRAINT IF EXISTS fk_package_item_book;
ALTER TABLE book_package_items DROP CONSTRAINT IF EXISTS fk_package_item_package;
ALTER TABLE book_package_items DROP COLUMN IF EXISTS class_id;
ALTER TABLE book_package_items
    ADD CONSTRAINT fk_package_item_package FOREIGN KEY (package_id) REFERENCES book_packages(id),
    ADD CONSTRAINT fk_package_item_book FOREIGN KEY (book_id) REFERENCES books(id);
DROP TABLE IF EXISTS invoice_item_excluded_books CASCADE;
ALTER TABLE fee_invoice_items DROP CONSTRAINT IF EXISTS chk_item_list_price;
ALTER TABLE fee_invoice_items DROP COLUMN IF EXISTS list_price;
ALTER TABLE payments DROP CONSTRAINT IF EXISTS fk_payment_invoice_total;
ALTER TABLE payments ADD CONSTRAINT fk_payment_invoice FOREIGN KEY (invoice_id) REFERENCES fee_invoices(id);
DROP INDEX IF EXISTS idx_invoices_outstanding;
DROP INDEX IF EXISTS uq_admission_invoice;
ALTER TABLE fee_invoices DROP CONSTRAINT IF EXISTS uq_invoice_total;
ALTER TABLE fee_invoices DROP CONSTRAINT IF EXISTS chk_admission_no_month;
ALTER TABLE fee_invoices DROP CONSTRAINT IF EXISTS chk_issued_has_total;
ALTER TABLE fee_invoices DROP CONSTRAINT IF EXISTS chk_total_positive;
ALTER TABLE fee_invoices DROP CONSTRAINT IF EXISTS chk_invoice_type;
ALTER TABLE fee_invoices
    DROP COLUMN IF EXISTS cancel_reason,
    DROP COLUMN IF EXISTS cancelled_at,
    DROP COLUMN IF EXISTS paid_at,
    DROP COLUMN IF EXISTS issued_at,
    DROP COLUMN IF EXISTS total_amount,
    DROP COLUMN IF EXISTS invoice_type;
DROP TABLE IF EXISTS app_settings CASCADE;
DROP TABLE IF EXISTS number_sequences CASCADE;
ALTER TABLE teachers DROP CONSTRAINT IF EXISTS uq_teacher_no;
ALTER TABLE teachers DROP COLUMN IF EXISTS teacher_no;
ALTER TABLE fee_types DROP CONSTRAINT IF EXISTS uq_fee_type_code;
ALTER TABLE fee_types DROP COLUMN IF EXISTS code;
        """
    )
