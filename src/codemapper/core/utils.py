from pathlib import Path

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

    def get_file_path(self, module_name: str) -> Path:
        """Best-effort resolution of a module name back to a file path."""
        # Try as a direct file: pkg.mod -> pkg/mod.py
        rel_path = Path(*module_name.split(".")).with_suffix(".py")
        full_path = self.project_root / rel_path
        if full_path.exists():
            return full_path
            
        # Try as a package: pkg.mod -> pkg/mod/__init__.py
        pkg_path = self.project_root / Path(*module_name.split(".")) / "__init__.py"
        if pkg_path.exists():
            return pkg_path
            
        return full_path # Return theoretical path if not found
