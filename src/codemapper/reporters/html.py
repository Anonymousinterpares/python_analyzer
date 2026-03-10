import json
from pathlib import Path

from codemapper.core.models import AnalysisReport, Severity
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.reporters.html")

def generate_html_report(report: AnalysisReport, output_dir: Path) -> Path:
    """
    Generates an interactive HTML dashboard using Cytoscape.js for graph visualization.
    Includes a detailed sidebar, filtering, and call-graph exploration features.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    index_path = output_dir / "index.html"
    data_path = output_dir / "codemapper_data.json"
    
    # 1. Convert models to Cytoscape format elements
    elements = []
    
    # Mapping severity to colors
    SEVERITY_COLORS = {
        Severity.CRITICAL.value: "#c0392b", # Dark red
        Severity.HIGH.value: "#e74c3c",     # Red
        Severity.MEDIUM.value: "#f39c12",   # Orange
        Severity.LOW.value: "#f1c40f",      # Yellow
        Severity.INFO.value: "#3498db",     # Blue
    }
    
    # Nodes (Symbols)
    for qname, symbol in report.symbols.items():
        findings = [f for f in report.findings if f.symbol_name == qname]
        
        # Determine node color based on highest severity finding
        highest_severity = "none"
        node_color = "#95a5a6" # Default gray (no findings)
        
        severity_order = [s.value for s in Severity] # info, low, medium, high, critical
        # Reverse to check highest first
        for sev in reversed(severity_order):
            if any(f.severity.value == sev for f in findings):
                highest_severity = sev
                node_color = SEVERITY_COLORS.get(sev, "#3498db")
                break
            
        elements.append({
            "group": "nodes",
            "data": {
                "id": qname,
                "label": symbol.name,
                "type": symbol.symbol_type.value,
                "color": node_color,
                "severity": highest_severity,
                "findingsCount": len(findings),
                "filePath": str(symbol.file_path),
                "lineStart": symbol.line_start,
                "lineEnd": symbol.line_end,
                "docstring": symbol.docstring or "",
                "returnType": symbol.return_type or "None",
                "complexity": symbol.complexity,
                "parameters": [
                    {
                        "name": p.name,
                        "type_hint": p.type_hint or "Any",
                        "has_default": p.has_default
                    } for p in symbol.parameters
                ],
                "findings": [
                    {
                        "rule_id": f.rule_id,
                        "category": f.category,
                        "severity": f.severity.value,
                        "message": f.message,
                        "suggestion": f.suggestion or "",
                        "line": f.line
                    } for f in findings
                ]
            }
        })
        
    # Edges
    if report.graph:
        for src, dst, etype in report.graph.get_all_edges():
            elements.append({
                "group": "edges",
                "data": {
                    "id": f"e_{src}_{dst}_{etype.value}",
                    "source": src,
                    "target": dst,
                    "label": etype.value,
                    "type": etype.value
                }
            })
    
    # 2. Write data manifest
    with open(data_path, "w") as f:
        json.dump(elements, f, indent=2)

    # 3. Write HTML wrapper
    # Using simple replace to avoid f-string brace issues
    template = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>CodeMapper Analysis Dashboard</title>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/cytoscape/3.26.0/cytoscape.min.js"></script>
        <style>
            :root {
                --sidebar-width: 400px;
                --header-height: 60px;
                --bg-color: #f8f9fa;
                --primary-color: #2c3e50;
                --border-color: #dee2e6;
            }
            
            body { 
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
                margin: 0; 
                padding: 0; 
                display: flex;
                flex-direction: column;
                height: 100vh;
                overflow: hidden;
            }
            
            #header { 
                height: var(--header-height);
                padding: 0 20px; 
                background: var(--primary-color); 
                color: white; 
                display: flex; 
                align-items: center;
                justify-content: space-between; 
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                z-index: 100;
            }
            
            #main-container {
                display: flex;
                flex: 1;
                overflow: hidden;
            }
            
            #controls-sidebar {
                width: 250px;
                background: white;
                border-right: 1px solid var(--border-color);
                padding: 15px;
                overflow-y: auto;
            }
            
            #cy-container {
                flex: 1;
                position: relative;
                background: var(--bg-color);
            }
            
            #cy { 
                width: 100%; 
                height: 100%; 
                display: block; 
            }
            
            #info-sidebar {
                width: var(--sidebar-width);
                background: white;
                border-left: 1px solid var(--border-color);
                padding: 0;
                overflow-y: auto;
                display: none;
                flex-direction: column;
            }
            
            .sidebar-header {
                padding: 15px;
                background: #e9ecef;
                border-bottom: 1px solid var(--border-color);
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            
            .sidebar-content {
                padding: 15px;
            }
            
            .finding-card {
                border-radius: 4px;
                padding: 10px;
                margin-bottom: 10px;
                border-left: 5px solid #ccc;
                background: #fff;
                box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            }
            
            .severity-critical { border-left-color: __CRITICAL_COLOR__; }
            .severity-high { border-left-color: __HIGH_COLOR__; }
            .severity-medium { border-left-color: __MEDIUM_COLOR__; }
            .severity-low { border-left-color: __LOW_COLOR__; }
            .severity-info { border-left-color: __INFO_COLOR__; }
            
            .control-group { margin-bottom: 20px; }
            .control-group h3 { margin-top: 0; font-size: 14px; color: #6c757d; text-transform: uppercase; }
            
            .btn {
                padding: 5px 10px;
                cursor: pointer;
                background: #fff;
                border: 1px solid var(--border-color);
                border-radius: 4px;
            }
            
            .btn:hover { background: #f8f9fa; }
            
            .badge {
                display: inline-block;
                padding: 2px 6px;
                border-radius: 10px;
                font-size: 11px;
                font-weight: bold;
                text-transform: uppercase;
                color: white;
            }
            
            #search-box {
                width: 100%;
                padding: 8px;
                box-sizing: border-box;
                border: 1px solid var(--border-color);
                border-radius: 4px;
                margin-bottom: 10px;
            }
            
            .filter-list { list-style: none; padding: 0; margin: 0; }
            .filter-item { margin-bottom: 5px; font-size: 14px; }
            
            pre {
                background: #f1f3f5;
                padding: 10px;
                border-radius: 4px;
                font-size: 12px;
                overflow-x: auto;
            }
        </style>
    </head>
    <body>
        <div id="header">
            <h2 style="margin:0">CodeMapper Dashboard</h2>
            <div>
                <span class="badge" style="background: #27ae60">Coverage: __COVERAGE__</span>
                <span class="badge" style="background: #e74c3c">Resolution: __RESOLUTION__</span>
            </div>
        </div>
        
        <div id="main-container">
            <div id="controls-sidebar">
                <div class="control-group">
                    <h3>Search</h3>
                    <input type="text" id="search-box" placeholder="Filter symbols...">
                </div>
                
                <div class="control-group">
                    <h3>Node Types</h3>
                    <div class="filter-list" id="type-filters">
                        <!-- Populated by JS -->
                    </div>
                </div>
                
                <div class="control-group">
                    <h3>Severity</h3>
                    <div class="filter-list" id="severity-filters">
                        <div class="filter-item"><label><input type="checkbox" value="critical" checked> Critical</label></div>
                        <div class="filter-item"><label><input type="checkbox" value="high" checked> High</label></div>
                        <div class="filter-item"><label><input type="checkbox" value="medium" checked> Medium</label></div>
                        <div class="filter-item"><label><input type="checkbox" value="low" checked> Low</label></div>
                        <div class="filter-item"><label><input type="checkbox" value="info" checked> Info</label></div>
                        <div class="filter-item"><label><input type="checkbox" value="none" checked> No Findings</label></div>
                    </div>
                </div>

                <div class="control-group">
                    <button class="btn" onclick="resetView()">Reset View</button>
                    <button class="btn" onclick="runLayout()">Re-run Layout</button>
                </div>
            </div>
            
            <div id="cy-container">
                <div id="cy"></div>
            </div>
            
            <div id="info-sidebar">
                <div class="sidebar-header">
                    <h3 id="sidebar-title" style="margin:0">Details</h3>
                    <button class="btn" onclick="closeSidebar()">×</button>
                </div>
                <div class="sidebar-content" id="sidebar-content">
                    <p>Select a node to see details.</p>
                </div>
            </div>
        </div>

        <script>
            let cy;
            const SEVERITY_COLORS = __SEVERITY_COLORS_JSON__;
            
            fetch('codemapper_data.json')
                .then(res => res.json())
                .then(elements => {
                    initCytoscape(elements);
                    initFilters(elements);
                });
                
            function initCytoscape(elements) {
                cy = cytoscape({
                    container: document.getElementById('cy'),
                    elements: elements,
                    style: [
                        {
                            selector: 'node',
                            style: {
                                'background-color': 'data(color)',
                                'label': 'data(label)',
                                'color': '#333',
                                'font-size': '12px',
                                'text-valign': 'center',
                                'text-halign': 'right',
                                'text-margin-x': 5,
                                'width': 30,
                                'height': 30,
                                'border-width': 2,
                                'border-color': '#fff'
                            }
                        },
                        {
                            selector: 'edge',
                            style: {
                                'width': 1.5,
                                'line-color': '#adb5bd',
                                'target-arrow-color': '#adb5bd',
                                'target-arrow-shape': 'triangle',
                                'curve-style': 'bezier',
                                'label': 'data(label)',
                                'font-size': '8px',
                                'opacity': 0.6
                            }
                        },
                        {
                            selector: 'node:selected',
                            style: {
                                'border-width': 4,
                                'border-color': '#333'
                            }
                        },
                        {
                            selector: '.highlighted',
                            style: {
                                'background-color': '#2ecc71',
                                'line-color': '#2ecc71',
                                'target-arrow-color': '#2ecc71',
                                'transition-property': 'background-color, line-color, target-arrow-color',
                                'transition-duration': '0.5s',
                                'opacity': 1,
                                'width': 3
                            }
                        },
                        {
                            selector: '.faded',
                            style: {
                                'opacity': 0.1
                            }
                        }
                    ],
                    layout: {
                        name: 'cose',
                        animate: false,
                        nodeOverlap: 20,
                        refresh: 20,
                        componentSpacing: 100,
                        nodeRepulsion: 400000,
                        edgeElasticity: 100,
                        nestingFactor: 5,
                        gravity: 80,
                        numIter: 1000,
                        initialTemp: 200,
                        coolingFactor: 0.95,
                        minTemp: 1.0
                    }
                });
                
                cy.on('tap', 'node', function(evt){
                    const node = evt.target;
                    showNodeDetails(node.data());
                    highlightConnections(node);
                });
                
                cy.on('tap', function(evt){
                    if(evt.target === cy){
                        resetHighlight();
                        closeSidebar();
                    }
                });
            }
            
            function initFilters(elements) {
                const types = [...new Set(elements.filter(e => e.group === 'nodes').map(e => e.data.type))];
                const container = document.getElementById('type-filters');
                types.forEach(type => {
                    const div = document.createElement('div');
                    div.className = 'filter-item';
                    div.innerHTML = `<label><input type="checkbox" value="${type}" checked> ${type}</label>`;
                    container.appendChild(div);
                });
                
                document.querySelectorAll('.filter-item input').forEach(input => {
                    input.addEventListener('change', applyFilters);
                });
                
                document.getElementById('search-box').addEventListener('input', applyFilters);
            }
            
            function applyFilters() {
                const searchTerm = document.getElementById('search-box').value.toLowerCase();
                const activeTypes = Array.from(document.querySelectorAll('#type-filters input:checked')).map(i => i.value);
                const activeSeverities = Array.from(document.querySelectorAll('#severity-filters input:checked')).map(i => i.value);
                
                cy.nodes().forEach(node => {
                    const data = node.data();
                    const matchesSearch = data.label.toLowerCase().includes(searchTerm) || data.id.toLowerCase().includes(searchTerm);
                    const matchesType = activeTypes.includes(data.type);
                    const matchesSeverity = activeSeverities.includes(data.severity);
                    
                    if (matchesSearch && matchesType && matchesSeverity) {
                        node.show();
                    } else {
                        node.hide();
                    }
                });
            }
            
            function showNodeDetails(data) {
                document.getElementById('sidebar-title').innerText = data.label;
                let html = `
                    <div style="margin-bottom: 20px;">
                        <strong>Full Path:</strong> <code style="font-size:12px; word-break: break-all;">${data.id}</code><br>
                        <strong>Type:</strong> ${data.type}<br>
                        <strong>File:</strong> ${data.filePath} (Line ${data.lineStart} - ${data.lineEnd})<br>
                        <strong>Complexity:</strong> ${data.complexity}
                    </div>
                `;

                if (data.type === 'function' || data.type === 'method') {
                    html += `
                        <div style="margin-bottom: 20px;">
                            <h3>Signature</h3>
                            <div><strong>Returns:</strong> ${data.returnType}</div>
                            <div><strong>Parameters:</strong></div>
                            <ul>
                                ${data.parameters.length > 0 ? 
                                    data.parameters.map(p => `<li>${p.name}: ${p.type_hint}${p.has_default ? ' (default)' : ''}</li>`).join('') : 
                                    '<li>None</li>'}
                            </ul>
                        </div>
                    `;
                }
                
                if (data.docstring) {
                    html += `
                        <div style="margin-bottom: 20px;">
                            <h3>Docstring</h3>
                            <div style="font-style: italic; background: #f8f9fa; padding: 10px; border-left: 3px solid #ccc;">
                                ${data.docstring.replace(/\\n/g, '<br>')}
                            </div>
                        </div>
                    `;
                }
                
                html += `<h3>Findings (${data.findings.length})</h3>`;
                if (data.findings.length === 0) {
                    html += '<p>No findings for this symbol.</p>';
                } else {
                    data.findings.forEach(f => {
                        html += `
                            <div class="finding-card severity-${f.severity}">
                                <div style="display: flex; justify-content: space-between;">
                                    <strong>${f.rule_id}</strong>
                                    <span class="badge" style="background: ${SEVERITY_COLORS[f.severity]}">${f.severity}</span>
                                </div>
                                <div style="margin-top: 5px; font-weight: bold;">${f.category}</div>
                                <div style="margin-top: 5px;">${f.message}</div>
                                ${f.suggestion ? `<div style="margin-top: 10px; font-size: 13px; color: #555;"><strong>Suggestion:</strong> ${f.suggestion}</div>` : ''}
                                <div style="margin-top: 5px; font-size: 11px; color: #888;">Line: ${f.line}</div>
                            </div>
                        `;
                    });
                }
                
                document.getElementById('sidebar-content').innerHTML = html;
                document.getElementById('info-sidebar').style.display = 'flex';
            }
            
            function highlightConnections(node) {
                resetHighlight();
                const neighborhood = node.neighborhood().add(node);
                cy.elements().addClass('faded');
                neighborhood.removeClass('faded').addClass('highlighted');
            }
            
            function resetHighlight() {
                cy.elements().removeClass('faded highlighted');
            }
            
            function resetView() {
                cy.fit();
                resetHighlight();
                closeSidebar();
            }
            
            function runLayout() {
                cy.layout({ name: 'cose', animate: true }).run();
            }
            
            function closeSidebar() {
                document.getElementById('info-sidebar').style.display = 'none';
            }
        </script>
    </body>
    """

    html_content = template.replace("__COVERAGE__", f"{report.analysis_coverage:.1%}")
    html_content = html_content.replace("__RESOLUTION__", f"{report.resolution_rate:.1%}")
    html_content = html_content.replace("__SEVERITY_COLORS_JSON__", json.dumps(SEVERITY_COLORS))
    html_content = html_content.replace("__CRITICAL_COLOR__", SEVERITY_COLORS[Severity.CRITICAL.value])
    html_content = html_content.replace("__HIGH_COLOR__", SEVERITY_COLORS[Severity.HIGH.value])
    html_content = html_content.replace("__MEDIUM_COLOR__", SEVERITY_COLORS[Severity.MEDIUM.value])
    html_content = html_content.replace("__LOW_COLOR__", SEVERITY_COLORS[Severity.LOW.value])
    html_content = html_content.replace("__INFO_COLOR__", SEVERITY_COLORS[Severity.INFO.value])
    
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(html_content)
        
    logger.info("Generated HTML Report", path=str(index_path))
    return index_path
