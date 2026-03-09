import ast
import sys
import types
import importlib.abc
import importlib.machinery
from typing import Any

from codemapper.core.logger import get_logger

logger = get_logger("codemapper.runtime.hook")

# Global buffer for runtime events
_RUNTIME_EVENTS = []

def _codemapper_trace(name):
    """
    Tracing decorator injected at runtime.
    Records entry, exit, and arguments (if we wanted to extend it).
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            event = {
                "event": "call",
                "name": name,
                "module": func.__module__
            }
            _RUNTIME_EVENTS.append(event)
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                _RUNTIME_EVENTS.append({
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

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        qualified_name = f"{self.module_name}.{node.name}"
        
        if qualified_name in self.targets:
            # Inject `@_codemapper_trace("qualified.name")`
            trace_call = ast.Call(
                func=ast.Name(id='_codemapper_trace', ctx=ast.Load()),
                args=[ast.Constant(value=qualified_name)],
                keywords=[]
            )
            node.decorator_list.insert(0, trace_call)
            
        self.generic_visit(node)
        return node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        self.visit_FunctionDef(node)  # type: ignore
        return node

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
            
    def source_to_code(self, data: bytes, path: str, *, _optimize: int = -1) -> types.CodeType:
        source = data.decode("utf-8")
        tree = ast.parse(source, filename=path)
        
        # We don't inject the full decorator here anymore, 
        # but we need to ensure the module has access to _codemapper_trace.
        # We can inject it into the module's globals later or during loading.
        # For now, we'll inject a reference to the global one.
        
        transformer = InstrumentingTransformer(module_name=self.fullname, targets=self.targets)
        modified_tree = transformer.visit(tree)
        ast.fix_missing_locations(modified_tree)
        
        return compile(modified_tree, path, "exec", optimize=_optimize)

class InstrumentingImportHook(importlib.abc.MetaPathFinder):
    """
    Intercepts imports. If the module has targets that need tracing, 
    we override its loader to weave in decorators at compile time.
    """
    def __init__(self, targets: set[str]):
        self.targets = targets
        self._target_modules: set[str] = {t.rsplit('.', 1)[0] for t in targets}
    
    def find_spec(self, fullname: str, path: Any, target: Any = None) -> importlib.machinery.ModuleSpec | None:
        if fullname not in self._target_modules:
            return None
            
        for finder in sys.meta_path:
            if finder is not self and hasattr(finder, "find_spec"):
                spec = finder.find_spec(fullname, path, target)
                if spec and spec.origin and spec.origin.endswith('.py'):
                    spec.loader = InstrumentingLoader(fullname, spec.origin, self.targets)
                    return spec
        return None

def install_hook(targets: set[str]):
    hook = InstrumentingImportHook(targets)
    sys.meta_path.insert(0, hook)
    
    # Also need to make _codemapper_trace available globally 
    # so the instrumented modules can find it.
    import builtins
    setattr(builtins, "_codemapper_trace", _codemapper_trace)
    return hook

def get_events():
    return _RUNTIME_EVENTS

def clear_events():
    global _RUNTIME_EVENTS
    _RUNTIME_EVENTS = []
