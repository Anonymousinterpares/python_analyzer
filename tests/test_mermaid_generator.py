from pathlib import Path

from codemapper.core.engine import CodeMapperEngine
from codemapper.reporters.mermaid import MermaidGenerator

def test_mermaid_generator_integration(tmp_path: Path):
    """
    Integration test for MermaidGenerator. 
    Constructs a real multi-file system, analyzes it, and asserts Mermaid diagram structural correctness.
    """
    # 1. Setup mini project
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    
    (pkg / "core.py").write_text("""
class BaseSystem:
    def boot(self):
        pass
""", encoding="utf-8")

    (pkg / "api.py").write_text("""
from .core import BaseSystem

class APIServer(BaseSystem):
    def handle_request(self):
        self.boot()
""", encoding="utf-8")

    (pkg / "main.py").write_text("""
from .api import APIServer

def main():
    server = APIServer()
    server.handle_request()
""", encoding="utf-8")

    # 2. Run Analysis
    engine = CodeMapperEngine(tmp_path, cache_dir=tmp_path / ".cache")
    report = engine.run()
    
    assert report.is_complete
    assert report.graph is not None

    # 3. Generate Diagrams
    generator = MermaidGenerator(report)
    
    class_diagram = generator.generate_class_diagram()
    call_diagram = generator.generate_call_diagram()

    # 4. Assert Class Diagram Integrity
    assert "classDiagram" in class_diagram
    assert "class pkg_core_BaseSystem {" in class_diagram
    assert "class pkg_api_APIServer {" in class_diagram
    assert "pkg_core_BaseSystem <|-- pkg_api_APIServer" in class_diagram
    assert "+boot()" in class_diagram
    assert "+handle_request()" in class_diagram

    # 5. Assert Call Flowchart Integrity
    assert "flowchart TD" in call_diagram
    # main calls APIServer (init)
    assert "pkg_main_main" in call_diagram
    assert "pkg_api_APIServer" in call_diagram
    # server.handle_request() calls
    assert "pkg_api_APIServer_handle_request" in call_diagram
    # self.boot() inside handle_request
    assert "pkg_core_BaseSystem_boot" in call_diagram
    
    # We should see direct edge mapping in the text
    assert "-->|calls|" in call_diagram

    # 6. Test File Export
    export_dir = tmp_path / "out"
    paths = generator.export_all(export_dir)
    assert "classes" in paths
    assert "calls" in paths
    assert paths["classes"].exists()
    assert paths["calls"].exists()
