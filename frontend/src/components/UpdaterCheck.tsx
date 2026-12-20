import { useEffect } from "react";
import { isTauri } from "@tauri-apps/api/core";
import { invoke } from "@tauri-apps/api/core";
import { check } from "@tauri-apps/plugin-updater";
import { relaunch } from "@tauri-apps/plugin-process";

export function UpdaterCheck() {
  useEffect(() => {
    if (!isTauri()) return;

    let cancelled = false;
    void (async () => {
      try {
        const update = await check();
        if (cancelled || !update) return;
        if (!window.confirm(`A new version (${update.version}) is available. Install it now?`)) return;
        await update.downloadAndInstall();
        await relaunch();
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        try {
          await invoke("log_app_error", { message: `Updater error: ${message}` });
        } catch {
          // Logging is best-effort; the app should remain usable.
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  return null;
}
