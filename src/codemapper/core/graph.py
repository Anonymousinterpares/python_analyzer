import rustworkx as rx
from typing import FrozenSet, Any

from codemapper.core.models import EdgeType

class CodeGraph:
    """Read-only graph facade — Output of Phase 2."""
    def __init__(self, graph: rx.PyDiGraph, node_map: dict[str, int]):
        self._graph = graph
        self._node_map = node_map

    def get_callers(self, node: str) -> FrozenSet[str]:
        if node not in self._node_map:
            return frozenset()
        
        idx = self._node_map[node]
        # Predecessors via Call edges
        callers = []
        # Use a set of indices to avoid processing the same parent multiple times
        # predecessor_indices in rustworkx can return the same parent multiple times for multi-edges
        for parent_idx in set(self._graph.predecessor_indices(idx)):
            edges = self._graph.get_all_edge_data(parent_idx, idx)
            for edge_data in edges:
                if isinstance(edge_data, dict) and edge_data.get("type") == EdgeType.CALLS:
                    callers.append(self._graph[parent_idx])
                    break # Already found a CALLS edge from this parent
                
        return frozenset(callers)

    def has_edge(self, src: str, dst: str, edge_type: EdgeType | None = None) -> bool:
        if src not in self._node_map or dst not in self._node_map:
            return False
            
        src_idx = self._node_map[src]
        dst_idx = self._node_map[dst]
        
        try:
            edges = self._graph.get_all_edge_data(src_idx, dst_idx)
        except rx.NoEdgeBetweenNodes:
            return False
            
        if not edges:
            return False
            
        if not edge_type:
            return True
            
        for d in edges:
            if isinstance(d, dict) and d.get("type") == edge_type:
                return True
        return False
        
    @property
    def node_count(self) -> int:
        return self._graph.num_nodes()
        
    @property
    def edge_count(self) -> int:
        return self._graph.num_edges()

    def get_all_edges(self) -> list[tuple[str, str, EdgeType]]:
        """Safely extracts all edges with resolved string identifiers."""
        result = []
        for edge_idx in self._graph.edge_indices():
            src_idx, dst_idx = self._graph.get_edge_endpoints_by_index(edge_idx)
            data = self._graph.get_edge_data_by_index(edge_idx)
            
            src = self._graph[src_idx]
            dst = self._graph[dst_idx]
            
            if isinstance(data, dict) and "type" in data:
                result.append((src, dst, data["type"]))
        return result

    def to_dict(self) -> dict[str, Any]:
        """Serializes the graph for UI visualization (Cytoscape format)."""
        nodes = []
        for node_id in self._node_map:
            nodes.append({"id": node_id, "label": node_id.split(".")[-1]})
            
        edges = []
        for src, dst, etype in self.get_all_edges():
            edges.append({
                "source": src,
                "target": dst,
                "type": etype.value if hasattr(etype, "value") else str(etype)
            })
            
        return {
            "nodes": nodes,
            "edges": edges
        }

class GraphBuilder:
    """Phase 2 — mutable DURING construction, then finalized into CodeGraph."""
    def __init__(self) -> None:
        self._graph = rx.PyDiGraph()
        self._node_map: dict[str, int] = {}
        self._finalized = False
        
    def _get_or_add_node(self, node_id: str) -> int:
        if node_id in self._node_map:
            return self._node_map[node_id]
        
        idx = self._graph.add_node(node_id)
        self._node_map[node_id] = idx
        return idx

    def add_edge(self, src: str, dst: str, edge_type: EdgeType, metadata: dict[str, Any] | None = None) -> None:
        if self._finalized:
            raise RuntimeError("Graph already finalized")
            
        src_idx = self._get_or_add_node(src)
        dst_idx = self._get_or_add_node(dst)
        
        data: dict[str, Any] = {"type": edge_type}
        if metadata:
            data.update(metadata)
            
        self._graph.add_edge(src_idx, dst_idx, data)

    def finalize(self) -> CodeGraph:
        """Produce read-only view."""
        self._finalized = True
        return CodeGraph(self._graph, self._node_map)
