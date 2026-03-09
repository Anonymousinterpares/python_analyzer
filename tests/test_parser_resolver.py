import ast
from pathlib import Path
from codemapper.parser.adapter import PythonASTParser
from codemapper.parser.resolver import NameResolver, ImportMapBuilder

def _setup_resolver(source_code: str, module_name: str = "test_mod") -> NameResolver:
    parser = PythonASTParser()
    file_path = Path(f"{module_name}.py")
    res = parser.parse_file(file_path, module_name, source_code=source_code)
    
    symbol_table = {s.qualified_name: s for s in res.symbols}
    import_builder = ImportMapBuilder()
    import_map = import_builder.build([res])
    
    return NameResolver(symbol_table, import_map)

def test_name_resolver_legb_scoping():
    source = """
global_var = 10

def my_func():
    def inner_func():
        pass
    return inner_func
"""
    resolver = _setup_resolver(source, "myapp")

    # 1. Resolve global from module scope
    # global_var is at module level
    call_node = ast.Call(func=ast.Name(id="global_var", ctx=ast.Load()), args=[], keywords=[])
    assert resolver.resolve_call(call_node, "myapp") == "myapp.global_var"

    # 2. Resolve global from function scope (G in LEGB)
    assert resolver.resolve_call(call_node, "myapp.my_func") == "myapp.global_var"

    # 3. Resolve local from function scope (L in LEGB)
    inner_call = ast.Call(func=ast.Name(id="inner_func", ctx=ast.Load()), args=[], keywords=[])
    assert resolver.resolve_call(inner_call, "myapp.my_func") == "myapp.my_func.inner_func"

    # 4. Resolve enclosing from nested scope (E in LEGB)
    outer_call = ast.Call(func=ast.Name(id="my_func", ctx=ast.Load()), args=[], keywords=[])
    assert resolver.resolve_call(outer_call, "myapp.my_func.inner_func") == "myapp.my_func"

    # 5. Resolve builtin (B in LEGB)
    print_call = ast.Call(func=ast.Name(id="print", ctx=ast.Load()), args=[], keywords=[])
    assert resolver.resolve_call(print_call, "myapp.my_func") == "builtins.print"

def test_name_resolver_imports():
    source_a = "from module_b import external_func as local_name"
    source_b = "def external_func(): pass"
    
    parser = PythonASTParser()
    res_a = parser.parse_file(Path("a.py"), "module_a", source_code=source_a)
    res_b = parser.parse_file(Path("b.py"), "module_b", source_code=source_b)
    
    symbol_table = {s.qualified_name: s for s in res_a.symbols}
    symbol_table.update({s.qualified_name: s for s in res_b.symbols})
    
    import_builder = ImportMapBuilder()
    import_map = import_builder.build([res_a, res_b])
    
    resolver = NameResolver(symbol_table, import_map)
    
    call_node = ast.Call(func=ast.Name(id="local_name", ctx=ast.Load()), args=[], keywords=[])
    assert resolver.resolve_call(call_node, "module_a") == "module_b.external_func"

def test_name_resolver_inheritance():
    source = """
class Base:
    def method(self): pass

class Child(Base):
    def some_func(self):
        self.method()
"""
    resolver = _setup_resolver(source, "pkg")
    
    # Resolve self.method() within pkg.Child.some_func
    call_node = ast.Call(
        func=ast.Attribute(value=ast.Name(id="self", ctx=ast.Load()), attr="method", ctx=ast.Load()),
        args=[], keywords=[]
    )
    
    assert resolver.resolve_call(call_node, "pkg.Child.some_func") == "pkg.Base.method"

def test_name_resolver_attribute_resolution():
    source = """
class Helper:
    def do_work(self): pass

def main():
    h = Helper()
    h.do_work()
"""
    resolver = _setup_resolver(source, "pkg")
    
    # Resolve Helper.do_work() within pkg.main
    # Note: In the source 'h.do_work()' is used, but the test originally used 'Helper.do_work()'
    # Let's test both if possible, or stick to the original intent.
    
    # 1. Direct class attribute Helper.do_work (if it were a classmethod/staticmethod, but here it's an instance method)
    # Actually, Helper.do_work in 'h.do_work()' resolves to 'pkg.Helper.do_work'
    
    call_node = ast.Call(
        func=ast.Attribute(value=ast.Name(id="Helper", ctx=ast.Load()), attr="do_work", ctx=ast.Load()),
        args=[], keywords=[]
    )
    assert resolver.resolve_call(call_node, "pkg.main") == "pkg.Helper.do_work"
    
    # 2. Instance attribute resolution via heuristic
    instance_call = ast.Call(
        func=ast.Attribute(value=ast.Name(id="h", ctx=ast.Load()), attr="do_work", ctx=ast.Load()),
        args=[], keywords=[]
    )
    assert resolver.resolve_call(instance_call, "pkg.main") == "pkg.Helper.do_work"
