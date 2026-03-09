from codemapper.core.engine import CodeMapperEngine

def test_golden_file_circular_dependency(tmp_path):
    """
    Test that the engine handles circular imports without crashing.
    a.py -> from b import B
    b.py -> from a import A
    """
    pkg = tmp_path / "circular"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    
    (pkg / "a.py").write_text("""
from .b import B
class A:
    def use_b(self):
        return B()
""", encoding="utf-8")

    (pkg / "b.py").write_text("""
from .a import A
class B:
    def use_a(self):
        return A()
""", encoding="utf-8")

    engine = CodeMapperEngine(tmp_path, cache_dir=tmp_path / ".cache")
    report = engine.run()
    
    assert "circular.a.A" in report.symbols
    assert "circular.b.B" in report.symbols
    # Should not crash and should resolve what it can
    assert report.resolution_rate >= 0

def test_golden_file_broken_imports(tmp_path):
    """
    Test engine behavior with truly unresolved calls.
    """
    pkg = tmp_path / "broken"
    pkg.mkdir()
    
    (pkg / "main.py").write_text("""
def main():
    something() # No import, no local def
""", encoding="utf-8")

    engine = CodeMapperEngine(tmp_path, cache_dir=tmp_path / ".cache")
    report = engine.run()
    
    assert "broken.main.main" in report.symbols
    # Resolution failure should be recorded
    assert any("something" in f for f in report.resolution_failures)

def test_golden_file_complex_mro(tmp_path):
    """
    Deep inheritance and cross-file resolution.
    """
    root = tmp_path / "mro_test"
    root.mkdir()
    
    (root / "base.py").write_text("""
class GrandParent:
    def target(self): return "found"
""", encoding="utf-8")

    (root / "mid.py").write_text("""
from .base import GrandParent
class Parent(GrandParent):
    pass
""", encoding="utf-8")

    (root / "child.py").write_text("""
from .mid import Parent
class Child(Parent):
    def test(self):
        self.target()
""", encoding="utf-8")

    engine = CodeMapperEngine(tmp_path, cache_dir=tmp_path / ".cache")
    report = engine.run()
    
    assert report.symbols["mro_test.child.Child.test"]
    # Verify self.target() resolves to GrandParent.target
    edges = report.graph.get_all_edges()
    found = False
    for src, dst, etype in edges:
        if src == "mro_test.child.Child.test" and dst == "mro_test.base.GrandParent.target":
            found = True
            break
    assert found, "Failed to resolve multi-level cross-file inheritance"
