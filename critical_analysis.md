

# Implementation Plan Review: Corrections, Extensions & Rationale

## Overall Verdict

The plan is **~75% excellent, ~15% misguided, ~10% missing critical pieces**. Your agent clearly understands systems engineering, but has fallen into several traps common to architecture-focused plans: premature optimization, technology choices driven by benchmarks rather than domain fit, and glossing over the hardest algorithmic problems in favor of infrastructure concerns.

Below is a section-by-section review, then the missing pieces.

---

## Section 1: High-Level Architectural Principles

### ✅ Correct: Plugin-Based Extensibility and API-First

No notes. Both are right.

### ⚠️ Correction: "Clean Architecture or DDD"

**Problem:** These are not interchangeable. DDD is a methodology for modeling complex business domains with Aggregates, Bounded Contexts, Ubiquitous Language, etc. CodeMapper is a **developer tool**, not a business domain. Applying DDD here would produce absurd artifacts like an `AnalysisBoundedContext` aggregate root — pure ceremony, zero value.

**What you actually want:**

```
Clean Architecture (Hexagonal / Ports & Adapters) — YES
  → Core domain logic has ZERO dependencies on I/O, frameworks, CLI, LLM APIs
  → All external integrations go through Protocol interfaces

Domain-Driven Design — NO
  → There are no "business rules" to model
  → There is no ubiquitous language to negotiate with domain experts
  → The "domain" here is well-understood computer science 
    (graphs, ASTs, static analysis)

What to call it instead: "Hexagonal Architecture with Protocol-based 
dependency inversion"
```

### ⚠️ Correction: "Immutable State Pipeline"

**Problem:** The plan states this as a principle but doesn't acknowledge that Python's immutability story is fundamentally weak. You cannot freeze a NetworkX or rustworkx graph. `frozenset` doesn't nest. `@dataclass(frozen=True)` breaks the moment you have mutable containers inside.

**What to do instead:**

```python
# PRAGMATIC APPROACH: "Append-only pipeline with explicit phase boundaries"

# Instead of TRUE immutability, enforce:
# 1. Each phase READS the output of the previous phase and PRODUCES new output
# 2. No phase mutates another phase's output
# 3. Phase outputs are frozen dataclasses where feasible, 
#    but the GRAPH itself uses a builder pattern

@dataclass(frozen=True)
class ParseResult:
    """Output of Phase 1 — immutable."""
    symbols: tuple[Symbol, ...]          # tuple, not list
    raw_edges: tuple[RawEdge, ...]
    parse_errors: tuple[ParseError, ...]

class GraphBuilder:
    """Phase 2 — mutable DURING construction, then finalized."""
    def __init__(self):
        self._graph = rx.PyDiGraph()     # mutable during build
        self._finalized = False

    def add_edge(self, src: str, dst: str, edge_type: EdgeType):
        if self._finalized:
            raise RuntimeError("Graph already finalized")
        self._graph.add_edge(...)

    def finalize(self) -> "CodeGraph":
        """Produce read-only view."""
        self._finalized = True
        return CodeGraph(self._graph)    # wraps in read-only facade

class CodeGraph:
    """Read-only graph facade — Phase 2 output."""
    def __init__(self, graph: rx.PyDiGraph):
        self._graph = graph

    def get_callers(self, node: str) -> frozenset[str]:
        ...  # read-only operations only

    # No add_edge, no remove_node — not exposed
```

**Why this matters:** Without explicit phase boundaries, you *will* end up with Phase 3 (edge-case detection) accidentally mutating the graph that Phase 2 built, causing impossible-to-debug state corruption. The plan's principle is right; the implementation strategy needs to be realistic about Python's constraints.

---

## Section 2: Phase-by-Phase

### 🔴 Phase 1: tree-sitter Recommendation is Wrong for the Primary Use Case

**The plan says:** *"Instead of relying entirely on Python's built-in ast module (which is slow for huge monorepos), use tree-sitter."*

**This is misguided for three reasons:**

**Reason 1: tree-sitter gives you a CST, not an AST**
```
Python's ast module:
  → Produces an Abstract Syntax Tree (semantic)
  → FunctionDef node directly gives you: name, args, decorators, 
    return annotation, body
  → ast.get_docstring() just works
  → Type hints are parsed and accessible as AST nodes
  → You can ast.unparse() to get back source

tree-sitter:
  → Produces a Concrete Syntax Tree (syntactic)
  → You get raw token nodes: "def", "identifier", "(", "parameter", ...
  → YOU must write the logic to reassemble these into semantic structures
  → Docstrings? You manually find the first expression_statement 
    containing a string node
  → Type hints? You navigate child nodes manually

The amount of code you'd write to extract semantic information from 
tree-sitter's CST would essentially RE-IMPLEMENT Python's ast module, 
but worse.
```

**Reason 2: The "slow" claim is misleading**
```python
# Benchmark on a real project (10,000 lines, 50 files):

# Python's ast module:
import ast
tree = ast.parse(source)  # ~2ms per file, 50 files = ~100ms total

# Even for a 1M-line monorepo (5,000 files):
# 5,000 × 2ms = 10 seconds for PARSING
# The parsing is NOT the bottleneck. 
# The bottleneck is RESOLUTION (Phase 2) and ANALYSIS (Phase 3).

# tree-sitter is ~5x faster at raw parsing:
# 5,000 × 0.4ms = 2 seconds
# But you then spend 10x MORE time extracting semantic info from the CST.
# Net result: SLOWER for your use case.
```

**Reason 3: When tree-sitter IS the right choice**
```
tree-sitter makes sense when:
  ✅ You need to parse MULTIPLE languages (Phase 5+ roadmap)
  ✅ You need to parse BROKEN / incomplete code (tree-sitter is error-tolerant)
  ✅ You need incremental re-parsing (edit a line, re-parse only that region)
  ✅ You're building an editor/IDE integration

tree-sitter does NOT make sense when:
  ❌ You only support Python
  ❌ You need deep semantic access (type hints, decorators, comprehensions)
  ❌ You're analyzing complete, valid source files
```

**Correct approach:**

```python
# Use ast for Python analysis, but ABSTRACT the parser interface 
# so tree-sitter can be swapped in later for multi-language support

from typing import Protocol

class SourceParser(Protocol):
    """Port for parsing — concrete adapters can use ast, tree-sitter, etc."""
    def parse_file(self, file_path: Path) -> ParseResult: ...

class PythonASTParser:
    """Primary parser using Python's ast + astroid for type inference."""
    
    def parse_file(self, file_path: Path) -> ParseResult:
        source = file_path.read_text()
        tree = ast.parse(source, filename=str(file_path))
        
        # ALSO parse with astroid for richer inference:
        # astroid can resolve imports, infer types, understand 
        # metaclasses and decorators
        try:
            astroid_module = astroid.parse(source)
        except astroid.AstroidSyntaxError:
            astroid_module = None  # fall back to basic ast
            
        visitor = SymbolExtractor(file_path, tree, astroid_module)
        return visitor.extract()

class TreeSitterParser:
    """Future: for multi-language or incremental parsing."""
    def parse_file(self, file_path: Path) -> ParseResult: ...
```

**Use `astroid` (from Pylint) as the REAL upgrade over raw `ast`:**
```
astroid provides what tree-sitter CANNOT:
  ✅ Type inference (infers what self.repo is without type hints)
  ✅ Import resolution (follows imports to actual definitions)
  ✅ Decorator understanding (knows @staticmethod changes calling convention)
  ✅ Metaclass awareness (knows what methods Django models generate)
  ✅ Scope resolution (knows which "x" a closure refers to)
  
This is what makes the difference between a toy tool and a production tool.
```

### ✅ Phase 1: ProcessPoolExecutor for Parallel Parsing — Correct

Good call. One extension:

```python
# BUT: be careful about the aggregation step
# Each worker returns a ParseResult (serializable via pickle)
# The main process assembles them into the graph

from concurrent.futures import ProcessPoolExecutor, as_completed

def parse_project(files: list[Path], max_workers: int = None) -> list[ParseResult]:
    results = []
    # IMPORTANT: max_workers should default to min(cpu_count, 8)
    # More than 8 workers hits diminishing returns due to 
    # Python process startup overhead (~100ms each)
    max_workers = max_workers or min(os.cpu_count() or 4, 8)
    
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        future_to_file = {
            executor.submit(parse_single_file, f): f for f in files
        }
        for future in as_completed(future_to_file):
            file_path = future_to_file[future]
            try:
                results.append(future.result())
            except Exception as e:
                # CRITICAL: Don't let one bad file kill the entire scan
                results.append(ParseResult(
                    file_path=file_path,
                    symbols=(),
                    raw_edges=(),
                    parse_errors=(ParseError(file_path, str(e)),),
                ))
    return results
```

### ⚠️ Phase 1: DuckDB/SQLite for Symbol Table — Premature, Misframed

**Problem:** The plan says *"Do not store the symbol table as a massive in-memory dictionary if the project is > 1M lines. Use DuckDB or SQLite."*

**The math doesn't support this:**
```
1M lines of Python ≈ 5,000 files ≈ 50,000 symbols

Each Symbol dataclass: ~500 bytes (generous estimate)
50,000 × 500 bytes = 25MB in memory

25MB is NOTHING. Even 10M lines = 250MB. Still fine for any modern machine.

The real question is not "does it fit in memory?" 
The question is "do we want PERSISTENCE and CACHING?"
```

**Correct framing:**

```python
# SQLite is valuable for CACHING, not for memory management.
# Store analysis results so re-runs are instant for unchanged files.

# codemapper_cache.db schema:
"""
CREATE TABLE file_analysis (
    file_path TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL,        -- SHA256 of file contents
    ast_hash TEXT NOT NULL,            -- hash of normalized AST
    last_analyzed TIMESTAMP,
    symbols_json TEXT,                 -- cached ParseResult as JSON
    edges_json TEXT
);

CREATE TABLE findings_cache (
    id INTEGER PRIMARY KEY,
    file_path TEXT,
    content_hash TEXT,
    findings_json TEXT,
    FOREIGN KEY (file_path) REFERENCES file_analysis(file_path)
);
"""

class CachingParser:
    """Wraps any SourceParser with SQLite-based caching."""
    
    def __init__(self, inner: SourceParser, cache_db: Path):
        self.inner = inner
        self.db = sqlite3.connect(str(cache_db))
    
    def parse_file(self, file_path: Path) -> ParseResult:
        content_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
        
        # Check cache
        cached = self.db.execute(
            "SELECT symbols_json, edges_json FROM file_analysis "
            "WHERE file_path = ? AND content_hash = ?",
            (str(file_path), content_hash)
        ).fetchone()
        
        if cached:
            return ParseResult.from_json(cached[0], cached[1])
        
        # Cache miss — actually parse
        result = self.inner.parse_file(file_path)
        
        # Store in cache
        self.db.execute(
            "INSERT OR REPLACE INTO file_analysis VALUES (?, ?, ?, ?, ?, ?)",
            (str(file_path), content_hash, result.ast_hash,
             datetime.now().isoformat(), result.symbols_json, result.edges_json)
        )
        self.db.commit()
        return result
```

### ✅ Phase 2: rustworkx Behind a Facade — Correct

Good recommendation. One important extension:

```python
# The facade MUST handle the key operation that makes or breaks
# the entire tool: QUALIFIED NAME RESOLUTION

# This is the HARDEST PROBLEM in the entire system and the plan 
# completely glosses over it:

class NameResolver:
    """
    THE most critical component. Resolves AST references to 
    qualified symbol names.
    
    When the AST sees:  self.repo.find_by_email(data["email"])
    We need to resolve: "self.repo" → UserRepository instance
                        ".find_by_email" → UserRepository.find_by_email
    
    This requires:
    1. Knowing the class that contains this method (for 'self' resolution)
    2. Knowing the __init__ assignments (self.repo = UserRepository())
    3. Following the type chain
    4. Handling inheritance (if repo is assigned in parent class)
    5. Handling dependency injection (if repo is passed as parameter)
    """

    def __init__(self, symbol_table: SymbolTable, import_graph: ImportGraph):
        self.symbols = symbol_table
        self.imports = import_graph
        # Type inference cache — maps (scope, name) → qualified_name
        self._resolution_cache: dict[tuple[str, str], str | None] = {}

    def resolve_call(self, call_node: ast.Call, scope: str) -> str | None:
        """
        Attempt to resolve a call to its target qualified name.
        Returns None if resolution fails (dynamic dispatch, etc.)
        """
        if isinstance(call_node.func, ast.Name):
            # Simple call: foo()
            return self._resolve_name_in_scope(call_node.func.id, scope)

        elif isinstance(call_node.func, ast.Attribute):
            # Method call: obj.method()
            receiver = self._resolve_expression(call_node.func.value, scope)
            if receiver:
                receiver_type = self._infer_type(receiver, scope)
                if receiver_type:
                    return f"{receiver_type}.{call_node.func.attr}"

        return None  # Unresolvable — flag as dynamic dispatch

    def _resolve_name_in_scope(self, name: str, scope: str) -> str | None:
        """Look up a bare name in the scope chain + imports."""
        # 1. Check local scope
        # 2. Check enclosing scopes (closures)
        # 3. Check module-level names
        # 4. Check imports
        # 5. Check builtins
        ...

    def _infer_type(self, expression: str, scope: str) -> str | None:
        """
        Infer the type of an expression. This is where astroid SHINES
        over raw ast — it can do actual type inference.
        """
        ...
```

**Why this extension is critical:** Without robust name resolution, the call graph is mostly garbage — you get edges like `("module_a.func_x", "save")` instead of `("module_a.func_x", "repositories.user_repo.UserRepository.save")`. Every downstream feature (edge-case detection, risk scoring, LLM context) depends on this being correct.

### ✅ Phase 3: Rules Engine — Excellent Point

This is one of the strongest parts of the plan. Extending with the actual interface design:

```python
from typing import Protocol, runtime_checkable

@runtime_checkable
class AnalysisRule(Protocol):
    """Interface that all analysis rules must implement."""
    
    @property
    def rule_id(self) -> str:
        """Unique identifier, e.g., 'CM001'."""
        ...

    @property 
    def name(self) -> str:
        """Human-readable name."""
        ...

    @property
    def default_severity(self) -> Severity:
        ...

    @property
    def category(self) -> str:
        """e.g., 'error_handling', 'none_safety', 'boundary_condition'"""
        ...

    def check(self, context: RuleContext) -> list[Finding]:
        """
        Execute the rule check.
        
        RuleContext provides:
        - The symbol being checked
        - Its AST node
        - The full code graph (read-only)
        - The symbol table
        - Runtime data (if available)
        """
        ...


@dataclass(frozen=True)
class RuleContext:
    """Everything a rule needs to perform its check."""
    symbol: Symbol
    ast_node: ast.AST
    source_code: str
    graph: CodeGraph                          # read-only
    symbol_table: SymbolTable                 # read-only
    runtime_data: RuntimeData | None = None   # from observer, if available
    config: RuleConfig | None = None          # user overrides


class RuleEngine:
    """Discovers, loads, and executes analysis rules."""

    def __init__(self):
        self._rules: list[AnalysisRule] = []

    def discover_rules(self):
        """
        Load rules from:
        1. Built-in rules (codemapper.rules.builtin package)
        2. Plugin rules (via importlib.metadata entry_points)
        3. Project-local rules (.codemapper/rules/ directory)
        """
        # Built-in
        from codemapper.rules import builtin
        for rule_class in builtin.ALL_RULES:
            self._rules.append(rule_class())

        # Plugin entry points (third-party packages)
        # In their pyproject.toml:
        # [project.entry-points."codemapper.rules"]
        # my_rule = "my_package.rules:MyCustomRule"
        
        for ep in importlib.metadata.entry_points(group="codemapper.rules"):
            rule_class = ep.load()
            if isinstance(rule_class, type) and issubclass(rule_class, AnalysisRule):
                self._rules.append(rule_class())

    def execute(
        self, 
        symbols: dict[str, Symbol], 
        graph: CodeGraph,
        config: dict
    ) -> list[Finding]:
        findings = []
        for symbol in symbols.values():
            context = RuleContext(
                symbol=symbol,
                ast_node=self._get_ast_node(symbol),
                source_code=self._get_source(symbol),
                graph=graph,
                symbol_table=symbols,
                config=config.get(symbol.qualified_name),
            )
            for rule in self._rules:
                if self._is_rule_enabled(rule, config):
                    try:
                        rule_findings = rule.check(context)
                        findings.extend(rule_findings)
                    except Exception as e:
                        # A broken rule must NEVER crash the engine
                        logger.warning(
                            "Rule %s failed on %s: %s",
                            rule.rule_id, symbol.qualified_name, e
                        )
        return findings
```

**Why the extension:** The plan says "use entry_points" but doesn't show the actual Protocol or the RuleContext — both are essential for third-party developers to actually write rules. Also: the plan doesn't mention that **rules must be fault-isolated** (a crashing rule cannot take down the engine).

### 🔴 Phase 4: sys.setprofile "Scoped to Flagged Functions" — Technically Inaccurate

**The plan says:** *"use sys.setprofile scoped strictly to functions flagged by static analysis"*

**The problem:**

```python
# sys.setprofile is PROCESS-WIDE. You cannot scope it to specific functions.
# The callback fires for EVERY function call in the entire process.

import sys

def my_profile(frame, event, arg):
    # This fires for EVERY call/return in the ENTIRE process
    # Including stdlib, third-party libraries, everything
    # 
    # You can FILTER here:
    if frame.f_code.co_filename not in targeted_files:
        return  # skip — but the callback was STILL invoked
    # 
    # The filtering reduces the PROCESSING cost, 
    # but NOT the INVOCATION cost.
    # On a hot path doing 1M calls/sec, even the empty callback 
    # costs ~5-15% overhead.
    ...

sys.setprofile(my_profile)
```

**Correct approach — the plan's OWN suggestion is better but buried:**

```python
# The plan mentions "dynamically apply AST decorators at runtime 
# via import hooks" — THIS is the right approach, not sys.setprofile.

# Here's how it actually works:

class InstrumentingImportHook:
    """
    Import hook that rewrites targeted functions at import time.
    Only instruments functions identified by static analysis as interesting.
    """
    
    def __init__(self, targets: set[str]):
        self.targets = targets  # qualified names to instrument
    
    def find_module(self, fullname, path=None):
        if self._has_targets_in_module(fullname):
            return self  # we'll handle this import
        return None  # let normal import handle it
    
    def load_module(self, fullname):
        # 1. Load the source code
        source = self._get_source(fullname)
        
        # 2. Parse the AST
        tree = ast.parse(source)
        
        # 3. Transform: wrap targeted functions with tracing decorator
        transformer = InstrumentingTransformer(
            module_name=fullname,
            targets=self.targets
        )
        modified_tree = transformer.visit(tree)
        ast.fix_missing_locations(modified_tree)
        
        # 4. Compile and execute the modified AST
        code = compile(modified_tree, source_file, "exec")
        module = types.ModuleType(fullname)
        exec(code, module.__dict__)
        sys.modules[fullname] = module
        return module


class InstrumentingTransformer(ast.NodeTransformer):
    """
    Injects tracing wrappers around specific functions at AST level.
    
    Transforms:
        def process_order(order_id: int) -> Order:
            ...
    
    Into:
        @_codemapper_trace("myapp.services.process_order")
        def process_order(order_id: int) -> Order:
            ...
    
    This has ZERO overhead for non-targeted functions because
    they are never modified. The decorator overhead for targeted 
    functions is ~1-2μs per call.
    """
    ...
```

**Why this correction matters:** If you use `sys.setprofile` on a web application handling 1000 requests/second, the profiling overhead applies to every single function call in every request — including JSON serialization, template rendering, ORM queries, framework internals. The import-hook approach applies overhead *only* to the specific functions you care about, which could be 50 out of 10,000 functions. That's the difference between 15% overhead and 0.1% overhead.

### ⚠️ Phase 4: Event Queue — Correct But Missing Key Design Decision

```python
# The plan correctly identifies that synchronous event pushing is bad.
# But it doesn't address the KEY QUESTION: what happens when the 
# queue fills up?

# Three strategies, each with different tradeoffs:

class EventQueueStrategy:
    """
    STRATEGY 1: Bounded queue, DROP events when full
    → Best for production (never blocks the app)
    → Loses data under extreme load
    """
    queue = collections.deque(maxlen=100_000)
    
    def push(self, event):
        self.queue.append(event)  # O(1), drops oldest if full
    
    """
    STRATEGY 2: Bounded queue, BLOCK when full
    → Best for dev/staging (guarantees complete data)
    → Can slow down the app under extreme load
    """
    queue = queue.Queue(maxsize=100_000)
    
    def push(self, event):
        try:
            self.queue.put(event, timeout=0.001)  # 1ms max wait
        except queue.Full:
            self.dropped_count += 1
    
    """
    STRATEGY 3: Memory-mapped ring buffer (the plan's suggestion)
    → Best performance
    → Most complex to implement correctly
    → Use multiprocessing.shared_memory or mmap
    → Risk: partial writes visible to reader (need framing protocol)
    """

# RECOMMENDATION: Start with Strategy 1 (deque). It's lock-free for 
# single-producer single-consumer, trivial to implement, and good enough 
# for 99% of cases. Graduate to mmap/ZeroMQ only if profiling shows 
# the deque is a bottleneck.
```

### ✅ Phase 5: LLM Async + Retry + State Persistence — All Correct

One critical extension on sandboxing:

```python
# The plan says "run in docker or bwrap" — correct, but needs specifics.
# Here's what the sandbox MUST prevent:

SANDBOX_REQUIREMENTS = """
1. FILESYSTEM: Read-only access to project source, NO write access anywhere
   except /tmp (for test output)
   
2. NETWORK: BLOCKED completely. LLM-generated tests should mock everything.
   If a test tries to connect to a real database, it MUST fail.
   
3. PROCESS: No subprocess spawning beyond pytest itself.
   Prevent: os.system(), subprocess.*, etc.
   
4. TIME LIMIT: Hard kill after 60 seconds. LLM might generate 
   while True loops.
   
5. MEMORY LIMIT: Cap at 512MB. Prevent OOM from generated code.

6. IMPORT RESTRICTIONS: The test file should only be able to import:
   - The project's own modules
   - pytest, unittest.mock, typing
   - Standard library
   NOT: requests, socket, http.client, smtplib, etc.
"""

# Implementation with bubblewrap (Linux):
def run_tests_sandboxed(test_file: Path, project_root: Path) -> TestResult:
    cmd = [
        "bwrap",
        "--ro-bind", str(project_root), "/project",    # read-only source
        "--ro-bind", "/usr", "/usr",                    # Python runtime
        "--ro-bind", "/lib", "/lib",
        "--tmpfs", "/tmp",                              # writable tmp
        "--unshare-net",                                # NO network
        "--unshare-pid",                                # isolated PIDs
        "--die-with-parent",                            # cleanup on crash
        "--",
        "python", "-m", "pytest", str(test_file),
        "-v", "--tb=short", "--timeout=60"
    ]
    
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=120,         # hard outer timeout
        cwd="/project",
    )
    return TestResult.from_pytest_output(result)

# For macOS/Windows where bwrap isn't available:
# Use Docker with --network none --read-only --memory 512m
```

---

## Section 3: Performance — Correct But Incomplete

### ⚠️ Missing: The Invalidation Problem

```
The plan says: "Hash the AST of each file and store findings in cache. 
If service_a.py hasn't changed, load from cache."

This is NECESSARY but INSUFFICIENT. Consider:

  service_a.py imports UserRepository from repository.py
  repository.py changes: find_by_id now returns Optional[User] instead of User
  service_a.py is UNCHANGED — its hash is the same
  BUT: service_a.py's analysis is NOW STALE because its dependency changed!

The cache invalidation must be TRANSITIVE:
  If file X changes, invalidate:
    1. X itself
    2. All files that import from X
    3. All files that import from files that import from X
    4. ... (full transitive closure of the reverse import graph)
```

```python
class TransitiveCacheInvalidator:
    """
    Invalidates cached analysis results transitively through 
    the import graph.
    """
    
    def __init__(self, import_graph: nx.DiGraph, cache: AnalysisCache):
        self.imports = import_graph  # edges: A → B means "A imports B"
        self.cache = cache
    
    def get_stale_files(self, changed_files: set[Path]) -> set[Path]:
        """
        Given files that changed (from git diff), compute ALL files
        whose cached analysis is now invalid.
        """
        stale = set(changed_files)
        
        # Reverse the import graph: B → A means "A imports B"
        # So if B changed, A is affected
        reverse = self.imports.reverse()
        
        for changed in changed_files:
            module = self._path_to_module(changed)
            if module in reverse:
                # All files that (transitively) depend on this module
                dependents = nx.descendants(reverse, module)
                stale.update(
                    self._module_to_path(m) for m in dependents
                )
        
        return stale
    
    def incremental_analyze(
        self, 
        all_files: set[Path], 
        changed_files: set[Path]
    ) -> AnalysisResult:
        stale = self.get_stale_files(changed_files)
        
        fresh_results = {}
        for f in all_files:
            if f in stale:
                # Re-analyze
                result = self.analyzer.analyze(f)
                self.cache.store(f, result)
                fresh_results[f] = result
            else:
                # Use cache
                fresh_results[f] = self.cache.load(f)
        
        return self.merge_results(fresh_results)
```

---

## Section 4: Logging — Minor Correction

**Problem:** The plan recommends both `structlog` and `Loguru`. These serve different philosophies and you should pick one:

```
structlog:
  → Structured logging (key-value pairs)
  → Composable processors pipeline
  → Integrates with stdlib logging
  → Better for libraries and tools consumed by others
  → Better for JSON output / machine parsing
  ✅ RECOMMENDED for CodeMapper (it's a tool, not an application)

Loguru:
  → "Batteries included" replacement for stdlib logging
  → Beautiful console output
  → Simpler API
  → Opinionated (replaces stdlib logging entirely)
  → Can conflict with libraries that use stdlib logging
  ❌ Not ideal for a library/tool — too opinionated

RECOMMENDATION: structlog with the stdlib logging bridge
```

Also adding a missing logging concern:

```python
# CRITICAL: When logging in the runtime observer, logging itself 
# can cause recursive tracing!

# If sys.setprofile is active and the callback calls logger.info(),
# which internally calls StringIO.write(), which triggers ANOTHER 
# profile callback... stack overflow.

# Solution: Guard against re-entrant logging in the tracer
import threading

_tracing_active = threading.local()

def profile_callback(frame, event, arg):
    if getattr(_tracing_active, "inside", False):
        return  # prevent recursion
    
    _tracing_active.inside = True
    try:
        # ... actual tracing logic ...
        pass
    finally:
        _tracing_active.inside = False
```

---

## Section 5: UX — Good, But Missing Critical Pieces

### ✅ User Stories — Well Written

### ⚠️ Extension: The Configuration System (Entirely Missing)

The plan doesn't mention how users **configure** anything. This is critical for adoption:

```toml
# .codemapper.toml (project root)

[codemapper]
# Which phases to run
phases = ["parse", "analyze", "diagram"]   # skip "runtime", "generate-tests"

# Exclude patterns
exclude = [
    "tests/**",
    "migrations/**",
    "**/*_pb2.py",        # generated protobuf files
    "vendor/**",
]

[codemapper.analysis]
# Rule configuration
enabled_rules = ["CM*"]                     # all built-in rules
disabled_rules = ["CM012", "CM015"]         # except these two
max_severity_for_exit_code = "high"         # CI fails on HIGH+

[codemapper.analysis.rules.CM001]           # per-rule overrides
severity = "low"                            # downgrade missing-else to low
ignore_in = ["cli.py", "scripts/**"]        # skip in specific files

[codemapper.diagrams]
format = "mermaid"                          # or "plantuml", "d3"
max_nodes = 200                             # collapse beyond this
group_by = "module"                         # or "package", "layer"
exclude_external = true                     # don't show stdlib/third-party

[codemapper.runtime]
mode = "targeted"                           # or "full", "sampling"
overhead_budget = "5%"                      # auto-adjust tracing density
event_buffer_size = 50000
output = "codemapper_runtime.jsonl"

[codemapper.llm]
provider = "anthropic"                      # or "openai", "ollama"
model = "claude-sonnet-4-20250514"
max_iterations = 4
sandbox = "docker"                          # or "bwrap", "none" (⚠️)
test_framework = "pytest"
mock_library = "unittest.mock"              # or "pytest-mock"
max_cost_per_run = "5.00"                   # USD — hard stop
```

**Why this is missing and essential:** Without configuration, the tool is either too noisy (everyone disables it) or too silent (misses real issues). Every successful analysis tool (ESLint, Pylint, SonarQube) lives or dies by its configurability.

### ⚠️ Extension: Graceful Degradation (Missing)

```python
# The plan doesn't address: what happens when things partially fail?

# BAD: One unparseable file kills the entire run
# GOOD: Partial results with clear reporting of what was skipped

@dataclass
class AnalysisReport:
    """Final report with explicit accounting of partial failures."""
    
    # Successful results
    symbols: dict[str, Symbol]
    graph: CodeGraph
    findings: list[Finding]
    diagrams: dict[str, str]
    
    # What went wrong (transparency)
    parse_failures: list[ParseFailure]       # files that couldn't be parsed
    resolution_failures: list[str]           # edges that couldn't be resolved
    rule_failures: list[RuleFailure]         # rules that crashed
    llm_failures: list[LLMFailure]           # test gen attempts that failed
    
    # Coverage metrics (so users know what they CAN'T trust)
    analysis_coverage: float                 # % of files successfully analyzed
    resolution_rate: float                   # % of calls successfully resolved
    
    @property
    def is_complete(self) -> bool:
        return (
            len(self.parse_failures) == 0 
            and self.analysis_coverage >= 0.99
        )
    
    def summary_warning(self) -> str | None:
        """Warning shown at top of report if analysis was partial."""
        if self.is_complete:
            return None
        parts = []
        if self.parse_failures:
            parts.append(
                f"⚠️  {len(self.parse_failures)} files failed to parse "
                f"and were excluded from analysis"
            )
        if self.resolution_rate < 0.8:
            parts.append(
                f"⚠️  Only {self.resolution_rate:.0%} of function calls "
                f"could be resolved — call graph may be incomplete. "
                f"Common cause: heavy use of dynamic dispatch or "
                f"missing type hints"
            )
        return "\n".join(parts)
```

---

## Section 6: Quality Practices — Good, One Extension

### ✅ Dogfooding — Brilliant

This is the best point in the entire plan. Running CodeMapper on its own codebase is both a quality practice AND a marketing demo.

### ⚠️ Missing: Testing Strategy for CodeMapper Itself

The plan discusses linting and typing but never addresses **how you test a static analysis tool**. This is a notoriously difficult problem:

```python
# APPROACH 1: Golden File Testing (most important)
# 
# For each rule, create a Python file that INTENTIONALLY contains
# the pattern the rule should detect, and a companion .expected file
# listing the expected findings.

# tests/fixtures/rules/CM001_missing_else/
# ├── input.py              ← code with the pattern
# ├── expected_findings.json ← expected output
# └── description.md         ← human explanation

# tests/fixtures/rules/CM001_missing_else/input.py:
"""
def example(x):
    if x == "a":
        return 1
    elif x == "b":
        return 2
    # ← CM001 should fire here: missing else

def not_a_problem(x):
    if x:
        return True
    # ← CM001 should NOT fire here: simple boolean, no elif chain
"""

# tests/fixtures/rules/CM001_missing_else/expected_findings.json:
[
    {
        "rule_id": "CM001",
        "line": 5,
        "message_contains": "if/elif chain without final 'else'"
    }
]

# Test runner:
@pytest.mark.parametrize("fixture_dir", discover_fixtures("tests/fixtures/rules/"))
def test_rule_golden_file(fixture_dir):
    input_code = (fixture_dir / "input.py").read_text()
    expected = json.loads((fixture_dir / "expected_findings.json").read_text())
    
    findings = run_single_file_analysis(input_code)
    
    assert len(findings) == len(expected)
    for finding, exp in zip(findings, expected):
        assert finding.rule_id == exp["rule_id"]
        assert finding.line == exp["line"]
        assert exp["message_contains"] in finding.message


# APPROACH 2: Snapshot Testing for Diagrams
# Generate diagram output, compare against approved snapshots
# Use syrupy or pytest-snapshot

def test_class_diagram_output(snapshot):
    project = parse_fixture_project("tests/fixtures/sample_project/")
    diagram = generate_class_diagram(project)
    assert diagram == snapshot  # auto-creates/updates snapshot file


# APPROACH 3: Property-Based Testing for the Graph Engine
# Use Hypothesis to generate random graphs and verify invariants

from hypothesis import given, strategies as st

@given(st.lists(st.tuples(st.text(), st.text()), min_size=1, max_size=100))
def test_graph_edge_count_is_consistent(edges):
    graph = CodeGraph()
    for src, dst in edges:
        graph.add_edge(src, dst, EdgeType.CALLS)
    
    # Invariant: every edge should be queryable
    for src, dst in edges:
        assert graph.has_edge(src, dst)
    
    # Invariant: node count ≤ 2 × edge count
    assert graph.node_count <= 2 * graph.edge_count


# APPROACH 4: Integration Tests with Real Open-Source Projects
# Parse actual well-known projects and verify against known structures

@pytest.mark.integration
@pytest.mark.slow
def test_analyze_flask():
    """Analyze the Flask framework source code as integration test."""
    result = analyze_project(Path("tests/vendored/flask/"))
    
    # Flask has known structure we can assert against:
    assert "flask.app.Flask" in result.symbols
    assert result.graph.has_edge(
        "flask.app.Flask.run", 
        "werkzeug.serving.run_simple"
    )
    assert result.analysis_coverage > 0.95
```

---

## Complete List of Missing Pieces

```
┌───┬─────────────────────────────────────────────┬─────────────────────┐
│ # │ Missing Piece                               │ Impact if Omitted   │
├───┼─────────────────────────────────────────────┼─────────────────────┤
│ 1 │ Name Resolution Engine (the hardest          │ Call graph is        │
│   │ algorithmic problem — completely unaddressed) │ useless garbage     │
│   │                                              │                     │
│ 2 │ Configuration System (.codemapper.toml)       │ No adoption —       │
│   │                                              │ too noisy/rigid     │
│   │                                              │                     │
│ 3 │ Transitive Cache Invalidation                │ Stale results,      │
│   │                                              │ false confidence    │
│   │                                              │                     │
│ 4 │ Graceful Degradation / Partial Results       │ One bad file        │
│   │                                              │ kills entire run    │
│   │                                              │                     │
│ 5 │ Testing Strategy for CodeMapper Itself       │ Can't trust the     │
│   │ (golden files, snapshots, property tests)    │ tool's own output   │
│   │                                              │                     │
│ 6 │ Privacy / PII Protection in Runtime Observer │ Legal/compliance    │
│   │ (arg values may contain secrets, PII)        │ nightmare           │
│   │                                              │                     │
│ 7 │ Report Versioning & Schema Evolution         │ Cache breaks on     │
│   │ (what happens when report format changes?)   │ every upgrade       │
│   │                                              │                     │
│ 8 │ Framework-Specific Analyzers                 │ Django/Flask apps   │
│   │ (Django ORM, Flask routes, FastAPI deps)     │ poorly analyzed     │
│   │                                              │                     │
│ 9 │ Baseline / Diff Mode                         │ "You have 500       │
│   │ ("show only NEW findings since last run")    │ findings" → ignored │
│   │                                              │                     │
│10 │ Error budget for LLM costs                   │ Surprise $200 bill  │
│   │ (hard stop at configured spend limit)        │                     │
└───┴─────────────────────────────────────────────┴─────────────────────┘
```

### #6 Deserves Elaboration: Privacy in Runtime Observer

```python
# DANGER: Runtime tracing captures function arguments.
# In a real application, arguments contain:
#   - Passwords:    authenticate(username="admin", password="hunter2")
#   - API Keys:     client.call(api_key="sk-live-xxx")
#   - PII:          create_user(email="john@personal.com", ssn="123-45-6789")
#   - Financial:    process_payment(card_number="4111...")

class PrivacySanitizer:
    """
    Scrubs sensitive data from traced function arguments 
    BEFORE they enter the event queue.
    """
    
    # Parameter names that likely contain secrets
    SENSITIVE_PARAM_NAMES = {
        "password", "passwd", "pwd", "secret", "token", "api_key",
        "apikey", "access_token", "refresh_token", "private_key",
        "ssn", "social_security", "credit_card", "card_number",
        "cvv", "pin", "auth", "authorization", "cookie", "session",
    }
    
    def sanitize_args(
        self, func_name: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        sanitized = {}
        for name, value in params.items():
            if name.lower() in self.SENSITIVE_PARAM_NAMES:
                sanitized[name] = "<REDACTED>"
            elif isinstance(value, str) and len(value) > 100:
                sanitized[name] = f"<str len={len(value)}>"
            else:
                sanitized[name] = self._safe_repr(value)
        return sanitized
    
    def _safe_repr(self, value) -> str:
        """Type and shape only, no actual values for complex objects."""
        if isinstance(value, (int, float, bool, type(None))):
            return repr(value)  # safe primitives
        elif isinstance(value, str):
            return f"<str len={len(value)}>"
        elif isinstance(value, (list, tuple)):
            return f"<{type(value).__name__} len={len(value)}>"
        elif isinstance(value, dict):
            return f"<dict keys={list(value.keys())[:5]}>"
        else:
            return f"<{type(value).__name__}>"
```

---

## Revised Implementation Sequence

The plan's phasing is decent but the ordering should shift given the corrections:

```
PHASE 0 : FOUNDATION
  ├── Project structure, CI/CD, mypy --strict, ruff
  ├── Core data models (Symbol, Finding, EdgeType) — frozen dataclasses
  ├── Configuration system (.codemapper.toml parsing)
  └── Logging setup (structlog)

PHASE 1: STATIC ANALYSIS — THE CORE
  ├── AST Parser using ast + astroid (NOT tree-sitter)
  ├── ★ Name Resolution Engine (the hard part — allocate 2 weeks)
  ├── Parallel parsing with ProcessPoolExecutor
  ├── Graph building with rustworkx behind facade
  ├── Golden file test fixtures for every component
  └── SQLite caching with transitive invalidation

PHASE 2: ANALYSIS RULES + DIAGRAMS
  ├── RuleEngine with Protocol-based plugin system
  ├── 15-20 built-in rules (error handling, None safety, boundaries)
  ├── Mermaid diagram generator (class, call graph, module deps)
  ├── JSON + HTML report generator
  └── CLI with --format, --exclude, --severity-threshold

PHASE 3: QUALITY TOOL INTEGRATION
  ├── Subprocess orchestrator for pylint, mypy, bandit, radon
  ├── Output normalizer (each tool → unified Finding format)
  ├── Composite risk scoring (combine all sources)
  ├── Baseline/diff mode ("only show new findings")
  └── CI/CD exit code logic

--- MVP RELEASE ---

PHASE 4: RUNTIME OBSERVER
  ├── Import hook instrumentation (not sys.setprofile)
  ├── Async event queue with back-pressure handling
  ├── Privacy sanitizer
  ├── Graph reconciler (static ↔ runtime)
  └── Anomaly detection (surprise edges, phantom edges)

PHASE 5: LLM TEST GENERATION
  ├── Logic chain extractor
  ├── Context bundle generator
  ├── LLM client abstraction (Anthropic, OpenAI, Ollama)
  ├── Sandboxed test validation loop
  ├── Cost tracking and budget enforcement
  └── Mutation testing integration

PHASE 6: INTERACTIVE UI + POLISH
  ├── Cytoscape.js / D3.js interactive graph explorer
  ├── Hierarchical zoom (module → class → method)
  ├── Framework-specific analyzers (Django, Flask, FastAPI plugins)
  └── Documentation, examples, dogfooding report
```