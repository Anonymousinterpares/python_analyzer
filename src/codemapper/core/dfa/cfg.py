import ast
from dataclasses import dataclass, field
from typing import Optional, Union, List, Set, Dict, Any

@dataclass
class CFGEdge:
    source: 'CFGNode'
    target: 'CFGNode'
    condition: Optional[bool] = None # True for then, False for else, None for sequential

@dataclass
class CFGNode:
    id: int
    ast_node: Optional[ast.AST] = None
    successors: List[CFGEdge] = field(default_factory=list)
    predecessors: List[CFGEdge] = field(default_factory=list)
    label: str = ""

    def __repr__(self) -> str:
        return f"CFGNode(id={self.id}, label='{self.label}')"

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, CFGNode):
            return False
        return self.id == other.id

    def add_successor(self, other: 'CFGNode', condition: Optional[bool] = None) -> None:
        edge = CFGEdge(self, other, condition)
        if edge not in self.successors:
            self.successors.append(edge)
            if edge not in other.predecessors:
                other.predecessors.append(edge)

class CFGBuilder:
    """
    Constructs a Control-Flow Graph (CFG) from a function's AST.
    """
    def __init__(self) -> None:
        self.node_count = 0

    def _new_node(self, ast_node: Optional[ast.AST] = None, label: str = "") -> CFGNode:
        node = CFGNode(id=self.node_count, ast_node=ast_node, label=label)
        self.node_count += 1
        return node

    def build_for_function(self, func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef]) -> CFGNode:
        """
        Builds a CFG for a function and returns the entry node.
        """
        entry = self._new_node(label=f"Entry: {func_node.name}")
        exit_node = self._new_node(label=f"Exit: {func_node.name}")
        
        # Build for the function body
        last_nodes = self._build_sequence(func_node.body, [entry], exit_node)
        
        # Connect all terminal nodes to the exit node
        for ln in last_nodes:
            ln.add_successor(exit_node)
            
        return entry

    def _build_sequence(self, stmts: List[ast.stmt], prev_nodes: List[CFGNode], exit_node: CFGNode) -> List[CFGNode]:
        """
        Builds nodes for a sequence of statements.
        Returns the set of nodes that are 'active' (terminal) after the sequence.
        """
        current_prevs = prev_nodes
        for stmt in stmts:
            if not current_prevs:
                # Dead code after return/break/continue
                break
            current_prevs = self._build_stmt(stmt, current_prevs, exit_node)
        return current_prevs

    def _build_stmt(self, stmt: ast.stmt, prev_nodes: List[CFGNode], exit_node: CFGNode) -> List[CFGNode]:
        if isinstance(stmt, ast.If):
            return self._build_if(stmt, prev_nodes, exit_node)
        elif isinstance(stmt, (ast.While, ast.For)):
            return self._build_loop(stmt, prev_nodes, exit_node)
        elif isinstance(stmt, (ast.Return, ast.Raise)):
            node = self._new_node(stmt, label=type(stmt).__name__)
            for pn in prev_nodes:
                pn.add_successor(node)
            node.add_successor(exit_node)
            return [] # Terminal node
        else:
            # Generic statement (Assign, Expr, etc.)
            node = self._new_node(stmt, label=type(stmt).__name__)
            for pn in prev_nodes:
                pn.add_successor(node)
            return [node]

    def _build_if(self, stmt: ast.If, prev_nodes: List[CFGNode], exit_node: CFGNode) -> List[CFGNode]:
        test_node = self._new_node(stmt.test, label=f"If: {ast.unparse(stmt.test)}")
        for pn in prev_nodes:
            pn.add_successor(test_node)
            
        # Then branch
        then_entry = self._new_node(label="Then-Entry")
        test_node.add_successor(then_entry, condition=True)
        then_lasts = self._build_sequence(stmt.body, [then_entry], exit_node)
        
        # Else branch
        else_entry = self._new_node(label="Else-Entry")
        test_node.add_successor(else_entry, condition=False)
        if stmt.orelse:
            else_lasts = self._build_sequence(stmt.orelse, [else_entry], exit_node)
        else:
            else_lasts = [else_entry]
            
        return list(set(then_lasts) | set(else_lasts))

    def _build_loop(self, stmt: Union[ast.While, ast.For], prev_nodes: List[CFGNode], exit_node: CFGNode) -> List[CFGNode]:
        test_label = f"While: {ast.unparse(stmt.test)}" if isinstance(stmt, ast.While) else f"For: {ast.unparse(stmt.target)}"
        test_node = self._new_node(stmt, label=test_label)
        
        for pn in prev_nodes:
            pn.add_successor(test_node)
            
        # Loop body
        body_lasts = self._build_sequence(stmt.body, [test_node], exit_node)
        
        # Back edges
        for bl in body_lasts:
            bl.add_successor(test_node)
            
        # Exit the loop (when test is False)
        # Note: 'orelse' in loops is ignored for simplicity here, but can be added
        return [test_node]
