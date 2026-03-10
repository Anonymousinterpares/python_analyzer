import ast
import builtins
import importlib.util
from typing import Any
from codemapper.core.models import Symbol, SymbolType, ParseResult, EdgeType
from codemapper.core.logger import get_logger

logger = get_logger(__name__)

HAS_ASTROID = importlib.util.find_spec("astroid") is not None

class ResolverCache:
    def __init__(self) -> None:
        self._cache: dict[tuple[str, str], str | None] = {}

class NameResolver:
    """
    The critical algorithmic core resolving raw AST identifiers to global Qualified Names.
    
    Resolution follows Python's LEGB scoping rule:
    Local → Enclosing → Global (module) → Builtins
    """
    def __init__(
        self, 
        symbol_table: dict[str, Symbol], 
        import_map: dict[str, dict[str, str]],
        astroid_modules: dict[str, Any] | None = None
    ):
        self.symbols = symbol_table
        self.import_map = import_map
        self.astroid_modules = astroid_modules or {}
        self._resolution_cache = ResolverCache()

    def resolve_call(self, call_node: ast.Call, scope: str) -> str | None:
        """Attempt to trace a call invocation back to its definition."""
        cache_key = (scope, ast.dump(call_node.func))
        if cache_key in self._resolution_cache._cache:
            return self._resolution_cache._cache[cache_key]

        result = self._resolve_call_inner(call_node, scope)
        self._resolution_cache._cache[cache_key] = result
        return result

    def _resolve_call_inner(self, call_node: ast.Call, scope: str) -> str | None:
        if isinstance(call_node.func, ast.Name):
            return self._resolve_bare_name(call_node.func.id, scope)
            
        elif isinstance(call_node.func, ast.Attribute):
            return self._resolve_attribute_call(call_node.func, scope)
            
        return None

    def _resolve_bare_name(self, name: str, scope: str) -> str | None:
        """Lookup local -> closure -> module -> imports -> builtins."""
        module_name = self._get_module_for_scope(scope)

        # Step 1-3: Walk up the scope chain for local/enclosing/module
        scope_parts = scope.split(".")
        for i in range(len(scope_parts), 0, -1):
            candidate_scope = ".".join(scope_parts[:i])
            candidate = f"{candidate_scope}.{name}"
            if candidate in self.symbols:
                return candidate

        # Step 5: Imports in the module where this scope lives
        module_imports = self.import_map.get(module_name, {})
        if name in module_imports:
            return module_imports[name]

        # Step 6: Builtins
        if hasattr(builtins, name):
            return f"builtins.{name}"

        return None

    def _resolve_attribute_call(self, attr_node: ast.Attribute, scope: str) -> str | None:
        """Resolve obj.method() style calls."""
        attr_name = attr_node.attr

        # Case: self.method() or cls.method()
        if isinstance(attr_node.value, ast.Name) and attr_node.value.id in ("self", "cls"):
            containing_class = self._find_containing_class(scope)
            if containing_class:
                return self._resolve_method_on_class(containing_class, attr_name)

        # Case: module.function() or obj.method()
        receiver_expr = self._resolve_expression(attr_node.value)
        if receiver_expr:
            # 1. If it's a known name in scope (like an imported module or class)
            resolved_receiver = self._resolve_bare_name(receiver_expr, scope)
            if resolved_receiver:
                # Try direct call pkg.mod.func
                candidate = f"{resolved_receiver}.{attr_name}"
                if candidate in self.symbols:
                    return candidate
                
                # If resolved_receiver is a class, check its methods (static or class methods)
                sym = self.symbols.get(resolved_receiver)
                if sym and sym.symbol_type == SymbolType.CLASS:
                    inherited = self._resolve_method_on_class(resolved_receiver, attr_name)
                    if inherited:
                        return inherited

            # 2. Heuristic for local variables: u = User(); u.process()
            # We look for assignments to receiver_expr in the parent scope's AST
            parent_sym = self.symbols.get(scope)
            if parent_sym and parent_sym.ast_node:
                inferred_type = self._infer_local_type(receiver_expr, parent_sym.ast_node, scope)
                if inferred_type:
                    return self._resolve_method_on_class(inferred_type, attr_name)

        # Fallback to astroid if available
        return self._astroid_infer_attribute(attr_node, scope)

    def _infer_local_type(self, var_name: str, parent_node: ast.AST, scope: str) -> str | None:
        """Heuristic to find 'var_name = Class()' in parent_node."""
        for node in ast.walk(parent_node):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == var_name:
                        if isinstance(node.value, ast.Call):
                            # It's a call, likely an instantiation: u = User()
                            class_name = self._resolve_expression(node.value.func)
                            if class_name:
                                return self._resolve_bare_name(class_name, scope)
        return None

    def _resolve_expression(self, node: ast.AST) -> str | None:
        try:
            return ast.unparse(node)
        except Exception:
            return None

    def _find_containing_class(self, scope: str) -> str | None:
        parts = scope.split(".")
        for i in range(len(parts) - 1, 0, -1):
            candidate = ".".join(parts[:i])
            sym = self.symbols.get(candidate)
            if sym and sym.symbol_type == SymbolType.CLASS:
                return candidate
        return None

    def _resolve_method_on_class(self, class_qname: str, method_name: str, depth: int = 0) -> str | None:
        """Look up method in class or its MRO."""
        if depth > 20: # Prevent infinite recursion
            return None
            
        direct = f"{class_qname}.{method_name}"
        if direct in self.symbols:
            return direct

        # Check bases for MRO
        sym = self.symbols.get(class_qname)
        if sym and sym.symbol_type == SymbolType.CLASS:
            for base in sym.bases:
                # Resolve base name in the context of the class's module
                module_name = self._get_module_for_scope(class_qname)
                resolved_base = self._resolve_bare_name(base, module_name)
                if resolved_base:
                    inherited = self._resolve_method_on_class(resolved_base, method_name, depth + 1)
                    if inherited:
                        return inherited
        return None

    def _astroid_infer_attribute(self, attr_node: ast.Attribute, scope: str) -> str | None:
        if not HAS_ASTROID:
            return None
            
        module_name = self._get_module_for_scope(scope)
        module_sym = self.symbols.get(module_name)
        if not module_sym:
            return None

        import astroid # type: ignore
        # Load the module into astroid
        mod = astroid.MANAGER.ast_from_file(str(module_sym.file_path))
        
        # Find the corresponding astroid node
        target_node = self._find_astroid_node(mod, attr_node)
        if not target_node:
            return None
            
        # Perform inference
        try:
            inference_gen = target_node.infer()
            for inferred in inference_gen:
                if inferred is astroid.Uninferable:
                    continue

                qname = None

                if hasattr(inferred, "qname"):
                    qname = inferred.qname()
                
                if not qname and hasattr(inferred, "pytype"):
                    qname = inferred.pytype()

                if qname:
                    normalized = self._normalize_astroid_qname(qname)
                    
                    # If it's a class but we are an attribute, maybe it's a method on that class?
                    if isinstance(inferred, astroid.nodes.ClassDef):
                        method_candidate = f"{normalized}.{attr_node.attr}"
                        if method_candidate in self.symbols:
                            return method_candidate
                    
                    if normalized in self.symbols:
                        return normalized
                    
                    # Try to find best match in symbols
                    for sym_qname in self.symbols:
                        if normalized == sym_qname or normalized.endswith("." + sym_qname) or sym_qname.endswith("." + normalized):
                            return sym_qname
                    
                    # Special case for methods: if it returns class.method
                    # astroid qname for methods is often 'module.Class.method'
                    if normalized:
                        return normalized
        except (astroid.exceptions.InferenceError, StopIteration):
            return None
        except Exception:
            logger.exception("Unexpected error during astroid inference")
            return None
        return None

    def _normalize_astroid_qname(self, qname: str) -> str:
        """Strip file paths and .py extensions from astroid qnames."""
        # Remove common prefix or drive letter
        if ":" in qname:
            qname = qname.split(":")[-1]
            
        # Replace path separators with dots
        qname = qname.replace("\\", ".").replace("/", ".")
        
        # Remove .py
        qname = qname.replace(".py.", ".").replace(".py", "")
        
        # Strip leading dots
        qname = qname.lstrip(".")
        
        return qname

    def _find_astroid_node(self, root: Any, target: ast.AST) -> Any | None:
        """Find an astroid node that matches the standard ast node's location."""
        import astroid
        
        # Cast to Any because mypy doesn't know which AST nodes have location info
        t: Any = target

        # We look for nodes with the same line and column
        candidates = []
        for node in root.nodes_of_class(astroid.nodes.NodeNG):
            if (node.lineno == t.lineno and 
                node.col_offset == t.col_offset):
                
                # Check for type match
                if isinstance(target, ast.Attribute) and isinstance(node, astroid.nodes.Attribute):
                    if node.attrname == target.attr:
                        candidates.append(node)
                elif isinstance(target, ast.Name) and isinstance(node, astroid.nodes.Name):
                    if node.name == target.id:
                        candidates.append(node)
                elif isinstance(target, ast.Call) and isinstance(node, astroid.nodes.Call):
                    candidates.append(node)
        
        if not candidates:
            return None
            
        # If we have multiple candidates (e.g. nested attributes),
        # we try to match end location if available
        if hasattr(t, "end_lineno"):
            for c in candidates:
                if (c.end_lineno == t.end_lineno and 
                    c.end_col_offset == t.end_col_offset):
                    return c
        
        # Fallback to the last one (usually the outermost in depth-first walk)
        return candidates[-1]

    def _get_module_for_scope(self, scope: str) -> str:
        parts = scope.split(".")
        for i in range(len(parts), 0, -1):
            candidate = ".".join(parts[:i])
            sym = self.symbols.get(candidate)
            if sym and sym.symbol_type == SymbolType.MODULE:
                return candidate

        # If no explicit module symbol exists, assume the top-level package/module
        return parts[0] if parts else ""

class ImportMapBuilder:
    """
    Builds module -> {local_name: qualified_name} mapping.
    Operating on existing ParseResults to avoid redundant I/O and parsing.
    """
    def build(self, parse_results: list[ParseResult]) -> dict[str, dict[str, str]]:
        import_map: dict[str, dict[str, str]] = {}

        for result in parse_results:
            # Find the module-level symbol to get the full AST
            module_sym = next((s for s in result.symbols if s.symbol_type == SymbolType.MODULE), None)
            if not module_sym:
                continue

            module_name = module_sym.qualified_name
            module_imports: dict[str, str] = {}

            for edge in result.raw_edges:
                if edge.edge_type == EdgeType.IMPORTS:
                    metadata = dict(edge.metadata)
                    local = metadata.get("local_name")
                    if not local:
                        continue
                        
                    target = edge.target
                    level = metadata.get("level", 0)
                    
                    if level > 0:
                        # Handle relative imports
                        # target is like '.models' or just 'models' with level=1
                        base_module = target.lstrip(".")
                        resolved_target = self._resolve_relative_import(module_name, base_module, level)
                        module_imports[local] = resolved_target
                    else:
                        module_imports[local] = target

            import_map[module_name] = module_imports

        return import_map

    def _resolve_relative_import(self, current_module: str, target: str, level: int) -> str:
        parts = current_module.split(".")
        # level 1: from . import X -> same package as current_module
        # if current_module is 'pkg.models', parts=['pkg', 'models']
        # level 1 -> base_parts=['pkg']
        # level 2 -> base_parts=[]
        base_parts = parts[:max(0, len(parts) - level)]
        if not base_parts:
            return target
        if target:
            return ".".join(base_parts + [target])
        return ".".join(base_parts)
