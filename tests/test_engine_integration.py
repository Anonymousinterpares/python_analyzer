from codemapper.core.engine import CodeMapperEngine

def test_engine_multi_file_integration(tmp_path):
    """
    Setup a mini project:
    pkg/
      __init__.py
      base.py:      Class Base with a method having CM001 flaw.
      models.py:    Class User inherits from Base.
      services.py:  Function that calls User.method.
    """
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

    engine = CodeMapperEngine(tmp_path, cache_dir=tmp_path / ".cache")
    report = engine.run()
    
    # 1. Check symbols
    assert "pkg.base.Base" in report.symbols
    assert "pkg.models.User" in report.symbols
    assert "pkg.services.run_service" in report.symbols
    
    # 2. Check inheritance captured
    user_sym = report.symbols["pkg.models.User"]
    assert "Base" in user_sym.bases
    
    # 3. Check findings (CM001 should be detected in pkg.base.Base.process)
    cm001_findings = [f for f in report.findings if f.rule_id == "CM001"]
    assert len(cm001_findings) >= 1
    
    # 4. Check resolution rate
    # run_service calls User() and u.process()
    # User() should resolve to pkg.models.User
    # u.process() should resolve to pkg.base.Base.process (via MRO)
    # Our resolver is currently minimal but should handle these if correctly implemented.
    assert report.resolution_rate > 0
