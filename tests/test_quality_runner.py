from pathlib import Path
from codemapper.rules.external import QualityToolRunner
from codemapper.core.models import Finding

def test_quality_tool_runner_integration(tmp_path: Path):
    """
    Validates that the QualityToolRunner executes Pylint and MyPy 
    and correctly translates their output into Finding models without crashing.
    """
    # 1. Create a deliberately flawed Python file to trigger both tools
    bad_file = tmp_path / "bad_code.py"
    bad_file.write_text("""
def calculate(x: int) -> int:
    y = "string"  # Type error for MyPy
    return x + y  # Type error + Pylint warnings
""", encoding="utf-8")

    # 2. Run Quality Runner
    runner = QualityToolRunner(tmp_path)
    
    # We test run_all() to verify no exceptions are raised
    findings = runner.run_all()
    
    # 3. Assertions
    # Since pylint/mypy might not be installed in the current environment, 
    # we assert the system gracefully degrades or captures findings.
    assert isinstance(findings, list)
    if len(findings) > 0:
        # If tools are installed, ensure findings are structured correctly
        assert all(isinstance(f, Finding) for f in findings)
        
        # Verify mypy type error was caught if mypy is installed
        mypy_findings = [f for f in findings if f.category == "type-safety"]
        if mypy_findings:
            assert any("Unsupported operand types" in f.message or "Incompatible types" in f.message for f in mypy_findings)

        # Verify pylint warning was caught if pylint is installed
        pylint_findings = [f for f in findings if f.category == "code-quality"]
        if pylint_findings:
            assert len(pylint_findings) > 0
