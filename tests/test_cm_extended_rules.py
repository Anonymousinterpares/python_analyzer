import ast
from pathlib import Path
from codemapper.core.models import Symbol, SymbolType
from codemapper.rules.engine import RuleContext
from codemapper.rules.builtin.cm002_bare_except import CM002BareExceptRule
from codemapper.rules.builtin.cm003_unguarded_none import CM003UnguardedNoneRule
from codemapper.core.graph import GraphBuilder

def test_cm002_bare_except():
    rule = CM002BareExceptRule()
    code = """
def bad_func():
    try:
        do_something()
    except:
        pass
        
def swallowing_func():
    try:
        do_something()
    except Exception:
        pass
        
def swallowing_ellipsis():
    try:
        do_something()
    except Exception:
        ...
"""
    tree = ast.parse(code)
    # Wrap in a symbol
    sym = Symbol("test", "test", SymbolType.FUNCTION, Path("test.py"), 1, 100, ast_node=tree)
    context = RuleContext(
        symbol=sym,
        ast_node=tree,
        source_code=code,
        graph=None,
        symbol_table={},
        config=None
    )
    
    findings = rule.check(context)
    # Should find: 1 bare except, 2 swallowing (pass and ellipsis)
    assert len(findings) == 3
    assert any("Bare 'except:'" in f.message for f in findings)
    assert any("silently swallowed" in f.message for f in findings)

def test_cm003_unguarded_none():
    rule = CM003UnguardedNoneRule()
    
    # Define a function that returns None implicitly
    code_none = "def maybe_none():\n    if False: return 1"
    tree_none = ast.parse(code_none)
    sym_none = Symbol("maybe_none", "pkg.maybe_none", SymbolType.FUNCTION, Path("test.py"), 1, 2, ast_node=tree_none)
    
    # Mock graph with no callers for now
    builder = GraphBuilder()
    graph = builder.finalize()
    
    context = RuleContext(
        symbol=sym_none,
        ast_node=tree_none,
        source_code=code_none,
        graph=graph,
        symbol_table={"pkg.maybe_none": sym_none},
        config=None
    )
    
    findings = rule.check(context)
    # Should flag missing return hint (default is LOW severity)
    assert len(findings) == 1
    assert "return hint" in findings[0].message
