import json
import os
import urllib.request
import urllib.error
from typing import Any, Optional, Protocol, TYPE_CHECKING, cast
from pydantic import BaseModel
from pathlib import Path

from codemapper.core.logger import get_logger
from codemapper.core.models import Symbol, SymbolType, Finding

if TYPE_CHECKING:
    from codemapper.core.graph import CodeGraph

from codemapper.llm.sandbox import run_tests_sandboxed

logger = get_logger("codemapper.llm.agent")

class LLMClientProtocol(Protocol):
    async def generate(self, system: str, prompt: str) -> str: ...

class UnifiedLLMClient:
    """
    Unified client for multiple LLM providers using standard library urllib.
    Supports OpenRouter, OpenAI, Google (via Gemini API), and Ollama.
    """
    def __init__(self, provider: str, model: str, api_key: Optional[str] = None):
        self.provider = provider.lower()
        self.model = model
        self.api_key = api_key or self._get_default_api_key()
        self.timeout = 60

    def _get_default_api_key(self) -> Optional[str]:
        keys = {
            "openrouter": "OPENROUTER_API_KEY",
            "openai": "OPENAI_API_KEY",
            "google": "GOOGLE_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY"
        }
        return os.getenv(keys.get(self.provider, ""))

    async def generate(self, system: str, prompt: str) -> str:
        # Wrap sync call for now.
        return self._generate_sync(system, prompt)

    def _generate_sync(self, system: str, prompt: str) -> str:
        if self.provider == "openrouter":
            return self._call_openai_compatible("https://openrouter.ai/api/v1/chat/completions", system, prompt)
        elif self.provider == "openai":
            return self._call_openai_compatible("https://api.openai.com/v1/chat/completions", system, prompt)
        elif self.provider == "google":
            return self._call_google(system, prompt)
        elif self.provider == "ollama":
            return self._call_ollama(system, prompt)
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")

    def _call_openai_compatible(self, url: str, system: str, prompt: str) -> str:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/google/gemini-cli"
            headers["X-Title"] = "CodeMapper"

        data = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt}
            ]
        }
        
        req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                res = json.loads(response.read().decode())
                return cast(str, res["choices"][0]["message"]["content"])
        except Exception as e:
            logger.error("LLM API call failed", provider=self.provider, error=str(e))
            raise

    def _call_google(self, system: str, prompt: str) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        data = {
            "contents": [{
                "parts": [{"text": f"System: {system}\n\nUser: {prompt}"}]
            }]
        }
        req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                res = json.loads(response.read().decode())
                return cast(str, res["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e:
            logger.error("Google LLM API call failed", error=str(e))
            raise

    def _call_ollama(self, system: str, prompt: str) -> str:
        url = "http://localhost:11434/api/generate"
        data = {
            "model": self.model,
            "prompt": f"{system}\n\n{prompt}",
            "stream": False
        }
        req = urllib.request.Request(url, data=json.dumps(data).encode())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                res = json.loads(response.read().decode())
                return cast(str, res["response"])
        except Exception as e:
            logger.error("Ollama API call failed", error=str(e))
            raise

class LogicChain(BaseModel):
    name: str
    type: str  # "entry_point_flow" | "critical_path"
    nodes: list[str]
    target_node: Optional[str] = None
    risk_score: float = 0.0

class LogicChainExtractor:
    """Extracts meaningful paths from the CodeGraph for targeted testing."""
    def __init__(self, graph: 'CodeGraph', symbols: dict[str, Symbol]):
        self.graph = graph
        self.symbols = symbols

    def extract_chains(self) -> list[LogicChain]:
        chains = []
        for qname, sym in self.symbols.items():
            if sym.symbol_type in (SymbolType.FUNCTION, SymbolType.METHOD):
                callers = self.graph.get_callers(qname)
                risk_score = float(len(callers)) + (sym.complexity / 5.0)
                
                if risk_score > 1.5:
                    chains.append(LogicChain(
                        name=f"risk_{sym.name}",
                        type="critical_path",
                        nodes=list(callers) + [qname],
                        target_node=qname,
                        risk_score=risk_score
                    ))
        
        chains.sort(key=lambda x: x.risk_score, reverse=True)
        return chains

class ContextBundleGenerator:
    """Prepares the data bundle for the LLM prompt by reading actual source code."""
    def __init__(self, symbols: dict[str, Symbol], findings: list[Finding]):
        self.symbols = symbols
        self.findings = findings
        self._file_cache: dict[Path, list[str]] = {}

    def _read_lines(self, file_path: Path) -> list[str]:
        if file_path not in self._file_cache:
            if not file_path.exists():
                return []
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                self._file_cache[file_path] = f.readlines()
        return self._file_cache[file_path]

    def _get_source_range(self, sym: Symbol) -> str:
        lines = self._read_lines(sym.file_path)
        if not lines:
            return f"# Source not available for {sym.qualified_name}"
        start = max(0, sym.line_start - 1)
        end = min(len(lines), sym.line_end)
        return "".join(lines[start:end])

    def generate(self, chain: LogicChain) -> dict[str, Any]:
        bundle: dict[str, Any] = {
            "target": chain.target_node,
            "source_code": {},
            "known_issues": []
        }
        for node_qname in chain.nodes:
            sym = self.symbols.get(node_qname)
            if sym:
                bundle["source_code"][node_qname] = self._get_source_range(sym)
        for f in self.findings:
            if f.symbol_name in chain.nodes:
                bundle["known_issues"].append({
                    "rule": f.rule_id,
                    "message": f.message,
                    "severity": f.severity.value,
                    "line": f.line
                })
        return bundle

class TestGenerationAgent:
    """Multi-turn LLM generation with sandbox validation and mutation retries."""
    __test__ = False
    
    SYSTEM_PROMPT = """You are an expert Python SDET. Your job is to write Pytest functions 
that achieve maximum branch and edge-case coverage on the provided code.
You MUST NOT mock standard library functions unless absolutely necessary.
Focus on None-safety, Boundary values, and Exception Handling blocks.
Return ONLY valid python pytest code. 
Ensure you import the necessary modules from the project.
Target code is provided with its qualified names.
"""

    def __init__(self, llm_client: LLMClientProtocol, project_root: Path, max_iterations: int = 4):
        self.llm = llm_client
        self.project_root = project_root
        self.max_iterations = max_iterations

    async def generate_tests(self, chain: LogicChain, bundle: dict[str, Any]) -> str:
        prompt = self._build_prompt(bundle)
        test_code = await self.llm.generate(self.SYSTEM_PROMPT, prompt)

        for iteration in range(self.max_iterations):
            test_code = self._extract_python_code(test_code)
            success, error_msg = self._validate_in_sandbox(test_code, chain)
            if success:
                logger.info("Test passed sandbox validation", iteration=iteration, target=chain.target_node)
                return test_code
            logger.warning("Test failed sandbox validation, asking LLM to refine", error=error_msg[:200])
            refinement_prompt = self._build_refinement_prompt(test_code, error_msg)
            test_code = await self.llm.generate(self.SYSTEM_PROMPT, refinement_prompt)
        return test_code

    def _extract_python_code(self, text: str) -> str:
        if "```python" in text:
            return text.split("```python")[1].split("```")[0].strip()
        elif "```" in text:
            return text.split("```")[1].split("```")[0].strip()
        return text.strip()

    def _validate_in_sandbox(self, test_code: str, chain: LogicChain) -> tuple[bool, str]:
        test_dir = self.project_root / ".codemapper" / "temp_tests"
        test_dir.mkdir(parents=True, exist_ok=True)
        test_file = test_dir / f"test_gen_{chain.name}.py"
        with open(test_file, "w", encoding="utf-8") as f:
            f.write(test_code)
        try:
            result = run_tests_sandboxed(test_file, self.project_root)
            if result.all_passed:
                return True, ""
            else:
                return False, result.output + (result.error or "")
        except Exception as e:
            return False, str(e)

    def _build_prompt(self, bundle: dict[str, Any]) -> str:
        sources = []
        for qname, code in bundle["source_code"].items():
            sources.append(f"### Source for {qname}:\n```python\n{code}\n```")
        issues = []
        for issue in bundle["known_issues"]:
            issues.append(f"- {issue['rule']}: {issue['message']} (Line {issue['line']}, Severity: {issue['severity']})")
        sources_md = "\n\n".join(sources)
        issues_md = "\n".join(issues) if issues else "No known issues found."
        return f"""
TARGET CODE SOURCE:
{sources_md}

KNOWN ISSUES TO TARGET:
{issues_md}

Please generate a comprehensive pytest file to test the target: {bundle['target']}.
Include imports based on the qualified names provided.
"""
    
    def _build_refinement_prompt(self, test_code: str, error_msg: str) -> str:
        return f"""
The pytest code you generated failed. 

FAILED TEST CODE:
```python
{test_code}
```

ERROR/TRACEBACK:
{error_msg}

Please fix the tests and provide the full corrected python code.
"""
