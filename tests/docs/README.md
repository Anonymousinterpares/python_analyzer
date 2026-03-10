# Test Suite Documentation

This directory contains descriptions of the test suite for the Python Analyzer (CodeMapper) project. Each test file is designed to verify specific components of the pipeline, from AST parsing and relationship mapping to LLM-driven test generation and runtime observation.

## Core Component Tests

### `test_parser_adapter.py`
- **What it does:** Verifies the basic functionality of the `PythonASTParser`.
- **How it works:** It feeds the parser valid Python code, code with syntax errors, and non-existent file paths, then asserts that the parser correctly extracts symbols or reports errors in a `ParseResult` object.

### `test_import_builder.py`
- **What it does:** Validates the construction of the global import map.
- **How it works:** Analyzes `import`, `import as`, `from ... import`, and relative imports across different files to ensure local names are correctly mapped to fully qualified names.

### `test_parser_resolver.py`
- **What it does:** Tests the `NameResolver` engine, which is the heart of the call-graph construction.
- **How it works:** Exercises the **LEGB scoping** rules (Local, Enclosing, Global, Builtins), handles imported names, and resolves attributes through simple class hierarchies.

### `test_astroid_inference.py`
- **What it does:** Verifies deep attribute resolution using the `astroid` library.
- **How it works:** Tests complex cases like `self.repo.save()` where the type of `self.repo` must be inferred from the `__init__` method assignments to resolve the `save()` call to the correct class method.

### `test_core_graph.py`
- **What it does:** Validates the structural integrity of the `CodeGraph` and `GraphBuilder`.
- **How it works:** Uses standard unit tests and **Property-Based Testing** (via Hypothesis) to ensure that graph invariants (node/edge counts, reachability, read-only constraints) always hold regardless of input complexity.

### `test_serialization.py`
- **What it does:** Ensures that AST nodes can be safely serialized to strings and deserialized back into functional AST objects.
- **How it works:** Performs round-trip tests for `Symbol` and `RawEdge` objects, verifying that `ast.unparse` and `ast.parse` logic (centralized in `utils.py`) preserves the structure and type of the nodes.

## Analysis & Rules Tests

### `test_cm001_missing_else.py`
- **What it does:** Golden file test for Rule **CM001** (Missing else branch).
- **How it works:** Compares findings from a specific "flawed" input file against an expected JSON result, ensuring the rule correctly identifies `if/elif` chains without terminal `else` clauses.

### `test_cm003_crossfile.py`
- **What it does:** Tests Rule **CM003** (Unguarded None) in a multi-file scenario.
- **How it works:** Sets up two modules where one returns `None` and the other calls it without a check. It verifies that the `RuleEngine` can use the `CodeGraph` to flag the caller in a different file.

### `test_cm_extended_rules.py`
- **What it does:** Tests Rule **CM002** (Bare except/swallowing) and **CM003** (Unguarded None - single file).
- **How it works:** Feeds various code patterns (bare `except:`, `except Exception: pass`, implicit `None` returns) into the rule engine and asserts that the expected high/medium severity findings are generated.

### `test_quality_runner.py`
- **What it does:** Validates integration with external tools like **Pylint** and **MyPy**.
- **How it works:** Runs a `QualityToolRunner` on a deliberately flawed file and verifies that the stdout from these tools is correctly normalized into the internal `Finding` model.

## Engine & Pipeline Integration Tests

### `test_caching.py`
- **What it does:** Tests the `CachingParser` and `TransitiveCacheInvalidator`.
- **How it works:** Verifies that unchanged files are served from the SQLite cache and that changing a low-level dependency correctly "stales" all parent modules that import it.

### `test_engine_integration.py`
- **What it does:** End-to-end integration test for the `CodeMapperEngine`.
- **How it works:** Simulates a mini-project on disk, runs the full pipeline (Parse -> Resolve -> Graph -> Analyze -> Diagram), and asserts that symbols are found, inheritance is captured, and rules are triggered.

### `test_golden_files.py`
- **What it does:** Tests the engine against complex real-world scenarios.
- **How it works:** Sets up projects with circular dependencies, broken imports, and deep multi-level MRO inheritance to ensure the engine is robust and resolves names accurately across multiple layers.

### `test_integration_failures.py`
- **What it does:** Verifies the pipeline execution flow.
- **How it works:** Manually triggers the different phases of the engine and ensures that findings from one phase are correctly passed to the next.

### `test_negative_cases.py`
- **What it does:** Tests the system's "graceful degradation" and error handling.
- **How it works:** Provides malformed configuration files, files with syntax errors, and empty files to ensure the engine reports issues without crashing.

## Specialized Feature Tests

### `test_hook.py`
- **What it does:** Validates the runtime instrumentation hook.
- **How it works:** Uses a `sys.meta_path` import hook to wrap targeted functions with tracing logic at import time. It then calls these functions and verifies that call events are captured.

### `test_mermaid_generator.py`
- **What it does:** Ensures that Mermaid diagrams are generated correctly.
- **How it works:** Analyzes a project and checks the generated `classDiagram` and `flowchart TD` text for specific structural markers, inheritance arrows (`<|--`), and call edges (`-->`).

### `test_sandbox.py`
- **What it does:** Tests the execution of generated tests in an isolated sandbox.
- **How it works:** Runs `pytest` inside a restricted environment (using `bwrap` or similar isolation) and verifies that passing and failing tests are reported accurately.

### `test_agent.py` & `test_agent_refinement.py`
- **What it does:** Tests the LLM-driven test generation logic.
- **How it works:** 
    - `test_agent.py` verifies logic chain extraction (identifying high-risk call paths) and context bundle generation.
    - `test_agent_refinement.py` mocks an LLM interaction to ensure the agent correctly retries and refines test code if the initial sandbox run fails.
