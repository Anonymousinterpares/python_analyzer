from pathlib import Path

from codemapper.parser.adapter import PythonASTParser
from codemapper.parser.cache import CachingParser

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
