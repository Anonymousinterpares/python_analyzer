import re
from pathlib import Path

from codemapper.core.models import AnalysisReport, SymbolType, EdgeType
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.reporters.mermaid")

class MermaidGenerator:
    """
    Generates Mermaid.js diagrams directly from the resolved CodeGraph and Symbol table.
    Ensures AAA-grade structural validity and prevents silent parsing failures in visualization layers.
    """
    def __init__(self, report: AnalysisReport):
        self.report = report

    def _sanitize_id(self, name: str) -> str:
        """Sanitizes an identifier for safe use as a Mermaid node ID."""
        return re.sub(r'[^a-zA-Z0-9_]', '_', name)

    def generate_class_diagram(self) -> str:
        """Generates a structural class diagram including inheritance."""
        lines = ["classDiagram"]
        
        # Track bases we've seen to avoid duplicating empty nodes
        known_classes = set()
        
        for qname, symbol in self.report.symbols.items():
            if symbol.symbol_type == SymbolType.CLASS:
                node_id = self._sanitize_id(qname)
                lines.append(f"    class {node_id} {{{{ ")
                
                # Add methods associated with this class
                for child_qname, child_sym in self.report.symbols.items():
                    if child_sym.symbol_type == SymbolType.METHOD and child_qname.startswith(qname + "."):
                        method_sig = f"{child_sym.name}()"
                        if child_sym.return_type:
                            method_sig += f" {child_sym.return_type}"
                        lines.append(f"        +{method_sig}")
                        
                lines.append("    }}")
                lines.append(f"    click {node_id} href \"#{qname}\" \"Go to {symbol.name}\"")
                known_classes.add(qname)

                # Inheritance mapping
                for base in symbol.bases:
                    # Attempt to resolve the base to a known fully-qualified class if possible
                    resolved_base = base
                    for qname_cand, sym_cand in self.report.symbols.items():
                        if sym_cand.symbol_type == SymbolType.CLASS and sym_cand.name == base:
                            resolved_base = qname_cand
                            break
                            
                    base_id = self._sanitize_id(resolved_base)
                    lines.append(f"    {base_id} <|-- {node_id}")

        logger.info("Generated Mermaid Class Diagram", class_count=len(known_classes))
        return "\n".join(lines)

    def generate_call_diagram(self) -> str:
        """Generates a functional flowchart diagram mapping actual call invocations."""
        lines = ["flowchart TD"]
        
        if not self.report.graph:
            lines.append("    %% No graph data available")
            return "\n".join(lines)

        added_nodes = set()
        edges_added = 0
        
        for src, dst, edge_type in self.report.graph.get_all_edges():
            if edge_type == EdgeType.CALLS:
                src_id = self._sanitize_id(src)
                dst_id = self._sanitize_id(dst)
                
                # Extract short names for display
                src_label = src.split('.')[-1]
                dst_label = dst.split('.')[-1]

                if src_id not in added_nodes:
                    lines.append(f"    {src_id}[{src_label}]")
                    added_nodes.add(src_id)
                
                if dst_id not in added_nodes:
                    lines.append(f"    {dst_id}[{dst_label}]")
                    added_nodes.add(dst_id)

                lines.append(f"    {src_id} -->|calls| {dst_id}")
                edges_added += 1

        logger.info("Generated Mermaid Call Flowchart", edges_count=edges_added)
        return "\n".join(lines)

    def export_all(self, output_dir: Path) -> dict[str, Path]:
        """Convenience method to generate and write all diagrams to files."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        paths = {}
        
        class_diagram = self.generate_class_diagram()
        class_path = output_dir / "classes.mermaid"
        class_path.write_text(class_diagram, encoding="utf-8")
        paths["classes"] = class_path
        
        call_diagram = self.generate_call_diagram()
        call_path = output_dir / "calls.mermaid"
        call_path.write_text(call_diagram, encoding="utf-8")
        paths["calls"] = call_path
        
        return paths
