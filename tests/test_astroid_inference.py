import ast
from pathlib import Path
from codemapper.core.models import Symbol, SymbolType
from codemapper.parser.resolver import NameResolver

def test_astroid_inference_self_attribute():
    # Setup files on disk for astroid
    project_root = Path("test_astroid_proj").resolve()
    project_root.mkdir(exist_ok=True)
    (project_root / "__init__.py").touch()
    
    code = """
class Repo:
    def save(self):
        return True

class Service:
    def __init__(self):
        self.repo = Repo()
    
    def execute(self):
        return self.repo.save()
"""
    file_path = project_root / "service.py"
    file_path.write_text(code)
    
    try:
        # Parse and get symbols
        tree = ast.parse(code)
        
        # Manually create symbols for this test
        sym_mod = Symbol("service", "service", SymbolType.MODULE, file_path, 1, 10, ast_node=tree)
        sym_repo = Symbol("Repo", "service.Repo", SymbolType.CLASS, file_path, 2, 4)
        sym_repo_save = Symbol("save", "service.Repo.save", SymbolType.METHOD, file_path, 3, 4)
        sym_service = Symbol("Service", "service.Service", SymbolType.CLASS, file_path, 6, 12)
        sym_service_init = Symbol("init", "service.Service.__init__", SymbolType.METHOD, file_path, 7, 8)
        sym_service_exec = Symbol("execute", "service.Service.execute", SymbolType.METHOD, file_path, 10, 12)
        
        symbol_table = {
            "service": sym_mod,
            "service.Repo": sym_repo,
            "service.Repo.save": sym_repo_save,
            "service.Service": sym_service,
            "service.Service.__init__": sym_service_init,
            "service.Service.execute": sym_service_exec
        }
        
        # Find the self.repo.save() call in Service.execute
        # In 'return self.repo.save()', 'self.repo.save' is an ast.Attribute
        # We look for the call where func is an Attribute
        call_node = next(n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute))
        attr_node = call_node.func # self.repo.save
        
        resolver = NameResolver(symbol_table=symbol_table, import_map={})
        
        # Test _astroid_infer_attribute
        # This should resolve to service.Repo.save
        # Use HAS_ASTROID check
        from codemapper.parser.resolver import HAS_ASTROID
        if HAS_ASTROID:
            resolved = resolver._astroid_infer_attribute(attr_node, "service.Service.execute")
            assert resolved == "service.Repo.save"
        else:
            print("Skipping astroid test as it is not installed")
            
    finally:
        # Cleanup
        if (project_root / "__init__.py").exists():
            (project_root / "__init__.py").unlink()
        if file_path.exists():
            file_path.unlink()
        if project_root.exists():
            project_root.rmdir()
