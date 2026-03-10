use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::CommandEvent;
use tauri::Emitter;

// Learn more about Tauri commands at https://tauri.app/develop/calling-rust/
#[tauri::command]
fn greet(name: &str) -> String {
    format!("Hello, {}! You've been greeted from Rust!", name)
}

#[tauri::command]
async fn run_scan(app: tauri::AppHandle, target_path: String, out_path: String) -> Result<(), String> {
    let sidecar_command = app.shell()
        .sidecar("codemapper-engine")
        .map_err(|e| e.to_string())?
        .args(["scan", &target_path, "--out", &out_path, "--format", "json", "--gui-mode"]);

    let (mut rx, _child) = sidecar_command.spawn().map_err(|e| e.to_string())?;

    tauri::async_runtime::spawn(async move {
        while let Some(event) = rx.recv().await {
            match event {
                CommandEvent::Stdout(line) => {
                    let msg = String::from_utf8_lossy(&line).to_string();
                    app.emit("scan-progress", msg).unwrap();
                }
                CommandEvent::Stderr(line) => {
                    let msg = String::from_utf8_lossy(&line).to_string();
                    app.emit("scan-error", msg).unwrap();
                }
                CommandEvent::Terminated(payload) => {
                    app.emit("scan-finished", payload.code).unwrap();
                }
                _ => {}
            }
        }
    });

    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(tauri_plugin_fs::init())
        .invoke_handler(tauri::generate_handler![greet, run_scan])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
