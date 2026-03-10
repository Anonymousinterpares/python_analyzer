import subprocess
import sys
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from codemapper.core.logger import get_logger

logger = get_logger("codemapper.llm.sandbox")

@dataclass
class TestResult:
    all_passed: bool
    output: str
    error: Optional[str] = None
    
    @classmethod
    def from_pytest_output(cls, result: subprocess.CompletedProcess[str]) -> "TestResult":
        # Pytest exits 0 for all passing, 1 for failures
        all_passed = result.returncode == 0
        return cls(all_passed=all_passed, output=result.stdout, error=result.stderr)

def run_tests_sandboxed(test_file: Path, project_root: Path) -> TestResult:
    """
    Executes a generated test within severe containment (Linux specific implementation).
    Must drop network privileges, mount root as readonly, and force a tmpfs over /tmp.
    """
    try:
        cmd = [
            "bwrap",
            "--ro-bind", str(project_root), "/project",    # read-only source
            "--ro-bind", "/usr", "/usr",                    
            "--ro-bind", "/lib", "/lib",
            "--ro-bind", "/lib64", "/lib64",                # Often required for python runtimes
            "--ro-bind", "/bin", "/bin",
            "--tmpfs", "/tmp",                              # writable tmp
            "--unshare-net",                                # NO network
            "--unshare-pid",                                
            "--die-with-parent",                            
            "--",
            sys.executable, "-m", "pytest", str(test_file.name),
            "-v", "--tb=short", "--timeout=60"
        ]
        
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            timeout=120, 
            cwd="/project"
        )
        return TestResult.from_pytest_output(result)
        
    except FileNotFoundError:
        # Fallback if bwrap doesn't exist (MacOS/Windows development mode)
        logger.warning("bwrap not found, running UNCONTAINED pytest. NOT FOR PRODUCTION.")
        
        # On Windows, pytest collection sometimes hits permission errors on system folders
        # We'll run the test file directly as a script if it's simple enough, or use a restricted pytest call
        cmd = [
            sys.executable, "-m", "pytest", str(test_file),
            "-v", "--tb=short",
            "-p", "no:cacheprovider",
            "-p", "no:conftest",
            "--rootdir", str(project_root)
        ]
        
        env = os.environ.copy()
        env["PYTHONPATH"] = str(project_root) + os.pathsep + env.get("PYTHONPATH", "")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env, cwd=str(project_root))
        return TestResult.from_pytest_output(result)
    except subprocess.TimeoutExpired:
        return TestResult(all_passed=False, output="", error="Test Exceeded 120s timeout")
