import ast
from pathlib import Path
from codemapper.core.models import Symbol, SymbolType, Severity, EdgeType
from codemapper.rules.engine import RuleContext, RuleConfig
from codemapper.rules.builtin.cm003_unguarded_none import CM003UnguardedNoneRule
from codemapper.core.graph import GraphBuilder

def test_cm003_crossfile_caller():
    rule = CM003UnguardedNoneRule()
    
    # Module A: Define function that returns None
    code_a = "def get_data():\n    return None"
    tree_a = ast.parse(code_a)
    func_node = tree_a.body[0]
    sym_a = Symbol("get_data", "mod_a.get_data", SymbolType.FUNCTION, Path("mod_a.py"), 1, 2, ast_node=func_node)
    
    # Module B: Call function from Module A without guard
    code_b = "import mod_a\ndef process():\n    data = mod_a.get_data()\n    return data.value"
    tree_b = ast.parse(code_b)
    caller_node = tree_b.body[1]
    # Find the Call node in tree_b
    _ = next(n for n in ast.walk(tree_b) if isinstance(n, ast.Call))
    sym_b = Symbol("process", "mod_b.process", SymbolType.FUNCTION, Path("mod_b.py"), 2, 4, ast_node=caller_node)
    
    # Setup graph: mod_b.process -> mod_a.get_data
    builder = GraphBuilder()
    builder.add_edge("mod_b.process", "mod_a.get_data", EdgeType.CALLS)
    graph = builder.finalize()
    
    # RuleContext for mod_a.get_data
    # The rule is checked for EACH symbol.
    # When checked for mod_a.get_data, it should find the caller mod_b.process.
    context = RuleContext(
        symbol=sym_a,
        ast_node=func_node,
        source_code=code_a,
        graph=graph,
        symbol_table={
            "mod_a.get_data": sym_a,
            "mod_b.process": sym_b
        },
        sources={
            "mod_a.py": code_a,
            "mod_b.py": code_b
        },
        config=RuleConfig()
    )
    
    findings = rule.check(context)
    
    # Should find 2 findings:
    # 1. mod_a.get_data: Missing return hint (LOW)
    # 2. mod_b.process: Unguarded call (HIGH)
    
    assert len(findings) >= 1
    # Check for the high severity finding in mod_b.process
    high_findings = [f for f in findings if f.severity == Severity.HIGH]
    assert len(high_findings) == 1
    assert high_findings[0].symbol_name == "mod_b.process"
    assert "None-guard" in high_findings[0].message or "not guarded" in high_findings[0].message
