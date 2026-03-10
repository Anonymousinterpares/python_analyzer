import sqlite3
import hashlib
import json
from pathlib import Path
from datetime import datetime

import rustworkx as rx

from codemapper.core.models import ParseResult, EdgeType
from codemapper.parser.adapter import SourceParser
from codemapper.core.utils import PathResolver
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.parser.cache")

class AnalysisCache:
    """Manages SQLite storage of ParseResults."""
    def __init__(self, db_path: Path):
        self.db_path = db_path
        # Increase timeout to 30s to handle concurrent schema initialization/writes
        self.db = sqlite3.connect(str(db_path), timeout=30.0)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self._init_schema()
        
    def _init_schema(self) -> None:
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS file_analysis (
                file_path TEXT PRIMARY KEY,
                content_hash TEXT NOT NULL,
                ast_hash TEXT NOT NULL,
                last_analyzed TIMESTAMP,
                symbols_json TEXT,
                edges_json TEXT
            );
        """)
        self.db.commit()
    
    def get(self, file_path: Path, content_hash: str) -> ParseResult | None:
        try:
            row = self.db.execute(
                "SELECT ast_hash, symbols_json, edges_json FROM file_analysis WHERE file_path = ? AND content_hash = ?",
                (str(file_path), content_hash)
            ).fetchone()
            
            if row:
                return ParseResult.from_json(file_path, row[0], row[1], row[2])
        except Exception as e:
            logger.warning(f"Cache corruption or read failure for {file_path}: {e}")
            
        return None
        
    def store(self, result: ParseResult, content_hash: str) -> None:
        if not result.symbols_json:
            result.populate_json()

        try:
            self.db.execute(
                "INSERT OR REPLACE INTO file_analysis VALUES (?, ?, ?, ?, ?, ?)",
                (
                    str(result.file_path),
                    content_hash,
                    result.ast_hash,
                    datetime.now().isoformat(),
                    result.symbols_json,
                    result.edges_json
                )
            )
            self.db.commit()
        except Exception as e:
            logger.error(f"Failed to store cache for {result.file_path}: {e}")

    def get_all_cached_edges(self) -> list[tuple[Path, str]]:
        """Retrieves all cached edges_json for building the global import graph."""
        try:
            return [
                (Path(row[0]), row[1]) 
                for row in self.db.execute("SELECT file_path, edges_json FROM file_analysis").fetchall()
            ]
        except Exception as e:
            logger.warning(f"Failed to retrieve cached edges: {e}")
            return []
    
    def close(self) -> None:
        self.db.close()

class TransitiveCacheInvalidator:
    """Invalidates cached analysis results transitively through the import graph."""
    
    def __init__(self, cache: AnalysisCache, path_resolver: PathResolver):
        self.cache = cache
        self.path_resolver = path_resolver
        self.imports = rx.PyDiGraph()  
        self.node_map: dict[str, int] = {}

    def load_from_cache(self) -> None:
        """Loads all cached import relationships to build the invalidation graph."""
        cached_data = self.cache.get_all_cached_edges()
        for file_path, edges_json in cached_data:
            module_name = self.path_resolver.get_module_name(file_path)
            src_idx = self._get_or_add_node(module_name)
            
            try:
                edge_dicts = json.loads(edges_json)
                for d in edge_dicts:
                    if d.get("edge_type") == EdgeType.IMPORTS.value:
                        dst_idx = self._get_or_add_node(d["target"])
                        self.imports.add_edge(src_idx, dst_idx, None)
            except Exception as e:
                logger.warning(f"Failed to load cached imports for {file_path}: {e}")

    def build_import_graph(self, parse_results: list[ParseResult]) -> None:
        """Populates the internal rustworkx graph with import relationships."""
        for res in parse_results:
            module_name = self.path_resolver.get_module_name(res.file_path)
            src_idx = self._get_or_add_node(module_name)

            for edge in res.raw_edges:
                if edge.edge_type == EdgeType.IMPORTS:
                    # Best-effort resolution of import targets to module names
                    dst_idx = self._get_or_add_node(edge.target)
                    self.imports.add_edge(src_idx, dst_idx, None)


    def _get_or_add_node(self, name: str) -> int:
        if name in self.node_map:
            return self.node_map[name]
        idx = self.imports.add_node(name)
        self.node_map[name] = idx
        return idx
    
    def get_stale_files(self, changed_files: set[Path]) -> set[Path]:
        """Given files that changed (from git diff), compute ALL files whose cached analysis is now invalid."""
        stale = set(changed_files)
        
        for changed_file in changed_files:
            module_name = self.path_resolver.get_module_name(changed_file)
            if module_name in self.node_map:
                # Find all nodes that depend ON this changed node by tracing predecessors
                idx = self.node_map[module_name]
                # BFS predecessors in rustworkx
                dependents = rx.ancestors(self.imports, idx)
                for n in dependents:
                    dep_module = self.imports[n]
                    dep_path = self.path_resolver.get_file_path(dep_module)
                    if dep_path:
                        stale.add(dep_path)
                
        return stale

class CachingParser(SourceParser):
    """Wraps any SourceParser with SQLite-based caching."""
    def __init__(self, inner: SourceParser, cache_db: Path):
        self.inner = inner
        self.cache = AnalysisCache(cache_db)
    
    def parse_file(self, file_path: Path, module_name: str | None = None, source_code: str | None = None, bypass_cache: bool = False) -> ParseResult:
        if source_code is not None:
            # Skip cache for explicit source_code (usually for testing)
            return self.inner.parse_file(file_path, module_name, source_code=source_code)

        try:
            content_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
        except Exception as e:
            # If we fail to read, delegate to inner which will return ParseError in ParseResult
            logger.warning(f"Could not hash {file_path}: {e}")
            return self.inner.parse_file(file_path, module_name)
            
        if not bypass_cache:
            cached = self.cache.get(file_path, content_hash)
            if cached:
                return cached
            
        result = self.inner.parse_file(file_path, module_name)
        if not result.parse_errors:
            self.cache.store(result, content_hash)
        return result
