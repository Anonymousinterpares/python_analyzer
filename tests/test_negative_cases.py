import pytest
from pathlib import Path
from codemapper.core.engine import CodeMapperEngine
from codemapper.config.settings import Config, CodeMapperConfigError

def test_negative_malformed_config(tmp_path):
    config_file = tmp_path / ".codemapper.toml"
    config_file.write_text("invalid = { toml", encoding="utf-8")
    
    with pytest.raises(CodeMapperConfigError) as excinfo:
        Config.load(config_file)
    assert "Failed to parse" in str(excinfo.value)

def test_negative_syntax_error_in_source(tmp_path):
    """
    Ensure the engine doesn't crash on syntax errors, but reports them.
    """
    (tmp_path / "bad.py").write_text("if True:", encoding="utf-8") # Missing indent/body
    
    engine = CodeMapperEngine(tmp_path, cache_dir=tmp_path / ".cache")
    report = engine.run()
    
    assert len(report.parse_failures) >= 1
    assert any("bad.py" in str(err.file_path) for err in report.parse_failures)
    # The rest of the project should still be analyzed if there were other files
    assert report.analysis_coverage < 1.0

def test_negative_nonexistent_project_root():
    """
    Engine should handle non-existent project root gracefully (e.g. empty results or error).
    """
    non_existent = Path("/tmp/definitely_does_not_exist_12345")
    engine = CodeMapperEngine(non_existent, cache_dir=non_existent / ".cache")
    
    # Discovery will find 0 files
    report = engine.run()
    assert len(report.symbols) == 0
    assert report.analysis_coverage == 1.0 # 0/0 is 1.0 in our engine's current logic (max(len(files), 1))

def test_negative_empty_file(tmp_path):
    """
    Empty files should be handled without errors.
    """
    (tmp_path / "empty.py").write_text("", encoding="utf-8")
    
    engine = CodeMapperEngine(tmp_path, cache_dir=tmp_path / ".cache")
    report = engine.run()
    
    assert "empty" in report.symbols # Module symbol should still exist
    assert len(report.parse_failures) == 0
