use serde::Serialize;
use std::path::PathBuf;
use tauri::Manager;
use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::CommandEvent;

// ==========================================
// PRODUCTION CONFIGURATION
// ==========================================

const DEFAULT_SCHOOL_DATABASE_URL: &str = "postgresql://postgres:adb172@localhost:5432/SchoolDB";
const RUNTIME_CONFIG_FILE: &str = "runtime-config.json";

const SCHOOL_API_URL: &str = "http://127.0.0.1:8000";

const SCHOOL_API_SECRET: &str = "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET";

// ==========================================

#[derive(Serialize)]
struct BackendInfo {
    url: String,
    secret: String,
}

#[derive(Serialize)]
struct AppInfo {
    version: String,
    data_dir: String,
}

#[tauri::command]
fn get_backend_url() -> BackendInfo {
    BackendInfo {
        url: SCHOOL_API_URL.to_string(),
        secret: SCHOOL_API_SECRET.to_string(),
    }
}

#[tauri::command]
fn get_app_info(app: tauri::AppHandle) -> AppInfo {
    let data_dir = app
        .path()
        .app_data_dir()
        .unwrap_or_else(|_| PathBuf::from("."))
        .to_string_lossy()
        .to_string();

    AppInfo {
        version: env!("CARGO_PKG_VERSION").to_string(),
        data_dir,
    }
}

fn runtime_config_path(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    let data_dir = app.path().app_data_dir().map_err(|e| e.to_string())?;
    Ok(data_dir.join(RUNTIME_CONFIG_FILE))
}

fn stored_database_url(app: &tauri::AppHandle) -> Option<String> {
    let path = runtime_config_path(app).ok()?;
    let value: serde_json::Value = serde_json::from_slice(&std::fs::read(path).ok()?).ok()?;
    value
        .get("database_url")
        .and_then(|value| value.as_str())
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .map(str::to_string)
}

fn active_database_url(app: &tauri::AppHandle) -> String {
    std::env::var("SCHOOL_DATABASE_URL")
        .ok()
        .map(|value| value.trim().to_string())
        .filter(|value| !value.is_empty())
        .or_else(|| stored_database_url(app))
        .unwrap_or_else(|| DEFAULT_SCHOOL_DATABASE_URL.to_string())
}

#[tauri::command]
fn get_database_url(app: tauri::AppHandle) -> Result<String, String> {
    Ok(active_database_url(&app))
}

#[tauri::command(rename_all = "camelCase")]
fn set_database_url(app: tauri::AppHandle, database_url: String) -> Result<(), String> {
    let database_url = database_url.trim();
    if database_url.is_empty()
        || !(database_url.starts_with("postgresql://")
            || database_url.starts_with("postgresql+psycopg://"))
    {
        return Err("Enter a valid PostgreSQL connection URL.".to_string());
    }

    let path = runtime_config_path(&app)?;
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
    }
    let mut config = match std::fs::read(&path) {
        Ok(bytes) => serde_json::from_slice::<serde_json::Value>(&bytes)
            .unwrap_or_else(|_| serde_json::json!({})),
        Err(_) => serde_json::json!({}),
    };
    if !config.is_object() {
        config = serde_json::json!({});
    }
    config["database_url"] = serde_json::Value::String(database_url.to_string());
    std::fs::write(
        path,
        serde_json::to_vec_pretty(&config).map_err(|e| e.to_string())?,
    )
    .map_err(|e| e.to_string())
}

#[tauri::command]
fn open_backup_folder(app: tauri::AppHandle, folder: Option<String>) -> Result<(), String> {
    let base = app.path().app_data_dir().map_err(|e| e.to_string())?;

    let target = match folder {
        Some(f) if !f.trim().is_empty() => {
            let p = PathBuf::from(f);
            if p.is_absolute() { p } else { base.join(p) }
        }
        _ => base.join("backups"),
    };

    std::fs::create_dir_all(&target).map_err(|e| e.to_string())?;

    tauri_plugin_opener::open_path(target, None::<&str>).map_err(|e| e.to_string())
}

#[tauri::command]
fn log_app_error(app: tauri::AppHandle, message: String) -> Result<(), String> {
    let dir = app.path().app_data_dir().map_err(|e| e.to_string())?;
    let log_dir = dir.join("logs");

    std::fs::create_dir_all(&log_dir).map_err(|e| e.to_string())?;

    use std::io::Write;

    let mut file = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(log_dir.join("app.log"))
        .map_err(|e| e.to_string())?;

    writeln!(file, "{message}").map_err(|e| e.to_string())
}

fn append_backend_log(app: &tauri::AppHandle, stream: &str, data: &[u8]) {
    if let Ok(dir) = app.path().app_data_dir() {
        let log_dir = dir.join("logs");
        let _ = std::fs::create_dir_all(&log_dir);

        if let Ok(mut file) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(log_dir.join("backend.log"))
        {
            use std::io::Write;
            let text = String::from_utf8_lossy(data);
            let _ = writeln!(file, "[{stream}] {text}");
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .setup(|app| {
            let app_handle = app.handle().clone();

            let data_dir = app
                .path()
                .app_data_dir()
                .unwrap_or_else(|_| PathBuf::from("."));

            let database_url = active_database_url(&app_handle);
            let api_secret = SCHOOL_API_SECRET.to_string();

            tauri::async_runtime::spawn(async move {
                let sidecar = match app_handle.shell().sidecar("school-api") {
                    Ok(command) => command,
                    Err(error) => {
                        append_backend_log(&app_handle, "startup", error.to_string().as_bytes());
                        return;
                    }
                };

                let sidecar = sidecar
                    .env("DATA_DIR", data_dir)
                    .env("DATABASE_URL", database_url)
                    .env("API_SECRET", api_secret);

                let (mut receiver, _child) = match sidecar.spawn() {
                    Ok(process) => process,
                    Err(error) => {
                        append_backend_log(&app_handle, "startup", error.to_string().as_bytes());
                        return;
                    }
                };

                while let Some(event) = receiver.recv().await {
                    match event {
                        CommandEvent::Stdout(data) => {
                            append_backend_log(&app_handle, "stdout", &data);
                        }
                        CommandEvent::Stderr(data) => {
                            append_backend_log(&app_handle, "stderr", &data);
                        }
                        CommandEvent::Error(error) => {
                            append_backend_log(&app_handle, "error", error.as_bytes());
                        }
                        CommandEvent::Terminated(payload) => {
                            append_backend_log(
                                &app_handle,
                                "terminated",
                                format!("code={:?} signal={:?}", payload.code, payload.signal)
                                    .as_bytes(),
                            );
                            break;
                        }
                        _ => {}
                    }
                }
            });

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            get_backend_url,
            get_app_info,
            open_backup_folder,
            log_app_error,
            get_database_url,
            set_database_url
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
