import pytest
from hypothesis import given, strategies as st
from codemapper.core.graph import GraphBuilder, CodeGraph
from codemapper.core.models import EdgeType

def test_graph_builder_and_facade():
    builder = GraphBuilder()
    
    # Add nodes and edges
    builder.add_edge("module.a.func_1", "module.b.func_2", EdgeType.CALLS)
    builder.add_edge("module.a.func_1", "module.c.ClassA", EdgeType.INSTANTIATES)
    builder.add_edge("module.b.func_2", "module.b.func_3", EdgeType.CALLS)
    builder.add_edge("module.x.func_4", "module.b.func_2", EdgeType.CALLS)
    
    # Finalize into read-only CodeGraph
    graph = builder.finalize()
    
    # Test read-only facade
    assert isinstance(graph, CodeGraph)
    assert graph.node_count == 5
    assert graph.edge_count == 4
    
    # Test edges exist
    assert graph.has_edge("module.a.func_1", "module.b.func_2", EdgeType.CALLS)
    assert graph.has_edge("module.a.func_1", "module.c.ClassA", EdgeType.INSTANTIATES)
    
    # Test edges don't exist
    assert not graph.has_edge("module.b.func_2", "module.a.func_1")
    assert not graph.has_edge("module.a.func_1", "module.b.func_2", EdgeType.INHERITS)
    
    # Test get_callers
    callers_func_2 = graph.get_callers("module.b.func_2")
    assert "module.a.func_1" in callers_func_2
    assert "module.x.func_4" in callers_func_2
    assert len(callers_func_2) == 2
    
    callers_func_3 = graph.get_callers("module.b.func_3")
    assert "module.b.func_2" in callers_func_3
    assert len(callers_func_3) == 1
    
    callers_class_a = graph.get_callers("module.c.ClassA")
    assert len(callers_class_a) == 0 # because INSTANTIATES is not CALLS
    
    # Ensure modification after finalize throws an error
    with pytest.raises(RuntimeError, match="Graph already finalized"):
        builder.add_edge("x", "y", EdgeType.CALLS)

def test_missing_nodes():
    builder = GraphBuilder()
    graph = builder.finalize()
    assert not graph.has_edge("nonexistent_1", "nonexistent_2")
    assert len(graph.get_callers("nonexistent")) == 0

@given(st.lists(st.tuples(
    st.text(min_size=1, alphabet=st.characters(blacklist_categories=('Cs',), blacklist_characters='\x00')),
    st.text(min_size=1, alphabet=st.characters(blacklist_categories=('Cs',), blacklist_characters='\x00')),
    st.sampled_from(EdgeType)
)))
def test_graph_invariants(edges):
    builder = GraphBuilder()
    for src, dst, etype in edges:
        builder.add_edge(src, dst, etype)
    
    graph = builder.finalize()
    
    # Invariant: node count equals number of unique node IDs added
    unique_nodes = set()
    for src, dst, _ in edges:
        unique_nodes.add(src)
        unique_nodes.add(dst)
    assert graph.node_count == len(unique_nodes)
    
    # Invariant: edge count equals number of add_edge calls
    assert graph.edge_count == len(edges)
    
    # Invariant: every edge added is queryable
    for src, dst, etype in edges:
        assert graph.has_edge(src, dst, etype)
        
    # Invariant: get_callers returns all nodes that have a CALLS edge to the node
    for src, dst, etype in edges:
        if etype == EdgeType.CALLS:
            assert src in graph.get_callers(dst)
            
    # Invariant: reverse check for get_callers
    for node in unique_nodes:
        callers = graph.get_callers(node)
        for caller in callers:
            # Every caller returned must actually have a CALLS edge to this node
            assert graph.has_edge(caller, node, EdgeType.CALLS)

    # Invariant: get_all_edges returns exactly what was put in
    all_edges = graph.get_all_edges()
    assert len(all_edges) == len(edges)
    
    def sort_key(e):
        return (e[0], e[1], e[2].value)
        
    assert sorted(all_edges, key=sort_key) == sorted(edges, key=sort_key)
