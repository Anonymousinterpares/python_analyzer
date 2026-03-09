from pathlib import Path
from codemapper.parser.adapter import PythonASTParser
from codemapper.core.graph import GraphBuilder
from codemapper.llm.agent import LogicChainExtractor, ContextBundleGenerator, LogicChain
from codemapper.core.models import Finding, Severity

def test_logic_chain_extraction(tmp_path: Path):
    """Verifies that LogicChainExtractor identifies high-risk paths from a real graph."""
    source = """
def internal_helper(x):
    return x + 1

def core_logic(a):
    return internal_helper(a) * 2

def entry_point():
    for i in range(10):
        core_logic(i)

def another_entry():
    core_logic(5)
    """
    file_path = tmp_path / "app.py"
    file_path.write_text(source)
    
    parser = PythonASTParser()
    result = parser.parse_file(file_path)
    
    builder = GraphBuilder()
    for edge in result.raw_edges:
        # Simplified: Use raw target which might not be fully qualified 
        # but in this flat file it matches our symbols
        builder.add_edge(edge.source, f"app.{edge.target}", edge.edge_type)
        
    graph = builder.finalize()
    symbols = {s.qualified_name: s for s in result.symbols}
    
    extractor = LogicChainExtractor(graph, symbols)
    chains = extractor.extract_chains()
    
    # app.core_logic has 2 callers in our builder (app.entry_point, app.another_entry)
    # Risk score = 2.0. Threshold is 1.5.
    assert len(chains) >= 1
    assert any(c.target_node == "app.core_logic" for c in chains)

def test_context_bundle_generator(tmp_path: Path):
    """Verifies that ContextBundleGenerator reads actual source for nodes in a chain."""
    source = "def target_func():\n    return 42\n\ndef caller():\n    return target_func()"
    file_path = tmp_path / "lib.py"
    file_path.write_text(source)
    
    parser = PythonASTParser()
    result = parser.parse_file(file_path)
    symbols = {s.qualified_name: s for s in result.symbols}
    
    # The qualified names will be lib.target_func and lib.caller
    target_qname = "lib.target_func"
    caller_qname = "lib.caller"
    
    findings = [
        Finding(
            rule_id="CM001",
            category="logic",
            severity=Severity.HIGH,
            symbol_name=target_qname,
            file_path=file_path,
            line=1,
            message="Missing else",
            suggestion="Add else"
        )
    ]
    
    generator = ContextBundleGenerator(symbols, findings)
    chain = LogicChain(
        name="test_chain",
        type="critical_path",
        nodes=[target_qname, caller_qname],
        target_node=target_qname
    )
    
    bundle = generator.generate(chain)
    
    assert target_qname in bundle["source_code"]
    assert caller_qname in bundle["source_code"]
    assert "def target_func():" in bundle["source_code"][target_qname]
    assert "def caller():" in bundle["source_code"][caller_qname]
    assert len(bundle["known_issues"]) == 1
    assert bundle["known_issues"][0]["rule"] == "CM001"

