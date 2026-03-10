import json
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any
from codemapper.core.utils import serialize_ast_node, deserialize_ast_node

class SymbolType(Enum):
    MODULE = "module"
    CLASS = "class"
    METHOD = "method"
    FUNCTION = "function"
    GLOBAL_VAR = "global_var"
    PROPERTY = "property"

class EdgeType(Enum):
    CALLS = "calls"
    INHERITS = "inherits"
    IMPLEMENTS = "implements"
    COMPOSES = "composes"
    IMPORTS = "imports"
    OVERRIDES = "overrides"
    DECORATES = "decorates"
    INSTANTIATES = "instantiates"
    RAISES = "raises"
    CATCHES = "catches"
    YIELDS = "yields"
    CALLBACK = "callback"
    TYPE_DEPENDENCY = "type_dependency"

class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"

@dataclass(frozen=True)
class Parameter:
    name: str
    type_hint: str | None
    has_default: bool
    default_value_repr: str | None = None

@dataclass
class Symbol:
    name: str
    qualified_name: str
    symbol_type: SymbolType
    file_path: Path
    line_start: int
    line_end: int
    decorators: tuple[str, ...] = field(default_factory=tuple)
    parameters: tuple[Parameter, ...] = field(default_factory=tuple)
    bases: tuple[str, ...] = field(default_factory=tuple) # Required for MRO resolution
    return_type: str | None = None
    docstring: str | None = None
    complexity: int = 0
    is_public: bool = True
    is_abstract: bool = False
    is_static: bool = False
    is_property: bool = False
    is_async: bool = False
    ast_node: Any | None = None # Attached during parsing for rule engine

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["symbol_type"] = self.symbol_type.value
        d["file_path"] = str(self.file_path)
        d["ast_node"] = serialize_ast_node(self.ast_node)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Symbol":
        sym_type = SymbolType(d["symbol_type"])
        d["symbol_type"] = sym_type
        d["file_path"] = Path(d["file_path"])
        node_source = d.pop("ast_node", None)
        # Parameters need to be converted back from dicts if they are dicts
        d["parameters"] = tuple(Parameter(**p) if isinstance(p, dict) else p for p in d.get("parameters", ()))
        sym = cls(**d)
        sym.ast_node = deserialize_ast_node(node_source, is_module=(sym_type == SymbolType.MODULE))
        return sym

@dataclass(frozen=True)
class Finding:
    rule_id: str
    category: str
    severity: Severity
    symbol_name: str
    file_path: Path
    line: int
    message: str
    suggestion: str | None = None
    reference_url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["severity"] = self.severity.value
        d["file_path"] = str(self.file_path)
        return d

@dataclass
class RawEdge:
    source: str
    target: str
    edge_type: EdgeType
    line: int = 0
    is_resolved: bool = False
    metadata: tuple[tuple[str, Any], ...] = field(default_factory=tuple)
    ast_node: Any | None = None # Attached for resolution phase

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["edge_type"] = self.edge_type.value
        d["ast_node"] = serialize_ast_node(self.ast_node)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "RawEdge":
        d["edge_type"] = EdgeType(d["edge_type"])
        node_source = d.pop("ast_node", None)
        edge = cls(**d)
        edge.ast_node = deserialize_ast_node(node_source)
        return edge

@dataclass(frozen=True)
class ParseError:
    file_path: Path
    message: str
    line: int = 0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["file_path"] = str(self.file_path)
        return d

@dataclass
class ParseResult:
    """Output of Phase 1 — immutable-ish (unfrozen for cache population)."""
    file_path: Path
    ast_hash: str
    symbols: tuple[Symbol, ...]
    raw_edges: tuple[RawEdge, ...]
    parse_errors: tuple[ParseError, ...] = field(default_factory=tuple)
    symbols_json: str = ""
    edges_json: str = ""

    def populate_json(self) -> None:
        syms = [s.to_dict() for s in self.symbols]
        edges = [e.to_dict() for e in self.raw_edges]
        self.symbols_json = json.dumps(syms)
        self.edges_json = json.dumps(edges)

    @classmethod
    def from_json(cls, file_path: Path, ast_hash: str, symbols_json: str, edges_json: str) -> "ParseResult":
        sym_dicts = json.loads(symbols_json)
        edge_dicts = json.loads(edges_json)
        
        symbols = tuple(Symbol.from_dict(d) for d in sym_dicts)
        raw_edges = tuple(RawEdge.from_dict(d) for d in edge_dicts)
        
        return cls(
            file_path=file_path,
            ast_hash=ast_hash,
            symbols=symbols,
            raw_edges=raw_edges,
            parse_errors=(),
            symbols_json=symbols_json,
            edges_json=edges_json
        )

@dataclass(frozen=True)
class RuleFailure:
    rule_id: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass(frozen=True)
class LLMFailure:
    component: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass
class AnalysisReport:
    """Final report with explicit accounting of partial failures."""
    symbols: dict[str, Symbol]
    findings: list[Finding]
    diagrams: dict[str, str]
    
    parse_failures: list[ParseError]
    resolution_failures: list[str]
    rule_failures: list[RuleFailure]
    llm_failures: list[LLMFailure]
    
    analysis_coverage: float
    resolution_rate: float
    graph: Any | None = None
    
    @property
    def is_complete(self) -> bool:
        return len(self.parse_failures) == 0 and self.analysis_coverage >= 0.99
    
    def summary_warning(self) -> str | None:
        if self.is_complete:
            return None
        parts = []
        if self.parse_failures:
            parts.append(f"⚠️  {len(self.parse_failures)} files failed to parse")
        if self.resolution_rate < 0.8:
            parts.append(f"⚠️  Only {self.resolution_rate:.0%} of function calls could be resolved")
        return "\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbols": {q: s.to_dict() for q, s in self.symbols.items()},
            "findings": [f.to_dict() for f in self.findings],
            "diagrams": self.diagrams,
            "parse_failures": [e.to_dict() for e in self.parse_failures],
            "resolution_failures": self.resolution_failures,
            "rule_failures": [f.to_dict() for f in self.rule_failures],
            "llm_failures": [f.to_dict() for f in self.llm_failures],
            "analysis_coverage": self.analysis_coverage,
            "resolution_rate": self.resolution_rate,
            "graph": self.graph.to_dict() if self.graph and hasattr(self.graph, "to_dict") else None,
            "is_complete": self.is_complete,
            "summary_warning": self.summary_warning()
        }

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)
