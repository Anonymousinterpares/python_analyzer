import os
import ast
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

from typing import Any, Optional, Sequence

from codemapper.core.models import Symbol, ParseError, ParseResult, AnalysisReport, RuleFailure, LLMFailure
from codemapper.core.graph import GraphBuilder
from codemapper.core.utils import PathResolver
from codemapper.parser.adapter import PythonASTParser
from codemapper.parser.resolver import NameResolver, ImportMapBuilder
from codemapper.parser.cache import CachingParser, TransitiveCacheInvalidator
from codemapper.rules.engine import RuleEngine
from codemapper.rules.external import QualityToolRunner
from codemapper.reporters.mermaid import MermaidGenerator

from codemapper.config.settings import Config
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.core.engine")

class CodeMapperEngine:
    """
    The orchestrator that manages the analysis pipeline.
    Phase 1: Parse (with Caching)
    Phase 1.5: Resolve & Build Graph
    Phase 2: Analyze Rules
    """
    def __init__(self, project_root: Path, config: Config | None = None, max_workers: int | None = None, cache_dir: Path | None = None):
        self.project_root = project_root.resolve()
        self.config = config or Config()
        self.path_resolver = PathResolver(self.project_root)
        self.max_workers = max_workers or min(os.cpu_count() or 4, 8)
        
        # Setup Caching
        self.cache_dir = cache_dir or self.project_root / ".codemapper_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._parser: Optional[CachingParser] = None
        
        self.rule_engine = RuleEngine()
        self.rule_engine.discover_rules()

    @property
    def parser(self) -> CachingParser:
        if self._parser is None:
            self._parser = CachingParser(PythonASTParser(), self.cache_dir / "analysis.db")
        return self._parser

    def _discover_files(self) -> list[Path]:
        all_py = list(self.project_root.rglob("*.py"))
        # Filter out anything inside cache_dir
        return [p for p in all_py if not str(p.resolve()).startswith(str(self.cache_dir.resolve()))]

    @staticmethod
    def _parse_worker(parser_init_args: Sequence[Any], file_path: Path, module_name: str, bypass_cache: bool = False) -> ParseResult:
        # Re-initialize parser in the worker process to avoid pickling SQLite connections
        cache_db_path, = parser_init_args
        parser = CachingParser(PythonASTParser(), cache_db_path)
        return parser.parse_file(file_path, module_name, bypass_cache=bypass_cache)

    def run(self, changed_files: set[Path] | None = None) -> AnalysisReport:
        files = self._discover_files()
        logger.info(f"Starting analysis run on {len(files)} files")
        
        # Transitive Invalidation
        stale_files = set()
        if changed_files:
            invalidator = TransitiveCacheInvalidator(self.parser.cache, self.path_resolver)
            invalidator.load_from_cache()
            stale_files = invalidator.get_stale_files(changed_files)
            logger.info(f"Transitive invalidation found {len(stale_files)} stale files")
            files = list(set(files) | stale_files)

        # Phase 1: Parallel Parsing
        parse_results: list[ParseResult] = []
        parser_args = (self.cache_dir / "analysis.db",)
        
        if self.max_workers > 1 and len(files) > 1:
            with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_file = {
                    executor.submit(
                        self._parse_worker, 
                        parser_args, 
                        f, 
                        self.path_resolver.get_module_name(f),
                        bypass_cache=(f in stale_files)
                    ): f 
                    for f in files
                }
                for future in as_completed(future_to_file):
                    try:
                        parse_results.append(future.result())
                    except Exception as e:
                        file_path = future_to_file[future]
                        logger.error(f"Worker crash for {file_path}: {e}")
                        parse_results.append(ParseResult(
                            file_path=file_path,
                            ast_hash="",
                            symbols=(),
                            raw_edges=(),
                            parse_errors=(ParseError(file_path=file_path, message=f"Worker crash: {e}"),)
                        ))
        else:
            # Sequential fallback for small sets or single core
            for f in files:
                try:
                    parse_results.append(self.parser.parse_file(
                        f, 
                        self.path_resolver.get_module_name(f),
                        bypass_cache=(f in stale_files)
                    ))
                except Exception as e:
                    logger.error(f"Parse error for {f}: {e}")
                    parse_results.append(ParseResult(
                        file_path=f,
                        ast_hash="",
                        symbols=(),
                        raw_edges=(),
                        parse_errors=(ParseError(file_path=f, message=str(e)),)
                    ))

        # Collect all symbols and build import map
        all_symbols: dict[str, Symbol] = {}
        for res in parse_results:
            for sym in res.symbols:
                all_symbols[sym.qualified_name] = sym
        
        import_builder = ImportMapBuilder()
        import_map = import_builder.build(parse_results)

        # Phase 1.5: Resolve Names & Build Graph
        resolver = NameResolver(symbol_table=all_symbols, import_map=import_map)
        graph_builder = GraphBuilder()
        
        resolution_failures = []
        total_raw_edges = 0
        resolved_count = 0

        for res in parse_results:
            for edge in res.raw_edges:
                total_raw_edges += 1
                # Attempt to resolve the target using the captured AST node
                resolved_target = None
                if edge.ast_node and isinstance(edge.ast_node, ast.Call):
                    resolved_target = resolver.resolve_call(edge.ast_node, edge.source)

                if resolved_target:
                    graph_builder.add_edge(edge.source, resolved_target, edge.edge_type)
                    resolved_count += 1
                else:
                    resolution_failures.append(f"{edge.source} -> {edge.target}")

        graph = graph_builder.finalize()

        # Phase 2: Analysis Rules
        rule_failures = []
        try:
            findings, engine_rule_failures = self.rule_engine.execute(all_symbols, graph, self.config.to_dict())
            rule_failures.extend(engine_rule_failures)
        except Exception as e:
            findings = []
            logger.error(f"Rule engine crash: {e}")
            rule_failures.append(RuleFailure(rule_id="engine", message=f"Rule engine crash: {e}"))
        
        # Phase 3: External Quality Tools (Pylint & MyPy)
        quality_runner = QualityToolRunner(self.project_root)
        findings.extend(quality_runner.run_all())
        
        # Collect Failures
        parse_failures = [err for res in parse_results for err in res.parse_errors]
        llm_failures: list[LLMFailure] = []

        # Phase 4: Report Assembly & Diagram Generation
        report = AnalysisReport(
            symbols=all_symbols,
            findings=findings,
            diagrams={}, 
            parse_failures=parse_failures,
            resolution_failures=resolution_failures,
            rule_failures=rule_failures,
            llm_failures=llm_failures,
            analysis_coverage=1.0 - (len(parse_failures) / max(len(files), 1)),
            resolution_rate=resolved_count / max(total_raw_edges, 1),
            graph=graph
        )
        
        try:
            mermaid_gen = MermaidGenerator(report)
            report.diagrams["class_diagram"] = mermaid_gen.generate_class_diagram()
            report.diagrams["call_graph"] = mermaid_gen.generate_call_diagram()
        except Exception as e:
            logger.error(f"Diagram generation failed: {e}")
            llm_failures.append(LLMFailure(component="MermaidGenerator", message=str(e)))
            
        return report

    def _get_module_name(self, file_path: Path) -> str:
        return self.path_resolver.get_module_name(file_path)
