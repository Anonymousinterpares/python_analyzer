import ast
from pathlib import Path
from codemapper.core.models import Symbol, SymbolType, RawEdge, EdgeType, Parameter
from codemapper.core.utils import serialize_ast_node, deserialize_ast_node

def test_ast_node_serialization_unparse():
    """Test that valid AST nodes are unparsed to strings."""
    node = ast.parse("x = 1").body[0]
    serialized = serialize_ast_node(node)
    assert isinstance(serialized, str)
    # Different python versions might unparse slightly differently, but it should be valid python
    assert "x = 1" in serialized or "x=1" in serialized

def test_ast_node_serialization_dump_fallback():
    """Test that nodes that cannot be unparsed (if any) are dumped."""
    # It's hard to make ast.unparse fail on a valid node, but we can mock it if needed.
    # For now, let's just ensure it handles None.
    assert serialize_ast_node(None) is None
    assert serialize_ast_node("already string") == "already string"

def test_ast_node_deserialization_expression():
    """Test that expression strings are deserialized back to the expression node, not the Expr wrapper."""
    source = "foo(bar)"
    node = deserialize_ast_node(source)
    assert isinstance(node, ast.Call)
    assert isinstance(node.func, ast.Name)
    assert node.func.id == "foo"

def test_ast_node_deserialization_module():
    """Test that module serialization returns the full Module node when is_module=True."""
    source = "import os\ndef foo(): pass"
    node = deserialize_ast_node(source, is_module=True)
    assert isinstance(node, ast.Module)
    assert len(node.body) == 2

def test_ast_node_deserialization_fallback():
    """Test that invalid python strings return the original string."""
    source = "Invalid Python ( dump output probably )"
    node = deserialize_ast_node(source)
    assert node == source

def test_symbol_serialization_roundtrip():
    """Test that a Symbol can be serialized to dict and back without losing AST info."""
    node = ast.parse("def my_func(): pass").body[0]
    sym = Symbol(
        name="my_func",
        qualified_name="pkg.mod.my_func",
        symbol_type=SymbolType.FUNCTION,
        file_path=Path("pkg/mod.py"),
        line_start=1,
        line_end=2,
        ast_node=node
    )
    
    d = sym.to_dict()
    assert isinstance(d["ast_node"], str)
    
    sym2 = Symbol.from_dict(d)
    assert sym2.name == sym.name
    assert isinstance(sym2.ast_node, ast.FunctionDef)
    assert sym2.ast_node.name == "my_func"

def test_raw_edge_serialization_roundtrip():
    """Test that a RawEdge can be serialized to dict and back without losing AST info."""
    node = ast.parse("call() ").body[0].value
    edge = RawEdge(
        source="src",
        target="dst",
        edge_type=EdgeType.CALLS,
        line=10,
        ast_node=node
    )
    
    d = edge.to_dict()
    assert isinstance(d["ast_node"], str)
    
    edge2 = RawEdge.from_dict(d)
    assert edge2.source == edge.source
    assert isinstance(edge2.ast_node, ast.Call)
