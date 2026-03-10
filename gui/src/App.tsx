import { useState, useEffect } from "react";
import { invoke } from "@tauri-apps/api/core";
import { open } from "@tauri-apps/plugin-dialog";
import { listen } from "@tauri-apps/api/event";
import { Store } from "@tauri-apps/plugin-store";
import { readFile } from "@tauri-apps/plugin-fs";
import { 
  FolderOpen, 
  History, 
  Activity, 
  ShieldAlert, 
  CheckCircle2, 
  Search,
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

function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [isScanning, setIsScanning] = useState(false);
  const [logs, setLogs] = useState<string[]>([]);
  const [currentPercent, setCurrentPercent] = useState(0);
  const [view, setView] = useState<"landing" | "dashboard" | "explorer">("landing");
  const [selectedProject, setSelectedProject] = useState<string | null>(null);
  const [scanData, setScanData] = useState<any>(null);
  const [writeMode, setWriteMode] = useState(false);

  useEffect(() => {
    const loadProjects = async () => {
      const store = await Store.load("projects.json");
      const saved = await store.get<Project[]>("recent");
      if (saved) setProjects(saved);
    };
    loadProjects();

    const unlistenProgress = listen<string>("scan-progress", (event) => {
      try {
        const data: ScanProgress = JSON.parse(event.payload);
        setLogs((prev) => [...prev.slice(-100), data.message]);
        if (data.percent) setCurrentPercent(data.percent);
      } catch {
        setLogs((prev) => [...prev.slice(-100), event.payload]);
      }
    });

    const unlistenFinished = listen<number>("scan-finished", async (event) => {
      setIsScanning(false);
      setLogs((prev) => [...prev, `Scan finished with code: ${event.payload}`]);
      
      if (event.payload === 0 && selectedProject) {
        try {
          const reportPath = `${selectedProject}/codemapper_report/codemapper_data.json`;
          const contents = await readFile(reportPath);
          const data = JSON.parse(new TextDecoder().decode(contents));
          setScanData(data);
          setView("dashboard");
        } catch (e) {
          console.error("Failed to load report data", e);
          setLogs((prev) => [...prev, `Error loading report: ${e}`]);
        }
      }
    });

    return () => {
      unlistenProgress.then((u) => u());
      unlistenFinished.then((u) => u());
    };
  }, [selectedProject]);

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
      
      const store = await Store.load("projects.json");
      await store.set("recent", updated);
      await store.save();
    }
  };

  const startScan = async (path: string) => {
    setSelectedProject(path);
    setIsScanning(true);
    setLogs([]);
    setCurrentPercent(0);
    const outPath = `${path}/codemapper_report`;
    try {
      await invoke("run_scan", { targetPath: path, outPath });
    } catch (e) {
      setLogs((prev) => [...prev, `Error: ${e}`]);
      setIsScanning(false);
    }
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
          <button><SettingsIcon size={20} /><span>Settings</span></button>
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
            <DiscoveryDashboard data={scanData} />
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
