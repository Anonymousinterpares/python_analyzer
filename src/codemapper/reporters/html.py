import json
from pathlib import Path

from codemapper.core.models import AnalysisReport
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.reporters.html")

def generate_html_report(report: AnalysisReport, output_dir: Path) -> Path:
    """
    Generates an interactive HTML dashboard using Cytoscape.js for graph visualization.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    index_path = output_dir / "index.html"
    data_path = output_dir / "codemapper_data.json"
    
    # 1. Convert models to Cytoscape format elements
    elements = []
    
    # Nodes (Symbols)
    for qname, symbol in report.symbols.items():
        node_color = "#3498db" # Default blue
        # High risk components red
        findings = [f for f in report.findings if f.symbol_name == qname]
        if any(f.severity.value == "high" for f in findings):
            node_color = "#e74c3c"
            
        elements.append({
            "data": {
                "id": qname,
                "label": symbol.name,
                "type": symbol.symbol_type.value,
                "color": node_color,
                "findingsCount": len(findings)
            }
        })
        
    # Edges (Raw extracted edges would be placed here, using graph facade for querying logic)
    # elements.append({"data": {"id": "e1", "source": "A", "target": "B", "label": "Calls"}})
    
    # 2. Write data manifest
    with open(data_path, "w") as f:
        json.dump(elements, f, indent=2)

    # 3. Write HTML wrapper
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>CodeMapper Analysis Dashboard</title>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/cytoscape/3.26.0/cytoscape.min.js"></script>
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; padding: 0; }}
            #header {{ padding: 20px; background: #2c3e50; color: white; display: flex; justify-content: space-between; }}
            #cy {{ width: 100vw; height: calc(100vh - 80px); display: block; }}
            .warning {{ background: #f39c12; padding: 10px; margin-bottom: 0px; color: white; }}
        </style>
    </head>
    <body>
        <div id="header">
            <h2>CodeMapper Report</h2>
            <div>
                Coverage: {report.analysis_coverage:.1%} | 
                Parse Failures: {len(report.parse_failures)}
            </div>
        </div>
        
        {"<div class='warning'>" + report.summary_warning() + "</div>" if report.summary_warning() else ""}

        <div id="cy"></div>
        <script>
            fetch('codemapper_data.json')
                .then(res => res.json())
                .then(elements => {{
                    var cy = cytoscape({{
                        container: document.getElementById('cy'),
                        elements: elements,
                        style: [
                            {{
                                selector: 'node',
                                style: {{
                                    'background-color': 'data(color)',
                                    'label': 'data(label)',
                                    'color': '#fff',
                                    'text-outline-width': 2,
                                    'text-outline-color': '#888'
                                }}
                            }},
                            {{
                                selector: 'edge',
                                style: {{
                                    'width': 2,
                                    'line-color': '#ccc',
                                    'target-arrow-color': '#ccc',
                                    'target-arrow-shape': 'triangle',
                                    'curve-style': 'bezier',
                                    'label': 'data(label)',
                                    'font-size': '10px'
                                }}
                            }}
                        ],
                        layout: {{
                            name: 'cose',
                            animate: false
                        }}
                    }});
                }});
        </script>
    </body>
    </html>
    """
    
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(html_content)
        
    logger.info("Generated HTML Report", path=str(index_path))
    return index_path
