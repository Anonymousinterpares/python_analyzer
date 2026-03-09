from pathlib import Path
from codemapper.llm.sandbox import run_tests_sandboxed

def test_sandbox_executes_passing_test(tmp_path: Path):
    """Verifies that sandbox correctly reports a passing test."""
    # Use a subfolder to avoid polluting the tmp_path for other tests
    test_dir = tmp_path / "pass"
    test_dir.mkdir()
    test_file = test_dir / "test_passing_unit.py"
    test_file.write_text("def test_ok(): assert True", encoding="utf-8")
    
    result = run_tests_sandboxed(test_file, test_dir)
    if not result.all_passed:
        print(f"DEBUG OUTPUT: {result.output}")
        print(f"DEBUG ERROR: {result.error}")
    assert result.all_passed
    assert "1 passed" in result.output

def test_sandbox_executes_failing_test(tmp_path: Path):
    """Verifies that sandbox correctly reports a failing test."""
    test_dir = tmp_path / "fail"
    test_dir.mkdir()
    test_file = test_dir / "test_failing_unit.py"
    test_file.write_text("def test_fail(): assert False", encoding="utf-8")
    
    result = run_tests_sandboxed(test_file, test_dir)
    assert not result.all_passed
    assert "1 failed" in result.output
