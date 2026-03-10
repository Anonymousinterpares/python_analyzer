from pathlib import Path

from codemapper.parser.adapter import PythonASTParser
from codemapper.parser.cache import CachingParser, AnalysisCache, TransitiveCacheInvalidator
from codemapper.core.utils import PathResolver
from codemapper.core.models import ParseResult, RawEdge, EdgeType

def test_caching_parser_saves_time(tmp_path: Path):
    """Verifies that CachingParser avoids re-parsing unchanged files."""
    db_path = tmp_path / "cache.db"
    file_path = tmp_path / "hello.py"
    file_path.write_text("def hello(): print('world')", encoding="utf-8")
    
    # Track calls to the inner parser
    class MockParser(PythonASTParser):
        def __init__(self):
            self.call_count = 0
        def parse_file(self, file_path: Path, module_name: str | None = None):
            self.call_count += 1
            return super().parse_file(file_path, module_name)
            
    inner = MockParser()
    caching_parser = CachingParser(inner, db_path)
    
    # 1. First parse (Cache Miss)
    res1 = caching_parser.parse_file(file_path)
    assert inner.call_count == 1
    assert "hello" in [s.name for s in res1.symbols]
    
    # 2. Second parse (Cache Hit)
    res2 = caching_parser.parse_file(file_path)
    assert inner.call_count == 1  # Should not increase
    assert res1.ast_hash == res2.ast_hash
    
    # 3. Modify file (Cache Invalidation)
    file_path.write_text("def hello(): print('modified')", encoding="utf-8")
    res3 = caching_parser.parse_file(file_path)
    assert inner.call_count == 2 # Should increase
    assert res3.ast_hash != res1.ast_hash

def test_transitive_cache_invalidator(tmp_path: Path):
    """Verifies that cache invalidation propagates transitively through imports."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    
    file_a = project_root / "a.py"
    file_b = project_root / "b.py"
    file_c = project_root / "c.py"
    
    file_a.touch()
    file_b.touch()
    file_c.touch()
    
    resolver = PathResolver(project_root)
    cache = AnalysisCache(tmp_path / "dummy.db")
    invalidator = TransitiveCacheInvalidator(cache, resolver)
    
    res_a = ParseResult(file_a, symbols=(), raw_edges=(
        RawEdge("a", "b", EdgeType.IMPORTS, str(file_a), 1),
    ), parse_errors=(), ast_hash="hash_a")
    res_b = ParseResult(file_b, symbols=(), raw_edges=(
        RawEdge("b", "c", EdgeType.IMPORTS, str(file_b), 1),
    ), parse_errors=(), ast_hash="hash_b")
    res_c = ParseResult(file_c, symbols=(), raw_edges=(), parse_errors=(), ast_hash="hash_c")
    
    invalidator.build_import_graph([res_a, res_b, res_c])
    
    stale_a = invalidator.get_stale_files({file_a})
    assert stale_a == {file_a}
    
    stale_c = invalidator.get_stale_files({file_c})
    assert stale_c == {file_a, file_b, file_c}
    
    stale_b = invalidator.get_stale_files({file_b})
    assert stale_b == {file_a, file_b}
