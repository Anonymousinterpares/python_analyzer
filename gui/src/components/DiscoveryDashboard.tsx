import { useEffect, useRef, useMemo } from "react";
import CytoscapeComponent from "react-cytoscapejs";
import mermaid from "mermaid";
import { revealItemInDir } from "@tauri-apps/plugin-opener";
import { 
  Maximize2, 
  RefreshCcw,
  ShieldAlert,
  Activity,
  CheckCircle2,
  LayoutDashboard,
  ExternalLink
} from "lucide-react";

interface Props {
  data: any; // AnalysisReport JSON
  onFix: (path: string) => void;
}

export function DiscoveryDashboard({ data, onFix }: Props) {
  const mermaidRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<any>(null);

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

  // Convert CodeMapper graph to Cytoscape elements
  const elements = useMemo(() => {
    if (!data?.graph) return [];

    const nodes = data.graph.nodes.map((n: any) => ({
      data: { 
        id: n.id, 
        label: n.label,
        symbol: data.symbols?.[n.id] 
      }
    }));

    const edges = data.graph.edges.map((e: any, i: number) => ({
      data: { 
        id: `e${i}`,
        source: e.source, 
        target: e.target,
        type: e.type 
      }
    }));

    return [...nodes, ...edges];
  }, [data]);

  const handleNodeClick = async (event: any) => {
    const nodeData = event.target.data();
    if (nodeData.symbol?.file_path) {
      console.log(`Opening file: ${nodeData.symbol.file_path} at line ${nodeData.symbol.line_start}`);
      try {
        await revealItemInDir(nodeData.symbol.file_path);
      } catch (err) {
        console.error("Failed to open file:", err);
      }
    }
  };

  const resetLayout = () => {
    if (cyRef.current) {
      cyRef.current.layout({ name: 'cose', animate: true }).run();
      cyRef.current.fit();
    }
  };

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
            <span className="value">{((data?.resolution_rate || 0) * 100).toFixed(1)}%</span>
          </div>
        </div>
        <div className="metric-card neon-border-green">
          <CheckCircle2 size={24} className="icon-green" />
          <div className="metric-info">
            <span className="label">Coverage</span>
            <span className="value">{((data?.analysis_coverage || 0) * 100).toFixed(1)}%</span>
          </div>
        </div>
      </div>

      {/* Main row: Graph and Mermaid */}
      <div className="viz-row">
        <div className="viz-card graph-container">
          <div className="viz-header">
            <h3><Activity size={18} /> Interactive Call Graph</h3>
            <div className="viz-actions">
              <button title="Reset Layout" onClick={resetLayout}><RefreshCcw size={16} /></button>
              <button title="Fullscreen"><Maximize2 size={16} /></button>
            </div>
          </div>
          <CytoscapeComponent 
            elements={elements} 
            style={{ width: '100%', height: '500px', background: 'transparent' }}
            layout={{ name: 'cose', padding: 30 }}
            cy={(cy: any) => {
                cyRef.current = cy;
                cy.off('tap', 'node'); // Remove old listeners
                cy.on('tap', 'node', handleNodeClick);

                // Change cursor on hover
                cy.on('mouseover', 'node', () => {
                  cy.container().style.cursor = 'pointer';
                });
                cy.on('mouseout', 'node', () => {
                  cy.container().style.cursor = 'default';
                });
                
                cy.style([
                    {
                        selector: 'node',
                        style: {
                            'background-color': '#1e293b',
                            'label': 'data(label)',
                            'color': '#00f2ff',
                            'font-size': '10px',
                            'text-valign': 'center',
                            'text-halign': 'center',
                            'width': '50px',
                            'height': '50px',
                            'border-width': '2px',
                            'border-color': '#3b82f6',
                            'text-outline-color': '#1e293b',
                            'text-outline-width': '1px'
                        }
                    },
                    {
                        selector: 'node:selected',
                        style: {
                            'border-color': '#ff00ff',
                            'border-width': '4px'
                        }
                    },
                    {
                        selector: 'edge',
                        style: {
                            'width': 1.5,
                            'line-color': '#475569',
                            'target-arrow-color': '#475569',
                            'target-arrow-shape': 'triangle',
                            'curve-style': 'bezier',
                            'opacity': 0.6,
                            'label': 'data(type)',
                            'font-size': '8px',
                            'color': '#94a3b8',
                            'text-rotation': 'autorotate'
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
                <td className="symbol-cell">
                  <div className="symbol-link" onClick={() => revealItemInDir(f.file_path)}>
                    {f.symbol_name} <ExternalLink size={12} />
                  </div>
                </td>
                <td>{f.message}</td>
                <td>
                  <button className="fix-btn" onClick={() => onFix(f.file_path)}>Fix</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
