import ast
from pathlib import Path
from typing import Protocol, Any

from codemapper.core.logger import get_logger

logger = get_logger(__name__)

try:
    import astroid # type: ignore
    from astroid.exceptions import AstroidSyntaxError # type: ignore
    HAS_ASTROID = True
except ImportError:
    HAS_ASTROID = False

from codemapper.core.models import ParseResult, Symbol, ParseError, Parameter, SymbolType, RawEdge, EdgeType

class SourceParser(Protocol):
    """Port for parsing source code into immutable structured graph representations."""
    def parse_file(self, file_path: Path, module_name: str | None = None, source_code: str | None = None) -> ParseResult: ...

class PythonASTParser:
    """Primary parser adapter using Python's ast + astroid for type inference."""

    def parse_file(self, file_path: Path, module_name: str | None = None, source_code: str | None = None) -> ParseResult:
        try:
            source = source_code if source_code is not None else file_path.read_text(encoding="utf-8")
        except Exception as e:
            return ParseResult(
                file_path=file_path,
                ast_hash="",
                symbols=(),
                raw_edges=(),
                parse_errors=(ParseError(file_path=file_path, message=f"Failed to read: {e}"),)
            )

        try:
            tree = ast.parse(source, filename=str(file_path))
        except SyntaxError as e:
            return ParseResult(
                file_path=file_path,
                ast_hash="",
                symbols=(),
                raw_edges=(),
                parse_errors=(ParseError(file_path=file_path, message=str(e), line=e.lineno or 0),)
            )

        astroid_module = None
        if HAS_ASTROID:
            try:
                astroid_module = astroid.parse(source)
            except AstroidSyntaxError:
                pass  # Fall back to pure ast parsing later
        
        # Hash source for cache invalidation strategies
        import hashlib
        ast_hash = hashlib.sha256(source.encode()).hexdigest()

        extractor = SymbolExtractor(file_path, tree, astroid_module, module_name=module_name)
        symbols, raw_edges = extractor.extract()

        # Add module symbol
        mod_name = module_name or file_path.stem
        module_symbol = Symbol(
            name=mod_name.split(".")[-1],
            qualified_name=mod_name,
            symbol_type=SymbolType.MODULE,
            file_path=file_path,
            line_start=1,
            line_end=len(source.splitlines()) or 1,
            ast_node=tree
        )
        all_symbols = [module_symbol] + symbols

        return ParseResult(
            file_path=file_path,
            ast_hash=ast_hash,
            symbols=tuple(all_symbols),
            raw_edges=tuple(raw_edges),
            parse_errors=()
        )

class SymbolExtractor(ast.NodeVisitor):
    def __init__(self, file_path: Path, tree: ast.AST, astroid_module: Any | None, module_name: str | None = None):
        self.file_path = file_path
        self.tree = tree
        self.astroid_module = astroid_module
        
        # Internal state
        self.symbols: list[Symbol] = []
        self.raw_edges: list[RawEdge] = []
        # Use provided module_name or fallback to file stem
        self.scope_stack: list[str] = [module_name or file_path.stem]
        
    def extract(self) -> tuple[list[Symbol], list[RawEdge]]:
        self.visit(self.tree)
        return self.symbols, self.raw_edges
        
    @property
    def current_scope(self) -> str:
        return ".".join(self.scope_stack)
        
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        name = node.name
        qualified_name = f"{self.current_scope}.{name}"
        
        # Extract base classes for MRO
        bases = []
        for base in node.bases:
            try:
                bases.append(ast.unparse(base))
            except (ValueError, SyntaxError) as e:
                logger.warning(
                    "Failed to unparse base class", 
                    base=ast.dump(base), 
                    error=str(e)
                )
                bases.append("<UnresolvedBase>")

        sym = Symbol(
            name=name,
            qualified_name=qualified_name,
            symbol_type=SymbolType.CLASS,
            file_path=self.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            docstring=ast.get_docstring(node),
            bases=tuple(bases),
            ast_node=node
        )
        self.symbols.append(sym)
        self.scope_stack.append(name)
        self.generic_visit(node)
        self.scope_stack.pop()

    def visit_Call(self, node: ast.Call) -> None:
        # Capture raw call edges
        target = ast.unparse(node.func)
        edge = RawEdge(
            source=self.current_scope,
            target=target,
            edge_type=EdgeType.CALLS,
            line=node.lineno,
            ast_node=node
        )
        self.raw_edges.append(edge)
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        # Only capture global variables (module-level)
        if len(self.scope_stack) == 1:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    name = target.id
                    qualified_name = f"{self.current_scope}.{name}"
                    sym = Symbol(
                        name=name,
                        qualified_name=qualified_name,
                        symbol_type=SymbolType.GLOBAL_VAR,
                        file_path=self.file_path,
                        line_start=node.lineno,
                        line_end=node.end_lineno or node.lineno,
                        ast_node=node
                    )
                    self.symbols.append(sym)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            local = alias.asname or alias.name
            edge = RawEdge(
                source=self.current_scope,
                target=alias.name,
                edge_type=EdgeType.IMPORTS,
                line=node.lineno,
                ast_node=node,
                metadata=(("local_name", local),)
            )
            self.raw_edges.append(edge)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        base_module = node.module or ""
        # We don't resolve relative imports here, that's done in Phase 1.5
        for alias in node.names:
            local = alias.asname or alias.name
            target = f"{base_module}.{alias.name}" if base_module else alias.name
            edge = RawEdge(
                source=self.current_scope,
                target=target,
                edge_type=EdgeType.IMPORTS,
                line=node.lineno,
                ast_node=node,
                metadata=(("local_name", local), ("level", node.level))
            )
            self.raw_edges.append(edge)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        is_method_context = len(self.scope_stack) > 1
        name = node.name
        qualified_name = f"{self.current_scope}.{name}"
        
        params = []
        for arg in node.args.args:
            if arg.arg in ("self", "cls"):
                continue
            params.append(Parameter(
                name=arg.arg,
                type_hint=ast.unparse(arg.annotation) if arg.annotation else None,
                has_default=False # will map defaults logic later
            ))
            
        sym = Symbol(
            name=name,
            qualified_name=qualified_name,
            symbol_type=SymbolType.METHOD if is_method_context else SymbolType.FUNCTION,
            file_path=self.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            parameters=tuple(params),
            return_type=ast.unparse(node.returns) if node.returns else None,
            docstring=ast.get_docstring(node),
            ast_node=node
        )
        
        self.symbols.append(sym)
        self.scope_stack.append(name)
        
        self.generic_visit(node)
        self.scope_stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.visit_FunctionDef(node)
