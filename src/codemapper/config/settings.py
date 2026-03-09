import sys
from pathlib import Path
from dataclasses import dataclass
from typing import Any

if sys.version_info < (3, 11):
    import tomli as tomllib
else:
    import tomllib

class CodeMapperConfigError(Exception):
    pass

@dataclass(frozen=True)
class Config:
    phases: tuple[str, ...] = ("parse", "analyze", "diagram")
    exclude: tuple[str, ...] = ("tests/**", "vendor/**", "migrations/**", "**/*_pb2.py")
    
    # Analysis
    enabled_rules: tuple[str, ...] = ("CM*",)
    disabled_rules: tuple[str, ...] = ()
    max_severity_for_exit_code: str = "high"
    
    # Diagrams
    diagram_format: str = "mermaid"
    diagram_max_nodes: int = 200
    diagram_group_by: str = "module"
    diagram_exclude_external: bool = True
    
    # Runtime
    runtime_mode: str = "targeted"
    runtime_overhead_budget: str = "5%"
    runtime_event_buffer_size: int = 50000
    runtime_output: str = "codemapper_runtime.jsonl"
    
    # LLM
    llm_provider: str = "openrouter"
    llm_model: str = "openai/gpt-oss-120b"
    llm_max_iterations: int = 4
    llm_sandbox: str = "bwrap"
    llm_max_cost_per_run: float = 5.0

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict
        return asdict(self)
    
    @classmethod
    def load(cls, path: Path) -> "Config":
        if not path.exists():
            return cls()
        
        try:
            with open(path, "rb") as f:
                data = tomllib.load(f)
        except Exception as e:
            raise CodeMapperConfigError(f"Failed to parse {path}: {e}")
            
        cm_data = data.get("codemapper", {})
        analysis = cm_data.get("analysis", {})
        diagrams = cm_data.get("diagrams", {})
        runtime = cm_data.get("runtime", {})
        llm = cm_data.get("llm", {})

        return cls(
            phases=tuple(cm_data.get("phases", cls.phases)),
            exclude=tuple(cm_data.get("exclude", cls.exclude)),
            
            enabled_rules=tuple(analysis.get("enabled_rules", cls.enabled_rules)),
            disabled_rules=tuple(analysis.get("disabled_rules", cls.disabled_rules)),
            max_severity_for_exit_code=analysis.get("max_severity_for_exit_code", cls.max_severity_for_exit_code),
            
            diagram_format=diagrams.get("format", cls.diagram_format),
            diagram_max_nodes=diagrams.get("max_nodes", cls.diagram_max_nodes),
            diagram_group_by=diagrams.get("group_by", cls.diagram_group_by),
            diagram_exclude_external=diagrams.get("exclude_external", cls.diagram_exclude_external),
            
            runtime_mode=runtime.get("mode", cls.runtime_mode),
            runtime_overhead_budget=runtime.get("overhead_budget", cls.runtime_overhead_budget),
            runtime_event_buffer_size=runtime.get("event_buffer_size", cls.runtime_event_buffer_size),
            runtime_output=runtime.get("output", cls.runtime_output),
            
            llm_provider=llm.get("provider", cls.llm_provider),
            llm_model=llm.get("model", cls.llm_model),
            llm_max_iterations=llm.get("max_iterations", cls.llm_max_iterations),
            llm_sandbox=llm.get("sandbox", cls.llm_sandbox),
            llm_max_cost_per_run=float(llm.get("max_cost_per_run", cls.llm_max_cost_per_run))
        )
