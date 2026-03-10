import { useState, useEffect, useMemo, useRef } from "react";
import { invoke } from "@tauri-apps/api/core";
import { open } from "@tauri-apps/plugin-dialog";
import { listen } from "@tauri-apps/api/event";
import { Store } from "@tauri-apps/plugin-store";
import { readFile } from "@tauri-apps/plugin-fs";
import { 
  FolderOpen, 
  History, 
  Activity, 
  LayoutDashboard,
  FileCode,
  Settings as SettingsIcon,
  Play,
  Lock,
  Unlock
} from "lucide-react";
import "./App.css";
import { DiscoveryDashboard } from "./components/DiscoveryDashboard";

interface Project {
  path: string;
  name: string;
  lastScanned: string;
  healthScore: "A" | "B" | "C" | "D" | "F";
}

interface ScanProgress {
  type: string;
  message: string;
  percent: number;
}

function ExplorerView({ data }: { data: any }) {
  console.log("ExplorerView received data:", data);
  const files = useMemo(() => {
    if (!data?.symbols) {
       console.log("No symbols found in data");
       return {};
    }
    const grouped: Record<string, { symbols: any[], findings: any[] }> = {};
    
    Object.values(data.symbols).forEach((sym: any) => {
      if (!grouped[sym.file_path]) {
        grouped[sym.file_path] = { symbols: [], findings: [] };
      }
      grouped[sym.file_path].symbols.push(sym);
    });

    data.findings?.forEach((find: any) => {
      if (grouped[find.file_path]) {
        grouped[find.file_path].findings.push(find);
      }
    });

    console.log("Grouped files for explorer:", grouped);
    return grouped;
  }, [data]);

  return (
    <div className="explorer-view">
      {Object.entries(files).map(([path, info]: [string, any]) => (
        <div key={path} className="file-node viz-card">
          <div className="file-header">
            <FileCode size={16} />
            <span className="file-path">{path}</span>
            {info.findings.length > 0 && (
              <span className="badge sev-critical">{info.findings.length} findings</span>
            )}
          </div>
          <div className="symbol-list">
            {info.symbols.map((s: any) => (
              <div key={s.qualified_name} className="symbol-item">
                <span className={`symbol-type type-${s.symbol_type}`}>{s.symbol_type[0]}</span>
                <span className="symbol-name">{s.name}</span>
                <span className="line-num">L{s.line_start}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function SettingsView({ onSave, currentSettings, modelsConfig }: { onSave: (s: any) => void, currentSettings: any, modelsConfig: any }) {
  const [provider, setProvider] = useState(currentSettings.provider || "openrouter");
  const [model, setModel] = useState(currentSettings.model || "openai/gpt-oss-120b");

  const availableModels = useMemo(() => {
    return modelsConfig?.[provider] || [];
  }, [provider, modelsConfig]);

  // Update model if it's not in the new provider's list
  useEffect(() => {
    if (availableModels.length > 0 && !availableModels.find((m: any) => m.id === model)) {
       setModel(availableModels[0].id);
    }
  }, [provider, availableModels]);

  return (
    <div className="settings-view viz-card">
      <h2><SettingsIcon size={24} /> Engine Configuration</h2>
      <div className="settings-grid">
        <div className="setting-item">
          <label>LLM Provider</label>
          <select value={provider} onChange={(e) => setProvider(e.target.value)}>
            {Object.keys(modelsConfig || {}).map(p => (
              <option key={p} value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>
            ))}
          </select>
        </div>
        <div className="setting-item">
          <label>Model selection</label>
          <select value={model} onChange={(e) => setModel(e.target.value)}>
            {availableModels.map((m: any) => (
              <option key={m.id} value={m.id} title={m.description}>{m.name}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="settings-footer">
        <button className="primary-btn" onClick={() => onSave({ provider, model })}>
          Save Configuration
        </button>
      </div>
    </div>
  );
}

function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [isScanning, setIsScanning] = useState(false);
  const [logs, setLogs] = useState<string[]>([]);
  const [currentPercent, setCurrentPercent] = useState(0);
  const [isFixing, setIsFixing] = useState(false);
  const [view, setView] = useState<"landing" | "dashboard" | "explorer" | "settings">("landing");
  const [selectedProject, setSelectedProject] = useState<string | null>(null);
  const selectedProjectRef = useRef<string | null>(null);
  const [scanData, setScanData] = useState<any>(null);
  const [writeMode, setWriteMode] = useState(false);
  const [llmSettings, setLlmSettings] = useState({ provider: "openrouter", model: "openai/gpt-oss-120b" });
  const [modelsConfig, setModelsConfig] = useState<any>(null);

  // Sync ref with state
  useEffect(() => {
    console.log("selectedProject updated:", selectedProject);
    selectedProjectRef.current = selectedProject;
  }, [selectedProject]);

  useEffect(() => {
    const loadProjects = async () => {
      const store = await Store.load("projects.json");
      const saved = await store.get<Project[]>("recent");
      if (saved) setProjects(saved);
      
      const savedSettings = await store.get<any>("llm_settings");
      if (savedSettings) setLlmSettings(savedSettings);

      // Load models.json via Rust command to avoid frontend filesystem restrictions
      try {
        console.log("Invoking load_models_config...");
        const contents: string = await invoke("load_models_config");
        const models = JSON.parse(contents);
        setModelsConfig(models);
        console.log("Models loaded:", models);
      } catch (e) {
        console.error("Failed to load models.json", e);
      }
    };
    loadProjects();
  }, []);

  useEffect(() => {
    console.log("Registering event listeners...");
    const unlistenProgress = listen<string>("scan-progress", (event) => {
      console.log("scan-progress received:", event.payload);
      try {
        const data: ScanProgress = JSON.parse(event.payload);
        setLogs((prev) => [...prev.slice(-100), data.message]);
        if (data.percent) setCurrentPercent(data.percent);
      } catch {
        setLogs((prev) => [...prev.slice(-100), event.payload]);
      }
    });

    const unlistenError = listen<string>("scan-error", (event) => {
      console.error("scan-error received:", event.payload);
      setLogs((prev) => [...prev.slice(-100), `ERROR: ${event.payload}`]);
    });

    const unlistenFinished = listen<number>("scan-finished", async (event) => {
      console.log("scan-finished received with code:", event.payload);
      setIsScanning(false);
      setLogs((prev) => [...prev, `Scan finished with code: ${event.payload}`]);
      
      const currentPath = selectedProjectRef.current;
      console.log("Current path for report loading:", currentPath);
      
      if (event.payload === 0 && currentPath) {
        try {
          const reportPath = `${currentPath}/codemapper_report/codemapper_data.json`;
          console.log("Attempting to read report from:", reportPath);
          const contents = await readFile(reportPath);
          const data = JSON.parse(new TextDecoder().decode(contents));
          console.log("Report data loaded successfully:", data);
          setScanData(data);
          setView("dashboard");
        } catch (e) {
          console.error("Failed to load report data:", e);
          setLogs((prev) => [...prev, `Error loading report: ${e}`]);
        }
      } else if (event.payload !== 0) {
        console.error("Scan failed with exit code:", event.payload);
      }
    });

    const unlistenFixProgress = listen<string>("fix-progress", (event) => {
      console.log("fix-progress received:", event.payload);
      setLogs((prev) => [...prev.slice(-100), event.payload]);
    });

    const unlistenFixError = listen<string>("fix-error", (event) => {
      console.error("fix-error received:", event.payload);
      setLogs((prev) => [...prev.slice(-100), `FIX ERROR: ${event.payload}`]);
    });

    const unlistenFixFinished = listen<number>("fix-finished", (event) => {
      console.log("fix-finished received with code:", event.payload);
      setIsFixing(false);
      setLogs((prev) => [...prev, `Fix generation finished with code: ${event.payload}`]);
    });

    return () => {
      console.log("Unregistering event listeners...");
      unlistenProgress.then((u) => u());
      unlistenError.then((u) => u());
      unlistenFinished.then((u) => u());
      unlistenFixProgress.then((u) => u());
      unlistenFixError.then((u) => u());
      unlistenFixFinished.then((u) => u());
    };
  }, []);

  const selectFolder = async () => {
    const selected = await open({
      directory: true,
      multiple: false,
    });
    if (selected && typeof selected === "string") {
      const name = selected.split(/[\\/]/).pop() || selected;
      const newProject: Project = {
        path: selected,
        name,
        lastScanned: new Date().toLocaleString(),
        healthScore: "A"
      };
      
      const updated = [newProject, ...projects.filter(p => p.path !== selected)].slice(0, 5);
      setProjects(updated);
      setSelectedProject(selected);
      selectedProjectRef.current = selected; // Immediate sync
      
      const store = await Store.load("projects.json");
      await store.set("recent", updated);
      await store.save();
    }
  };

  const startScan = async (path: string) => {
    console.log("Starting scan for:", path);
    setSelectedProject(path);
    selectedProjectRef.current = path; // Immediate sync
    setIsScanning(true);
    setLogs([`Initiating scan for: ${path}`]);
    setCurrentPercent(0);
    const outPath = `${path}/codemapper_report`;
    try {
      console.log("Invoking run_scan with:", { targetPath: path, outPath: outPath });
      await invoke("run_scan", { 
        targetPath: path, 
        outPath: outPath,
        llmProvider: llmSettings.provider,
        llmModel: llmSettings.model
      });
    } catch (e) {
      console.error("Invoke run_scan failed:", e);
      setLogs((prev) => [...prev, `Error: ${e}`]);
      setIsScanning(false);
    }
  };

  const startFix = async (path: string) => {
    console.log("Starting fix for:", path);
    setIsFixing(true);
    setLogs([`Triggering LLM test generation for: ${path}`]);
    try {
      await invoke("run_test_gen", { 
        targetPath: path,
        llmProvider: llmSettings.provider,
        llmModel: llmSettings.model
      });
    } catch (e) {
      console.error("Invoke run_test_gen failed:", e);
      setLogs((prev) => [...prev, `Error: ${e}`]);
      setIsFixing(false);
    }
  };

  const saveSettings = async (newSettings: any) => {
    setLlmSettings(newSettings);
    const store = await Store.load("projects.json");
    await store.set("llm_settings", newSettings);
    await store.save();
    setView("landing");
  };

  return (
    <div className="app-container">
      {/* Sidebar */}
      <nav className="sidebar">
        <div className="logo">
          <Activity className="logo-icon" />
          <span>CodeMapper</span>
        </div>
        <div className="nav-items">
          <button className={view === "landing" ? "active" : ""} onClick={() => setView("landing")}>
            <LayoutDashboard size={20} />
            <span>Projects</span>
          </button>
          <button className={view === "dashboard" ? "active" : ""} onClick={() => setView("dashboard")}>
            <Activity size={20} />
            <span>Dashboard</span>
          </button>
          <button className={view === "explorer" ? "active" : ""} onClick={() => setView("explorer")}>
            <FileCode size={20} />
            <span>Explorer</span>
          </button>
        </div>
        <div className="write-mode-toggle">
           <button 
            className={writeMode ? "wm-on" : "wm-off"} 
            onClick={() => setWriteMode(!writeMode)}
            title={writeMode ? "Write Mode Enabled: LLM can modify files" : "Audit Mode: Read-only"}
           >
             {writeMode ? <Unlock size={18} /> : <Lock size={18} />}
             <span>{writeMode ? "Write Mode" : "Audit Mode"}</span>
           </button>
        </div>
        <div className="nav-footer">
          <button className={view === "settings" ? "active" : ""} onClick={() => setView("settings")}>
            <SettingsIcon size={20} />
            <span>Settings</span>
          </button>
        </div>
      </nav>

      {/* Main Content */}
      <main className="main-content">
        {view === "landing" && (
          <div className="landing-view">
            <header className="view-header">
              <h1>Project Navigator</h1>
              <button className="primary-btn" onClick={selectFolder}>
                <FolderOpen size={20} />
                <span>Open Repository</span>
              </button>
            </header>

            <section className="recent-section">
              <h3><History size={18} /> Recent Projects</h3>
              <div className="project-grid">
                {projects.map((p) => (
                  <div key={p.path} className="project-card" onClick={() => setSelectedProject(p.path)}>
                    <div className="card-header">
                      <div className={`health-badge score-${p.healthScore}`}>{p.healthScore}</div>
                      <button className="run-btn" onClick={(e) => { e.stopPropagation(); startScan(p.path); }}>
                        <Play size={16} fill="currentColor" />
                      </button>
                    </div>
                    <h4>{p.name}</h4>
                    <p className="path-text">{p.path}</p>
                    <div className="card-footer">
                      <span>Last scanned: {p.lastScanned}</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {isScanning && (
              <section className="scan-overlay">
                <div className="scan-modal">
                  <h2>Scanning Repository...</h2>
                  <div className="progress-container">
                    <div className="progress-bar" style={{ width: `${currentPercent}%` }}></div>
                  </div>
                  <div className="log-window">
                    {logs.map((log, i) => <div key={i} className="log-line">{log}</div>)}
                  </div>
                </div>
              </section>
            )}
          </div>
        )}

        {view === "dashboard" && (
          <div className="dashboard-view">
            <header className="view-header">
              <h1>Discovery Dashboard</h1>
              <div className="project-info">
                <span className="project-name">{selectedProject?.split(/[\\/]/).pop()}</span>
              </div>
            </header>
            <DiscoveryDashboard data={scanData} onFix={startFix} />
          </div>
        )}

        {view === "explorer" && (
          <div className="explorer-page">
            <header className="view-header">
              <h1>Source Explorer</h1>
            </header>
            <ExplorerView data={scanData} />
          </div>
        )}

        {view === "settings" && (
          <div className="settings-page">
            <header className="view-header">
              <h1>Application Settings</h1>
            </header>
            <SettingsView onSave={saveSettings} currentSettings={llmSettings} modelsConfig={modelsConfig} />
          </div>
        )}

        {isFixing && (
          <section className="scan-overlay">
            <div className="scan-modal">
              <h2>Generating Verified Tests...</h2>
              <p>CodeMapper is analyzing logic chains and invoking LLM agents.</p>
              <div className="log-window">
                {logs.map((log, i) => <div key={i} className="log-line">{log}</div>)}
              </div>
              <button className="primary-btn" style={{marginTop: '20px', width: '100%'}} onClick={() => setIsFixing(false)}>
                Run in Background
              </button>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
