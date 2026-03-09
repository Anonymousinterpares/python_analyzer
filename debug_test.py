from pathlib import Path
from codemapper.core.engine import CodeMapperEngine
import tempfile
import ast

def run_debug():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        pkg = tmp_path / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")

        (pkg / "base.py").write_text("""
class Base:
    def process(self, x):
        if x == 1:
            return "one"
        elif x == 2:
            return "two"
        # Missing else - CM001
""", encoding="utf-8")

        (pkg / "models.py").write_text("""
from .base import Base
class User(Base):
    pass
""", encoding="utf-8")

        (pkg / "services.py").write_text("""
from .models import User
def run_service():
    u = User()
    u.process(1)
""", encoding="utf-8")

        engine = CodeMapperEngine(tmp_path, max_workers=1)
        
        # We manually step through engine.run to print debugs
        files = engine._discover_files()
        
        parse_results = []
        for f in files:
            parse_results.append(engine.parser.parse_file(f, engine._get_module_name(f)))

        all_symbols = {}
        for res in parse_results:
            for sym in res.symbols:
                all_symbols[sym.qualified_name] = sym
        
        from codemapper.parser.resolver import ImportMapBuilder, NameResolver
        import_builder = ImportMapBuilder()
        def file_to_mod(path):
            return engine._get_module_name(path)
        import_builder._file_to_module = file_to_mod
        import_map = import_builder.build(parse_results)

        print(f"IMPORT MAP: {import_map}")
        
        resolver = NameResolver(symbol_table=all_symbols, import_map=import_map)
        
        total = 0
        resolved = 0
        
        for res in parse_results:
            for edge in res.raw_edges:
                total += 1
                resolved_target = None
                if edge.ast_node and isinstance(edge.ast_node, ast.Call):
                    resolved_target = resolver.resolve_call(edge.ast_node, edge.source)
                    print(f"Resolving: {edge.source} -> {edge.target} | AST: {ast.dump(edge.ast_node.func)} | Result: {resolved_target}")
                else:
                    print(f"Edge missing AST node or not a Call: {edge.source} -> {edge.target}")

                if resolved_target:
                    resolved += 1
        
        print(f"Total: {total}, Resolved: {resolved}")

if __name__ == "__main__":
    run_debug()
