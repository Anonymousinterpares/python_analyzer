import ast
from codemapper.core.models import Finding, Severity
from codemapper.rules.engine import AnalysisRule, RuleContext

class CM001MissingElseRule(AnalysisRule):
    @property
    def rule_id(self) -> str:
        return "CM001"
        
    @property 
    def name(self) -> str:
        return "Missing Else Branch"
        
    @property
    def default_severity(self) -> Severity:
        return Severity.MEDIUM
        
    @property
    def category(self) -> str:
        return "boundary_condition"
        
    def check(self, context: RuleContext) -> list[Finding]:
        findings = []
        elif_node_ids: set[int] = set()
        
        # We look for ast.If chains. If an If node has orelse blocks
        # that are purely another ast.If (which represents elif), the
        # chain must eventually terminate in an orelse block that is NOT
        # just an ast.If.
        
        class IfVisitor(ast.NodeVisitor):
            def visit_If(self, node: ast.If) -> None:
                # Only check root 'if' of an if-elif chain
                if id(node) not in elif_node_ids:
                    current = node
                    depth = 1
                    while current.orelse and len(current.orelse) == 1 and isinstance(current.orelse[0], ast.If):
                        current = current.orelse[0]
                        elif_node_ids.add(id(current))
                        depth += 1
                    
                    # Only trigger if it's an if/elif chain (depth > 1)
                    if depth > 1 and not current.orelse:
                        findings.append(Finding(
                            rule_id="CM001",
                            category="boundary_condition",
                            severity=Severity.MEDIUM,
                            symbol_name=context.symbol.qualified_name,
                            file_path=context.symbol.file_path,
                            line=current.lineno,
                            message="if/elif chain without final 'else'",
                            suggestion="Add a final 'else' branch to handle edge cases explicitly, even if just to raise an exception or logging."
                        ))
                self.generic_visit(node)
                
        IfVisitor().visit(context.ast_node)
        return findings
