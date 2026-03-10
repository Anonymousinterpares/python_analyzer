import ast
from pathlib import Path
from codemapper.core.models import Symbol, SymbolType, Severity, EdgeType
from codemapper.rules.engine import RuleContext, RuleConfig
from codemapper.rules.builtin.cm003_unguarded_none import CM003UnguardedNoneRule
from codemapper.core.graph import GraphBuilder

def test_cm003_dfa_aliasing():
    rule = CM003UnguardedNoneRule()
    
    code_a = "def get_none():\n    return None"
    tree_a = ast.parse(code_a)
    sym_a = Symbol("get_none", "mod.get_none", SymbolType.FUNCTION, Path("mod.py"), 1, 2, ast_node=tree_a.body[0])
    
    code_b = "def caller():\n    x = get_none()\n    y = x\n    return y.attr"
    tree_b = ast.parse(code_b)
    sym_b = Symbol("caller", "mod.caller", SymbolType.FUNCTION, Path("mod.py"), 4, 7, ast_node=tree_b.body[0])
    
    builder = GraphBuilder()
    builder.add_edge("mod.caller", "mod.get_none", EdgeType.CALLS)
    graph = builder.finalize()
    
    context = RuleContext(
        symbol=sym_a,
        ast_node=tree_a.body[0],
        source_code=code_a,
        graph=graph,
        symbol_table={"mod.get_none": sym_a, "mod.caller": sym_b},
        sources={"mod.py": code_a + "\n" + code_b}
    )
    
    findings = rule.check(context)
    high_findings = [f for f in findings if f.severity == Severity.HIGH]
    assert len(high_findings) == 1
    assert "Variable 'y' (from 'get_none') is used without None-guard." in high_findings[0].message

def test_cm003_dfa_branching_safe():
    rule = CM003UnguardedNoneRule()
    
    code_a = "def get_none():\n    return None"
    tree_a = ast.parse(code_a)
    sym_a = Symbol("get_none", "mod.get_none", SymbolType.FUNCTION, Path("mod.py"), 1, 2, ast_node=tree_a.body[0])
    
    code_b = "def caller():\n    x = get_none()\n    if x is not None:\n        return x.attr\n    return None"
    tree_b = ast.parse(code_b)
    sym_b = Symbol("caller", "mod.caller", SymbolType.FUNCTION, Path("mod.py"), 4, 8, ast_node=tree_b.body[0])
    
    builder = GraphBuilder()
    builder.add_edge("mod.caller", "mod.get_none", EdgeType.CALLS)
    graph = builder.finalize()
    
    context = RuleContext(
        symbol=sym_a,
        ast_node=tree_a.body[0],
        source_code=code_a,
        graph=graph,
        symbol_table={"mod.get_none": sym_a, "mod.caller": sym_b},
        sources={"mod.py": code_a + "\n" + code_b}
    )
    
    findings = rule.check(context)
    high_findings = [f for f in findings if f.severity == Severity.HIGH]
    assert len(high_findings) == 0

def test_cm003_dfa_branching_unsafe():
    rule = CM003UnguardedNoneRule()
    
    code_a = "def get_none():\n    return None"
    tree_a = ast.parse(code_a)
    sym_a = Symbol("get_none", "mod.get_none", SymbolType.FUNCTION, Path("mod.py"), 1, 2, ast_node=tree_a.body[0])
    
    code_b = "def caller():\n    x = get_none()\n    if x is None:\n        pass\n    return x.attr"
    tree_b = ast.parse(code_b)
    sym_b = Symbol("caller", "mod.caller", SymbolType.FUNCTION, Path("mod.py"), 4, 8, ast_node=tree_b.body[0])
    
    builder = GraphBuilder()
    builder.add_edge("mod.caller", "mod.get_none", EdgeType.CALLS)
    graph = builder.finalize()
    
    context = RuleContext(
        symbol=sym_a,
        ast_node=tree_a.body[0],
        source_code=code_a,
        graph=graph,
        symbol_table={"mod.get_none": sym_a, "mod.caller": sym_b},
        sources={"mod.py": code_a + "\n" + code_b}
    )
    
    findings = rule.check(context)
    high_findings = [f for f in findings if f.severity == Severity.HIGH]
    assert len(high_findings) == 1

def test_cm003_dfa_assert_safe():
    rule = CM003UnguardedNoneRule()
    
    code_a = "def get_none():\n    return None"
    tree_a = ast.parse(code_a)
    sym_a = Symbol("get_none", "mod.get_none", SymbolType.FUNCTION, Path("mod.py"), 1, 2, ast_node=tree_a.body[0])
    
    code_b = "def caller():\n    x = get_none()\n    assert x is not None\n    return x.attr"
    tree_b = ast.parse(code_b)
    sym_b = Symbol("caller", "mod.caller", SymbolType.FUNCTION, Path("mod.py"), 4, 7, ast_node=tree_b.body[0])
    
    builder = GraphBuilder()
    builder.add_edge("mod.caller", "mod.get_none", EdgeType.CALLS)
    graph = builder.finalize()
    
    context = RuleContext(
        symbol=sym_a,
        ast_node=tree_a.body[0],
        source_code=code_a,
        graph=graph,
        symbol_table={"mod.get_none": sym_a, "mod.caller": sym_b},
        sources={"mod.py": code_a + "\n" + code_b}
    )
    
    findings = rule.check(context)
    high_findings = [f for f in findings if f.severity == Severity.HIGH]
    assert len(high_findings) == 0
