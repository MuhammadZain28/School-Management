use serde::Serialize;
use std::path::PathBuf;
use tauri::Manager;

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
    let url = std::env::var("SCHOOL_API_URL")
        .unwrap_or_else(|_| "http://127.0.0.1:8000".to_string());
    let secret = std::env::var("SCHOOL_API_SECRET").unwrap_or_default();
    BackendInfo { url, secret }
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

#[tauri::command]
fn open_backup_folder(app: tauri::AppHandle, folder: Option<String>) -> Result<(), String> {
    let base = app
        .path()
        .app_data_dir()
        .map_err(|e| e.to_string())?;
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

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .invoke_handler(tauri::generate_handler![
            get_backend_url,
            get_app_info,
            open_backup_folder
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
