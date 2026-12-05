-- =========================================================
-- SCHOOL MANAGEMENT SYSTEM
-- Migration 0004: English fixed-command voice assistant
--
-- Requires: 0001 (base schema) and 0002 (amendments:
--           audit_log, app_settings, fee_types.code,
--           guard_invoice_header(), forbid_delete()).
--
-- Adds: command/session state, recognition metadata, exactly-once
--       links, voice audit attribution, and voice settings.
-- =========================================================

-- =========================================================
-- 1. VOICE SESSIONS (one activated interaction)
-- =========================================================

CREATE TABLE voice_sessions (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    started_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at         TIMESTAMPTZ,

    language         VARCHAR(10) NOT NULL DEFAULT 'en',
    status           VARCHAR(10) NOT NULL DEFAULT 'active',

    CONSTRAINT chk_voice_session_status
        CHECK (status IN ('active', 'closed', 'expired')),

    CONSTRAINT chk_voice_session_language
        CHECK (language = 'en')
);


-- =========================================================
-- 2. VOICE COMMANDS (one row per fixed command, never deleted)
-- =========================================================

CREATE TABLE voice_commands (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    session_id          UUID NOT NULL REFERENCES voice_sessions(id),

    command_name        VARCHAR(80),                  -- fixed catalogue key; NULL until matched
    status              VARCHAR(25) NOT NULL DEFAULT 'collecting',

    action_hash         VARCHAR(64),                  -- SHA-256 of the exact pending action
    confirmed_action_hash VARCHAR(64),                -- hash acknowledged by the operator
    confirmation_method VARCHAR(10),
    confirmed_at        TIMESTAMPTZ,
    executed_at         TIMESTAMPTZ,

    error_code          VARCHAR(60),

    expires_at          TIMESTAMPTZ NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_voice_command_status
        CHECK (status IN (
            'collecting', 'awaiting_confirmation', 'executing',
            'executed', 'failed', 'cancelled', 'expired'
        )),

    CONSTRAINT chk_voice_confirmation_method
        CHECK (confirmation_method IS NULL
               OR confirmation_method IN ('button', 'voice')),

    CONSTRAINT chk_voice_confirmation_state
        CHECK (
            status <> 'awaiting_confirmation'
            OR (command_name IS NOT NULL AND action_hash IS NOT NULL)
        ),

    CONSTRAINT chk_voice_execution_command
        CHECK (status NOT IN ('executing', 'executed') OR command_name IS NOT NULL),

    -- Only consequential commands require confirmation before execution.
    CONSTRAINT chk_voice_confirmed_before_execution
        CHECK (
            status NOT IN ('executing', 'executed')
            OR command_name NOT IN (
                'admission.submit', 'admission.clear_form',
                'invoice.issue', 'payment.record', 'invoice.cancel',
                'attendance.save', 'bulk.execute', 'promotion.commit'
            )
            OR (confirmed_at IS NOT NULL
                AND confirmation_method IS NOT NULL
                AND action_hash IS NOT NULL
                AND confirmed_action_hash = action_hash)
        ),

    CONSTRAINT chk_voice_execution_timestamp
        CHECK (status <> 'executed' OR executed_at IS NOT NULL),

    CONSTRAINT chk_voice_failed_has_error
        CHECK (status <> 'failed' OR error_code IS NOT NULL),

    CONSTRAINT chk_voice_command_name
        CHECK (command_name IS NULL OR command_name IN (
            'navigation.dashboard', 'navigation.student_admission',
            'navigation.students', 'navigation.fee_management',
            'navigation.create_invoice', 'navigation.books',
            'navigation.teachers', 'navigation.student_attendance',
            'navigation.teacher_attendance', 'navigation.reports',
            'navigation.settings',
            'admission.start_new', 'admission.enter_student_name',
            'admission.enter_father_name', 'admission.enter_contact_number',
            'admission.enter_address', 'admission.enter_date_of_birth',
            'admission.enter_gender', 'admission.enter_admission_date',
            'admission.select_class', 'admission.enter_monthly_fee',
            'admission.enter_admission_fee', 'admission.enable_fee_invoice',
            'admission.disable_fee_invoice', 'admission.review_form',
            'admission.clear_form',
            'admission.save_draft', 'admission.submit', 'admission.cancel_entry',
            'form.next_field', 'form.previous_field', 'form.repeat',
            'form.read_current', 'form.correct_current_field',
            'form.clear_current_field', 'voice.stop_listening',
            'voice.cancel_task', 'voice.help',
            'class.select_1', 'class.select_2', 'class.select_3',
            'class.select_4', 'class.select_5', 'class.select_6',
            'class.select_7', 'class.select_8', 'class.select_9',
            'class.select_10'
        )),

    CONSTRAINT chk_voice_command_hash
        CHECK (action_hash IS NULL OR action_hash ~ '^[0-9a-f]{64}$'),

    CONSTRAINT chk_voice_confirmed_hash
        CHECK (confirmed_action_hash IS NULL OR confirmed_action_hash ~ '^[0-9a-f]{64}$')
);

-- At most one open command per session
CREATE UNIQUE INDEX uq_voice_open_command
ON voice_commands (session_id)
WHERE status IN ('collecting', 'awaiting_confirmation', 'executing');

CREATE INDEX idx_voice_commands_session ON voice_commands (session_id, id);
CREATE INDEX idx_voice_commands_name    ON voice_commands (command_name, created_at);
CREATE INDEX idx_voice_commands_status  ON voice_commands (status)
    WHERE status IN ('collecting', 'awaiting_confirmation');

CREATE TRIGGER trg_voice_commands_updated
BEFORE UPDATE ON voice_commands
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_no_delete_voice_commands
BEFORE DELETE ON voice_commands
FOR EACH ROW EXECUTE FUNCTION forbid_delete();


-- =========================================================
-- 3. VOICE TURNS (recognition metadata only)
-- =========================================================
-- Neither audio nor recognized transcript text is stored in this table.

CREATE TABLE voice_turns (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    session_id     UUID NOT NULL REFERENCES voice_sessions(id),
    command_id     BIGINT REFERENCES voice_commands(id),

    turn_no        INTEGER NOT NULL,
    role           VARCHAR(10) NOT NULL,
    input_mode     VARCHAR(10),                -- NULL for assistant turns

    stt_provider   VARCHAR(30),
    stt_confidence NUMERIC(4,3),
    audio_ms       INTEGER,

    latency_ms     JSONB,                      -- recognition/command processing timing only

    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_voice_turn_no
        UNIQUE (session_id, turn_no),

    CONSTRAINT chk_voice_turn_role
        CHECK (role IN ('user', 'assistant')),

    CONSTRAINT chk_voice_turn_mode
        CHECK (
            (role = 'user'      AND input_mode IS NOT NULL AND input_mode = 'voice')
         OR (role = 'assistant' AND input_mode IS NULL)
        ),

    CONSTRAINT chk_voice_turn_confidence
        CHECK (stt_confidence IS NULL OR stt_confidence BETWEEN 0 AND 1),

    CONSTRAINT chk_voice_turn_audio_ms
        CHECK (audio_ms IS NULL OR audio_ms >= 0)
);

CREATE INDEX idx_voice_turns_command ON voice_turns (command_id);
CREATE INDEX idx_voice_turns_created ON voice_turns (created_at);


-- =========================================================
-- 4. EXACTLY-ONCE LINKS TO BUSINESS RECORDS
-- =========================================================
-- A voice command can create at most one student, one invoice
-- and one payment. Enforced by partial unique indexes.

ALTER TABLE students
    ADD COLUMN voice_command_id BIGINT REFERENCES voice_commands(id);
CREATE UNIQUE INDEX uq_students_voice_command
    ON students (voice_command_id) WHERE voice_command_id IS NOT NULL;

ALTER TABLE fee_invoices
    ADD COLUMN voice_command_id BIGINT REFERENCES voice_commands(id);
CREATE UNIQUE INDEX uq_invoices_voice_command
    ON fee_invoices (voice_command_id) WHERE voice_command_id IS NOT NULL;

ALTER TABLE payments
    ADD COLUMN voice_command_id BIGINT REFERENCES voice_commands(id);
CREATE UNIQUE INDEX uq_payments_voice_command
    ON payments (voice_command_id) WHERE voice_command_id IS NOT NULL;


-- Issued invoices: voice_command_id is now part of the immutable header
CREATE OR REPLACE FUNCTION guard_invoice_header() RETURNS trigger AS $$
BEGIN
    IF NOT (OLD.status = NEW.status
         OR (OLD.status = 'draft'  AND NEW.status = 'issued')
         OR (OLD.status = 'issued' AND NEW.status IN ('paid', 'cancelled'))) THEN
        RAISE EXCEPTION 'INVALID_STATUS_TRANSITION: % -> %', OLD.status, NEW.status;
    END IF;
    IF OLD.status <> 'draft' AND (
           NEW.invoice_no        IS DISTINCT FROM OLD.invoice_no
        OR NEW.student_id        IS DISTINCT FROM OLD.student_id
        OR NEW.enrollment_id     IS DISTINCT FROM OLD.enrollment_id
        OR NEW.total_amount      IS DISTINCT FROM OLD.total_amount
        OR NEW.billing_month     IS DISTINCT FROM OLD.billing_month
        OR NEW.billing_year      IS DISTINCT FROM OLD.billing_year
        OR NEW.voice_command_id  IS DISTINCT FROM OLD.voice_command_id) THEN
        RAISE EXCEPTION 'INVOICE_IMMUTABLE: issued invoice fields cannot change';
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;


-- =========================================================
-- 5. AUDIT TRAIL: WHO/WHAT CAUSED THE ACTION
-- =========================================================

ALTER TABLE audit_log
    ADD COLUMN source            VARCHAR(10) NOT NULL DEFAULT 'ui',
    ADD COLUMN voice_command_id  BIGINT REFERENCES voice_commands(id),
    ADD CONSTRAINT chk_audit_source
        CHECK (source IN ('ui', 'voice', 'system')),
    ADD CONSTRAINT chk_audit_voice_link
        CHECK ((source = 'voice') = (voice_command_id IS NOT NULL));

CREATE INDEX idx_audit_voice_command
    ON audit_log (voice_command_id) WHERE voice_command_id IS NOT NULL;


-- =========================================================
-- 6. DEFAULT VOICE SETTINGS (disabled until configured)
-- =========================================================

INSERT INTO app_settings (key, value) VALUES
('voice', '{
    "enabled": false,
    "language": "en",
    "command_catalog": "requirements-v1",
    "store_audio": false,
    "store_transcripts": false
}'::jsonb)
ON CONFLICT (key) DO NOTHING;


-- =========================================================
-- END OF MIGRATION 0004
-- =========================================================