Comprehensive Analysis: The "Code Mapper" Concept
1. Executive Summary
No single tool today does all of what you describe in a unified pipeline. However, most of the individual capabilities exist in fragmented tools. The real opportunity is an orchestrator that combines AST parsing, static analysis, call-graph resolution, edge-case heuristics, quality checks, and diagram generation into one coherent report.

2. What Already Exists (The Landscape)
2.1 Structure / Relationship Mapping
Tool	What it does	Limitation
Pyreverse (part of Pylint)	Generates UML class/package diagrams	No call-graph, no edge-case detection
Pydeps	Module-level dependency graphs	No function/method-level granularity
code2flow	Converts Python to flowcharts	Single-function scope only
pyflowchart	AST → flowchart (Mermaid support!)	Single-function, no cross-referencing
pycallgraph / pyan	Call-graph generation	Runtime-based (pycallgraph) or limited static (pyan)
Understand (SciTools)	Deep structural analysis + visualization	Expensive commercial, not Mermaid-native
Sourcetrail (discontinued)	Interactive code explorer with graphs	Dead project, C/C++/Java/Python
Dependency Cruiser	Dependency graphs (JS-focused)	Not Python
2.2 Edge-Case / Defect Detection
Tool	What it does	Limitation
Pylint	Broad static analysis + some logic checks	No visual mapping
MyPy / Pyright	Type-checking → catches None misuse, wrong types	Only type-related edges
Bandit	Security-focused flaw detection	No structural mapping
Vulture	Dead code detection	No visualization
Crosshair	Symbolic execution for Python contracts	Experimental, slow on large codebases
Hypothesis	Property-based test generation	Requires test harness, not static
Deal	Design-by-contract with pre/post conditions	Must annotate code first
Semgrep	Pattern-based bug/vulnerability detection	Rule-based, needs config
2.3 Code Quality Metrics
Tool	What it does
Radon	Cyclomatic complexity, Halstead metrics, maintainability index
Flake8	Style + logical linting
SonarQube	Comprehensive quality gate (bugs, smells, coverage, duplication)
Codacy / CodeClimate	Hosted quality dashboards
Wily	Tracks complexity over time (git history)
Xenon	Complexity threshold enforcement
2.4 Visualization / Diagramming
Tool	Output format
Graphviz	DOT → SVG/PNG
Mermaid	Markdown-embeddable diagrams
PlantUML	UML standard diagrams
D2	Modern declarative diagrams
2.5 The Gap
text

What you described:
  ✅ Parse entire application         → ast module, Pyreverse
  ✅ Map classes/methods/functions     → Pyreverse, pyan
  ✅ Show linkages / call-graphs       → pyan, pycallgraph
  ⚠️  Detect edge-case holes           → Partial (MyPy + Pylint + Crosshair)
  ✅ Generate Mermaid/Visio diagrams   → pyflowchart, custom Mermaid gen
  ✅ Code quality checks               → Radon, Pylint, Flake8, Bandit
  ❌ UNIFIED PIPELINE + SINGLE REPORT  → DOES NOT EXIST
3. Proposed Architecture: "CodeMapper"
3.1 High-Level Pipeline
text

┌─────────────────────────────────────────────────────────────────┐
│                        INPUT                                     │
│   Python project directory / Git repo / single file              │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│  PHASE 1: PARSING & EXTRACTION                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │ AST Parsing  │  │ Import       │  │ Decorator / Meta      │ │
│  │ (ast module) │  │ Resolution   │  │ Analysis              │ │
│  └──────┬───────┘  └──────┬───────┘  └──────────┬─────────────┘ │
│         └─────────────────┴─────────────────────┘               │
│                           │                                      │
│                    Symbol Table                                   │
│         (every class, function, method, global,                  │
│          constant, type alias — with file:line)                  │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│  PHASE 2: RELATIONSHIP MAPPING                                   │
│  ┌────────────────┐ ┌──────────────┐ ┌────────────────────────┐ │
│  │ Call Graph     │ │ Inheritance  │ │ Data Flow / Taint     │ │
│  │ (who calls     │ │ & Composition│ │ Analysis              │ │
│  │  whom)         │ │ Hierarchy    │ │ (var origins/sinks)   │ │
│  └────────┬───────┘ └──────┬───────┘ └──────────┬─────────────┘ │
│           └────────────────┴─────────────────────┘               │
│                           │                                      │
│               Relationship Graph (NetworkX DAG)                  │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│  PHASE 3: EDGE-CASE & HOLE DETECTION                            │
│  ┌────────────────┐ ┌────────────────┐ ┌──────────────────────┐ │
│  │ Missing Error  │ │ Unguarded     │ │ Boundary Condition   │ │
│  │ Handling       │ │ None/Type     │ │ Heuristics           │ │
│  │ Detection      │ │ Returns       │ │                      │ │
│  └────────────────┘ └────────────────┘ └──────────────────────┘ │
│  ┌────────────────┐ ┌────────────────┐ ┌──────────────────────┐ │
│  │ Dead/Unreachable│ │ Missing      │ │ Concurrency /        │ │
│  │ Code Paths     │ │ Default Cases│ │ Race Conditions      │ │
│  └────────────────┘ └────────────────┘ └──────────────────────┘ │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│  PHASE 4: QUALITY ANALYSIS (delegates to existing tools)         │
│  ┌─────────┐ ┌───────┐ ┌──────┐ ┌───────┐ ┌──────┐ ┌────────┐ │
│  │ Pylint  │ │ MyPy  │ │Radon │ │Bandit │ │Vulture│ │Coverage│ │
│  └─────────┘ └───────┘ └──────┘ └───────┘ └──────┘ └────────┘ │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│  PHASE 5: REPORT & VISUALIZATION                                 │
│  ┌──────────────┐ ┌──────────────┐ ┌───────────────────────────┐│
│  │ Mermaid      │ │ Interactive  │ │ PDF/HTML Summary Report  ││
│  │ Diagrams     │ │ HTML Graph   │ │ with Severity Ranking    ││
│  │ (class, call,│ │ (D3.js /     │ │                          ││
│  │  sequence)   │ │  Cytoscape)  │ │                          ││
│  └──────────────┘ └──────────────┘ └───────────────────────────┘│
└──────────────────────────────────────────────────────────────────┘
3.2 Phase-by-Phase Deep Dive
PHASE 1: Parsing & Extraction
The foundation. Uses Python's ast module (or astroid from Pylint for richer inference).

Python

# Core data structures extracted:
@dataclass
class Symbol:
    name: str
    qualified_name: str          # e.g., "myapp.services.user.UserService.get_by_id"
    symbol_type: SymbolType      # CLASS, METHOD, FUNCTION, MODULE, GLOBAL_VAR
    file_path: Path
    line_start: int
    line_end: int
    decorators: list[str]
    parameters: list[Parameter]  # name, type_hint, default_value
    return_type: str | None
    docstring: str | None
    complexity: int              # cyclomatic (computed later)
    is_public: bool
    is_abstract: bool
    is_static: bool
    is_property: bool

@dataclass
class Parameter:
    name: str
    type_hint: str | None
    has_default: bool
    default_value: Any

# What the parser captures:
# - Every class (with bases, metaclass, decorators)
# - Every method (with self/cls distinction, static, abstract, property)
# - Every standalone function
# - Every module-level variable / constant
# - Every import (absolute and relative, with aliases)
# - Nested classes and closures
# - Lambda expressions
# - Comprehension scopes
Challenge: Dynamic features. Python allows:

Python

# These are HARD to statically resolve:
handler = getattr(module, f"handle_{event_type}")  # dynamic dispatch
cls = type("DynClass", (Base,), {"method": lambda self: ...})  # dynamic class
plugin_map[name]()  # dict-based dispatch
Strategy: Flag dynamic dispatch sites as "unresolved edges" in the graph with a warning, rather than silently ignoring them.

PHASE 2: Relationship Mapping
This builds a multi-layer graph where nodes are Symbols and edges are typed relationships:

Python

class EdgeType(Enum):
    CALLS           = "calls"           # function A calls function B
    INHERITS        = "inherits"        # class A extends class B
    IMPLEMENTS      = "implements"      # class A implements abstract methods of B
    COMPOSES        = "composes"        # class A has attribute of type B
    IMPORTS         = "imports"         # module A imports from module B
    OVERRIDES       = "overrides"       # method A overrides method B
    DECORATES       = "decorates"       # decorator applied to function
    INSTANTIATES    = "instantiates"    # function A creates instance of class B
    RAISES          = "raises"          # function A raises exception X
    CATCHES         = "catches"         # function A catches exception X
    YIELDS          = "yields"          # generator relationship
    CALLBACK        = "callback"        # function passed as argument
    TYPE_DEPENDENCY = "type_dependency" # type hint references
Sub-analyses:

a) Call Graph Construction (Static)

text

Using AST visitor:
- Direct calls:          foo()                → CALLS edge
- Method calls:          self.bar()           → CALLS edge (resolved via class)
- Chained calls:         obj.get().process()  → CALLS chain
- Super calls:           super().method()     → CALLS to parent
- Callback passing:      map(func, items)     → CALLBACK edge
- Decorator invocation:  @retry(3)            → CALLS + DECORATES
b) Inheritance Tree

text

class Animal:           # root
class Dog(Animal):      # INHERITS → Animal
class GuideDog(Dog):    # INHERITS → Dog
class ServiceMixin:     # standalone
class TherapyDog(Dog, ServiceMixin):  # multiple INHERITS edges
c) Composition / Aggregation Detection

Python

class OrderService:
    def __init__(self):
        self.repo = OrderRepository()      # COMPOSES → OrderRepository
        self.validator = OrderValidator()   # COMPOSES → OrderValidator
        self.logger = logging.getLogger()   # COMPOSES → Logger (external)
d) Data Flow Tracking (Simplified Taint Analysis)

text

Track where function return values GO:
  result = service.fetch(id)     # origin: service.fetch
  processed = transform(result)  # tainted by: service.fetch
  return processed               # propagated to caller

Purpose: Understand which functions' failures cascade WHERE
PHASE 3: Edge-Case & Hole Detection (The Novel Part)
This is where the most value is created. Most existing tools do parts of this, but none unify them or correlate findings with the relationship graph.

Detection Categories:

text

┌─────────────────────────────────────────────────────────────────┐
│  CATEGORY 1: ERROR HANDLING GAPS                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1a. Unprotected I/O operations                                 │
│      - File open/read/write without try/except                  │
│      - Network calls (requests, urllib) without timeout/except  │
│      - Database queries without exception handling              │
│                                                                  │
│  1b. Bare except / overly broad except                          │
│      - except:                    ← catches SystemExit!         │
│      - except Exception:          ← swallows everything         │
│      - except Exception as e:     ← but 'e' never logged       │
│                                                                  │
│  1c. Exception swallowing                                       │
│      try: ... except SomeError: pass  ← silent failure         │
│                                                                  │
│  1d. Inconsistent error handling                                │
│      - Function A handles ValueError from parse()              │
│      - Function B calls same parse() but doesn't               │
│      → Cross-reference call graph with exception edges          │
│                                                                  │
│  1e. Missing exception propagation documentation                │
│      - Function raises but no docstring/type hint mentions it   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  CATEGORY 2: NONE / NULL SAFETY                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  2a. Functions that CAN return None but callers don't check     │
│      def find_user(id) -> User | None:  ...                     │
│      user = find_user(id)                                       │
│      user.name  ← potential AttributeError                      │
│                                                                  │
│  2b. Optional parameters used without None guards               │
│      def process(data, transformer=None):                       │
│          transformer.apply(data)  ← boom if None                │
│                                                                  │
│  2c. Dictionary .get() results used directly                    │
│      value = config.get("key")                                  │
│      value.strip()  ← None has no .strip()                      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  CATEGORY 3: INPUT VALIDATION GAPS                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  3a. Public API functions without input validation              │
│      - No type checks on untyped parameters                     │
│      - No range/length/format validation                        │
│      - No empty collection checks                               │
│                                                                  │
│  3b. Boundary conditions                                        │
│      - Division without zero-check                              │
│      - Index access without bounds check                        │
│      - Substring/slice without length check                     │
│                                                                  │
│  3c. Type coercion dangers                                      │
│      - int() without ValueError handling                        │
│      - float() on user input                                    │
│      - json.loads() without JSONDecodeError handling            │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  CATEGORY 4: CONTROL FLOW GAPS                                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  4a. Missing else / default branches                            │
│      if x == "a": ...                                           │
│      elif x == "b": ...                                         │
│      # ← What if x == "c"?                                     │
│                                                                  │
│  4b. Match/case without wildcard                                │
│      match status:                                              │
│          case "active": ...                                     │
│          case "inactive": ...                                   │
│          # ← no case _: handler                                 │
│                                                                  │
│  4c. Empty collection iteration assumptions                     │
│      results = fetch_all()                                      │
│      best = results[0]  ← IndexError if empty                  │
│                                                                  │
│  4d. Loop invariant violations                                  │
│      - while loops without guaranteed termination               │
│      - Recursion without base case                              │
│      - Recursion depth not bounded                              │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  CATEGORY 5: CONCURRENCY / STATE ISSUES                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  5a. Shared mutable state without locks                         │
│  5b. async functions called without await                       │
│  5c. Thread-unsafe singleton patterns                           │
│  5d. File handles / connections not properly closed             │
│      (no context manager / no finally)                          │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  CATEGORY 6: STRUCTURAL SMELLS (via graph analysis)             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  6a. God classes (too many methods, too many dependencies)      │
│  6b. Circular dependencies (import cycles)                      │
│  6c. Orphan code (functions never called by anything)           │
│  6d. Deep nesting (call chains > N deep)                        │
│  6e. Fan-in/fan-out anomalies                                   │
│      - Function called by 50 others → high blast radius         │
│      - Function calling 20 others → doing too much              │
│  6f. Unstable abstractions (concrete classes with many deps)    │
│  6g. Missing abstraction (duplicate parameter signatures)       │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
PHASE 4: Quality Analysis (Delegated)
Rather than re-invent, orchestrate existing best-in-class tools:

Python

QUALITY_PIPELINE = {
    "linting":      ["pylint", "flake8", "ruff"],        # pick one or combine
    "type_safety":  ["mypy", "pyright"],
    "security":     ["bandit", "semgrep", "safety"],
    "complexity":   ["radon", "xenon"],
    "dead_code":    ["vulture"],
    "formatting":   ["black --check", "isort --check"],
    "docstrings":   ["pydocstyle", "interrogate"],
    "testing":      ["pytest --co -q", "coverage report"],
    "dependencies": ["pip-audit", "safety check"],
}

# Each tool's output is normalized into a common finding format:
@dataclass
class QualityFinding:
    tool: str
    severity: Severity          # CRITICAL, HIGH, MEDIUM, LOW, INFO
    category: str               # security, complexity, style, ...
    file_path: Path
    line: int
    symbol: str | None          # linked to our symbol table
    message: str
    suggestion: str | None
    reference_url: str | None
PHASE 5: Report & Visualization
5a. Mermaid Diagram Generation

Python

# Auto-generated outputs:

# 1. CLASS DIAGRAM
def generate_class_diagram(symbols, edges) -> str:
    """
    classDiagram
        class UserService {
            -UserRepository repo
            -EmailService email_svc
            +get_user(id: int) User
            +create_user(data: dict) User
            +delete_user(id: int) bool
        }
        class UserRepository {
            -Session db
            +find_by_id(id: int) User | None
            +save(user: User) User
        }
        UserService --> UserRepository : composes
        UserService --> EmailService : composes
        UserRepository ..|> BaseRepository : implements
    """

# 2. CALL GRAPH (function-level)
def generate_call_graph(symbols, edges) -> str:
    """
    graph LR
        main --> parse_args
        main --> load_config
        main --> run_server
        run_server --> init_db
        run_server --> register_routes
        register_routes --> user_router
        register_routes --> order_router
        user_router --> UserService.get_user
        UserService.get_user --> UserRepository.find_by_id
        UserService.get_user --> Cache.get
        
        style UserRepository.find_by_id fill:#ff6b6b
        %% RED = unhandled None return detected
    """

# 3. MODULE DEPENDENCY GRAPH
def generate_module_graph(modules, imports) -> str:
    """
    graph TD
        subgraph API Layer
            routes
            middleware  
        end
        subgraph Service Layer
            user_service
            order_service
        end
        subgraph Data Layer
            repositories
            models
        end
        routes --> user_service
        routes --> order_service
        user_service --> repositories
        order_service --> repositories
        repositories --> models
        
        middleware -.-> user_service
        %% dotted = potential circular concern
    """

# 4. SEQUENCE DIAGRAMS (for key flows)
def generate_sequence_diagram(call_chain) -> str:
    """
    sequenceDiagram
        participant C as Client
        participant R as Router
        participant S as UserService
        participant V as Validator
        participant DB as Repository
        
        C->>R: POST /users
        R->>S: create_user(data)
        S->>V: validate(data)
        V-->>S: ValidationResult
        alt validation failed
            S-->>R: raise ValidationError
            R-->>C: 400 Bad Request
        else validation passed
            S->>DB: save(user)
            DB-->>S: User
            S-->>R: User
            R-->>C: 201 Created
        end
    """

# 5. RISK HEATMAP
# Color-code nodes by composite risk score:
#   risk = (complexity * 0.3) + (missing_error_handling * 0.3) + 
#          (fan_in * 0.2) + (no_tests * 0.2)
5b. HTML Report Structure

text

report/
├── index.html                    # Dashboard with summary metrics
├── diagrams/
│   ├── class_diagram.mmd         # Mermaid source
│   ├── call_graph.mmd
│   ├── module_deps.mmd
│   ├── sequence_diagrams/
│   │   ├── user_creation_flow.mmd
│   │   └── order_processing_flow.mmd
│   └── rendered/                 # SVG/PNG pre-rendered versions
├── findings/
│   ├── edge_cases.json           # All detected gaps
│   ├── quality.json              # Aggregated tool results
│   └── metrics.json              # Complexity, coverage, etc.
├── symbols/
│   └── symbol_table.json         # Full symbol index
└── assets/
    └── interactive_graph.html    # D3.js / Cytoscape interactive explorer
5c. Dashboard Metrics

text

╔══════════════════════════════════════════════════════════════╗
║                    CODEMAPPER REPORT                         ║
║                    myapp v2.3.1                               ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  📊 STRUCTURE          │  ⚠️  FINDINGS          │  📈 QUALITY║
║  ──────────────────    │  ──────────────────    │  ───────── ║
║  Modules:        47    │  Critical:        3    │  Score: B+ ║
║  Classes:        83    │  High:           12    │            ║
║  Functions:     312    │  Medium:         34    │  Complex-  ║
║  Methods:       487    │  Low:            67    │  ity: 4.2  ║
║  Lines of Code: 18.4K  │                        │  avg CC    ║
║                        │  Edge-case gaps: 28    │            ║
║  Deepest call          │  Missing error         │  Type hint ║
║  chain: 11 levels      │  handlers: 15         │  coverage: ║
║                        │  Unguarded None: 9    │  67%       ║
║  Circular deps: 2      │  Dead code: 4 funcs   │            ║
║                        │                        │  Doc cov:  ║
║                        │                        │  43%       ║
╚══════════════════════════════════════════════════════════════╝
4. Implementation Sketch
4.1 Core Engine (Proof of Concept)
Python

# codemapper/engine.py

import ast
import json
from pathlib import Path
from dataclasses import dataclass, field
from enum import Enum
from typing import Generator
import networkx as nx


class SymbolType(Enum):
    MODULE = "module"
    CLASS = "class"
    METHOD = "method"
    FUNCTION = "function"
    GLOBAL_VAR = "global_var"


class EdgeType(Enum):
    CALLS = "calls"
    INHERITS = "inherits"
    COMPOSES = "composes"
    IMPORTS = "imports"
    RAISES = "raises"
    CATCHES = "catches"
    INSTANTIATES = "instantiates"
    OVERRIDES = "overrides"


class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


@dataclass
class Symbol:
    name: str
    qualified_name: str
    symbol_type: SymbolType
    file_path: str
    line_start: int
    line_end: int
    parameters: list[dict] = field(default_factory=list)
    return_annotation: str | None = None
    docstring: str | None = None
    decorators: list[str] = field(default_factory=list)
    complexity: int = 0


@dataclass
class Finding:
    category: str
    severity: Severity
    symbol_name: str
    file_path: str
    line: int
    message: str
    suggestion: str = ""


class CodeMapperVisitor(ast.NodeVisitor):
    """
    Walks the AST of each file, extracting symbols and relationships.
    """

    def __init__(self, file_path: str, module_name: str):
        self.file_path = file_path
        self.module_name = module_name
        self.symbols: list[Symbol] = []
        self.edges: list[tuple[str, str, EdgeType]] = []
        self.findings: list[Finding] = []
        self._scope_stack: list[str] = [module_name]

    @property
    def _current_scope(self) -> str:
        return ".".join(self._scope_stack)

    def visit_ClassDef(self, node: ast.ClassDef):
        qualified = f"{self._current_scope}.{node.name}"
        self.symbols.append(Symbol(
            name=node.name,
            qualified_name=qualified,
            symbol_type=SymbolType.CLASS,
            file_path=self.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            decorators=[self._decorator_name(d) for d in node.decorator_list],
            docstring=ast.get_docstring(node),
        ))

        # Inheritance edges
        for base in node.bases:
            base_name = self._resolve_name(base)
            if base_name:
                self.edges.append((qualified, base_name, EdgeType.INHERITS))

        self._scope_stack.append(node.name)
        self.generic_visit(node)
        self._scope_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef):
        is_method = len(self._scope_stack) > 1  # inside a class
        qualified = f"{self._current_scope}.{node.name}"

        params = []
        for arg in node.args.args:
            if arg.arg == "self" or arg.arg == "cls":
                continue
            params.append({
                "name": arg.arg,
                "type_hint": ast.unparse(arg.annotation) if arg.annotation else None,
            })

        self.symbols.append(Symbol(
            name=node.name,
            qualified_name=qualified,
            symbol_type=SymbolType.METHOD if is_method else SymbolType.FUNCTION,
            file_path=self.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            parameters=params,
            return_annotation=(
                ast.unparse(node.returns) if node.returns else None
            ),
            decorators=[self._decorator_name(d) for d in node.decorator_list],
            docstring=ast.get_docstring(node),
        ))

        # --- EDGE-CASE DETECTION WITHIN FUNCTION ---
        self._check_function_edge_cases(node, qualified)

        self._scope_stack.append(node.name)
        # Extract calls made within this function
        self._extract_calls(node, qualified)
        self.generic_visit(node)
        self._scope_stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef  # handle async too

    def _extract_calls(self, func_node: ast.FunctionDef, caller: str):
        """Walk function body to find all Call nodes."""
        for node in ast.walk(func_node):
            if isinstance(node, ast.Call):
                callee = self._resolve_name(node.func)
                if callee:
                    self.edges.append((caller, callee, EdgeType.CALLS))

            # Detect raise statements
            if isinstance(node, ast.Raise) and node.exc:
                exc_name = self._resolve_name(node.exc)
                if exc_name:
                    self.edges.append((caller, exc_name, EdgeType.RAISES))

    def _check_function_edge_cases(self, node: ast.FunctionDef, qualified: str):
        """Heuristic checks for common edge-case gaps."""
        body_source = ast.dump(node)

        # CHECK: Function can return None implicitly
        returns = [n for n in ast.walk(node) if isinstance(n, ast.Return)]
        has_implicit_none = any(r.value is None for r in returns)
        has_explicit_return = any(r.value is not None for r in returns)

        if has_implicit_none and has_explicit_return:
            self.findings.append(Finding(
                category="none_safety",
                severity=Severity.MEDIUM,
                symbol_name=qualified,
                file_path=self.file_path,
                line=node.lineno,
                message=(
                    f"Function '{node.name}' has mixed return paths — "
                    f"some return a value, some return None implicitly"
                ),
                suggestion=(
                    "Add explicit return type '-> X | None' and "
                    "ensure callers handle None"
                ),
            ))

        # CHECK: Division without zero guard
        for child in ast.walk(node):
            if isinstance(child, ast.BinOp) and isinstance(child.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                # Simplistic: flag if denominator is a Name (variable) 
                # and no zero check found nearby
                self.findings.append(Finding(
                    category="boundary_condition",
                    severity=Severity.LOW,
                    symbol_name=qualified,
                    file_path=self.file_path,
                    line=child.lineno,
                    message="Division operation — ensure denominator cannot be zero",
                    suggestion="Add a zero-check or handle ZeroDivisionError",
                ))

        # CHECK: Bare except
        for child in ast.walk(node):
            if isinstance(child, ast.ExceptHandler):
                if child.type is None:
                    self.findings.append(Finding(
                        category="error_handling",
                        severity=Severity.HIGH,
                        symbol_name=qualified,
                        file_path=self.file_path,
                        line=child.lineno,
                        message="Bare 'except:' catches all exceptions including SystemExit and KeyboardInterrupt",
                        suggestion="Use 'except Exception:' at minimum, or catch specific exceptions",
                    ))

        # CHECK: if/elif without else
        for child in ast.walk(node):
            if isinstance(child, ast.If):
                # Has elif but no else
                if child.orelse and isinstance(child.orelse[0], ast.If):
                    # This is an elif chain — check if terminal has else
                    terminal = child
                    while terminal.orelse and isinstance(terminal.orelse[0], ast.If):
                        terminal = terminal.orelse[0]
                    if not terminal.orelse:
                        self.findings.append(Finding(
                            category="control_flow",
                            severity=Severity.LOW,
                            symbol_name=qualified,
                            file_path=self.file_path,
                            line=child.lineno,
                            message="if/elif chain without final 'else' clause",
                            suggestion=(
                                "Add 'else' to handle unexpected values, "
                                "or add a comment explaining why it's unnecessary"
                            ),
                        ))

    def _resolve_name(self, node) -> str | None:
        """Attempt to resolve a call/reference to a dotted name."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            parent = self._resolve_name(node.value)
            if parent:
                return f"{parent}.{node.attr}"
        elif isinstance(node, ast.Call):
            return self._resolve_name(node.func)
        return None

    def _decorator_name(self, node) -> str:
        return self._resolve_name(node) or ast.unparse(node)


class CodeMapper:
    """
    Main orchestrator that processes an entire project.
    """

    def __init__(self, project_root: str):
        self.root = Path(project_root)
        self.graph = nx.DiGraph()
        self.symbols: dict[str, Symbol] = {}
        self.findings: list[Finding] = []

    def scan(self):
        """Scan all Python files in the project."""
        for py_file in self.root.rglob("*.py"):
            rel = py_file.relative_to(self.root)
            module_name = str(rel.with_suffix("")).replace("/", ".").replace("\\", ".")
            
            source = py_file.read_text(encoding="utf-8", errors="replace")
            try:
                tree = ast.parse(source, filename=str(py_file))
            except SyntaxError as e:
                self.findings.append(Finding(
                    category="parse_error",
                    severity=Severity.CRITICAL,
                    symbol_name=module_name,
                    file_path=str(py_file),
                    line=e.lineno or 0,
                    message=f"Syntax error: {e.msg}",
                ))
                continue

            visitor = CodeMapperVisitor(str(py_file), module_name)
            visitor.visit(tree)

            for sym in visitor.symbols:
                self.symbols[sym.qualified_name] = sym
                self.graph.add_node(sym.qualified_name, **{
                    "type": sym.symbol_type.value,
                    "file": sym.file_path,
                    "line": sym.line_start,
                })

            for src, dst, edge_type in visitor.edges:
                self.graph.add_edge(src, dst, relationship=edge_type.value)

            self.findings.extend(visitor.findings)

    def detect_circular_dependencies(self):
        """Find circular import / call chains."""
        cycles = list(nx.simple_cycles(self.graph))
        for cycle in cycles[:20]:  # limit report size
            self.findings.append(Finding(
                category="circular_dependency",
                severity=Severity.HIGH,
                symbol_name=" → ".join(cycle),
                file_path="(multiple)",
                line=0,
                message=f"Circular dependency detected: {' → '.join(cycle)}",
                suggestion="Break the cycle by introducing an interface/protocol or restructuring",
            ))

    def detect_orphan_code(self):
        """Find functions/methods with zero incoming call edges."""
        for node in self.graph.nodes:
            sym = self.symbols.get(node)
            if not sym or sym.symbol_type not in (SymbolType.FUNCTION, SymbolType.METHOD):
                continue
            # Exclude entry points, test functions, dunder methods
            if sym.name.startswith("test_") or sym.name.startswith("__"):
                continue
            in_degree = self.graph.in_degree(node)
            if in_degree == 0 and sym.symbol_type == SymbolType.FUNCTION:
                self.findings.append(Finding(
                    category="dead_code",
                    severity=Severity.LOW,
                    symbol_name=node,
                    file_path=sym.file_path,
                    line=sym.line_start,
                    message=f"Function '{sym.name}' is never called (potentially dead code)",
                    suggestion="Remove if unused, or verify if invoked dynamically",
                ))

    def compute_risk_scores(self) -> dict[str, float]:
        """Composite risk score per symbol."""
        risks = {}
        for name, sym in self.symbols.items():
            if sym.symbol_type not in (SymbolType.FUNCTION, SymbolType.METHOD):
                continue
            finding_count = sum(1 for f in self.findings if f.symbol_name == name)
            fan_in = self.graph.in_degree(name)
            # Higher fan-in + more findings = higher blast radius risk
            risks[name] = (finding_count * 2.0) + (fan_in * 0.5) + (sym.complexity * 0.3)
        return dict(sorted(risks.items(), key=lambda x: x[1], reverse=True))

    # ── MERMAID GENERATION ──────────────────────────────────────

    def generate_class_diagram(self) -> str:
        lines = ["classDiagram"]
        classes = {n: s for n, s in self.symbols.items() if s.symbol_type == SymbolType.CLASS}
        
        for qname, sym in classes.items():
            short = sym.name
            lines.append(f"    class {short} {{")
            # Find methods belonging to this class
            for mname, msym in self.symbols.items():
                if msym.symbol_type == SymbolType.METHOD and mname.startswith(qname + "."):
                    visibility = "+" if not msym.name.startswith("_") else "-"
                    params = ", ".join(
                        f"{p['name']}: {p.get('type_hint', 'Any')}" 
                        for p in msym.parameters
                    )
                    ret = msym.return_annotation or "None"
                    lines.append(f"        {visibility}{msym.name}({params}) {ret}")
            lines.append("    }")

        # Edges
        for src, dst, data in self.graph.edges(data=True):
            rel = data.get("relationship", "")
            src_class = self.symbols.get(src)
            dst_class = self.symbols.get(dst)
            if src_class and dst_class:
                if rel == EdgeType.INHERITS.value:
                    lines.append(f"    {dst_class.name} <|-- {src_class.name}")
                elif rel == EdgeType.COMPOSES.value:
                    lines.append(f"    {src_class.name} --> {dst_class.name}")

        return "\n".join(lines)

    def generate_call_graph_mermaid(self, max_nodes: int = 80) -> str:
        lines = ["graph LR"]
        risk_scores = self.compute_risk_scores()
        
        # Filter to top-N most connected nodes
        sorted_nodes = sorted(
            self.graph.nodes,
            key=lambda n: self.graph.degree(n),
            reverse=True
        )[:max_nodes]
        
        subgraph_set = set(sorted_nodes)
        for src, dst, data in self.graph.edges(data=True):
            if data.get("relationship") == EdgeType.CALLS.value:
                if src in subgraph_set or dst in subgraph_set:
                    src_short = src.split(".")[-1]
                    dst_short = dst.split(".")[-1]
                    lines.append(f"    {src_short} --> {dst_short}")

        # Color high-risk nodes
        for name, score in list(risk_scores.items())[:10]:
            short = name.split(".")[-1]
            if score > 5:
                lines.append(f"    style {short} fill:#ff6b6b,stroke:#c0392b")
            elif score > 2:
                lines.append(f"    style {short} fill:#f39c12,stroke:#e67e22")

        return "\n".join(lines)

    def generate_report(self) -> dict:
        """Generate full JSON report."""
        return {
            "summary": {
                "total_modules": sum(1 for s in self.symbols.values() if s.symbol_type == SymbolType.MODULE),
                "total_classes": sum(1 for s in self.symbols.values() if s.symbol_type == SymbolType.CLASS),
                "total_functions": sum(1 for s in self.symbols.values() if s.symbol_type == SymbolType.FUNCTION),
                "total_methods": sum(1 for s in self.symbols.values() if s.symbol_type == SymbolType.METHOD),
                "total_findings": len(self.findings),
                "critical": sum(1 for f in self.findings if f.severity == Severity.CRITICAL),
                "high": sum(1 for f in self.findings if f.severity == Severity.HIGH),
                "medium": sum(1 for f in self.findings if f.severity == Severity.MEDIUM),
                "low": sum(1 for f in self.findings if f.severity == Severity.LOW),
            },
            "findings": [
                {
                    "category": f.category,
                    "severity": f.severity.value,
                    "symbol": f.symbol_name,
                    "file": f.file_path,
                    "line": f.line,
                    "message": f.message,
                    "suggestion": f.suggestion,
                }
                for f in sorted(self.findings, key=lambda x: x.severity.value)
            ],
            "risk_ranking": [
                {"symbol": name, "risk_score": round(score, 2)}
                for name, score in list(self.compute_risk_scores().items())[:30]
            ],
            "diagrams": {
                "class_diagram": self.generate_class_diagram(),
                "call_graph": self.generate_call_graph_mermaid(),
            },
        }


# ── CLI ENTRY POINT ─────────────────────────────────────────────

def main():
    import sys
    project_path = sys.argv[1] if len(sys.argv) > 1 else "."
    
    mapper = CodeMapper(project_path)
    mapper.scan()
    mapper.detect_circular_dependencies()
    mapper.detect_orphan_code()
    
    report = mapper.generate_report()
    
    # Write outputs
    Path("codemapper_report.json").write_text(json.dumps(report, indent=2))
    Path("class_diagram.mmd").write_text(report["diagrams"]["class_diagram"])
    Path("call_graph.mmd").write_text(report["diagrams"]["call_graph"])
    
    # Console summary
    s = report["summary"]
    print(f"""
╔══════════════════════════════════════════╗
║         CODEMAPPER RESULTS               ║
╠══════════════════════════════════════════╣
║  Classes:    {s['total_classes']:>5}                     ║
║  Functions:  {s['total_functions']:>5}                     ║
║  Methods:    {s['total_methods']:>5}                     ║
║  ────────────────────────────────────    ║
║  Findings:   {s['total_findings']:>5}                     ║
║    Critical: {s['critical']:>5}                     ║
║    High:     {s['high']:>5}                     ║
║    Medium:   {s['medium']:>5}                     ║
║    Low:      {s['low']:>5}                     ║
╚══════════════════════════════════════════╝
    """)

if __name__ == "__main__":
    main()
5. What Makes This Different from Existing Tools
text

┌──────────────────────────┬──────────────┬──────────┬───────────────┐
│ Capability               │ Existing     │ Existing │ CodeMapper    │
│                          │ Individual   │ Combined │ (Proposed)    │
│                          │ Tool         │ Pipeline │               │
├──────────────────────────┼──────────────┼──────────┼───────────────┤
│ Symbol extraction        │ ✅ Pyreverse │ ✅       │ ✅            │
│ Call graph               │ ✅ pyan      │ ✅       │ ✅            │
│ Class diagrams           │ ✅ Pyreverse │ ✅       │ ✅            │
│ Mermaid output           │ ⚠️  Limited  │ ⚠️       │ ✅ Native     │
│ Edge-case detection      │ ⚠️  Partial  │ ⚠️       │ ✅ Systematic │
│ Quality tool integration │ ❌ Manual    │ ✅       │ ✅ Automated  │
│ Risk scoring per symbol  │ ❌           │ ❌       │ ✅            │
│ Graph-based smell detect │ ❌           │ ❌       │ ✅            │
│ Cross-reference findings │ ❌           │ ❌       │ ✅            │
│ Single unified report    │ ❌           │ ❌       │ ✅            │
│ Interactive exploration  │ ✅ Sourcetrail│ ❌      │ ✅            │
│ Sequence diagram gen     │ ❌           │ ❌       │ ✅            │
│ CI/CD integration        │ ✅ per-tool  │ ✅       │ ✅ Single cmd │
└──────────────────────────┴──────────────┴──────────┴───────────────┘
The core innovation is the CROSS-REFERENCING:

Tool X finds "function parse_input has high complexity"
Tool Y finds "no tests cover parse_input"
Call graph shows "parse_input is called by 14 other functions"
Edge-case detector finds "no ValueError handling despite int() call"
Composite insight: "This is your #1 risk — complex, untested, high blast radius, missing error handling"
No existing tool connects these dots.

6. Challenges & Limitations
6.1 Fundamental Python Challenges
Python

# PROBLEM 1: Dynamic dispatch — can't statically resolve
handler = registry.get(event_type)    # what's handler? unknown
getattr(obj, method_name)()           # what method? unknown

# PROBLEM 2: Monkey patching
SomeClass.method = my_replacement     # graph is now wrong

# PROBLEM 3: Metaclass magic
class Model(metaclass=DeclarativeMeta):  # generates methods at runtime

# PROBLEM 4: Import side effects  
import config  # this module runs code on import that registers handlers

# PROBLEM 5: Decorators that transform signatures
@app.route("/users")          # registers in a framework registry
@functools.wraps(fn)          # hides original function
@dataclass                    # generates __init__, __repr__, etc.
Mitigation: Plugin system for framework-specific analyzers (Django, Flask, FastAPI, SQLAlchemy, etc.)

6.2 Scale
100K+ LOC projects → graph becomes unreadable
Need: hierarchical zoom (module → class → method), filtering, search
Solution: Interactive HTML viewer with collapsible sub-graphs
6.3 False Positives
Not every missing else is a bug
Not every division needs a zero-check
Solution: Severity tuning, .codemapperignore, inline # noqa: CM001 comments
7. Extension Roadmap
text

Phase 1 (MVP):
  ✅ AST-based symbol extraction
  ✅ Call graph + class hierarchy
  ✅ Basic edge-case heuristics
  ✅ Mermaid diagram output
  ✅ JSON report

Phase 2:
  → Integration with Pylint/MyPy/Bandit (subprocess + output parsing)
  → Composite risk scoring
  → HTML dashboard with embedded Mermaid rendering
  → CLI with --format json|html|mermaid

Phase 3:
  → Interactive graph explorer (Cytoscape.js / D3)
  → Sequence diagram auto-generation for traced call chains
  → Git-aware diffing ("what changed since last scan")
  → CI/CD GitHub Action / GitLab CI template

Phase 4:
  → LLM-assisted analysis ("explain this finding", "suggest fix")
  → Framework plugins (Django model → ER diagram, FastAPI routes → OpenAPI overlay)
  → Test coverage correlation (map coverage gaps to high-risk symbols)
  → Multi-language support (JS/TS via tree-sitter)

Phase 5:
  → Runtime tracing mode (instrument code, capture actual call graphs)
  → Symbolic execution integration (Crosshair) for proof-level edge-case detection
  → Architecture conformance rules ("service layer must not import from routes")
8. Verdict
Does this exist as a single tool? No.

The closest contenders:

SciTools Understand — best structural analysis, but $$$$, no Mermaid, limited edge-case detection
SonarQube — best quality platform, but no call-graph diagrams, no edge-case heuristics
Sourcetrail — best interactive explorer, but discontinued and no quality/edge-case features
Is it buildable? Absolutely. The core engine (Phases 1-3) is a ~2-3 week project for a competent Python developer using ast + networkx + Mermaid string generation. The tool integration layer (Phase 4) adds another 1-2 weeks. The interactive UI is the most effort-intensive part.

Is it valuable? Extremely — especially for teams onboarding onto unfamiliar codebases, doing architecture reviews, or preparing for audits. The "risk heatmap correlated with structural centrality" alone would be a compelling feature that nothing on the market provides today.


Runtime Observation + LLM-Driven Test Generation: Deep Analysis
Part 1: The Runtime Observer ("Live Mode")
1.1 Why This Matters Enormously
You've identified the single biggest weakness of static analysis for Python. Consider this:

Python

# Static analysis sees THIS:
def process(handler, data):
    handler.execute(data)
    # ← Static: "handler" could be ANYTHING. Dead end.

# Runtime observation sees THIS:
# 14:23:01 → process() called with handler=<RetryHandler>, data={"user": 42}
# 14:23:01 → RetryHandler.execute() called
# 14:23:01 →   └── HttpClient.post() called
# 14:23:02 →       └── ConnectionError raised
# 14:23:02 →   └── RetryHandler._backoff() called
# 14:23:03 →   └── HttpClient.post() called (retry #1)
#
# NOW we know the ACTUAL call graph, ACTUAL types, ACTUAL exceptions
Static analysis gives you the theoretical map. Runtime gives you the real map. Combined, you get the complete map.

1.2 Architecture: The Runtime Observer
text

┌─────────────────────────────────────────────────────────────────────┐
│                     YOUR APPLICATION (live)                         │
│                                                                     │
│  ┌─────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐      │
│  │ Request │───▶│ Service  │───▶│  Repo    │───▶│    DB    │      │
│  │ Handler │    │  Layer   │    │  Layer   │    │          │      │
│  └─────────┘    └──────────┘    └──────────┘    └──────────┘      │
│       │              │               │               │             │
│       ▼              ▼               ▼               ▼             │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │              INSTRUMENTATION LAYER (hooks)                  │   │
│  │  sys.settrace / sys.setprofile / import hooks / wrappers    │   │
│  └──────────────────────────┬──────────────────────────────────┘   │
└─────────────────────────────┼──────────────────────────────────────┘
                              │  events (async queue / ring buffer)
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    CODEMAPPER OBSERVER (separate process)           │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────────┐ │
│  │ Event        │  │ Graph        │  │ Anomaly Detection         │ │
│  │ Collector    │──▶ Reconciler   │──▶ (expected vs observed)    │ │
│  │ & Aggregator │  │              │  │                           │ │
│  └──────────────┘  └──────────────┘  └───────────────────────────┘ │
│         │                 │                      │                  │
│         ▼                 ▼                      ▼                  │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │              UNIFIED KNOWLEDGE BASE                         │   │
│  │  Static Graph + Runtime Graph + Discrepancy Annotations     │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                      │
│              ┌───────────────┼───────────────┐                      │
│              ▼               ▼               ▼                      │
│       Live Dashboard    Updated Report   Alert Stream               │
└─────────────────────────────────────────────────────────────────────┘
1.3 Instrumentation Strategies (Ranked by Intrusiveness)
text

┌────────────────────────────────────────────────────────────────────────┐
│ STRATEGY          │ OVERHEAD │ DEPTH    │ HOW                         │
├────────────────────────────────────────────────────────────────────────┤
│                   │          │          │                              │
│ 1. Import Hooks   │ ~0%      │ Module   │ Wrap module imports to      │
│    (least         │ runtime  │ level    │ detect actual dependency    │
│     invasive)     │          │ only     │ graph at import time        │
│                   │          │          │                              │
│ 2. sys.setprofile │ ~5-10%   │ Function │ Called on every function    │
│                   │          │ call/ret │ call and return. Captures   │
│                   │          │          │ caller→callee + args types  │
│                   │          │          │                              │
│ 3. sys.settrace   │ ~20-40%  │ Line     │ Called on every line, call, │
│    (most          │          │ level    │ exception. Full visibility  │
│     granular)     │          │          │ but heavy cost              │
│                   │          │          │                              │
│ 4. AST Rewriting  │ ~2-5%    │ Targeted │ Inject tracing code at     │
│    (surgical)     │          │ points   │ specific points identified │
│                   │          │ only     │ by static analysis          │
│                   │          │          │                              │
│ 5. Sampling       │ ~1-3%    │ Statist- │ Like py-spy: periodically  │
│    Profiler       │          │ ical     │ snapshot the call stack     │
│                   │          │          │ from outside the process    │
│                   │          │          │                              │
│ 6. OpenTelemetry  │ ~3-8%    │ Span     │ Leverage existing OTel     │
│    Integration    │          │ level    │ instrumentation already in  │
│                   │          │          │ frameworks (Django, Flask)  │
│                   │          │          │                              │
└────────────────────────────────────────────────────────────────────────┘
1.4 The Smart Hybrid Approach
The key insight: don't trace everything all the time. Use the static analysis to know WHERE to focus:

Python

class SmartInstrumentor:
    """
    Uses static analysis results to decide WHAT to instrument at runtime.
    Only instruments the interesting/uncertain parts.
    """

    def __init__(self, static_graph: CodeMapper):
        self.static = static_graph

        # ONLY instrument these categories:
        self.targets = self._compute_instrumentation_targets()

    def _compute_instrumentation_targets(self) -> set[str]:
        targets = set()

        # 1. Dynamic dispatch sites (static analysis couldn't resolve)
        for edge in self.static.unresolved_edges:
            targets.add(edge.source_function)

        # 2. Functions with detected edge-case gaps
        for finding in self.static.findings:
            if finding.severity in (Severity.CRITICAL, Severity.HIGH):
                targets.add(finding.symbol_name)

        # 3. High fan-in functions (blast radius monitoring)
        for name, score in self.static.compute_risk_scores().items():
            if score > 5.0:
                targets.add(name)

        # 4. Functions with no type hints (need runtime type discovery)
        for name, sym in self.static.symbols.items():
            if sym.symbol_type in (SymbolType.FUNCTION, SymbolType.METHOD):
                if not sym.return_annotation and not all(
                    p.get("type_hint") for p in sym.parameters
                ):
                    targets.add(name)

        return targets

    def create_wrapper(self, func, qualified_name: str):
        """Create a tracing wrapper for targeted functions."""
        @functools.wraps(func)
        def traced(*args, **kwargs):
            # Capture input types and values (summarized, not full dumps)
            call_event = {
                "timestamp": time.monotonic(),
                "function": qualified_name,
                "arg_types": [type(a).__name__ for a in args],
                "kwarg_types": {k: type(v).__name__ for k, v in kwargs.items()},
                "arg_summaries": [self._summarize(a) for a in args],
            }

            try:
                result = func(*args, **kwargs)
                call_event["return_type"] = type(result).__name__
                call_event["returned_none"] = result is None
                call_event["status"] = "success"
                return result

            except Exception as exc:
                call_event["exception_type"] = type(exc).__name__
                call_event["exception_msg"] = str(exc)[:200]
                call_event["status"] = "exception"
                raise

            finally:
                self.event_queue.put_nowait(call_event)

        return traced

    def _summarize(self, value) -> dict:
        """Safe summary of a value without storing sensitive data."""
        return {
            "type": type(value).__name__,
            "is_none": value is None,
            "length": len(value) if hasattr(value, "__len__") else None,
            "is_empty": not bool(value) if value is not None else None,
            "repr_truncated": repr(value)[:100],
        }
1.5 What Runtime Observation Uniquely Reveals
text

┌──────────────────────────────────────────────────────────────────┐
│  INSIGHT                        │  STATIC  │  RUNTIME  │  BOTH  │
├──────────────────────────────────────────────────────────────────┤
│  Actual call graph              │    ⚠️     │    ✅     │   ✅   │
│  Dynamic dispatch resolution    │    ❌     │    ✅     │   ✅   │
│  Real type information          │    ⚠️     │    ✅     │   ✅   │
│  Exception frequency & types    │    ❌     │    ✅     │   ✅   │
│  None-return frequency          │    ❌     │    ✅     │   ✅   │
│  Hot paths (most called)        │    ❌     │    ✅     │   ✅   │
│  Dead code (actually never      │    ⚠️     │    ✅     │   ✅   │
│    called in production)        │          │           │        │
│  Real data shapes/sizes         │    ❌     │    ✅     │   ✅   │
│  Concurrency patterns           │    ❌     │    ✅     │   ✅   │
│  Performance bottlenecks        │    ❌     │    ✅     │   ✅   │
│  Latent exceptions (caught      │    ⚠️     │    ✅     │   ✅   │
│    and silently swallowed)      │          │           │        │
│                                 │          │           │        │
│  THEORETICAL code paths         │    ✅     │    ❌     │   ✅   │
│  Code that COULD fail but       │    ✅     │    ❌     │   ✅   │
│    hasn't yet (unknown unknowns)│          │           │        │
│  Structural smells              │    ✅     │    ❌     │   ✅   │
│  Missing handlers for edges     │    ✅     │    ❌     │   ✅   │
│    never triggered yet          │          │           │        │
└──────────────────────────────────────────────────────────────────┘

KEY INSIGHT: Static tells you what COULD happen.
             Runtime tells you what DOES happen.
             Together they tell you what COULD happen BUT YOU'RE NOT HANDLING.
1.6 The Reconciliation Engine (Where Magic Happens)
Python

class GraphReconciler:
    """
    Merges static analysis graph with runtime observations
    to produce a unified, annotated knowledge graph.
    """

    def reconcile(self, static: nx.DiGraph, runtime: nx.DiGraph) -> list[Insight]:
        insights = []

        # INSIGHT 1: Phantom Edges
        # Static predicted A → B, but at runtime it NEVER happened
        for src, dst in static.edges:
            if not runtime.has_edge(src, dst):
                insights.append(Insight(
                    type="phantom_edge",
                    severity=Severity.INFO,
                    message=f"Static analysis predicted {src} calls {dst}, "
                            f"but this was never observed at runtime",
                    implication="Possible dead code path or rare edge case",
                ))

        # INSIGHT 2: Surprise Edges
        # Runtime observed A → B, but static DIDN'T predict it
        for src, dst in runtime.edges:
            if not static.has_edge(src, dst):
                insights.append(Insight(
                    type="surprise_edge",
                    severity=Severity.HIGH,
                    message=f"Runtime observed {src} calling {dst}, "
                            f"which static analysis didn't predict",
                    implication="Dynamic dispatch, monkey-patching, or "
                               "framework magic — this path has NO static "
                               "analysis coverage for edge cases",
                ))

        # INSIGHT 3: Exception Patterns
        # Static said "this function doesn't handle ValueError"
        # Runtime confirms "ValueError was raised 47 times in 24 hours"
        for func, exc_data in runtime.observed_exceptions.items():
            static_catches = static.get_caught_exceptions(func)
            for exc_type, count in exc_data.items():
                if exc_type not in static_catches:
                    insights.append(Insight(
                        type="unhandled_runtime_exception",
                        severity=Severity.CRITICAL,
                        message=f"{func} raised {exc_type} {count} times "
                                f"but has no handler for it",
                        implication="Production errors are occurring silently "
                                   "or bubbling up uncontrolled",
                    ))

        # INSIGHT 4: None Returns in Practice
        for func, stats in runtime.return_stats.items():
            none_pct = stats.none_count / max(stats.total_count, 1) * 100
            if none_pct > 0:
                callers = static.get_callers(func)
                unguarded = [c for c in callers if not static.has_none_check(c, func)]
                if unguarded:
                    insights.append(Insight(
                        type="runtime_none_risk",
                        severity=Severity.HIGH,
                        message=f"{func} returns None {none_pct:.1f}% of the time "
                                f"({stats.none_count}/{stats.total_count} calls), "
                                f"but {len(unguarded)} callers don't check for None",
                        callers=unguarded,
                    ))

        # INSIGHT 5: Type Variance
        # Runtime shows that param "data" is sometimes dict, sometimes list
        for func, param_types in runtime.observed_param_types.items():
            for param, types_seen in param_types.items():
                if len(types_seen) > 1:
                    static_hint = static.get_type_hint(func, param)
                    if static_hint and not self._hint_covers_all(static_hint, types_seen):
                        insights.append(Insight(
                            type="type_variance",
                            severity=Severity.MEDIUM,
                            message=f"{func} param '{param}' is typed as "
                                    f"'{static_hint}' but received types: "
                                    f"{types_seen} at runtime",
                        ))

        return insights
1.7 Deployment Modes
text

MODE 1: Development (full tracing)
  └── sys.settrace, capture everything
  └── Use with: local dev, staging
  └── Overhead: 20-40%, acceptable for dev

MODE 2: Staging / Pre-prod (smart targeted)
  └── Only instrument static-analysis-flagged functions
  └── AST rewriting or selective wrapping
  └── Overhead: 3-8%

MODE 3: Production (sampling)
  └── Sampling profiler (like py-spy) for call stacks
  └── OpenTelemetry span integration for frameworks
  └── Exception hooks only (sys.excepthook)
  └── Overhead: 1-3%

MODE 4: Shadow / Replay
  └── Record production requests → replay in instrumented environment
  └── Zero production overhead
  └── Full tracing in replay
  └── Best of both worlds
Part 2: LLM-Driven Automatic Test Generation
2.1 Why the Code Map Changes Everything for LLM Test Generation
Current LLM test generators (Copilot, Codium/Qodo) work like this:

text

INPUT:  Single function source code
OUTPUT: Tests for that function
PROBLEM: No context about callers, dependencies, real data shapes, system invariants
With CodeMapper, the LLM gets:

text

INPUT:  Function source code
      + Complete call graph (who calls this, what this calls)
      + Parameter types (static hints + runtime observations)
      + Known edge cases detected by static analysis
      + Exception propagation paths
      + Real runtime data shapes and None-return frequencies
      + Related functions that should maintain consistency
      
OUTPUT: Deeply contextual, edge-case-aware, integration-aware tests
2.2 The Test Generation Pipeline
text

┌──────────────────────────────────────────────────────────────────────┐
│                   TEST GENERATION PIPELINE                           │
│                                                                      │
│  ┌────────────┐     ┌──────────────┐     ┌───────────────────────┐  │
│  │ CodeMapper │────▶│ Logic Chain  │────▶│ Context Bundle        │  │
│  │ Knowledge  │     │ Extractor    │     │ Generator             │  │
│  │ Base       │     │              │     │ (per chain)           │  │
│  └────────────┘     └──────────────┘     └───────────┬───────────┘  │
│                                                       │              │
│                                                       ▼              │
│                                          ┌───────────────────────┐  │
│                                          │ LLM Agent            │  │
│                                          │ (with specialized    │  │
│                                          │  system prompt)      │  │
│                                          └───────────┬───────────┘  │
│                                                       │              │
│                                                       ▼              │
│                                          ┌───────────────────────┐  │
│                                          │ Test Validator        │  │
│                                          │ • Syntax check        │  │
│                                          │ • Actually run tests  │  │
│                                          │ • Mutation testing    │  │
│                                          │ • Coverage check      │  │
│                                          └───────────┬───────────┘  │
│                                                       │              │
│                                                       ▼              │
│                                              Feedback Loop           │
│                                          (if tests fail/weak,        │
│                                           re-prompt with errors)     │
│                                                       │              │
│                                                       ▼              │
│                                          ┌───────────────────────┐  │
│                                          │ Final Test Suite      │  │
│                                          │ (pytest files)        │  │
│                                          └───────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
2.3 Logic Chain Extraction
This is the critical pre-processing step — it turns the graph into testable narratives:

Python

class LogicChainExtractor:
    """
    Extracts meaningful "logic chains" from the code graph.
    A logic chain = a path through the call graph that represents
    a complete user-facing operation or internal workflow.
    """

    def extract_chains(self, graph: nx.DiGraph, symbols: dict) -> list[LogicChain]:
        chains = []

        # STRATEGY 1: Entry-point-driven chains
        # Find all "entry points" (public API functions, route handlers,
        # CLI commands, celery tasks) and trace their complete call trees
        entry_points = self._find_entry_points(symbols)
        for ep in entry_points:
            tree = nx.dfs_tree(graph, ep)
            chains.append(LogicChain(
                name=f"flow_from_{ep}",
                entry_point=ep,
                nodes=list(tree.nodes),
                edges=list(tree.edges),
                depth=nx.dag_longest_path_length(tree) if nx.is_directed_acyclic_graph(tree) else -1,
                type="entry_point_flow",
            ))

        # STRATEGY 2: Critical path chains
        # Functions with highest risk score → trace all paths TO them
        risk_scores = self.mapper.compute_risk_scores()
        for func_name, score in list(risk_scores.items())[:20]:
            predecessors = nx.ancestors(graph, func_name)
            chains.append(LogicChain(
                name=f"paths_to_{func_name}",
                entry_point=None,
                target=func_name,
                nodes=list(predecessors) + [func_name],
                risk_score=score,
                type="critical_path",
            ))

        # STRATEGY 3: Exception propagation chains
        # "If function X throws, what catches it (or doesn't)?"
        for node in graph.nodes:
            raises_edges = [
                (node, dst) for _, dst, d in graph.out_edges(node, data=True)
                if d.get("relationship") == "raises"
            ]
            if raises_edges:
                callers = list(nx.ancestors(graph, node))
                catching_callers = [
                    c for c in callers
                    if self._has_exception_handler(c, symbols)
                ]
                non_catching = [c for c in callers if c not in catching_callers]
                chains.append(LogicChain(
                    name=f"exception_propagation_{node}",
                    type="exception_chain",
                    raises=node,
                    caught_by=catching_callers,
                    uncaught_in=non_catching,
                ))

        return chains


@dataclass
class LogicChain:
    name: str
    type: str  # "entry_point_flow" | "critical_path" | "exception_chain"
    nodes: list[str] = field(default_factory=list)
    edges: list[tuple] = field(default_factory=list)
    entry_point: str | None = None
    target: str | None = None
    risk_score: float = 0.0
    findings: list[Finding] = field(default_factory=list)  # associated findings
2.4 Context Bundle for LLM
This is what gets sent to the LLM — structured, rich, specific:

Python

class ContextBundleGenerator:
    """
    For each logic chain, generates a structured context bundle
    that gives the LLM everything it needs to write excellent tests.
    """

    def generate(self, chain: LogicChain) -> dict:
        bundle = {
            # SECTION 1: The actual source code of every function in the chain
            "source_code": {
                node: self._get_source(node) for node in chain.nodes
            },

            # SECTION 2: The call sequence (how functions connect)
            "call_sequence": self._describe_call_sequence(chain),

            # SECTION 3: Type information
            "type_info": {
                node: {
                    "parameters": self._get_param_types(node),
                    "return_type": self._get_return_type(node),
                    "runtime_types_observed": self._get_runtime_types(node),
                }
                for node in chain.nodes
            },

            # SECTION 4: Known edge cases and findings from static analysis
            "known_issues": [
                {
                    "function": f.symbol_name,
                    "issue": f.message,
                    "category": f.category,
                    "severity": f.severity.value,
                    "suggestion": f.suggestion,
                }
                for f in self._get_findings_for_chain(chain)
            ],

            # SECTION 5: Exception landscape
            "exception_info": {
                "raised_exceptions": self._get_raised_exceptions(chain),
                "caught_exceptions": self._get_caught_exceptions(chain),
                "uncaught_propagation_paths": self._get_uncaught_paths(chain),
            },

            # SECTION 6: Dependencies that need mocking
            "external_dependencies": self._identify_mockable_deps(chain),

            # SECTION 7: Runtime data samples (anonymized)
            "runtime_samples": {
                node: self._get_runtime_samples(node)
                for node in chain.nodes
                if self._has_runtime_data(node)
            },

            # SECTION 8: Existing tests (to avoid duplication)
            "existing_tests": self._find_existing_tests(chain),

            # SECTION 9: Business rules inferred from code
            "inferred_invariants": self._extract_invariants(chain),
        }
        return bundle
2.5 The System Prompt (The Critical Piece)
Python

SYSTEM_PROMPT = """
You are an expert Python test engineer specializing in edge-case detection 
and comprehensive test coverage. You are working with CodeMapper, a tool 
that has already analyzed the codebase and provided you with rich context.

YOUR TASK: Generate pytest test cases for the given logic chain.

RULES:
1. Generate tests in this priority order:
   a. CRITICAL: Tests for every finding flagged by static analysis
   b. HIGH: Tests for exception propagation paths (especially unhandled ones)
   c. HIGH: Tests for None-return scenarios and how callers handle them
   d. MEDIUM: Boundary conditions (empty collections, zero values, max values)
   e. MEDIUM: Type variance (what if wrong type is passed?)
   f. NORMAL: Happy path tests for each branch
   g. LOW: Performance edge cases (very large inputs)

2. For each test, include:
   - Descriptive name explaining WHAT and WHY
   - Docstring explaining the edge case being tested
   - Proper mocking of external dependencies
   - Both the assertion AND a comment on what would go wrong without the fix

3. Test categories to generate:
   - Unit tests (isolated function behavior)
   - Integration tests (chain of calls working together)
   - Error path tests (what happens when things fail)
   - Boundary tests (edge values)
   - Contract tests (pre/post conditions)

4. Use these fixtures and patterns:
   - @pytest.fixture for setup
   - @pytest.mark.parametrize for value variants
   - pytest.raises for expected exceptions
   - unittest.mock.patch / MagicMock for dependencies

5. NEVER generate tests that:
   - Test implementation details (test behavior, not internals)
   - Duplicate existing tests provided in context
   - Are trivially obvious (testing that 1+1=2)
   - Require actual database/network access without mocking

CONTEXT FORMAT:
You will receive a JSON bundle containing source code, call graphs,
type information, known issues, exception paths, and runtime observations.
Use ALL of this information to generate thorough tests.

OUTPUT FORMAT:
Return valid Python code in a single pytest file with clear section comments.
"""
2.6 The LLM Agent Loop
Python

class TestGenerationAgent:
    """
    Multi-turn LLM agent that generates, validates, and refines tests.
    """

    def __init__(self, llm_client, model: str = "claude-sonnet-4-20250514"):
        self.llm = llm_client
        self.model = model
        self.max_iterations = 4

    async def generate_tests(self, chain: LogicChain, bundle: dict) -> str:
        # STEP 1: Initial generation
        prompt = self._build_prompt(bundle)
        test_code = await self._call_llm(SYSTEM_PROMPT, prompt)

        for iteration in range(self.max_iterations):
            # STEP 2: Validate generated tests
            validation = self._validate_tests(test_code, bundle)

            if validation.all_passed:
                break

            # STEP 3: Refinement prompt with specific feedback
            refinement_prompt = self._build_refinement_prompt(
                test_code, validation
            )
            test_code = await self._call_llm(
                SYSTEM_PROMPT, refinement_prompt
            )

        # STEP 4: Mutation testing to verify test strength
        mutation_results = self._run_mutation_testing(test_code, bundle)
        if mutation_results.surviving_mutants > 0:
            # Some mutations weren't caught — ask LLM to add more tests
            mutation_prompt = self._build_mutation_prompt(
                test_code, mutation_results
            )
            test_code = await self._call_llm(SYSTEM_PROMPT, mutation_prompt)

        return test_code

    def _validate_tests(self, test_code: str, bundle: dict) -> ValidationResult:
        """Multi-stage validation of generated tests."""
        results = ValidationResult()

        # Stage 1: Syntax check
        try:
            ast.parse(test_code)
            results.syntax_valid = True
        except SyntaxError as e:
            results.syntax_valid = False
            results.syntax_error = str(e)
            return results  # can't proceed

        # Stage 2: Import resolution
        results.imports_valid = self._check_imports(test_code)

        # Stage 3: Actually run the tests
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write(test_code)
            f.flush()
            proc = subprocess.run(
                ["python", "-m", "pytest", f.name, "-v", "--tb=short"],
                capture_output=True, text=True, timeout=60
            )
            results.tests_pass = proc.returncode == 0
            results.pytest_output = proc.stdout + proc.stderr

        # Stage 4: Coverage of the target functions
        results.coverage = self._measure_coverage(test_code, bundle)

        # Stage 5: Are all known issues from static analysis covered?
        results.issues_covered = self._check_issue_coverage(
            test_code, bundle["known_issues"]
        )

        return results

    def _build_refinement_prompt(
        self, current_tests: str, validation: ValidationResult
    ) -> str:
        """Build a targeted refinement prompt based on what went wrong."""
        parts = ["The generated tests have issues. Please fix them:\n"]

        if not validation.syntax_valid:
            parts.append(f"SYNTAX ERROR: {validation.syntax_error}")

        if not validation.tests_pass:
            parts.append(f"TEST FAILURES:\n{validation.pytest_output}")

        if validation.issues_covered:
            uncovered = [
                issue for issue, covered in validation.issues_covered.items()
                if not covered
            ]
            if uncovered:
                parts.append(
                    f"UNCOVERED ISSUES (need tests for these):\n"
                    + "\n".join(f"  - {issue}" for issue in uncovered)
                )

        if validation.coverage and validation.coverage.percent < 80:
            parts.append(
                f"COVERAGE: Only {validation.coverage.percent}% — "
                f"missing lines: {validation.coverage.missing_lines}"
            )

        parts.append(f"\nCurrent test code:\n```python\n{current_tests}\n```")
        parts.append("\nPlease output the COMPLETE corrected test file.")

        return "\n".join(parts)

    def _build_mutation_prompt(
        self, current_tests: str, mutation_results: MutationResults
    ) -> str:
        """Ask LLM to kill surviving mutants."""
        return f"""
The tests pass, but MUTATION TESTING found weaknesses.
These code mutations were NOT caught by any test (surviving mutants):

{self._format_mutants(mutation_results.surviving_mutants)}

This means the tests are not strong enough to detect these specific bugs.
Please add additional test cases that would FAIL if these mutations 
were introduced.

Current tests:
```python
{current_tests}
Output the COMPLETE updated test file with additional tests to kill
these mutants.
"""

text


### 2.7 Example: What the LLM Would Generate

Given this source code and context:

```python
# Source: user_service.py
class UserService:
    def __init__(self, repo: UserRepository, email_svc: EmailService):
        self.repo = repo
        self.email_svc = email_svc

    def create_user(self, data: dict) -> User:
        if not data.get("email"):
            raise ValidationError("Email required")
        
        existing = self.repo.find_by_email(data["email"])
        if existing:
            raise DuplicateError(f"User {data['email']} exists")
        
        user = User(
            email=data["email"],
            name=data.get("name", ""),
            age=data.get("age"),
        )
        saved = self.repo.save(user)
        self.email_svc.send_welcome(saved.email)
        return saved
CodeMapper findings fed to LLM:

JSON

{
  "known_issues": [
    {"issue": "data.get('age') can be None — User.__init__ might not handle None age",
     "category": "none_safety", "severity": "medium"},
    {"issue": "email_svc.send_welcome() called without try/except — if email fails, user is created but welcome email is lost silently or crashes",
     "category": "error_handling", "severity": "high"},
    {"issue": "No validation on email format — only checks presence",
     "category": "input_validation", "severity": "medium"},
    {"issue": "data dict accessed without type check — what if data is None or not a dict?",
     "category": "input_validation", "severity": "medium"},
    {"issue": "repo.save() could raise DatabaseError — not handled",
     "category": "error_handling", "severity": "high"}
  ],
  "runtime_samples": {
    "create_user": {
      "data_examples": [
        {"email": "user@test.com", "name": "Test User", "age": 25},
        {"email": "admin@corp.com"},
        {"email": "", "name": "No Email"},
        {"email": "user@test.com", "age": "not_a_number"}
      ]
    }
  }
}
LLM generates:

Python

"""
Auto-generated tests for UserService.create_user logic chain.
Generated by CodeMapper + LLM Agent.
Coverage targets: user_service.py, user_repository.py (mocked)
"""
import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from user_service import UserService
from models import User
from exceptions import ValidationError, DuplicateError


@pytest.fixture
def mock_repo():
    repo = MagicMock()
    repo.find_by_email.return_value = None  # no existing user by default
    repo.save.side_effect = lambda user: user  # return same user as "saved"
    return repo


@pytest.fixture
def mock_email():
    return MagicMock()


@pytest.fixture
def service(mock_repo, mock_email):
    return UserService(repo=mock_repo, email_svc=mock_email)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 1: HAPPY PATH
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestCreateUserHappyPath:
    def test_creates_user_with_all_fields(self, service, mock_repo):
        """Standard case: all fields provided, user doesn't exist."""
        result = service.create_user({
            "email": "new@example.com",
            "name": "New User",
            "age": 30,
        })
        assert result.email == "new@example.com"
        assert result.name == "New User"
        mock_repo.save.assert_called_once()

    def test_creates_user_with_minimal_fields(self, service):
        """Only email provided — name should default, age can be None."""
        result = service.create_user({"email": "minimal@example.com"})
        assert result.email == "minimal@example.com"
        assert result.name == ""  # default

    def test_sends_welcome_email_after_creation(self, service, mock_email):
        """Verify welcome email is sent with correct address."""
        service.create_user({"email": "welcome@test.com"})
        mock_email.send_welcome.assert_called_once_with("welcome@test.com")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 2: EDGE CASES FROM STATIC ANALYSIS FINDINGS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestCreateUserEdgeCases:

    # Finding: "data.get('age') can be None"
    def test_none_age_is_handled(self, service):
        """
        CodeMapper Finding: age parameter can be None.
        Verify User model handles None age without AttributeError.
        """
        result = service.create_user({"email": "noage@test.com"})
        assert result.age is None  # Should be allowed, not crash

    # Finding: "No validation on email format"
    @pytest.mark.parametrize("bad_email", [
        "not-an-email",
        "@no-local-part.com",
        "spaces in@email.com",
        "a" * 500 + "@test.com",  # extremely long
        "user@",
        "@",
        "user@.com",
    ])
    def test_malformed_email_not_validated(self, service, bad_email):
        """
        CodeMapper Finding: Only checks email presence, not format.
        These malformed emails currently PASS validation — this test
        documents the gap. If format validation is added, update assertions.
        """
        # Currently this WON'T raise — documenting the gap
        result = service.create_user({"email": bad_email})
        assert result.email == bad_email
        # TODO: If email validation is added, change to:
        # with pytest.raises(ValidationError, match="invalid email"):
        #     service.create_user({"email": bad_email})

    # Finding: "data could be None or not a dict"
    def test_none_data_raises_appropriate_error(self, service):
        """
        CodeMapper Finding: No type check on data parameter.
        Passing None will cause AttributeError on .get() — should be 
        ValidationError.
        """
        with pytest.raises((ValidationError, TypeError, AttributeError)):
            service.create_user(None)

    def test_non_dict_data_raises_appropriate_error(self, service):
        """What if someone passes a string or list instead of dict?"""
        with pytest.raises((ValidationError, TypeError, AttributeError)):
            service.create_user("not a dict")

    # Runtime observation: age was "not_a_number" string
    def test_string_age_from_runtime_observation(self, service):
        """
        Runtime data showed age="not_a_number" was passed in production.
        Verify the system handles non-integer age gracefully.
        """
        result = service.create_user({
            "email": "strage@test.com",
            "age": "not_a_number"
        })
        # This might create a user with string age — potential DB issue
        # Document current behavior; fix should add validation


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 3: ERROR HANDLING GAPS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestCreateUserErrorHandling:

    # Finding: "email_svc.send_welcome() not wrapped in try/except"
    def test_email_failure_does_not_crash_user_creation(
        self, service, mock_email, mock_repo
    ):
        """
        CRITICAL: CodeMapper detected that email service failure will 
        crash create_user AFTER the user is already saved to DB.
        This means: user exists in DB, but function raises,
        caller might retry → DuplicateError on second attempt.
        """
        mock_email.send_welcome.side_effect = ConnectionError("SMTP down")

        # Current behavior: this WILL raise ConnectionError
        # Desired behavior: user should still be returned, email failure logged
        with pytest.raises(ConnectionError):
            service.create_user({"email": "emailfail@test.com"})

        # Verify user WAS saved even though email failed
        mock_repo.save.assert_called_once()
        # NOTE: This test documents a BUG. The fix should wrap
        # send_welcome in try/except and log the failure.

    # Finding: "repo.save() could raise DatabaseError"
    def test_database_error_during_save(self, service, mock_repo):
        """
        CodeMapper Finding: repo.save() has no exception handling.
        DatabaseError should propagate cleanly (not as AttributeError etc).
        """
        mock_repo.save.side_effect = Exception("DB connection lost")

        with pytest.raises(Exception, match="DB connection lost"):
            service.create_user({"email": "dbfail@test.com"})

        # Verify welcome email was NOT sent (save failed first)
        service.email_svc.send_welcome.assert_not_called()

    def test_duplicate_user_raises_duplicate_error(self, service, mock_repo):
        """Existing user should raise DuplicateError."""
        mock_repo.find_by_email.return_value = User(email="exists@test.com")

        with pytest.raises(DuplicateError, match="exists@test.com"):
            service.create_user({"email": "exists@test.com"})

        # Verify save was never called
        mock_repo.save.assert_not_called()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 4: VALIDATION BOUNDARY TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestCreateUserValidation:

    @pytest.mark.parametrize("empty_email", [
        "",           # empty string
        None,         # explicit None
        # Note: missing key tested separately
    ])
    def test_empty_email_raises_validation_error(self, service, empty_email):
        """Both empty string and None email should be rejected."""
        with pytest.raises(ValidationError, match="Email required"):
            service.create_user({"email": empty_email})

    def test_missing_email_key_raises_validation_error(self, service):
        """Data dict with no 'email' key at all."""
        with pytest.raises(ValidationError, match="Email required"):
            service.create_user({"name": "No Email User"})

    def test_empty_dict_raises_validation_error(self, service):
        with pytest.raises(ValidationError, match="Email required"):
            service.create_user({})

    def test_whitespace_only_email(self, service):
        """
        Edge case: email is whitespace only.
        data.get("email") returns "   " which is truthy!
        Current code would accept this as a valid email.
        """
        # This currently PASSES validation — documents the gap
        result = service.create_user({"email": "   "})
        assert result.email == "   "  # Bug: whitespace-only email accepted


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 5: INTEGRATION CHAIN TESTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestCreateUserIntegrationChain:

    def test_full_chain_repo_find_then_save_then_email(
        self, service, mock_repo, mock_email
    ):
        """
        Verify the complete operation sequence:
        1. Check existing (repo.find_by_email)
        2. Save new user (repo.save)
        3. Send email (email_svc.send_welcome)
        """
        service.create_user({"email": "chain@test.com", "name": "Chain"})

        # Verify order of operations
        assert mock_repo.find_by_email.call_count == 1
        assert mock_repo.save.call_count == 1
        assert mock_email.send_welcome.call_count == 1

        # Verify find was called BEFORE save
        find_call_order = mock_repo.find_by_email.call_args_list
        save_call_order = mock_repo.save.call_args_list
        # Both were called, find first (implicitly by code structure)

    def test_repo_find_called_with_correct_email(self, service, mock_repo):
        """Verify the email passed to find_by_email matches input."""
        service.create_user({"email": "lookup@test.com"})
        mock_repo.find_by_email.assert_called_with("lookup@test.com")
2.8 The Feedback and Mutation Testing Loop
text

ITERATION 1: LLM generates tests
    → Run pytest → 2 tests fail (import error, wrong exception type)
    → Feed errors back to LLM

ITERATION 2: LLM fixes failing tests
    → Run pytest → All pass ✅
    → Run coverage → 78% (missing some branches)
    → Feed coverage gaps back to LLM

ITERATION 3: LLM adds tests for uncovered lines
    → Run pytest → All pass ✅
    → Run coverage → 94% ✅
    → Run mutation testing (mutmut/cosmic-ray)
    → 3 surviving mutants found

ITERATION 4: LLM adds mutant-killing tests
    → Run pytest → All pass ✅
    → Run mutation testing → 0 surviving mutants ✅
    → DONE: High-quality test suite generated
Part 3: Combined Architecture
text

┌─────────────────────────────────────────────────────────────────────────┐
│                         CODEMAPPER UNIFIED PLATFORM                     │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                    ANALYSIS LAYER                                │    │
│  │                                                                  │    │
│  │   Static Analysis ◄──── reconcile ────► Runtime Observer        │    │
│  │   (AST, types,          │               (tracing, profiling,    │    │
│  │    call graph)          │                type capture)           │    │
│  │                         ▼                                        │    │
│  │              Unified Knowledge Graph                             │    │
│  │              (NetworkX + annotations)                            │    │
│  └──────────────────────────┬──────────────────────────────────────┘    │
│                              │                                          │
│           ┌──────────────────┼──────────────────┐                       │
│           ▼                  ▼                  ▼                        │
│  ┌─────────────┐   ┌─────────────────┐   ┌──────────────────┐          │
│  │ Diagram     │   │ Edge-Case       │   │ LLM Test         │          │
│  │ Generator   │   │ Detector        │   │ Generator         │          │
│  │             │   │                 │   │                   │          │
│  │ • Mermaid   │   │ • Error gaps    │   │ • Chain extract  │          │
│  │ • PlantUML  │   │ • None safety   │   │ • Context bundle │          │
│  │ • D3.js     │   │ • Boundaries    │   │ • LLM prompting  │          │
│  │ • Graphviz  │   │ • Dead code     │   │ • Test validation│          │
│  │             │   │ • Concurrency   │   │ • Mutation check │          │
│  └──────┬──────┘   └────────┬────────┘   └────────┬─────────┘          │
│         └───────────────────┼─────────────────────┘                     │
│                             ▼                                           │
│                  ┌────────────────────┐                                  │
│                  │  UNIFIED REPORT    │                                  │
│                  │  + TEST SUITE      │                                  │
│                  │  + DIAGRAMS        │                                  │
│                  │  + RISK DASHBOARD  │                                  │
│                  └────────────────────┘                                  │
└─────────────────────────────────────────────────────────────────────────┘
Part 4: Is This Viable? Honest Assessment
text

┌────────────────────────┬────────────┬────────────┬──────────────────────┐
│ Component              │ Difficulty │ Time Est.  │ Key Risk              │
├────────────────────────┼────────────┼────────────┼──────────────────────┤
│ Static AST Engine      │ Medium     │ 3-4 weeks  │ Dynamic Python magic │
│ Call Graph Builder      │ Medium     │ 2-3 weeks  │ Accuracy for dynamic │
│ Edge-Case Heuristics   │ Hard       │ 4-6 weeks  │ False positive rate  │
│ Mermaid/Diagram Gen    │ Easy       │ 1-2 weeks  │ Scale (large graphs) │
│ Quality Tool Orchestr. │ Easy       │ 1-2 weeks  │ Output normalization │
│ Runtime Observer       │ Hard       │ 4-6 weeks  │ Performance overhead │
│ Graph Reconciler       │ Hard       │ 3-4 weeks  │ Matching static↔RT   │
│ LLM Test Generator    │ Medium     │ 3-4 weeks  │ LLM output quality   │
│ Test Validator Loop    │ Medium     │ 2-3 weeks  │ Sandboxed execution  │
│ Interactive UI         │ Hard       │ 6-8 weeks  │ UX complexity        │
│ CI/CD Integration      │ Easy       │ 1-2 weeks  │ Env compatibility    │
├────────────────────────┼────────────┼────────────┼──────────────────────┤
│ TOTAL (full platform)  │            │ 6-9 months │                      │
│ MVP (static + diagrams │            │ 6-8 weeks  │                      │
│   + basic edge-case)   │            │            │                      │
└────────────────────────┴────────────┴────────────┴──────────────────────┘
Critical Success Factors
text

1. FALSE POSITIVE MANAGEMENT
   The #1 killer of static analysis tools is alert fatigue.
   Must have: tunable severity, ignore-lists, learning from dismissals.

2. RUNTIME OVERHEAD CONTROL
   If the observer makes the app 2x slower, nobody will use it.
   Must have: smart targeting, sampling mode, production-safe defaults.

3. LLM COST MANAGEMENT
   Generating tests for 500 logic chains × 4 iterations × large context
   = significant API costs.
   Must have: caching, incremental generation (only changed code),
   local LLM option (Ollama/llama.cpp for smaller models).

4. INCREMENTAL OPERATION
   Nobody wants to wait 20 minutes for a full re-scan on every commit.
   Must have: git-diff-aware incremental analysis, cached symbol table,
   only re-analyze changed files + their dependents.
Part 5: Competitive Landscape (Updated with Both Ideas)
Nothing combines all three layers (static + runtime + LLM test gen). The closest competitors each cover one slice:

text

                    Static     Runtime     LLM Tests    Diagrams
                    Analysis   Observer    Generation   
────────────────────────────────────────────────────────────────
CodeMapper (ours)    ✅          ✅          ✅           ✅
SonarQube            ✅          ❌          ❌           ❌
Qodo (Codium)        ⚠️          ❌          ✅           ❌
New Relic / Datadog  ❌          ✅          ❌           ⚠️
Understand           ✅          ❌          ❌           ✅
Pyreverse + Pylint   ✅          ❌          ❌           ⚠️
Coveralls + pytest   ❌          ⚠️          ❌           ❌
GitHub Copilot       ❌          ❌          ⚠️           ❌
The moat is the integration. Each individual piece is achievable; the value multiplier comes from them feeding into each other in a closed loop.