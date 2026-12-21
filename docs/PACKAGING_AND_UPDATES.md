# Desktop packaging and GitHub updates

The Windows installer packages the React frontend and a PyInstaller-built FastAPI sidecar. The installed application does not require Python or Node.js. A PostgreSQL 16 server (local or reachable on the configured host) is still required.

## Build prerequisites

- Windows 10/11
- Node.js 22+
- Rust and Cargo (the stable toolchain)
- Python 3.13
- `uv`
- PostgreSQL 16

From the repository root:

```powershell
cd frontend
npm ci
cd ..\backend
uv sync
cd ..
just build-sidecar
cd frontend
npm run tauri -- build
```

`just package-desktop` performs the sidecar and installer build. The installer and MSI/NSIS artifacts are written below `frontend/src-tauri/target/release/bundle/`.

The sidecar and application write runtime output to:

- `<AppData>\com.user.school-management-system\logs\backend.log`
- `<AppData>\com.user.school-management-system\logs\app.log`

Application startup and sidecar errors are appended to those files. Backend logs are also written to the configured `DATA_DIR/logs/backend.log` when the backend can start.

## Runtime database configuration

The desktop sidecar defaults to:

```text
postgresql://postgres:postgres@127.0.0.1:5432/SchoolDB
```

Override it when launching the installed application by setting `SCHOOL_DATABASE_URL`. `SCHOOL_API_SECRET` should be set consistently for both the Tauri process and sidecar. An operator-facing installer cannot safely embed a production database password; for packaged deployments set these values through the Windows environment or deployment policy and restart the application.

The desktop Settings window also provides a **Database** tab for storing the PostgreSQL URL in the application data directory. Saving this value restarts the application so the sidecar starts with the new connection. `SCHOOL_DATABASE_URL` remains the highest-precedence override. Stored runtime configuration is separate from source code and should be protected as it may contain database credentials.

Apply migrations before first use:

```powershell
cd backend
$env:DATABASE_URL="postgresql://postgres:<password>@127.0.0.1:5432/SchoolDB"
uv run alembic upgrade head
```

## Signed GitHub updates

The application checks GitHub Releases on startup and asks before downloading and installing a signed update.

Generate an updater key pair (run once):

```powershell
cd frontend
npm run tauri -- signer generate -w "$env:USERPROFILE\.tauri\school-management.key"
```

The command prints the public key. Put that public key in the `plugins.updater.pubkey` field in `src-tauri/tauri.conf.json` for local builds.

Create these GitHub repository secrets:

- `TAURI_SIGNING_PRIVATE_KEY`: contents of the generated private key file
- `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`: password used during key generation (empty if no password)
- `TAURI_UPDATER_PUBLIC_KEY`: public key printed by the signer command

Release by pushing a tag:

```powershell
git tag v0.1.1
git push origin v0.1.1
```

The Windows release workflow builds the sidecar and frontend, signs the release, and publishes the installer and `latest.json` to GitHub Releases. Keep the public key and private key/secret in sync. Do not commit private keys.

For an update to be accepted, `tauri.conf.json` must contain the matching public key and the GitHub release must contain a signed `latest.json`/artifact set. The release workflow substitutes `TAURI_UPDATER_PUBLIC_KEY` from GitHub Secrets automatically.

## Troubleshooting

- `SCHOOL_API_URL` must remain `http://127.0.0.1:8000` unless the backend port/configuration is changed.
- Check `logs/app.log` for updater and Tauri errors.
- Check `logs/backend.log` for sidecar stdout, stderr, and termination status.
- If the sidecar exits immediately, verify PostgreSQL, `SCHOOL_DATABASE_URL`, migrations, and the log files.
- If an updater reports a signature error, verify `plugins.updater.pubkey` and `TAURI_UPDATER_PUBLIC_KEY` are identical and that the release was signed with the matching private key.
