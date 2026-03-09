import ast
import json
from pathlib import Path
from codemapper.core.models import Symbol, SymbolType
from codemapper.rules.engine import RuleContext
from codemapper.rules.builtin.cm001_missing_else import CM001MissingElseRule
from codemapper.core.graph import CodeGraph

def test_cm001_golden_file():
    fixture_dir = Path("tests/fixtures/rules/CM001_missing_else")
    input_code = (fixture_dir / "input.py").read_text()
    expected = json.loads((fixture_dir / "expected_findings.json").read_text())
    
    # Parse the input code
    tree = ast.parse(input_code)
    
    # Mocking a rule context for the example function
    symbol = Symbol(
        name="example",
        qualified_name="input.example",
        symbol_type=SymbolType.FUNCTION,
        file_path=fixture_dir / "input.py",
        line_start=1,
        line_end=5
    )
    
    # Empty mock graph since this rule doesn't need it
    import rustworkx as rx
    graph = CodeGraph(rx.PyDiGraph(), {})
    
    context = RuleContext(
        symbol=symbol,
        ast_node=tree,
        source_code=input_code,
        graph=graph,
        symbol_table={"input.example": symbol}
    )
    
    rule = CM001MissingElseRule()
    findings = rule.check(context)
    
    assert len(findings) == len(expected), f"Expected {len(expected)} findings, got {len(findings)}"
    
    for finding, exp in zip(findings, expected):
        assert finding.rule_id == exp["rule_id"]
        assert finding.line == exp["line"]
        assert exp["message_contains"] in finding.message
