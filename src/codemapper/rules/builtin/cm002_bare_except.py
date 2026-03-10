import ast
from codemapper.core.models import Finding, Severity
from codemapper.rules.engine import AnalysisRule, RuleContext

class CM002BareExceptRule(AnalysisRule):
    @property
    def rule_id(self) -> str:
        return "CM002"
        
    @property 
    def name(self) -> str:
        return "Bare or Overly Broad Exception Handler"
        
    @property
    def default_severity(self) -> Severity:
        return Severity.HIGH
        
    @property
    def category(self) -> str:
        return "error_handling"
        
    def check(self, context: RuleContext) -> list[Finding]:
        findings = []
        
        class ExceptVisitor(ast.NodeVisitor):
            def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
                # 1. Bare except:
                if node.type is None:
                    findings.append(Finding(
                        rule_id="CM002",
                        category="error_handling",
                        severity=Severity.HIGH,
                        symbol_name=context.symbol.qualified_name,
                        file_path=context.symbol.file_path,
                        line=node.lineno,
                        message="Bare 'except:' catches all exceptions including SystemExit and KeyboardInterrupt",
                        suggestion="Use 'except Exception:' at minimum, or catch specific exception types."
                    ))
                
                # 2. except Exception: pass (swallowing)
                elif self._is_exception_type(node.type, "Exception") and self._is_swallowing(node.body):
                    findings.append(Finding(
                        rule_id="CM002",
                        category="error_handling",
                        severity=Severity.MEDIUM,
                        symbol_name=context.symbol.qualified_name,
                        file_path=context.symbol.file_path,
                        line=node.lineno,
                        message="Exception caught and silently swallowed with 'pass' or '...'",
                        suggestion="At minimum, log the exception or add a comment explaining why it is ignored."
                    ))
                self.generic_visit(node)

            def _is_exception_type(self, node: ast.AST, name: str) -> bool:
                if isinstance(node, ast.Name):
                    return node.id == name
                return False

            def _is_swallowing(self, body: list[ast.stmt]) -> bool:
                if len(body) != 1:
                    return False
                stmt = body[0]
                if isinstance(stmt, ast.Pass):
                    return True
                if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is ...:
                    return True
                return False
                
        ExceptVisitor().visit(context.ast_node)
        return findings
