import ast
from dataclasses import dataclass, field
from typing import Set, Dict, List, Optional, Any, Tuple
from codemapper.core.dfa.cfg import CFGNode

@dataclass(frozen=True)
class TaintState:
    tainted_vars: Set[str] = field(default_factory=set)

    def union(self, other: 'TaintState') -> 'TaintState':
        return TaintState(tainted_vars=self.tainted_vars | other.tainted_vars)

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, TaintState):
            return False
        return self.tainted_vars == other.tainted_vars

class TaintAnalyzer:
    """
    Performs data-flow analysis to track tainted variables through a CFG.
    """
    def __init__(self, entry_node: CFGNode):
        self.entry_node = entry_node
        self.node_states: Dict[int, TaintState] = {} # Out-states for each node
        self._sinks: Set[Tuple[int, str]] = set() # (ast_node_id, var_name) where a tainted var is used dangerously
        self._sink_nodes: Dict[int, ast.AST] = {}

    def analyze(self, initial_taint: Set[str], sources: Set[str]) -> List[Tuple[ast.AST, str]]:
        """
        Runs the data-flow analysis until it reaches a fixed point.
        """
        self._sinks = set()
        self._sink_nodes = {}
        
        # Initialize
        nodes = self._get_all_nodes(self.entry_node)
        for node in nodes:
            self.node_states[node.id] = TaintState()
        
        # entry node's out-state starts with initial taint
        self.node_states[self.entry_node.id] = TaintState(tainted_vars=initial_taint)

        changed = True
        while changed:
            changed = False
            for node in nodes:
                if node == self.entry_node:
                    continue
                
                # In-state is the union of all predecessor out-states
                in_state = self._compute_in_state(node)
                
                # Transfer function: Out = (In - Kill) + Gen
                new_out_state = self._transfer(node, in_state, sources)
                
                if new_out_state != self.node_states[node.id]:
                    self.node_states[node.id] = new_out_state
                    changed = True

        return [(self._sink_nodes[node_id], var_name) for node_id, var_name in self._sinks]

    def _get_all_nodes(self, entry: CFGNode) -> List[CFGNode]:
        visited = set()
        nodes = []
        stack = [entry]
        while stack:
            node = stack.pop()
            if node.id not in visited:
                visited.add(node.id)
                nodes.append(node)
                for edge in node.successors:
                    stack.append(edge.target)
        return nodes

    def _compute_in_state(self, node: CFGNode) -> TaintState:
        if not node.predecessors:
            return TaintState()
        
        merged_taint = set()
        for edge in node.predecessors:
            pred_out = set(self.node_states[edge.source.id].tainted_vars)
            
            # If this edge is a True branch (Then), prune variables sanitized by the test
            if edge.condition is True and edge.source.ast_node:
                sanitized = self._get_sanitized_vars(edge.source.ast_node)
                pred_out -= sanitized
            # If this edge is a False branch (Else), we could prune variables sanitized by the inverse test
            elif edge.condition is False and edge.source.ast_node:
                sanitized = self._get_inverse_sanitized_vars(edge.source.ast_node)
                pred_out -= sanitized
                
            merged_taint |= pred_out
            
        return TaintState(tainted_vars=merged_taint)

    def _get_inverse_sanitized_vars(self, test: ast.AST) -> Set[str]:
        sanitized = set()
        # Case: if x is None: ... else: (x is not None)
        if isinstance(test, ast.Compare):
            if len(test.ops) == 1 and isinstance(test.ops[0], ast.Is):
                if isinstance(test.left, ast.Name) and isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value is None:
                    sanitized.add(test.left.id)
        return sanitized

    def _transfer(self, node: CFGNode, in_state: TaintState, sources: Set[str]) -> TaintState:
        ast_node = node.ast_node
        new_taint = set(in_state.tainted_vars)

        if not ast_node:
            return TaintState(tainted_vars=new_taint)

        # 1. Check for Sanitization (Kill Taint)
        if isinstance(ast_node, ast.Assert):
            sanitized = self._get_sanitized_vars(ast_node.test)
            new_taint -= sanitized

        # 2. Check for Sinks (Attribute Access on Tainted Var)
        self._check_for_sinks(ast_node, new_taint)

        # 3. Check for Generation (Gen Taint)
        if isinstance(ast_node, ast.Assign):
            targets = self._get_assign_targets(ast_node)
            is_tainted_val = self._is_tainted_expression(ast_node.value, new_taint, sources)
            
            for t in targets:
                if is_tainted_val:
                    new_taint.add(t)
                else:
                    new_taint.discard(t)

        return TaintState(tainted_vars=new_taint)

    def _get_assign_targets(self, node: ast.Assign) -> List[str]:
        targets = []
        for t in node.targets:
            if isinstance(t, ast.Name):
                targets.append(t.id)
        return targets

    def _is_tainted_expression(self, expr: ast.AST, current_taint: Set[str], sources: Set[str]) -> bool:
        if isinstance(expr, ast.Constant) and expr.value is None:
            return True
        if isinstance(expr, ast.Name) and expr.id in current_taint:
            return True
        if isinstance(expr, ast.Call):
            func_name = self._get_func_name(expr)
            if func_name in sources:
                return True
        return False

    def _get_func_name(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            return node.func.id
        if isinstance(node.func, ast.Attribute):
            return node.func.attr
        return ""

    def _get_sanitized_vars(self, test: ast.AST) -> Set[str]:
        sanitized = set()
        # Case: x is not None
        if isinstance(test, ast.Compare):
            if len(test.ops) == 1 and isinstance(test.ops[0], ast.IsNot):
                if isinstance(test.left, ast.Name) and isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value is None:
                    sanitized.add(test.left.id)
        # Case: x (truthy check)
        if isinstance(test, ast.Name):
            sanitized.add(test.id)
        return sanitized

    def _check_for_sinks(self, node: ast.AST, current_taint: Set[str]) -> None:
        for child in ast.walk(node):
            if isinstance(child, ast.Attribute):
                if isinstance(child.value, ast.Name) and child.value.id in current_taint:
                    node_id = id(child)
                    self._sinks.add((node_id, child.value.id))
                    self._sink_nodes[node_id] = child
            if isinstance(child, ast.Subscript):
                if isinstance(child.value, ast.Name) and child.value.id in current_taint:
                    node_id = id(child)
                    self._sinks.add((node_id, child.value.id))
                    self._sink_nodes[node_id] = child
