import ast
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable, Any

from codemapper.core.models import Symbol, Finding, Severity, RuleFailure
from codemapper.core.graph import CodeGraph
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.rules")

@dataclass(frozen=True)
class RuleConfig:
    severity: Severity | None = None
    ignore_in: tuple[str, ...] = ()
    custom_settings: dict[str, Any] | None = None

@dataclass(frozen=True)
class RuleContext:
    symbol: Symbol
    ast_node: ast.AST
    source_code: str
    graph: CodeGraph
    symbol_table: dict[str, Symbol]
    sources: dict[str, str] = field(default_factory=dict)
    runtime_data: dict[str, Any] | None = None
    config: RuleConfig | None = None

@runtime_checkable
class AnalysisRule(Protocol):
    """Interface that all analysis rules must implement."""
    
    @property
    def rule_id(self) -> str: ...

    @property 
    def name(self) -> str: ...

    @property
    def default_severity(self) -> Severity: ...

    @property
    def category(self) -> str: ...

    def check(self, context: RuleContext) -> list[Finding]: ...


class RuleEngine:
    """Discovers, loads, and executes fault-isolated analysis rules."""
    def __init__(self) -> None:
        self._rules: list[AnalysisRule] = []

    def load_rule(self, rule: AnalysisRule) -> None:
        self._rules.append(rule)

    def discover_rules(self) -> None:
        """
        Load rules via plugin entry points (codemapper.rules).
        This isolates the engine from knowing all specific rules natively.
        """
        import importlib.metadata
        
        # Load internal builtins
        try:
            from codemapper.rules import builtin
            for rule_class in builtin.ALL_RULES:
                self._rules.append(rule_class())
        except ImportError:
            pass

        # Load plugins
        for ep in importlib.metadata.entry_points(group="codemapper.rules"):
            try:
                rule_class = ep.load()
                if isinstance(rule_class, type):
                    rule_instance = rule_class()
                    if isinstance(rule_instance, AnalysisRule):
                        self._rules.append(rule_instance)
            except Exception as e:
                logger.error("Failed to load plugin rule", entry_point=ep.name, error=str(e))

    def _is_rule_enabled(self, rule: AnalysisRule, global_config: dict[str, Any]) -> bool:
        # Check against global disabled/enabled rules configuration
        disabled = global_config.get("analysis", {}).get("disabled_rules", [])
        if rule.rule_id in disabled:
            return False
            
        enabled = global_config.get("analysis", {}).get("enabled_rules", ["*"])
        if "*" not in enabled and rule.rule_id not in enabled:
            return False
            
        return True

    def execute(
        self, 
        symbols: dict[str, Symbol], 
        graph: CodeGraph,
        global_config: dict[str, Any]
    ) -> tuple[list[Finding], list[RuleFailure]]:
        findings: list[Finding] = []
        rule_failures: list[RuleFailure] = []
        
        # Cache source code by file path to avoid redundant reads
        source_cache: dict[str, str] = {}
        # Cache parsed ASTs to avoid redundant parsing
        ast_cache: dict[str, ast.AST | None] = {}

        for symbol in symbols.values():
            if not symbol.ast_node:
                continue

            file_path_str = str(symbol.file_path)
            if file_path_str not in source_cache:
                try:
                    source_cache[file_path_str] = symbol.file_path.read_text(encoding="utf-8")
                except Exception:
                    source_cache[file_path_str] = ""

            # Ensure we have a real AST node, not a dump string from cache
            actual_ast_node = symbol.ast_node
            if isinstance(actual_ast_node, str):
                if file_path_str not in ast_cache:
                    try:
                        ast_cache[file_path_str] = ast.parse(source_cache[file_path_str])
                    except Exception:
                        ast_cache[file_path_str] = None
                
                # Try to find the specific node in the re-parsed tree
                ast_in_cache = ast_cache[file_path_str]
                if ast_in_cache is not None:
                    actual_ast_node = self._find_node_in_tree(ast_in_cache, symbol) or actual_ast_node

            if isinstance(actual_ast_node, str):
                # Fallback: if we still have a string, we can't run AST rules on it
                continue

            context = RuleContext(
                symbol=symbol,
                ast_node=actual_ast_node,
                source_code=source_cache[file_path_str],
                graph=graph,
                symbol_table=symbols,
                sources=source_cache,
                config=RuleConfig()
            )
            
            for rule in self._rules:
                if self._is_rule_enabled(rule, global_config):
                    try:
                        rule_findings = rule.check(context)
                        findings.extend(rule_findings)
                    except Exception as e:
                        logger.warning(
                            "Rule failed during execution",
                            rule_id=rule.rule_id, 
                            symbol=symbol.qualified_name, 
                            error=str(e)
                        )
                        rule_failures.append(RuleFailure(
                            rule_id=rule.rule_id,
                            message=f"Execution failed for {symbol.qualified_name}: {str(e)}"
                        ))
        return findings, rule_failures

    def _find_node_in_tree(self, tree: ast.AST, symbol: Symbol) -> ast.AST | None:
        """Find the AST node corresponding to the given symbol by looking at line numbers and types."""
        # Simple implementation: walk the tree and find node with matching line_start
        # In a real tool, we would use more precise matching (name, type, etc)
        for node in ast.walk(tree):
            if getattr(node, "lineno", -1) == symbol.line_start:
                # Type-specific matching
                from codemapper.core.models import SymbolType
                if symbol.symbol_type == SymbolType.CLASS and isinstance(node, ast.ClassDef):
                    return node
                if symbol.symbol_type in (SymbolType.FUNCTION, SymbolType.METHOD) and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    return node
                if symbol.symbol_type == SymbolType.MODULE and isinstance(node, ast.Module):
                    return node
        return None
