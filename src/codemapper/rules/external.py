import json
import subprocess
from pathlib import Path

from codemapper.core.models import Finding, Severity
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.rules.external")

class QualityToolRunner:
    """
    Adapter for integrating industry-standard static analysis tools into the CodeMapper pipeline.
    Parses output from pylint and mypy to generate native Finding objects.
    """
    def __init__(self, project_root: Path):
        self.project_root = project_root

    def _map_pylint_severity(self, type_str: str) -> Severity:
        mapping = {
            "error": Severity.CRITICAL,
            "fatal": Severity.CRITICAL,
            "warning": Severity.HIGH,
            "refactor": Severity.MEDIUM,
            "convention": Severity.LOW
        }
        return mapping.get(type_str.lower(), Severity.INFO)

    def run_pylint(self) -> list[Finding]:
        logger.info("Running Pylint integration...")
        try:
            # We enforce JSON output to ensure reliable parsing instead of regex fragility
            result = subprocess.run(
                ["pylint", str(self.project_root), "--output-format=json"],
                capture_output=True,
                text=True,
                cwd=str(self.project_root)
            )
            
            if not result.stdout.strip():
                return []
                
            issues = json.loads(result.stdout)
            findings = []
            for issue in issues:
                findings.append(Finding(
                    rule_id=issue.get("message-id", "pylint-unknown"),
                    category="code-quality",
                    severity=self._map_pylint_severity(issue.get("type", "")),
                    symbol_name=issue.get("obj", "unknown"),
                    file_path=Path(issue.get("path", "")),
                    line=issue.get("line", 0),
                    message=issue.get("message", "")
                ))
            return findings
        except FileNotFoundError:
            logger.warning("Pylint not found in environment, skipping.")
            return []
        except Exception as e:
            logger.error("Pylint execution crashed", error=str(e))
            return []

    def run_mypy(self) -> list[Finding]:
        logger.info("Running MyPy integration...")
        try:
            # Enforce clean text output for regex-free line splitting
            result = subprocess.run(
                ["mypy", str(self.project_root), "--show-error-codes", "--no-error-summary"],
                capture_output=True,
                text=True,
                cwd=str(self.project_root)
            )
            findings = []
            for line in result.stdout.splitlines():
                line = line.strip()
                if not line or line.startswith("Success"):
                    continue
                    
                # Standard format: file.py:line:col: severity: message [error-code]
                parts = line.split(":", 3)
                if len(parts) >= 4:
                    file_path, line_no, _col, msg_part = parts
                    msg_part = msg_part.strip()
                    
                    rule_id = "mypy-type-error"
                    if "[" in msg_part and msg_part.endswith("]"):
                        rule_id = msg_part.split("[")[-1].rstrip("]")
                        msg_part = msg_part.rsplit("[", 1)[0].strip()
                        
                    severity = Severity.HIGH if msg_part.lower().startswith("error:") else Severity.MEDIUM
                        
                    findings.append(Finding(
                        rule_id=rule_id,
                        category="type-safety",
                        severity=severity,
                        symbol_name="type_check",
                        file_path=Path(file_path),
                        line=int(line_no) if line_no.isdigit() else 0,
                        message=msg_part.replace("error: ", "").replace("note: ", "")
                    ))
            return findings
        except FileNotFoundError:
            logger.warning("MyPy not found in environment, skipping.")
            return []
        except Exception as e:
            logger.error("MyPy execution crashed", error=str(e))
            return []

    def run_all(self) -> list[Finding]:
        """Runs all configured quality tools and aggregates their findings."""
        findings = []
        findings.extend(self.run_pylint())
        findings.extend(self.run_mypy())
        return findings
