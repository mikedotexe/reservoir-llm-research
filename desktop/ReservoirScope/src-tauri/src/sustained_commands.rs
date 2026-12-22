//! Narrow IPC for explicit sustained runs, durable journal inspection and export.
use crate::{
    files::AppError,
    model_transport::BeneathStatus,
    sustained::{
        JournalDetail, JournalPage, SustainedConfig, SustainedRunLimits, SustainedState,
        SustainedUpdate,
    },
    sustained_store::{BundleReport, RecoveryDetail, RecoveryPage},
};
use std::sync::Arc;
use tauri::ipc::Channel;
use tauri_plugin_dialog::DialogExt;
fn worker(e: impl std::fmt::Display) -> AppError {
    AppError::new("sustained-command", "worker", e.to_string())
}
#[tauri::command]
pub async fn create_sustained(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    config: SustainedConfig,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || s.create(request_id, config))
        .await
        .map_err(worker)?
}
#[tauri::command]
pub async fn extend_sustained_limits(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
    expected_revision: String,
    limits: SustainedRunLimits,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.extend_limits(
            request_id,
            &session_id,
            &generation,
            &expected_revision,
            limits,
        )
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn update_sustained_check_in_settings(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
    expected_revision: String,
    prompt: String,
    include_telemetry: bool,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.update_check_in_settings(
            request_id,
            &session_id,
            &generation,
            &expected_revision,
            prompt,
            include_telemetry,
        )
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn get_sustained(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    on_update: Channel<SustainedUpdate>,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    let subscription_id = request_id.clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.get(
            request_id,
            Some(Arc::new(move |mut u| {
                u.request_id = subscription_id.clone();
                on_update.send(u).is_ok()
            })),
        )
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn start_sustained(
    app: tauri::AppHandle,
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        crate::execution_admission::start_sustained(&app, || {
            s.start(request_id, &session_id, &generation)
        })
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn pause_sustained(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || s.pause(request_id, &session_id, &generation))
        .await
        .map_err(worker)?
}
#[tauri::command]
pub async fn stop_sustained(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || s.stop(request_id, &session_id, &generation))
        .await
        .map_err(worker)?
}
#[tauri::command]
pub async fn send_sustained_note(
    app: tauri::AppHandle,
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
    prompt: String,
    include_context: Option<bool>,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        crate::execution_admission::start_sustained(&app, || {
            s.send_note(
                request_id,
                &session_id,
                &generation,
                prompt,
                include_context.unwrap_or(true),
            )
        })
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn cancel_sustained_note(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.cancel_note(request_id, &session_id, &generation)
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn retry_sustained_save(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || s.retry_save(request_id, &session_id, &generation))
        .await
        .map_err(worker)?
}
#[tauri::command]
pub async fn retry_sustained_language(
    app: tauri::AppHandle,
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        crate::execution_admission::start_sustained(&app, || {
            s.retry_language(request_id, &session_id, &generation)
        })
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn retry_sustained_embedding(
    app: tauri::AppHandle,
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        crate::execution_admission::start_sustained(&app, || {
            s.retry_embedding(request_id, &session_id, &generation)
        })
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn skip_sustained_feedback(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
    expected_entry_id: Option<String>,
    expected_attempt_id: Option<u64>,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.skip(
            request_id,
            &session_id,
            &generation,
            expected_entry_id,
            expected_attempt_id,
        )
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn open_sustained_journal_folder(
    state: tauri::State<'_, SustainedState>,
    session_id: String,
    generation: String,
) -> Result<(), AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        // Resolve only the selected session's owned directory. Release the state
        // lock before handing the folder to the system file manager.
        let path = s.journal_directory(&session_id, &generation)?;
        tauri_plugin_opener::open_path(path, None::<&str>).map_err(|e| {
            AppError::new(
                "journal-folder",
                "open",
                format!("Could not open the journal folder: {e}"),
            )
        })
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn list_sustained_journals(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
    offset: usize,
    limit: usize,
) -> Result<JournalPage, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.journal_page(request_id, &session_id, &generation, offset, limit)
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn get_sustained_journal(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
    entry_id: String,
) -> Result<JournalDetail, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.journal(request_id, &session_id, &generation, &entry_id)
    })
    .await
    .map_err(worker)?
}
#[tauri::command]
pub async fn list_sustained_recovery(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
) -> Result<RecoveryPage, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || s.recovery(request_id))
        .await
        .map_err(worker)?
}
#[tauri::command]
pub async fn inspect_sustained_recovery(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
) -> Result<RecoveryDetail, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || s.inspect(request_id, &session_id))
        .await
        .map_err(worker)?
}
#[tauri::command]
pub async fn resume_sustained(
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    expected_generation: String,
    expected_revision: String,
) -> Result<SustainedUpdate, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || {
        s.resume(
            request_id,
            &session_id,
            &expected_generation,
            &expected_revision,
        )
    })
    .await
    .map_err(worker)?
}
#[derive(serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportResult {
    request_id: String,
    session_id: String,
    generation: String,
    revision: String,
    bundle: Option<BundleReport>,
}
#[tauri::command]
pub async fn export_sustained(
    app: tauri::AppHandle,
    state: tauri::State<'_, SustainedState>,
    request_id: String,
    session_id: String,
    generation: String,
    expected_revision: Option<String>,
) -> Result<ExportResult, AppError> {
    let s = state.inner().clone();
    let root = super::resource_root(&app, "export-sustained")?;
    tauri::async_runtime::spawn_blocking(move || {
        let _guard = s.begin_export()?;
        let inspected = s.inspect(request_id.clone(), &session_id)?;
        if inspected.manifest.generation != generation
            || expected_revision
                .as_ref()
                .is_some_and(|r| r != &inspected.manifest.revision)
        {
            return Err(worker(
                "Selected snapshot changed before opening the export dialog",
            ));
        }
        let revision = inspected.manifest.revision;
        let bundle = if let Some(folder) = app
            .dialog()
            .file()
            .set_title("Choose parent folder for a new sustained session bundle")
            .blocking_pick_folder()
        {
            let path = folder.into_path().map_err(worker)?;
            Some(
                s.export(&session_id, &generation, Some(&revision), &path, &[root])?
                    .1,
            )
        } else {
            None
        };
        Ok(ExportResult {
            request_id,
            session_id,
            generation,
            revision,
            bundle,
        })
    })
    .await
    .map_err(worker)?
}

#[tauri::command]
pub async fn observe_sustained_sonar(
    state: tauri::State<'_, SustainedState>,
    session_id: String,
    generation: String,
    scan: bool,
    question: Option<reservoir_core::sustained::SustainedSonarQuestion>,
) -> Result<crate::sustained::SonarView, AppError> {
    let s = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || match question {
        Some(q) => s.sonar_question_view(&session_id, &generation, scan, Some(q)),
        None => s.sonar_view(&session_id, &generation, scan),
    })
    .await
    .map_err(worker)?
}

#[tauri::command]
pub async fn beneath_writer_status(
    endpoint: String,
) -> Result<Option<serde_json::Value>, AppError> {
    tauri::async_runtime::spawn_blocking(move || {
        let cancel = std::sync::atomic::AtomicBool::new(false);
        match crate::model_transport::beneath_status(&endpoint, &cancel)
            .map_err(|e| AppError::new("beneath-status", e.category, e.message))?
        {
            BeneathStatus::Ready(status) => Ok(Some(status)),
            BeneathStatus::Offline | BeneathStatus::Unsupported => Ok(None),
        }
    })
    .await
    .map_err(worker)?
}

static SPAWNED_BENEATH_WRITER: std::sync::OnceLock<std::sync::Mutex<Option<std::process::Child>>> =
    std::sync::OnceLock::new();
static PACKAGED_METAL_LAUNCHER: std::sync::OnceLock<std::path::PathBuf> =
    std::sync::OnceLock::new();

pub fn register_packaged_metal_launcher(path: std::path::PathBuf) {
    let _ = PACKAGED_METAL_LAUNCHER.set(path);
}

const METAL_ENDPOINT: &str = "http://127.0.0.1:11435";
const METAL_IPV6: &str = "http://[::1]:11435";

fn local_beneath_endpoint(endpoint: &str) -> Option<&'static str> {
    let trimmed = endpoint.trim();
    let normalized = trimmed.strip_suffix('/').unwrap_or(trimmed);
    [METAL_ENDPOINT, "http://localhost:11435", METAL_IPV6]
        .into_iter()
        .find(|allowed| allowed.eq_ignore_ascii_case(normalized))
}

fn writer_ready_for_start(
    endpoint: &str,
    cancel: &std::sync::atomic::AtomicBool,
) -> Result<Option<serde_json::Value>, AppError> {
    match crate::model_transport::beneath_status(endpoint, cancel)
        .map_err(|e| AppError::new("beneath-start", e.category, e.message))?
    {
        BeneathStatus::Ready(status) => Ok(Some(status)),
        BeneathStatus::Unsupported => Err(AppError::new(
            "beneath-start",
            "port-in-use",
            "Another service is using the Metal writer port (11435).",
        )),
        // An existing IPv6 writer is usable. The bundled Python launcher binds only IPv4.
        BeneathStatus::Offline if endpoint == METAL_IPV6 => Err(AppError::new(
            "beneath-start",
            "configuration",
            format!("Use {METAL_ENDPOINT} to start the bundled Metal writer."),
        )),
        BeneathStatus::Offline => Ok(None),
    }
}

fn resolve_launcher_from_paths(
    packaged: Option<&std::path::Path>,
    exe: Option<&std::path::Path>,
) -> Option<std::path::PathBuf> {
    if let Some(p) = packaged {
        if p.is_file() {
            return Some(p.to_path_buf());
        }
    }
    // Never run a same-named script from a working directory or arbitrary ancestor.
    let bin_dir = exe?.parent()?;
    if !bin_dir.ends_with("Contents/MacOS") {
        return None;
    }
    let bundled = bin_dir
        .parent()?
        .join("Resources/metal_writer/start-hippocampus-31b.sh");
    bundled.is_file().then_some(bundled)
}

fn locate_hippocampus_launcher() -> Option<std::path::PathBuf> {
    let exe = std::env::current_exe().ok();
    resolve_launcher_from_paths(
        PACKAGED_METAL_LAUNCHER.get().map(|p| p.as_path()),
        exe.as_deref(),
    )
}

fn terminate_process_group_child(mut child: std::process::Child) {
    if matches!(child.try_wait(), Ok(Some(_))) {
        return;
    }
    #[cfg(unix)]
    {
        let pid = child.id() as i32;
        if pid > 0 {
            // SAFETY: `child` was spawned with `process_group(0)`, so `-pid` addresses only
            // the app-owned `caffeinate + ollama_beneath.py` process group.
            unsafe {
                let _ = libc::kill(-pid, libc::SIGTERM);
            }
            for _ in 0..12 {
                std::thread::sleep(std::time::Duration::from_millis(50));
                if matches!(child.try_wait(), Ok(Some(_))) {
                    return;
                }
            }
            unsafe {
                let _ = libc::kill(-pid, libc::SIGKILL);
            }
        }
    }
    let _ = child.kill();
    let _ = child.wait();
}

pub fn shutdown_beneath_writer() {
    if let Some(slot) = SPAWNED_BENEATH_WRITER.get() {
        if let Ok(mut guard) = slot.lock() {
            if let Some(child) = guard.take() {
                terminate_process_group_child(child);
            }
        }
    }
}

pub fn ensure_beneath_writer_running(
    endpoint: Option<&str>,
    cancel: &std::sync::atomic::AtomicBool,
) -> Result<serde_json::Value, AppError> {
    let ep = local_beneath_endpoint(endpoint.unwrap_or(METAL_ENDPOINT)).ok_or_else(|| {
        AppError::new(
            "beneath-start",
            "configuration",
            format!("Use the local Metal writer endpoint {METAL_ENDPOINT}."),
        )
    })?;
    if let Some(status) = writer_ready_for_start(ep, cancel)? {
        return Ok(serde_json::json!({
            "status": "ready",
            "alreadyRunning": true,
            "beneath": status,
        }));
    }

    let launcher = locate_hippocampus_launcher().ok_or_else(|| {
        AppError::new(
            "beneath-start",
            "not-found",
            "Could not locate bundled Metal 3-D Writer resources in this Reservoir Scope build.",
        )
    })?;
    let home = std::env::var("HOME")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|_| std::env::temp_dir());
    let cache_dir = home.join(".cache").join("reservoir-scope");
    let _ = std::fs::create_dir_all(&cache_dir);
    let log_path = cache_dir.join("metal-writer.log");

    let slot = SPAWNED_BENEATH_WRITER.get_or_init(|| std::sync::Mutex::new(None));
    let lock = || {
        slot.lock()
            .map_err(|_| AppError::new("beneath-start", "lock", "Launcher lock poisoned"))
    };
    let poll = |child: &mut std::process::Child| {
        child.try_wait().map_err(|e| {
            AppError::new(
                "beneath-start",
                "io",
                format!("Could not check the Metal writer process. {e}"),
            )
        })
    };
    {
        let mut guard = lock()?;
        let still_running = match guard.as_mut() {
            Some(child) => poll(child)?.is_none(),
            None => false,
        };
        if !still_running {
            let log_out = std::fs::OpenOptions::new()
                .create(true)
                .append(true)
                .open(&log_path)
                .map_err(|e| {
                    AppError::new("beneath-start", "io", format!("Could not open log: {e}"))
                })?;
            let log_err = log_out.try_clone().map_err(|e| {
                AppError::new("beneath-start", "io", format!("Could not clone log: {e}"))
            })?;
            if cancel.load(std::sync::atomic::Ordering::Acquire) {
                return Err(AppError::new(
                    "beneath-start",
                    "cancelled",
                    "Metal 3-D Writer startup cancelled.",
                ));
            }
            let mut cmd = std::process::Command::new("/bin/bash");
            cmd.arg(&launcher)
                .env("HIPPOCAMPUS_PORT", "11435")
                .stdin(std::process::Stdio::null())
                .stdout(std::process::Stdio::from(log_out))
                .stderr(std::process::Stdio::from(log_err));
            if let Some(root) = launcher.parent() {
                cmd.current_dir(root);
            }
            #[cfg(unix)]
            {
                use std::os::unix::process::CommandExt;
                cmd.process_group(0);
            }
            let child = cmd.spawn().map_err(|e| {
                AppError::new(
                    "beneath-start",
                    "spawn",
                    format!("Could not start Metal 3-D Writer: {e}"),
                )
            })?;
            *guard = Some(child);
        }
    }

    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(180);
    while std::time::Instant::now() < deadline {
        if cancel.load(std::sync::atomic::Ordering::Acquire) {
            return Err(AppError::new(
                "beneath-start",
                "cancelled",
                "Metal 3-D Writer startup cancelled.",
            ));
        }
        std::thread::sleep(std::time::Duration::from_millis(500));
        if let Some(status) = writer_ready_for_start(ep, cancel)? {
            return Ok(serde_json::json!({
                "status": "ready",
                "alreadyRunning": false,
                "beneath": status,
            }));
        }
        let mut guard = lock()?;
        let child = guard.as_mut().ok_or_else(|| {
            AppError::new(
                "beneath-start",
                "exited",
                "Metal 3-D Writer stopped during startup.",
            )
        })?;
        if let Some(exit) = poll(child)? {
            *guard = None;
            return Err(AppError::new(
                "beneath-start",
                "exited",
                format!(
                    "Metal 3-D Writer exited ({exit}). See {} for details.",
                    log_path.display()
                ),
            ));
        }
    }

    Err(AppError::new(
        "beneath-start",
        "timeout",
        format!(
            "Metal 3-D Writer did not respond within three minutes. Check {} for download or calibration progress.",
            log_path.display()
        ),
    ))
}

#[cfg_attr(test, allow(dead_code))]
pub fn ensure_beneath_writer_for_language(
    config: &reservoir_core::stage::LanguageConfiguration,
    cancel: &std::sync::atomic::AtomicBool,
) -> Result<(), AppError> {
    if config.backend == reservoir_core::stage::LanguageKind::Ollama {
        if let Some(ep) = config.endpoint.as_deref() {
            if local_beneath_endpoint(ep).is_some() {
                ensure_beneath_writer_running(Some(ep), cancel)?;
            }
        }
    }
    Ok(())
}

#[tauri::command]
pub async fn start_beneath_writer(endpoint: Option<String>) -> Result<serde_json::Value, AppError> {
    tauri::async_runtime::spawn_blocking(move || {
        let cancel = std::sync::atomic::AtomicBool::new(false);
        ensure_beneath_writer_running(endpoint.as_deref(), &cancel)
    })
    .await
    .map_err(worker)?
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn recognizes_local_beneath_writer_endpoints_only() {
        assert_eq!(
            local_beneath_endpoint("http://127.0.0.1:11435/"),
            Some(METAL_ENDPOINT)
        );
        assert_eq!(
            local_beneath_endpoint(" HTTP://localhost:11435/ "),
            Some("http://localhost:11435")
        );
        assert_eq!(
            local_beneath_endpoint("http://[::1]:11435"),
            Some(METAL_IPV6)
        );
        // Cancellation keeps even an accidental regression from reaching a real listener.
        let cancel = std::sync::atomic::AtomicBool::new(true);
        for endpoint in [
            "",
            "http://127.0.0.1:11434",
            "http://localhost:59123",
            "http://127.0.0.1:11435//",
            "http://localhost:11435/api/tags",
            "http://localhost:11435?redirect",
            "http://user@localhost:11435",
            "http://localhost.example:11435",
            "https://localhost:11435",
        ] {
            let err = ensure_beneath_writer_running(Some(endpoint), &cancel).unwrap_err();
            assert_eq!(err.category, "configuration", "{endpoint}");
        }
        assert_eq!(
            ensure_beneath_writer_running(None, &cancel)
                .unwrap_err()
                .category,
            "cancelled"
        );
    }

    #[test]
    fn writer_start_is_granted_to_the_local_main_window() {
        let manifests: serde_json::Value =
            serde_json::from_str(include_str!("../gen/schemas/acl-manifests.json")).unwrap();
        let capabilities: serde_json::Value =
            serde_json::from_str(include_str!("../gen/schemas/capabilities.json")).unwrap();
        let main = &capabilities["main"];
        assert_eq!(main["windows"], serde_json::json!(["main"]));
        assert_eq!(main["local"], true);
        assert!(main["remote"].is_null());
        assert!(main["permissions"]
            .as_array()
            .unwrap()
            .iter()
            .any(|p| p == "allow-start-beneath-writer"));
        assert_eq!(
            manifests["__app-acl__"]["permissions"]["allow-start-beneath-writer"]["commands"]
                ["allow"],
            serde_json::json!(["start_beneath_writer"])
        );
        assert!(include_str!("main.rs").contains("sustained_commands::start_beneath_writer,"));
    }

    #[test]
    fn launcher_resolution_requires_packaged_resources() {
        let tmp = tempfile::tempdir().unwrap();
        let app_contents = tmp.path().join("Reservoir Scope.app").join("Contents");
        let macos_bin = app_contents.join("MacOS").join("reservoir-scope-desktop");
        let bundled_script = app_contents
            .join("Resources")
            .join("metal_writer")
            .join("start-hippocampus-31b.sh");
        let ancestor_script = tmp.path().join("start-hippocampus-31b.sh");
        std::fs::create_dir_all(macos_bin.parent().unwrap()).unwrap();
        std::fs::create_dir_all(bundled_script.parent().unwrap()).unwrap();
        std::fs::write(&macos_bin, b"").unwrap();
        std::fs::write(&bundled_script, b"#!/usr/bin/env bash\n").unwrap();
        std::fs::write(&ancestor_script, b"#!/usr/bin/env bash\n").unwrap();

        let resolved = resolve_launcher_from_paths(None, Some(&macos_bin));
        assert_eq!(resolved.as_deref(), Some(bundled_script.as_path()));
        let unrelated_bin = app_contents.join("other/bin");
        assert_eq!(
            resolve_launcher_from_paths(None, Some(&unrelated_bin)),
            None
        );

        std::fs::remove_file(&bundled_script).unwrap();
        assert_eq!(resolve_launcher_from_paths(None, Some(&macos_bin)), None);
        assert_eq!(
            resolve_launcher_from_paths(Some(&ancestor_script), Some(&macos_bin)),
            Some(ancestor_script)
        );
    }

    #[cfg(unix)]
    #[test]
    fn process_group_termination_reaps_grandchild_processes() {
        use std::os::unix::process::CommandExt;
        let tmp = tempfile::tempdir().unwrap();
        let pid_file = tmp.path().join("grandchild.pid");
        let script = format!(
            "sleep 30 & echo $! > '{}'; wait",
            pid_file.to_str().unwrap()
        );
        let mut cmd = std::process::Command::new("/bin/sh");
        cmd.arg("-c")
            .arg(&script)
            .stdin(std::process::Stdio::null())
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .process_group(0);
        let child = cmd.spawn().unwrap();
        for _ in 0..40 {
            if pid_file.exists() {
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(25));
        }
        let grandchild_pid: i32 = std::fs::read_to_string(&pid_file)
            .unwrap()
            .trim()
            .parse()
            .unwrap();
        assert_eq!(unsafe { libc::kill(grandchild_pid, 0) }, 0);

        terminate_process_group_child(child);
        std::thread::sleep(std::time::Duration::from_millis(50));
        assert_ne!(unsafe { libc::kill(grandchild_pid, 0) }, 0);
    }
}
