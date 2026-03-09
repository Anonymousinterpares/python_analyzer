from codemapper.parser.adapter import PythonASTParser
from codemapper.core.graph import GraphBuilder
from codemapper.rules.engine import RuleEngine
from codemapper.rules.builtin.cm001_missing_else import CM001MissingElseRule

def test_integration_pipeline_failure(tmp_path):
    # Setup: a real file that should trigger CM001
    test_file = tmp_path / "app.py"
    test_file.write_text("""
def process(x):
    if x == "a":
        return 1
    elif x == "b":
        return 2
    # Missing else
""", encoding="utf-8")

    # Phase 1: Parse
    parser = PythonASTParser()
    result = parser.parse_file(test_file)
    
    # ASSERTION 1: Should have symbols (module + function)
    assert len(result.symbols) == 2
    symbol = result.symbols[1] # The function
    
    # Phase 1.5: Graph
    builder = GraphBuilder()
    graph = builder.finalize()
    
    # Phase 2: Rules
    engine = RuleEngine()
    engine.load_rule(CM001MissingElseRule())
    
    # The actual engine execution
    findings = engine.execute(
        {symbol.qualified_name: symbol},
        graph,
        {"analysis": {"enabled_rules": ["*"]}}
    )
    
    # Verify findings are detected
    assert len(findings) > 0

def test_call_extraction(tmp_path):
    test_file = tmp_path / "caller.py"
    test_file.write_text("""
def main():
    other_func()
""", encoding="utf-8")

    parser = PythonASTParser()
    result = parser.parse_file(test_file)
    
    # Verify call edges are extracted
    assert len(result.raw_edges) > 0

