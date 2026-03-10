import ast
from pathlib import Path
from typing import Any

def serialize_ast_node(node: Any | None) -> Any | None:
    """Serializes an AST node to a string representation."""
    if node and isinstance(node, ast.AST):
        try:
            return ast.unparse(node)
        except Exception:
            return ast.dump(node)
    return node

def deserialize_ast_node(node_source: Any | None, is_module: bool = False) -> Any | None:
    """Deserializes an AST node from its string representation."""
    if not node_source or not isinstance(node_source, str):
        return node_source
    try:
        tree = ast.parse(node_source)
        if is_module:
            return tree
        elif tree.body and isinstance(tree.body[0], ast.Expr):
            return tree.body[0].value
        else:
            return tree.body[0] if tree.body else None
    except Exception:
        return node_source

class PathResolver:
    """
    Centralized utility for mapping between filesystem paths and Python module names.
    Ensures consistency across Parser, Resolver, and Engine.
    """
    def __init__(self, project_root: Path):
        self.project_root = project_root.resolve()

    def get_module_name(self, file_path: Path) -> str:
        """Converts a file path to a dot-separated module name relative to project root."""
        try:
            rel_path = file_path.resolve().relative_to(self.project_root)
            parts = list(rel_path.with_suffix("").parts)
            if parts and parts[-1] == "__init__":
                parts.pop()
            return ".".join(parts)
        except ValueError:
            # Fallback for files outside project root
            return file_path.stem

    def get_file_path(self, module_name: str) -> Path | None:
        """Best-effort resolution of a module name back to a file path within project root."""
        if not module_name:
            return None

        # Try as a direct file: pkg.mod -> pkg/mod.py
        rel_path = Path(*module_name.split(".")).with_suffix(".py")
        full_path = (self.project_root / rel_path).resolve()

        if full_path.exists() and str(full_path).startswith(str(self.project_root)):
            return full_path

        # Try as a package: pkg.mod -> pkg/mod/__init__.py
        pkg_path = (self.project_root / Path(*module_name.split(".")) / "__init__.py").resolve()
        if pkg_path.exists() and str(pkg_path).startswith(str(self.project_root)):
            return pkg_path

        return None

