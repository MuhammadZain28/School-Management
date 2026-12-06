CREATE TABLE admin_credentials (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE admin_sessions (
    token_hash VARCHAR(64) PRIMARY KEY,
    admin_id SMALLINT NOT NULL DEFAULT 1
        REFERENCES admin_credentials(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_admin_sessions_expires_at ON admin_sessions (expires_at);
