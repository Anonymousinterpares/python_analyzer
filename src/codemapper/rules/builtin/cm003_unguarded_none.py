import ast
from typing import Optional, Any, cast, List, Set
from codemapper.core.models import Finding, Severity, SymbolType
from codemapper.rules.engine import AnalysisRule, RuleContext
from codemapper.core.dfa.cfg import CFGBuilder
from codemapper.core.dfa.taint import TaintAnalyzer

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

        # 3. FORMAL DFA: Check all callers across files
        callers = context.graph.get_callers(context.symbol.qualified_name)
        for caller_qname in callers:
            caller_sym = context.symbol_table.get(caller_qname)
            if not caller_sym or not caller_sym.ast_node:
                continue
            if not isinstance(caller_sym.ast_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            
            # Build CFG for caller
            cfg_builder = CFGBuilder()
            try:
                entry_node = cfg_builder.build_for_function(caller_sym.ast_node)
            except Exception:
                # Silently skip if CFG fails (can be logged as debug)
                continue
            
            # Define Taint Sources: calls to THIS function
            taint_sources = {context.symbol.name, context.symbol.qualified_name.split(".")[-1]}
            
            # Run Taint Analysis
            analyzer = TaintAnalyzer(entry_node)
            sinks = analyzer.analyze(initial_taint=set(), sources=taint_sources)
            
            for sink_node, var_name in sinks:
                findings.append(Finding(
                    rule_id="CM003",
                    category="none_safety",
                    severity=Severity.HIGH,
                    symbol_name=caller_qname,
                    file_path=caller_sym.file_path,
                    line=sink_node.lineno,
                    message=f"Variable '{var_name}' (from '{context.symbol.name}') is used without None-guard.",
                    suggestion=f"Add 'if {var_name} is not None:' before accessing its attributes."
                ))

        return findings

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
        
        # Check for implicit None (if branch returns but no else return)
        for child in ast.walk(node):
            if isinstance(child, ast.If):
                body_returns = any(isinstance(n, ast.Return) for n in ast.walk(ast.Module(body=child.body, type_ignores=[])))
                if body_returns and not child.orelse:
                    return True
        return False
