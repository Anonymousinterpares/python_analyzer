use tauri::Manager;
use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::CommandEvent;
use tauri::Emitter;

// Learn more about Tauri commands at https://tauri.app/develop/calling-rust/
#[tauri::command]
fn greet(name: &str) -> String {
    format!("Hello, {}! You've been greeted from Rust!", name)
}

#[tauri::command]
async fn run_scan(
    app: tauri::AppHandle, 
    target_path: String, 
    out_path: String,
    llm_provider: Option<String>,
    llm_model: Option<String>
) -> Result<(), String> {
    app.emit("scan-progress", "Preparing sidecar environment...").unwrap();

    let mut args = vec![
        "scan".to_string(), 
        target_path, 
        "--out".to_string(), 
        out_path, 
        "--format".to_string(), 
        "json".to_string(), 
        "--gui-mode".to_string()
    ];

    let mut sidecar_command = app.shell()
        .sidecar("codemapper-engine")
        .map_err(|e| {
            let err = format!("Failed to find sidecar: {}", e);
            app.emit("scan-error", &err).unwrap();
            err
        })?
        .args(args);

    if let Some(p) = llm_provider {
        sidecar_command = sidecar_command.env("CODEMAPPER_LLM_PROVIDER", p);
    }
    if let Some(m) = llm_model {
        sidecar_command = sidecar_command.env("CODEMAPPER_LLM_MODEL", m);
    }

    let (mut rx, _child) = sidecar_command.spawn().map_err(|e| {
        let err = format!("Failed to spawn sidecar: {}", e);
        app.emit("scan-error", &err).unwrap();
        err
    })?;

    app.emit("scan-progress", "Sidecar process started.").unwrap();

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

#[tauri::command]
async fn run_test_gen(
    app: tauri::AppHandle, 
    target_path: String,
    llm_provider: Option<String>,
    llm_model: Option<String>
) -> Result<(), String> {
    app.emit("fix-progress", "Initializing LLM test generation...").unwrap();

    let args = vec!["generate-tests".to_string(), target_path];
    
    let mut sidecar_command = app.shell()
        .sidecar("codemapper-engine")
        .map_err(|e| {
            let err = format!("Failed to find sidecar: {}", e);
            app.emit("fix-error", &err).unwrap();
            err
        })?
        .args(args);

    if let Some(p) = llm_provider {
        sidecar_command = sidecar_command.env("CODEMAPPER_LLM_PROVIDER", p);
    }
    if let Some(m) = llm_model {
        sidecar_command = sidecar_command.env("CODEMAPPER_LLM_MODEL", m);
    }

    let (mut rx, _child) = sidecar_command.spawn().map_err(|e| {
        let err = format!("Failed to spawn sidecar: {}", e);
        app.emit("fix-error", &err).unwrap();
        err
    })?;

    app.emit("fix-progress", "Test generation process started.").unwrap();

    tauri::async_runtime::spawn(async move {
        while let Some(event) = rx.recv().await {
            match event {
                CommandEvent::Stdout(line) => {
                    let msg = String::from_utf8_lossy(&line).to_string();
                    app.emit("fix-progress", msg).unwrap();
                }
                CommandEvent::Stderr(line) => {
                    let msg = String::from_utf8_lossy(&line).to_string();
                    app.emit("fix-error", msg).unwrap();
                }
                CommandEvent::Terminated(payload) => {
                    app.emit("fix-finished", payload.code).unwrap();
                }
                _ => {}
            }
        }
    });

    Ok(())
}

#[tauri::command]
fn load_models_config(app: tauri::AppHandle) -> Result<String, String> {
    // 1. Try resource directory (bundled)
    if let Ok(resource_dir) = app.path().resource_dir() {
        let path = resource_dir.join("models.json");
        if path.exists() {
            return std::fs::read_to_string(path).map_err(|e| e.to_string());
        }
    }

    // 2. Fallback to walking up from current_dir (dev)
    if let Ok(mut current_dir) = std::env::current_dir() {
        for _ in 0..5 {
            let path = current_dir.join("models.json");
            if path.exists() {
                return std::fs::read_to_string(path).map_err(|e| e.to_string());
            }
            if !current_dir.pop() {
                break;
            }
        }
    }
    
    Err("Could not find models.json".to_string())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(tauri_plugin_fs::init())
        .invoke_handler(tauri::generate_handler![greet, run_scan, run_test_gen, load_models_config])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
