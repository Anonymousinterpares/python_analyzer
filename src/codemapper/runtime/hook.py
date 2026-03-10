import ast
import sys
import types
import importlib.abc
import importlib.machinery
from typing import Callable, TypeVar, ParamSpec, cast, Sequence

from codemapper.core.logger import get_logger
from codemapper.runtime.queue import EventQueue

logger = get_logger("codemapper.runtime.hook")

# Global queue for runtime events
_EVENT_QUEUE = EventQueue()

P = ParamSpec("P")
R = TypeVar("R")

def _codemapper_trace(name: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Tracing decorator injected at runtime.
    Records entry, exit, and arguments (if we wanted to extend it).
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            event: dict[str, str | None] = {
                "event": "call",
                "name": name,
                "module": getattr(func, "__module__", None)
            }
            _EVENT_QUEUE.push(event)
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                _EVENT_QUEUE.push({
                    "event": "exception",
                    "name": name,
                    "type": type(e).__name__,
                    "message": str(e)
                })
                raise
        return wrapper
    return decorator

class InstrumentingTransformer(ast.NodeTransformer):
    """
    Injects tracing wrappers around specific functions at AST level.
    """
    def __init__(self, module_name: str, targets: set[str]):
        self.module_name = module_name
        self.targets = targets
        self.instrumented = False

    def visit_Module(self, node: ast.Module) -> ast.Module:
        self.generic_visit(node)
        if self.instrumented:
            import_stmt = ast.ImportFrom(
                module='codemapper.runtime.hook',
                names=[ast.alias(name='_codemapper_trace', asname=None)],
                level=0
            )
            ast.copy_location(import_stmt, node.body[0] if node.body else node)
            node.body.insert(0, import_stmt)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        self._inject_trace(node)
        self.generic_visit(node)
        return node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        self._inject_trace(node)
        self.generic_visit(node)
        return node

    def _inject_trace(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualified_name = f"{self.module_name}.{node.name}"
        if qualified_name in self.targets:
            # Inject `@_codemapper_trace("qualified.name")`
            trace_call = ast.Call(
                func=ast.Name(id='_codemapper_trace', ctx=ast.Load()),
                args=[ast.Constant(value=qualified_name)],
                keywords=[]
            )
            node.decorator_list.insert(0, trace_call)
            self.instrumented = True

class InstrumentingLoader(importlib.abc.SourceLoader):
    def __init__(self, fullname: str, path: str, targets: set[str]):
        self.fullname = fullname
        self.path = path
        self.targets = targets

    def get_filename(self, fullname: str) -> str:
        return self.path

    def get_data(self, path: str) -> bytes:
        with open(path, "rb") as file:
            return file.read()
            
    def get_code(self, fullname: str) -> types.CodeType | None:
        source = self.get_source(fullname)
        if source is None:
            return None
            
        tree = ast.parse(source, filename=self.get_filename(fullname))
        
        transformer = InstrumentingTransformer(module_name=self.fullname, targets=self.targets)
        modified_tree = transformer.visit(tree)
        ast.fix_missing_locations(modified_tree)
        
        return compile(modified_tree, self.get_filename(fullname), "exec")

class InstrumentingImportHook(importlib.abc.MetaPathFinder):
    """
    Intercepts imports. If the module has targets that need tracing, 
    we override its loader to weave in decorators at compile time.
    """
    def __init__(self, targets: set[str]):
        self.targets = targets
        self._target_modules: set[str] = {t.rsplit('.', 1)[0] for t in targets}
    
    def find_spec(self, fullname: str, path: Sequence[str] | None, target: types.ModuleType | None = None) -> importlib.machinery.ModuleSpec | None:
        if fullname not in self._target_modules:
            return None
            
        for finder in sys.meta_path:
            if finder is not self and hasattr(finder, "find_spec"):
                spec = finder.find_spec(fullname, path, target)
                if spec and spec.origin and spec.origin.endswith('.py'):
                    spec.loader = InstrumentingLoader(fullname, spec.origin, self.targets)
                    return spec
        return None

def install_hook(targets: set[str]) -> InstrumentingImportHook:
    hook = InstrumentingImportHook(targets)
    sys.meta_path.insert(0, hook)
    return hook

def get_events() -> list[dict[str, str | None]]:
    return _EVENT_QUEUE.pop_all()

def clear_events() -> None:
    _EVENT_QUEUE.pop_all()
