import ast
from typing import Optional, Any, cast
from codemapper.core.models import Finding, Severity, SymbolType
from codemapper.rules.engine import AnalysisRule, RuleContext

class CM003UnguardedNoneRule(AnalysisRule):
    @property
    def rule_id(self) -> str:
        return "CM003"
        
    @property 
    def name(self) -> str:
        return "Unguarded None Return"
        
    @property
    def default_severity(self) -> Severity:
        return Severity.MEDIUM
        
    @property
    def category(self) -> str:
        return "none_safety"
        
    def check(self, context: RuleContext) -> list[Finding]:
        findings = []
        
        # only trigger for functions/methods
        if context.symbol.symbol_type not in (SymbolType.FUNCTION, SymbolType.METHOD):
            return []

        # 1. Determine if this function can return None
        can_ret_none = self._can_return_none(context.ast_node)
        if not can_ret_none:
            return []
            
        # 2. Check if return annotation says it can be None
        has_none_hint = context.symbol.return_type is not None and (
            "None" in context.symbol.return_type or 
            "|" in context.symbol.return_type or 
            "Optional" in context.symbol.return_type
        )
        
        if not has_none_hint:
            findings.append(Finding(
                rule_id="CM003",
                category="none_safety",
                severity=Severity.LOW,
                symbol_name=context.symbol.qualified_name,
                file_path=context.symbol.file_path,
                line=context.symbol.line_start,
                message=f"Function '{context.symbol.name}' can return None but its return hint '{context.symbol.return_type or 'Any'}' doesn't explicitly mention it.",
                suggestion="Annotate return type as 'X | None' or 'Optional[X]'."
            ))

        # 3. GRAPH-AWARE: Check all callers across files
        callers = context.graph.get_callers(context.symbol.qualified_name)
        for caller_qname in callers:
            caller_sym = context.symbol_table.get(caller_qname)
            if not caller_sym or not caller_sym.ast_node:
                continue
            
            # Find all calls to this function in the caller's AST
            for node in ast.walk(caller_sym.ast_node):
                if isinstance(node, ast.Call):
                    # Heuristic: does the call look like it targets this function?
                    # In a real tool, we'd use the resolution metadata from the edge.
                    call_name = self._get_call_name(node)
                    if call_name and (call_name == context.symbol.name or call_name == context.symbol.qualified_name.split(".")[-1]):
                        if not self._is_guarded_in_caller(node, caller_sym.ast_node):
                            findings.append(Finding(
                                rule_id="CM003",
                                category="none_safety",
                                severity=Severity.HIGH,
                                symbol_name=caller_qname,
                                file_path=caller_sym.file_path,
                                line=node.lineno,
                                message=f"Call to '{context.symbol.qualified_name}' is not guarded against None return.",
                                suggestion="Add a 'if result is not None:' check."
                            ))

        return findings

    def _get_call_name(self, node: ast.Call) -> str | None:
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            return node.func.attr
        return None

    def _is_guarded_in_caller(self, call_node: ast.Call, caller_ast: ast.AST) -> bool:
        """
        Heuristic check: is the result of this call used in a comparison or truthy check?
        """
        parent_map = {}
        for parent in ast.walk(caller_ast):
            for child in ast.iter_child_nodes(parent):
                parent_map[child] = parent
                
        # Find the actual node in this AST (call_node might be from a different parse/copy)
        actual_node: Optional[ast.Call] = None
        # Cast to Any for location access to satisfy mypy
        cn: Any = call_node
        for node in ast.walk(caller_ast):
            if isinstance(node, ast.Call):
                n: Any = node
                if (getattr(n, 'lineno', -1) == cn.lineno and 
                    getattr(n, 'col_offset', -1) == cn.col_offset):
                    actual_node = node
                    break
        
        if not actual_node:
            return False
            
        current: ast.AST = actual_node
        while current in parent_map:
            parent = parent_map[current]
            
            # Case 1: result is directly in an 'if' test: if call():
            if isinstance(parent, ast.If) and current == parent.test:
                return True
            
            # Case 2: result is in a comparison: if call() is not None:
            if isinstance(parent, ast.Compare):
                return True
            
            # Case 3: result is in a boolean operation: if call() and x:
            if isinstance(parent, ast.BoolOp):
                return True
                
            # Case 4: result is in a UnaryOp (e.g., 'if not call():')
            if isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.Not):
                return True

            # If we hit a statement boundary without finding a guard, it's likely unguarded
            if isinstance(parent, ast.stmt):
                # Exception: if it's the test of a while loop
                if isinstance(parent, ast.While) and current == parent.test:
                    return True
                break
                
            current = parent
            
        return False

    def _can_return_none(self, node: ast.AST) -> bool:
        returns = [n for n in ast.walk(node) if isinstance(n, ast.Return)]
        has_explicit_none = False
        for r in returns:
            if r.value is None or (isinstance(r.value, ast.Constant) and r.value.value is None):
                has_explicit_none = True
        if has_explicit_none:
            return True
        if not returns:
            return True
        
        for child in ast.walk(node):
            if isinstance(child, ast.If):
                body_returns = any(isinstance(n, ast.Return) for n in ast.walk(ast.Module(body=child.body, type_ignores=[])))
                if body_returns and not child.orelse:
                    return True
        return False
