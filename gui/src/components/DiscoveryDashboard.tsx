import { useEffect, useRef } from "react";
import CytoscapeComponent from "react-cytoscapejs";
import mermaid from "mermaid";
import { 
  Maximize2, 
  ZoomIn, 
  ZoomOut, 
  RefreshCcw,
  ShieldAlert,
  Info,
  Activity,
  CheckCircle2,
  LayoutDashboard
} from "lucide-react";

interface Props {
  data: any; // AnalysisReport JSON
}

export function DiscoveryDashboard({ data }: Props) {
  const mermaidRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    mermaid.initialize({ 
      startOnLoad: true, 
      theme: "dark",
      securityLevel: "loose",
      fontFamily: "Inter"
    });
    if (data?.diagrams?.class_diagram && mermaidRef.current) {
      mermaid.render("mermaid-diagram", data.diagrams.class_diagram).then((res) => {
        if (mermaidRef.current) mermaidRef.current.innerHTML = res.svg;
      });
    }
  }, [data]);

  // Convert CodeMapper graph to Cytoscape format
  // This is a simplified transformation for the prototype
  const elements = [
    { data: { id: 'root', label: 'Engine' }, position: { x: 0, y: 0 } },
    { data: { id: 'parser', label: 'Parser' }, position: { x: 100, y: 50 } },
    { data: { id: 'resolver', label: 'Resolver' }, position: { x: 100, y: -50 } },
    { data: { source: 'root', target: 'parser' } },
    { data: { source: 'root', target: 'resolver' } },
  ];

  return (
    <div className="discovery-grid">
      {/* Top row: Summary Metrics */}
      <div className="summary-row">
        <div className="metric-card neon-border-red">
          <ShieldAlert size={24} className="icon-critical" />
          <div className="metric-info">
            <span className="label">Critical Findings</span>
            <span className="value">{data?.findings?.filter((f: any) => f.severity === 'critical').length || 0}</span>
          </div>
        </div>
        <div className="metric-card neon-border-blue">
          <Activity size={24} className="icon-blue" />
          <div className="metric-info">
            <span className="label">Resolution Rate</span>
            <span className="value">{(data?.resolution_rate * 100).toFixed(1)}%</span>
          </div>
        </div>
        <div className="metric-card neon-border-green">
          <CheckCircle2 size={24} className="icon-green" />
          <div className="metric-info">
            <span className="label">Coverage</span>
            <span className="value">{(data?.analysis_coverage * 100).toFixed(1)}%</span>
          </div>
        </div>
      </div>

      {/* Main row: Graph and Mermaid */}
      <div className="viz-row">
        <div className="viz-card graph-container">
          <div className="viz-header">
            <h3><Activity size={18} /> Interactive Call Graph</h3>
            <div className="viz-actions">
              <button title="Reset Zoom"><RefreshCcw size={16} /></button>
              <button title="Fullscreen"><Maximize2 size={16} /></button>
            </div>
          </div>
          <CytoscapeComponent 
            elements={elements} 
            style={{ width: '100%', height: '400px', background: 'transparent' }}
            cy={(cy) => {
                cy.style([
                    {
                        selector: 'node',
                        style: {
                            'background-color': '#3b82f6',
                            'label': 'data(label)',
                            'color': '#fff',
                            'font-size': '12px',
                            'text-valign': 'center',
                            'text-halign': 'center',
                            'width': '60px',
                            'height': '60px',
                            'border-width': '2px',
                            'border-color': '#00f2ff'
                        }
                    },
                    {
                        selector: 'edge',
                        style: {
                            'width': 2,
                            'line-color': '#475569',
                            'target-arrow-color': '#475569',
                            'target-arrow-shape': 'triangle',
                            'curve-style': 'bezier'
                        }
                    }
                ]);
            }}
          />
        </div>

        <div className="viz-card mermaid-container">
          <div className="viz-header">
            <h3><LayoutDashboard size={18} /> Class Hierarchy</h3>
          </div>
          <div className="mermaid-viewer" ref={mermaidRef}>
            {/* Mermaid SVG injected here */}
          </div>
        </div>
      </div>

      {/* Findings Table */}
      <div className="findings-container viz-card">
        <div className="viz-header">
          <h3><ShieldAlert size={18} /> Auditor Findings</h3>
        </div>
        <table className="findings-table">
          <thead>
            <tr>
              <th>Severity</th>
              <th>Category</th>
              <th>Symbol</th>
              <th>Message</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {data?.findings?.map((f: any, i: number) => (
              <tr key={i} className={`severity-${f.severity}`}>
                <td><span className={`badge sev-${f.severity}`}>{f.severity}</span></td>
                <td>{f.category}</td>
                <td className="symbol-cell">{f.symbol_name}</td>
                <td>{f.message}</td>
                <td>
                  <button className="fix-btn">Fix</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
