

# Evaluation: CodeMapper Implementation Plan

## Overall Assessment

This plan is a **well-curated synthesis** of the previous design discussions — roughly 70% of the corrections and extensions were correctly absorbed. However, it has a fundamental problem: **it reads like a reference document, not an implementation plan.** It shows *what* code patterns to use but critically fails to address *how to get from zero to working software.* Several hard algorithmic problems are stubbed with `pass`, and the sequencing has gaps that would cause a coding agent to stall.

Below is a section-by-section evaluation, followed by everything that's missing.

---

## What Was Correctly Absorbed

These deserve acknowledgment because the agent made the right calls:

```
✅ ast + astroid instead of tree-sitter — correct correction absorbed
✅ Frozen dataclasses + GraphBuilder → CodeGraph pattern
✅ Protocol-based parser abstraction (SourceParser)
✅ ProcessPoolExecutor with fault tolerance per file
✅ SQLite caching with transitive invalidation
✅ NameResolver identified as "most critical component"
✅ RuleEngine with Protocol + fault isolation
✅ Golden file testing strategy
✅ Import hooks instead of sys.setprofile
✅ Privacy sanitizer for runtime observer
✅ Sandboxed LLM test execution (bwrap)
✅ Graceful degradation via AnalysisReport
✅ Configuration via .codemapper.toml
✅ Re-entrant logging guard for tracer
```

---

## Problem 1: The Skeleton Problem — Critical Methods Are `pass`

The plan's biggest failure is that it stubs the hardest parts and fully implements the easiest parts. This is backwards for a prescriptive document:

```python
# The plan gives FULL implementation for:
#   - Configuration TOML format (easy)
#   - Privacy sanitizer string matching (easy)
#   - Event queue with deque (trivial)
#   - bwrap CLI arguments (just flags)

# The plan gives `pass` for:
#   - NameResolver._resolve_name_in_scope()    ← THE hardest problem
#   - NameResolver._infer_type()                ← THE second hardest problem
#   - CodeGraph.get_callers()                   ← core graph operation
#   - GraphBuilder.add_edge()                   ← has "fill implementation" comment
#   - RuleEngine._get_ast_node()                ← needed for every rule
#   - RuleEngine._get_source()                  ← needed for every rule
#   - RuleEngine._is_rule_enabled()             ← needed for configuration
#   - InstrumentingImportHook._has_targets_in_module()
#   - InstrumentingImportHook._get_source()
#   - TransitiveCacheInvalidator._path_to_module()
#   - TransitiveCacheInvalidator._module_to_path()
```

**Why this is dangerous:** A coding agent encountering `pass` on the name resolver will either hallucinate an incorrect implementation or stall and ask for guidance. The name resolver alone could consume 40% of the implementation effort.

**What it should include instead:**

```python
class NameResolver:
    """
    Resolves AST name references to fully qualified symbol names.
    
    Resolution follows Python's LEGB scoping rule:
    Local → Enclosing → Global (module) → Builtins
    
    Extended with:
    - Import resolution (follows import statements to source)
    - Attribute resolution (self.x → looks up __init__ assignments)
    - Type inference delegation (astroid for complex cases)
    """

    def __init__(
        self,
        symbol_table: dict[str, Symbol],
        import_map: dict[str, dict[str, str]],  # module → {local_name: qualified_name}
        astroid_modules: dict[str, astroid.Module | None],
    ):
        self.symbols = symbol_table
        self.import_map = import_map
        self.astroid_modules = astroid_modules
        self._resolution_cache: dict[tuple[str, str], str | None] = {}

    def resolve_call(self, call_node: ast.Call, scope: str) -> str | None:
        cache_key = (scope, ast.dump(call_node.func))
        if cache_key in self._resolution_cache:
            return self._resolution_cache[cache_key]

        result = self._resolve_call_inner(call_node, scope)
        self._resolution_cache[cache_key] = result
        return result

    def _resolve_call_inner(self, call_node: ast.Call, scope: str) -> str | None:
        if isinstance(call_node.func, ast.Name):
            return self._resolve_bare_name(call_node.func.id, scope)

        elif isinstance(call_node.func, ast.Attribute):
            return self._resolve_attribute_call(call_node.func, scope)

        elif isinstance(call_node.func, ast.Subscript):
            # e.g., cast(int, x) or generics — resolve the base
            return self._resolve_call_inner(
                ast.Call(func=call_node.func.value, args=[], keywords=[]),
                scope,
            )

        return None  # Lambda, complex expression — unresolvable statically

    def _resolve_bare_name(self, name: str, scope: str) -> str | None:
        """
        Resolve a bare name like `foo()` in the given scope.
        
        Search order:
        1. Local definitions in the same function/method
        2. Class scope (if inside a method — but Python classes 
           DON'T create a LEGB scope for methods, only for 
           comprehensions)
        3. Enclosing function scopes (closures)
        4. Module-level definitions
        5. Imports in the module
        6. Builtins
        """
        module_name = scope.split(".")[0] if "." in scope else scope

        # Step 1-3: Walk up the scope chain
        scope_parts = scope.split(".")
        for i in range(len(scope_parts), 0, -1):
            candidate_scope = ".".join(scope_parts[:i])
            candidate = f"{candidate_scope}.{name}"
            if candidate in self.symbols:
                return candidate

        # Step 4: Module-level
        module_level = f"{module_name}.{name}"
        if module_level in self.symbols:
            return module_level

        # Step 5: Imports
        module_imports = self.import_map.get(module_name, {})
        if name in module_imports:
            return module_imports[name]

        # Step 6: Builtins (we don't track these in the graph,
        # return a sentinel)
        if name in dir(builtins):
            return f"builtins.{name}"

        return None  # Unresolved

    def _resolve_attribute_call(
        self, attr_node: ast.Attribute, scope: str
    ) -> str | None:
        """
        Resolve `obj.method()` style calls.
        
        Strategy:
        1. Resolve `obj` to a name/type
        2. If obj is `self` → look up the current class
        3. If obj is a known local variable → try to infer its type
        4. If obj is an import → resolve through import map
        5. Look up `method` on the resolved type
        """
        attr_name = attr_node.attr  # "method"

        # Case: self.method()
        if isinstance(attr_node.value, ast.Name) and attr_node.value.id == "self":
            containing_class = self._find_containing_class(scope)
            if containing_class:
                # Check the class and its MRO
                return self._resolve_method_on_class(
                    containing_class, attr_name
                )

        # Case: cls.method() (classmethod)
        if isinstance(attr_node.value, ast.Name) and attr_node.value.id == "cls":
            containing_class = self._find_containing_class(scope)
            if containing_class:
                return self._resolve_method_on_class(
                    containing_class, attr_name
                )

        # Case: imported_module.function()
        if isinstance(attr_node.value, ast.Name):
            base_name = attr_node.value.id
            module_name = self._get_module_for_scope(scope)
            module_imports = self.import_map.get(module_name, {})

            if base_name in module_imports:
                resolved_base = module_imports[base_name]
                candidate = f"{resolved_base}.{attr_name}"
                if candidate in self.symbols:
                    return candidate
                # Might be a module import: import os → os.path.join
                return candidate  # best-effort

        # Case: chained attribute (a.b.method())
        if isinstance(attr_node.value, ast.Attribute):
            parent_resolved = self._resolve_attribute_expression(
                attr_node.value, scope
            )
            if parent_resolved:
                # Try to infer type of parent_resolved and 
                # find attr_name on it
                candidate = f"{parent_resolved}.{attr_name}"
                if candidate in self.symbols:
                    return candidate

        # Fallback: try astroid inference
        return self._astroid_infer_attribute(attr_node, scope)

    def _find_containing_class(self, scope: str) -> str | None:
        """
        Given scope 'myapp.services.UserService.create_user',
        return 'myapp.services.UserService' if it's a class.
        """
        parts = scope.split(".")
        for i in range(len(parts) - 1, 0, -1):
            candidate = ".".join(parts[:i])
            sym = self.symbols.get(candidate)
            if sym and sym.symbol_type == SymbolType.CLASS:
                return candidate
        return None

    def _resolve_method_on_class(
        self, class_qname: str, method_name: str
    ) -> str | None:
        """
        Look up a method on a class, following the MRO 
        (Method Resolution Order) for inherited methods.
        """
        # Direct method
        direct = f"{class_qname}.{method_name}"
        if direct in self.symbols:
            return direct

        # Check parent classes (MRO)
        class_sym = self.symbols.get(class_qname)
        if class_sym and hasattr(class_sym, "bases"):
            for base in class_sym.bases:
                base_resolved = self._resolve_bare_name(
                    base, self._get_module_for_scope(class_qname)
                )
                if base_resolved:
                    inherited = self._resolve_method_on_class(
                        base_resolved, method_name
                    )
                    if inherited:
                        return inherited

        return None

    def _astroid_infer_attribute(
        self, attr_node: ast.Attribute, scope: str
    ) -> str | None:
        """
        Last resort: use astroid's type inference engine.
        Astroid can resolve things like:
          - self.repo = UserRepository() in __init__ 
            → self.repo.find() resolves to UserRepository.find
          - Variable assigned from function return with type hints
        """
        module_name = self._get_module_for_scope(scope)
        astroid_mod = self.astroid_modules.get(module_name)
        if not astroid_mod:
            return None

        try:
            # Find the corresponding astroid node and infer
            # This is a simplified sketch — real implementation 
            # needs to locate the correct scope in the astroid tree
            for inferred in astroid_mod.body:
                pass  # astroid inference logic
                # astroid_node.infer() yields possible types
        except astroid.InferenceError:
            return None

        return None

    def _get_module_for_scope(self, scope: str) -> str:
        """Extract module name from a qualified scope."""
        parts = scope.split(".")
        for i in range(len(parts), 0, -1):
            candidate = ".".join(parts[:i])
            sym = self.symbols.get(candidate)
            if sym and sym.symbol_type == SymbolType.MODULE:
                return candidate
        return parts[0]  # best guess: first component
```

**This is what a prescriptive plan must contain for the hardest component.** The coding agent now has the algorithm, the search order, the edge cases (self vs cls, chained attributes, MRO traversal), and a clear fallback strategy (astroid inference). The remaining `pass` in `_astroid_infer_attribute` is acceptable because astroid's API is well-documented and the intent is clear.

---

## Problem 2: Missing Data Model Definitions

The plan references `Symbol`, `Finding`, `RawEdge`, `ParseError`, `EdgeType`, `Severity`, `SymbolType` extensively but **never defines most of them**. A coding agent will invent inconsistent definitions.

```python
# THESE MUST BE IN THE PLAN:

from enum import Enum, auto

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
    COMPOSES = "composes"
    IMPORTS = "imports"
    RAISES = "raises"
    CATCHES = "catches"
    INSTANTIATES = "instantiates"
    OVERRIDES = "overrides"
    TYPE_DEPENDENCY = "type_dependency"

class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"

@dataclass(frozen=True)
class Symbol:
    name: str
    qualified_name: str
    symbol_type: SymbolType
    file_path: str
    line_start: int
    line_end: int
    parameters: tuple[Parameter, ...] = ()
    return_annotation: str | None = None
    docstring: str | None = None
    decorators: tuple[str, ...] = ()
    bases: tuple[str, ...] = ()         # for classes: base class names
    is_public: bool = True
    is_async: bool = False

@dataclass(frozen=True)
class Parameter:
    name: str
    type_hint: str | None = None
    has_default: bool = False
    default_repr: str | None = None     # repr of default, not the value

@dataclass(frozen=True)
class RawEdge:
    source: str          # qualified name of source symbol
    target: str          # qualified name OR unresolved name of target
    edge_type: EdgeType
    file_path: str
    line: int
    is_resolved: bool = False   # True if target is a confirmed qualified name

@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: Severity
    category: str
    symbol_name: str
    file_path: str
    line: int
    message: str
    suggestion: str = ""

@dataclass(frozen=True)
class ParseError:
    file_path: str
    error_message: str
    line: int | None = None

@dataclass(frozen=True)
class RuleFailure:
    rule_id: str
    symbol_name: str
    error_message: str

@dataclass(frozen=True)
class LLMFailure:
    chain_name: str
    iteration: int
    error_message: str
    prompt_tokens: int = 0
    cost_usd: float = 0.0

@dataclass(frozen=True)
class ParseFailure:
    file_path: str
    error_type: str
    error_message: str
```

**Why this matters:** Without these, the coding agent will encounter `Symbol` in `ParseResult`, guess at its fields, encounter `Symbol` again in `RuleContext`, possibly with different guessed fields, and produce type errors throughout. Frozen dataclasses with explicit fields are the contract between all phases.

---

## Problem 3: No Actual Rules Are Defined

The plan defines the `AnalysisRule` Protocol and the `RuleEngine` executor, but provides **zero concrete rule implementations**. The golden file test strategy is shown, but there are no golden files to test against because there are no rules to test.

A prescriptive plan must include at least 3-5 reference rule implementations:

```python
# codemapper/rules/builtin/cm001_missing_else.py

class MissingElseBranchRule:
    """
    CM001: Detects if/elif chains without a final else clause.
    
    Rationale: An if/elif chain without else means there exists
    at least one code path where NO branch is taken, which may
    indicate an unhandled case.
    
    Only triggers on chains with 2+ branches (if/elif), not
    simple if statements.
    """

    @property
    def rule_id(self) -> str:
        return "CM001"

    @property
    def name(self) -> str:
        return "Missing else in if/elif chain"

    @property
    def default_severity(self) -> Severity:
        return Severity.LOW

    @property
    def category(self) -> str:
        return "control_flow"

    def check(self, context: RuleContext) -> list[Finding]:
        findings = []
        for node in ast.walk(context.ast_node):
            if not isinstance(node, ast.If):
                continue
            # Only care about if/elif chains (not bare if)
            if not (node.orelse and isinstance(node.orelse[0], ast.If)):
                continue
            # Walk to the terminal elif
            terminal = node
            depth = 1
            while terminal.orelse and isinstance(terminal.orelse[0], ast.If):
                terminal = terminal.orelse[0]
                depth += 1
            # Check if terminal has an else
            if not terminal.orelse:
                findings.append(Finding(
                    rule_id=self.rule_id,
                    severity=self.default_severity,
                    category=self.category,
                    symbol_name=context.symbol.qualified_name,
                    file_path=context.symbol.file_path,
                    line=node.lineno,
                    message=(
                        f"if/elif chain ({depth} branches) without "
                        f"final 'else' clause"
                    ),
                    suggestion=(
                        "Add 'else: raise ValueError(...)' or "
                        "'else: pass  # intentionally unhandled' "
                        "to make intent explicit"
                    ),
                ))
        return findings


# codemapper/rules/builtin/cm002_bare_except.py

class BareExceptRule:
    """
    CM002: Detects bare 'except:' or 'except Exception:' with no body 
    action (silently swallowing errors).
    """

    @property
    def rule_id(self) -> str:
        return "CM002"

    @property
    def name(self) -> str:
        return "Bare or overly broad exception handler"

    @property
    def default_severity(self) -> Severity:
        return Severity.HIGH

    @property
    def category(self) -> str:
        return "error_handling"

    def check(self, context: RuleContext) -> list[Finding]:
        findings = []
        for node in ast.walk(context.ast_node):
            if not isinstance(node, ast.ExceptHandler):
                continue

            # Bare except (catches SystemExit, KeyboardInterrupt)
            if node.type is None:
                findings.append(Finding(
                    rule_id=self.rule_id,
                    severity=Severity.HIGH,
                    category=self.category,
                    symbol_name=context.symbol.qualified_name,
                    file_path=context.symbol.file_path,
                    line=node.lineno,
                    message=(
                        "Bare 'except:' catches ALL exceptions including "
                        "SystemExit and KeyboardInterrupt"
                    ),
                    suggestion="Use 'except Exception:' at minimum",
                ))

            # except Exception: pass (swallowing)
            elif (
                self._is_exception_type(node.type, "Exception")
                and self._body_is_pass_or_ellipsis(node.body)
            ):
                findings.append(Finding(
                    rule_id=self.rule_id,
                    severity=Severity.MEDIUM,
                    category=self.category,
                    symbol_name=context.symbol.qualified_name,
                    file_path=context.symbol.file_path,
                    line=node.lineno,
                    message="Exception caught and silently swallowed",
                    suggestion="At minimum, log the exception: logger.exception('...')",
                ))
        return findings

    def _is_exception_type(self, node: ast.expr, name: str) -> bool:
        return isinstance(node, ast.Name) and node.id == name

    def _body_is_pass_or_ellipsis(self, body: list[ast.stmt]) -> bool:
        if len(body) != 1:
            return False
        stmt = body[0]
        if isinstance(stmt, ast.Pass):
            return True
        if (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and stmt.value.value is ...
        ):
            return True
        return False


# codemapper/rules/builtin/cm003_unguarded_none_return.py

class UnguardedNoneReturnRule:
    """
    CM003: Detects functions that can return None (explicitly or
    implicitly) where callers in the graph don't check for None.
    
    This is a GRAPH-AWARE rule — it uses the CodeGraph to find
    callers and check if they guard against None.
    """

    @property
    def rule_id(self) -> str:
        return "CM003"

    @property
    def name(self) -> str:
        return "Unguarded None return value"

    @property
    def default_severity(self) -> Severity:
        return Severity.MEDIUM

    @property
    def category(self) -> str:
        return "none_safety"

    def check(self, context: RuleContext) -> list[Finding]:
        findings = []

        if context.symbol.symbol_type not in (
            SymbolType.FUNCTION, SymbolType.METHOD
        ):
            return findings

        # Check if this function can return None
        can_return_none = self._can_return_none(context.ast_node)
        if not can_return_none:
            return findings

        # Check if return type annotation acknowledges None
        has_none_annotation = (
            context.symbol.return_annotation is not None
            and "None" in context.symbol.return_annotation
        )

        if not has_none_annotation and can_return_none:
            findings.append(Finding(
                rule_id=self.rule_id,
                severity=Severity.MEDIUM,
                category=self.category,
                symbol_name=context.symbol.qualified_name,
                file_path=context.symbol.file_path,
                line=context.symbol.line_start,
                message=(
                    f"Function can return None but return type "
                    f"'{context.symbol.return_annotation or 'untyped'}' "
                    f"doesn't indicate this"
                ),
                suggestion="Annotate return type as '-> X | None'",
            ))

        # Graph-aware: check callers
        callers = context.graph.get_callers(
            context.symbol.qualified_name
        )
        for caller_qname in callers:
            caller_sym = context.symbol_table.get(caller_qname)
            if caller_sym:
                # Heuristic: check if caller's source contains
                # a None check after the call
                # (This is simplified — production version would
                # do proper data flow analysis)
                caller_source = self._get_source_for(
                    caller_sym, context
                )
                call_name = context.symbol.name
                if (
                    f"{call_name}" in caller_source
                    and f"if {call_name}" not in caller_source
                    and f"is None" not in caller_source
                    and f"is not None" not in caller_source
                    and f"if not " not in caller_source
                ):
                    findings.append(Finding(
                        rule_id=self.rule_id,
                        severity=Severity.HIGH,
                        category=self.category,
                        symbol_name=caller_qname,
                        file_path=caller_sym.file_path,
                        line=caller_sym.line_start,
                        message=(
                            f"Calls '{context.symbol.name}' which can "
                            f"return None, but doesn't check for None"
                        ),
                        suggestion=(
                            f"Add: 'if result is None: ...' after "
                            f"calling {context.symbol.name}()"
                        ),
                    ))

        return findings

    def _can_return_none(self, func_node: ast.AST) -> bool:
        """Check if a function has any path that returns None."""
        returns = [n for n in ast.walk(func_node) if isinstance(n, ast.Return)]
        
        if not returns:
            return True  # no return statement = implicit None

        has_bare_return = any(r.value is None for r in returns)
        has_explicit_none = any(
            r.value is not None
            and isinstance(r.value, ast.Constant)
            and r.value.value is None
            for r in returns
        )
        
        # Also: if not all code paths have a return, 
        # the function can fall through to None
        has_value_return = any(
            r.value is not None
            and not (isinstance(r.value, ast.Constant) and r.value.value is None)
            for r in returns
        )
        
        return has_bare_return or has_explicit_none or (
            has_value_return and len(returns) < self._count_branches(func_node)
        )

    def _count_branches(self, node: ast.AST) -> int:
        """Rough count of code branches that need return coverage."""
        count = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.ExceptHandler)):
                count += 1
        return count
```

**Why these examples are essential:** They demonstrate three different complexity levels of rules:
1. **CM001** — Pure AST, no graph needed, single-node analysis
2. **CM002** — AST with pattern matching on subtrees
3. **CM003** — Graph-aware rule that cross-references callers (the novel part of CodeMapper)

Without these, a coding agent doesn't understand the expected sophistication gradient.

---

## Problem 4: Phase 3 Is Entirely Missing

The plan jumps from Phase 2 (Rules Engine) to Phase 4 (Runtime Observer), completely skipping **Phase 3: Quality Tool Integration & Diagram Generation**. This is the phase that produces the primary user-visible output.

```python
# MISSING: Diagram Generation

class MermaidGenerator:
    """Generates Mermaid diagram strings from the CodeGraph."""

    def __init__(self, graph: CodeGraph, symbols: dict[str, Symbol]):
        self.graph = graph
        self.symbols = symbols

    def class_diagram(self, max_classes: int = 50) -> str:
        """
        Generate Mermaid classDiagram.
        
        Groups by module, shows inheritance and composition edges,
        includes method signatures for classes with ≤10 methods.
        """
        lines = ["classDiagram"]
        classes = sorted(
            [
                (qname, sym) for qname, sym in self.symbols.items()
                if sym.symbol_type == SymbolType.CLASS
            ],
            key=lambda x: self.graph.get_edge_count(x[0]),
            reverse=True,
        )[:max_classes]

        for qname, sym in classes:
            safe_name = self._safe_mermaid_id(sym.name)
            lines.append(f"    class {safe_name} {{")
            
            methods = [
                (mq, ms) for mq, ms in self.symbols.items()
                if ms.symbol_type == SymbolType.METHOD
                and mq.startswith(qname + ".")
                and "." not in mq[len(qname) + 1:]  # direct child only
            ]
            
            for mq, ms in methods[:10]:  # cap at 10 methods
                vis = "+" if ms.is_public else "-"
                params = ", ".join(
                    f"{p.name}: {p.type_hint or 'Any'}"
                    for p in ms.parameters
                )
                ret = ms.return_annotation or "None"
                lines.append(f"        {vis}{ms.name}({params}) {ret}")

            if len(methods) > 10:
                lines.append(f"        ... +{len(methods) - 10} more")
            lines.append("    }")

        # Edges
        class_qnames = {qname for qname, _ in classes}
        for src, dst, etype in self.graph.get_edges():
            if src in class_qnames and dst in class_qnames:
                src_name = self._safe_mermaid_id(self.symbols[src].name)
                dst_name = self._safe_mermaid_id(self.symbols[dst].name)
                if etype == EdgeType.INHERITS:
                    lines.append(f"    {dst_name} <|-- {src_name}")
                elif etype == EdgeType.COMPOSES:
                    lines.append(f"    {src_name} *-- {dst_name}")

        return "\n".join(lines)

    def call_graph(
        self,
        root: str | None = None,
        max_depth: int = 5,
        max_nodes: int = 80,
    ) -> str:
        """
        Generate Mermaid flowchart of function calls.
        
        If root is specified, shows the subgraph reachable from root.
        Otherwise shows the most-connected nodes.
        """
        lines = ["graph LR"]

        if root:
            nodes = self.graph.get_descendants(root, max_depth=max_depth)
            nodes = set(list(nodes)[:max_nodes])
            nodes.add(root)
        else:
            nodes = set(
                self.graph.get_most_connected_nodes(max_nodes)
            )

        emitted_edges: set[tuple[str, str]] = set()
        for node in nodes:
            for src, dst, etype in self.graph.get_edges_for_node(node):
                if etype != EdgeType.CALLS:
                    continue
                if dst not in nodes:
                    continue
                edge_key = (src, dst)
                if edge_key in emitted_edges:
                    continue
                emitted_edges.add(edge_key)

                src_label = self._short_label(src)
                dst_label = self._short_label(dst)
                src_id = self._safe_mermaid_id(src)
                dst_id = self._safe_mermaid_id(dst)
                lines.append(f"    {src_id}[{src_label}] --> {dst_id}[{dst_label}]")

        return "\n".join(lines)

    def module_dependency_graph(self) -> str:
        """Module-level import dependency diagram."""
        lines = ["graph TD"]
        modules = {
            qname: sym for qname, sym in self.symbols.items()
            if sym.symbol_type == SymbolType.MODULE
        }

        for src, dst, etype in self.graph.get_edges():
            if etype != EdgeType.IMPORTS:
                continue
            src_mod = self._module_of(src)
            dst_mod = self._module_of(dst)
            if src_mod and dst_mod and src_mod != dst_mod:
                src_id = self._safe_mermaid_id(src_mod)
                dst_id = self._safe_mermaid_id(dst_mod)
                lines.append(f"    {src_id} --> {dst_id}")

        return "\n".join(lines)

    def _safe_mermaid_id(self, name: str) -> str:
        """Mermaid IDs can't contain dots or special chars."""
        return name.replace(".", "_").replace("-", "_")

    def _short_label(self, qualified_name: str) -> str:
        """Show 'Class.method' or just 'function'."""
        parts = qualified_name.split(".")
        if len(parts) >= 2:
            return f"{parts[-2]}.{parts[-1]}"
        return parts[-1]

    def _module_of(self, qualified_name: str) -> str | None:
        parts = qualified_name.split(".")
        for i in range(len(parts), 0, -1):
            candidate = ".".join(parts[:i])
            if candidate in self.symbols and self.symbols[candidate].symbol_type == SymbolType.MODULE:
                return candidate
        return parts[0] if parts else None


# MISSING: Quality Tool Orchestrator

class QualityToolRunner:
    """Runs external quality tools and normalizes their output."""

    TOOL_CONFIGS = {
        "pylint": {
            "cmd": ["python", "-m", "pylint", "--output-format=json2"],
            "parser": "_parse_pylint",
        },
        "mypy": {
            "cmd": ["python", "-m", "mypy", "--output=json"],
            "parser": "_parse_mypy",
        },
        "bandit": {
            "cmd": ["python", "-m", "bandit", "-r", "-f", "json"],
            "parser": "_parse_bandit",
        },
        "radon": {
            "cmd": ["python", "-m", "radon", "cc", "-j"],
            "parser": "_parse_radon",
        },
    }

    def run_all(
        self,
        project_root: Path,
        enabled_tools: list[str],
        timeout: int = 300,
    ) -> list[Finding]:
        findings = []
        for tool_name in enabled_tools:
            if tool_name not in self.TOOL_CONFIGS:
                continue
            config = self.TOOL_CONFIGS[tool_name]
            try:
                result = subprocess.run(
                    config["cmd"] + [str(project_root)],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=str(project_root),
                )
                parser = getattr(self, config["parser"])
                tool_findings = parser(result.stdout)
                findings.extend(tool_findings)
            except subprocess.TimeoutExpired:
                findings.append(Finding(
                    rule_id=f"TOOL_{tool_name.upper()}",
                    severity=Severity.INFO,
                    category="tool_error",
                    symbol_name="",
                    file_path="",
                    line=0,
                    message=f"{tool_name} timed out after {timeout}s",
                ))
            except FileNotFoundError:
                findings.append(Finding(
                    rule_id=f"TOOL_{tool_name.upper()}",
                    severity=Severity.INFO,
                    category="tool_error",
                    symbol_name="",
                    file_path="",
                    line=0,
                    message=f"{tool_name} not installed",
                    suggestion=f"pip install {tool_name}",
                ))
        return findings
```

---

## Problem 5: The CLI Is a Single-Line Mention

`cli.py` is listed in the directory structure and mentioned as "Entrypoint" with no further detail. For a tool whose primary interface IS the CLI, this is a significant omission:

```python
# What the plan should specify:

"""
CLI Commands and Arguments:

codemapper scan <path>
    --config <path>              # .codemapper.toml location
    --format json|html|text      # output format
    --output <path>              # output directory
    --severity-threshold <level> # exit 1 if findings above this
    --phases parse,analyze,diagram  # which phases to run
    --include <glob>             # override config includes
    --exclude <glob>             # override config excludes
    --cache / --no-cache         # enable/disable SQLite cache
    --parallel <N>               # max parser workers
    --verbose / --quiet          # log level
    --diff <git-ref>             # only analyze changed files since ref

codemapper diagram <path>
    --type class|call|module|all
    --format mermaid|plantuml|d3
    --root <qualified.name>      # start diagram from this node
    --depth <N>                  # max depth from root
    --max-nodes <N>

codemapper observe <path-to-app>
    --mode targeted|full|sampling
    --overhead-budget <percent>
    --output <path>
    --duration <seconds>         # auto-stop after N seconds

codemapper generate-tests <path>
    --provider anthropic|openai|ollama
    --model <model-name>
    --max-cost <usd>
    --output-dir <path>
    --sandbox docker|bwrap|none
    --chains <N>                 # max logic chains to process

codemapper report <path>
    --compare <previous-report>  # diff mode
    --baseline <path>            # suppress known findings

Exit codes:
    0 — success, no findings above threshold
    1 — findings above threshold detected
    2 — CodeMapper itself errored (parse failure, config error)
"""
```

---

## Problem 6: The Import Map Construction Is Missing

The `NameResolver` receives an `import_map: dict[str, dict[str, str]]` but the plan never shows how this is built. This is a non-trivial piece:

```python
class ImportMapBuilder:
    """
    Builds a mapping of module → {local_name: qualified_name}
    by analyzing import statements in each file.
    """

    def build(self, parse_results: list[ParseResult]) -> dict[str, dict[str, str]]:
        import_map: dict[str, dict[str, str]] = {}

        for result in parse_results:
            module_name = self._file_to_module(result.file_path)
            module_imports: dict[str, str] = {}

            tree = ast.parse(Path(result.file_path).read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        # import os → {"os": "os"}
                        # import os as operating_system → {"operating_system": "os"}
                        local = alias.asname or alias.name
                        module_imports[local] = alias.name

                elif isinstance(node, ast.ImportFrom):
                    base_module = node.module or ""
                    # Handle relative imports
                    if node.level > 0:
                        base_module = self._resolve_relative_import(
                            module_name, base_module, node.level
                        )

                    for alias in node.names:
                        if alias.name == "*":
                            # from module import * → need to expand
                            star_names = self._expand_star_import(base_module)
                            module_imports.update(star_names)
                        else:
                            # from os.path import join → {"join": "os.path.join"}
                            # from os.path import join as j → {"j": "os.path.join"}
                            local = alias.asname or alias.name
                            module_imports[local] = f"{base_module}.{alias.name}"

            import_map[module_name] = module_imports

        return import_map

    def _resolve_relative_import(
        self, current_module: str, target: str, level: int
    ) -> str:
        """
        Resolve relative imports.
        
        current_module = "myapp.services.user"
        level = 1, target = "models" → "myapp.services.models"
        level = 2, target = "utils" → "myapp.utils"
        """
        parts = current_module.split(".")
        # Go up 'level' packages
        base_parts = parts[: max(0, len(parts) - level)]
        if target:
            return ".".join(base_parts + [target])
        return ".".join(base_parts)

    def _expand_star_import(self, module: str) -> dict[str, str]:
        """
        Expand 'from x import *'.
        
        If the module defines __all__, use that.
        Otherwise, all public names.
        
        NOTE: This is inherently imprecise for unanalyzed 
        third-party modules. Return empty and log a warning.
        """
        # Check if we've already parsed this module
        # If so, return its public symbols
        # If not (third-party), return {} and flag as unresolved
        return {}
```

---

## Problem 7: The CodeGraph Facade Needs Flesh

`CodeGraph` is the most-used object in the system — every rule, every diagram generator, the reconciler, the LLM context builder all depend on it. It has one method shown (`get_callers`) with `pass`:

```python
class CodeGraph:
    """
    Read-only graph facade over rustworkx.
    
    This is the PRIMARY interface that all downstream phases use.
    All methods are read-only. The graph is built by GraphBuilder
    and frozen.
    """

    def __init__(
        self,
        graph: rx.PyDiGraph,
        node_index: dict[str, int],    # qualified_name → rustworkx node index
        reverse_index: dict[int, str], # rustworkx node index → qualified_name
    ):
        self._graph = graph
        self._node_idx = node_index
        self._reverse_idx = reverse_index

    def has_node(self, qualified_name: str) -> bool:
        return qualified_name in self._node_idx

    def has_edge(self, src: str, dst: str) -> bool:
        src_idx = self._node_idx.get(src)
        dst_idx = self._node_idx.get(dst)
        if src_idx is None or dst_idx is None:
            return False
        return self._graph.has_edge(src_idx, dst_idx)

    def get_callers(self, qualified_name: str) -> frozenset[str]:
        """All nodes with a CALLS edge pointing TO this node."""
        idx = self._node_idx.get(qualified_name)
        if idx is None:
            return frozenset()
        predecessors = self._graph.predecessor_indices(idx)
        return frozenset(
            self._reverse_idx[p]
            for p in predecessors
            if self._get_edge_type(p, idx) == EdgeType.CALLS
        )

    def get_callees(self, qualified_name: str) -> frozenset[str]:
        """All nodes this node CALLS."""
        idx = self._node_idx.get(qualified_name)
        if idx is None:
            return frozenset()
        successors = self._graph.successor_indices(idx)
        return frozenset(
            self._reverse_idx[s]
            for s in successors
            if self._get_edge_type(idx, s) == EdgeType.CALLS
        )

    def get_ancestors(
        self, qualified_name: str, edge_type: EdgeType | None = None
    ) -> frozenset[str]:
        """All nodes that transitively reach this node."""
        idx = self._node_idx.get(qualified_name)
        if idx is None:
            return frozenset()
        ancestors = rx.ancestors(self._graph, idx)
        result = {self._reverse_idx[a] for a in ancestors}
        if edge_type:
            result = {
                n for n in result
                if self._has_path_of_type(n, qualified_name, edge_type)
            }
        return frozenset(result)

    def get_descendants(
        self, qualified_name: str, max_depth: int = 10
    ) -> frozenset[str]:
        """All nodes transitively reachable FROM this node."""
        idx = self._node_idx.get(qualified_name)
        if idx is None:
            return frozenset()
        visited: set[int] = set()
        self._bfs(idx, max_depth, visited)
        return frozenset(self._reverse_idx[v] for v in visited)

    def get_edges(self) -> list[tuple[str, str, EdgeType]]:
        """All edges in the graph."""
        result = []
        for edge_idx in self._graph.edge_indices():
            src_idx, dst_idx = self._graph.get_edge_endpoints_by_index(edge_idx)
            edge_data = self._graph.get_edge_data_by_index(edge_idx)
            result.append((
                self._reverse_idx[src_idx],
                self._reverse_idx[dst_idx],
                edge_data["type"],
            ))
        return result

    def get_edges_for_node(
        self, qualified_name: str
    ) -> list[tuple[str, str, EdgeType]]:
        """All edges where this node is src OR dst."""
        idx = self._node_idx.get(qualified_name)
        if idx is None:
            return []
        result = []
        for succ in self._graph.successor_indices(idx):
            etype = self._get_edge_type(idx, succ)
            result.append((qualified_name, self._reverse_idx[succ], etype))
        for pred in self._graph.predecessor_indices(idx):
            etype = self._get_edge_type(pred, idx)
            result.append((self._reverse_idx[pred], qualified_name, etype))
        return result

    def get_edge_count(self, qualified_name: str) -> int:
        idx = self._node_idx.get(qualified_name)
        if idx is None:
            return 0
        return (
            len(self._graph.successor_indices(idx))
            + len(self._graph.predecessor_indices(idx))
        )

    def get_most_connected_nodes(self, n: int) -> list[str]:
        """Top N nodes by total degree (in + out edges)."""
        counts = [
            (self._reverse_idx[idx], self.get_edge_count(self._reverse_idx[idx]))
            for idx in self._graph.node_indices()
        ]
        counts.sort(key=lambda x: x[1], reverse=True)
        return [name for name, _ in counts[:n]]

    def find_cycles(self) -> list[list[str]]:
        """Detect circular dependencies."""
        try:
            cycles = rx.digraph_find_cycle(self._graph)
            # Convert index-based cycles to name-based
            return [
                [self._reverse_idx[idx] for idx in cycle]
                for cycle in cycles
            ]
        except rx.DAGHasCycle:
            # Graph has cycles — use different algorithm
            # for enumerating them
            pass
        return []

    def _get_edge_type(self, src_idx: int, dst_idx: int) -> EdgeType:
        edge_data = self._graph.get_edge_data(src_idx, dst_idx)
        return edge_data["type"]

    def _bfs(
        self, start: int, max_depth: int, visited: set[int]
    ) -> None:
        queue: collections.deque[tuple[int, int]] = collections.deque(
            [(start, 0)]
        )
        while queue:
            node, depth = queue.popleft()
            if node in visited or depth > max_depth:
                continue
            visited.add(node)
            for succ in self._graph.successor_indices(node):
                queue.append((succ, depth + 1))
```

---

## Problem 8: Missing Orchestrator

The plan defines individual components beautifully but never shows how they connect. There is no main pipeline orchestrator:

```python
class CodeMapperEngine:
    """
    Main orchestrator. Runs the analysis pipeline in phase order,
    passing immutable artifacts between phases.
    """

    def __init__(self, config: CodeMapperConfig):
        self.config = config
        self.parser = CachingParser(
            inner=PythonASTParser(),
            cache_db=config.cache_path / "codemapper_cache.db",
        )

    def run(self, project_root: Path) -> AnalysisReport:
        # Phase 1: Parse
        files = self._discover_files(project_root)
        parse_results = parse_project(
            files,
            max_workers=self.config.parallel_workers,
        )
        
        # Build import map (needed for name resolution)
        import_map = ImportMapBuilder().build(parse_results)

        # Phase 1.5: Name Resolution + Graph Construction
        all_symbols = {}
        all_raw_edges = []
        parse_errors = []
        for result in parse_results:
            for sym in result.symbols:
                all_symbols[sym.qualified_name] = sym
            all_raw_edges.extend(result.raw_edges)
            parse_errors.extend(result.parse_errors)

        resolver = NameResolver(
            symbol_table=all_symbols,
            import_map=import_map,
            astroid_modules=self._build_astroid_modules(parse_results),
        )

        builder = GraphBuilder()
        resolution_failures = []
        for edge in all_raw_edges:
            if edge.is_resolved:
                builder.add_edge(edge.source, edge.target, edge.edge_type)
            else:
                resolved = resolver.resolve_call_target(
                    edge.target, edge.source
                )
                if resolved:
                    builder.add_edge(edge.source, resolved, edge.edge_type)
                else:
                    resolution_failures.append(edge.target)

        graph = builder.finalize()

        # Phase 2: Analysis Rules
        rule_engine = RuleEngine()
        rule_engine.discover_rules()
        findings, rule_failures = rule_engine.execute(
            all_symbols, graph, self.config.rules_config
        )

        # Phase 3: Quality Tools + Diagrams
        if "quality" in self.config.phases:
            tool_findings = QualityToolRunner().run_all(
                project_root, self.config.enabled_tools
            )
            findings.extend(tool_findings)

        diagrams = {}
        if "diagram" in self.config.phases:
            gen = MermaidGenerator(graph, all_symbols)
            diagrams["class_diagram"] = gen.class_diagram()
            diagrams["call_graph"] = gen.call_graph()
            diagrams["module_dependencies"] = gen.module_dependency_graph()

        # Assemble report
        total_edges = len(all_raw_edges)
        resolved_edges = total_edges - len(resolution_failures)
        
        return AnalysisReport(
            symbols=all_symbols,
            graph=graph,
            findings=sorted(findings, key=lambda f: f.severity.value),
            diagrams=diagrams,
            parse_failures=[
                ParseFailure(e.file_path, "SyntaxError", e.error_message)
                for e in parse_errors
            ],
            resolution_failures=resolution_failures,
            rule_failures=rule_failures,
            llm_failures=[],
            analysis_coverage=1.0 - (
                len(parse_errors) / max(len(files), 1)
            ),
            resolution_rate=(
                resolved_edges / max(total_edges, 1)
            ),
        )

    def _discover_files(self, root: Path) -> list[Path]:
        """Find all Python files, respecting exclude patterns."""
        all_files = list(root.rglob("*.py"))
        return [
            f for f in all_files
            if not any(
                f.match(pattern) for pattern in self.config.exclude_patterns
            )
        ]
```

---

## Summary Scorecard

```
┌───────────────────────────────────────┬────────┬─────────────────────────────┐
│ Aspect                                │ Grade  │ Issue                       │
├───────────────────────────────────────┼────────┼─────────────────────────────┤
│ Architecture & Principles             │  A-    │ DDD misnomer was dropped ✓  │
│                                       │        │ but no orchestrator shown   │
│                                       │        │                             │
│ Data Models                           │  D     │ Most models undefined       │
│                                       │        │ Agent will guess wrong      │
│                                       │        │                             │
│ Phase 1: Parsing                      │  B+    │ Good structure, but         │
│                                       │        │ ImportMapBuilder missing    │
│                                       │        │                             │
│ Phase 1: Name Resolution              │  C     │ Identified as critical but  │
│                                       │        │ entirely stubbed with pass  │
│                                       │        │                             │
│ Phase 2: Rules Engine                 │  B-    │ Protocol good, zero         │
│                                       │        │ concrete rules provided     │
│                                       │        │                             │
│ Phase 3: Diagrams + Quality           │  F     │ Completely absent           │
│                                       │        │                             │
│ Phase 4: Runtime Observer             │  B     │ All key pieces present      │
│                                       │        │                             │
│ Phase 5: LLM Test Generation          │  B-    │ Sandbox good, but context   │
│                                       │        │ bundle + prompts missing    │
│                                       │        │                             │
│ CodeGraph Facade                      │  D     │ One method with pass,       │
│                                       │        │ used by everything          │
│                                       │        │                             │
│ Pipeline Orchestration                │  F     │ No main engine connecting   │
│                                       │        │ all phases                  │
│                                       │        │                             │
│ CLI Specification                     │  F     │ Single line mention         │
│                                       │        │                             │
│ Testing Strategy                      │  B     │ Golden files shown,         │
│                                       │        │ no integration test spec    │
│                                       │        │                             │
│ Dependency Specification              │  F     │ No pyproject.toml,          │
│                                       │        │ no dependency list          │
│                                       │        │                             │
│ Error Handling Philosophy             │  B+    │ Graceful degradation good   │
│                                       │        │                             │
│ Sequencing / Build Order              │  C     │ Phases numbered but no      │
│                                       │        │ dependency graph between    │
│                                       │        │ implementation tasks        │
├───────────────────────────────────────┼────────┼─────────────────────────────┤
│ OVERALL                               │  C+    │ Good skeleton, not yet      │
│                                       │        │ implementable as-is         │
└───────────────────────────────────────┴────────┴─────────────────────────────┘
```

**Bottom line:** This plan correctly identifies the components and their interfaces, but a coding agent cannot execute it without getting stuck on the `pass` stubs in the most critical components. It needs the name resolver algorithm, the CodeGraph facade methods, the diagram generators, at least 3 reference rules, the pipeline orchestrator, the CLI specification, and a `pyproject.toml` with dependencies before a coding agent can run with it autonomously.