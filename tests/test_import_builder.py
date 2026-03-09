from codemapper.parser.resolver import ImportMapBuilder
from codemapper.parser.adapter import PythonASTParser

def test_import_map_builder_basic(tmp_path):
    file_a = tmp_path / "module_a.py"
    source = "import os\nimport sys as system\nfrom math import sqrt\nfrom . import local_mod"
    file_a.write_text(source, encoding="utf-8")
    
    parser = PythonASTParser()
    result = parser.parse_file(file_a, module_name="my_pkg.module_a")

    builder = ImportMapBuilder()
    import_map = builder.build([result])

    assert "my_pkg.module_a" in import_map
    module_a_imports = import_map["my_pkg.module_a"]
    
    assert module_a_imports["os"] == "os"
    assert module_a_imports["system"] == "sys"
    assert module_a_imports["sqrt"] == "math.sqrt"
    assert module_a_imports["local_mod"] == "my_pkg.local_mod"

def test_import_map_builder_relative(tmp_path):
    # Simulate a package structure
    pkg = tmp_path / "my_pkg"
    pkg.mkdir()
    file_sub = pkg / "sub.py"
    source = "from ..utils import helper"
    file_sub.write_text(source, encoding="utf-8")
    
    parser = PythonASTParser()
    result = parser.parse_file(file_sub, module_name="my_pkg.sub")

    builder = ImportMapBuilder()
    import_map = builder.build([result])

    assert "my_pkg.sub" in import_map
    sub_imports = import_map["my_pkg.sub"]
    assert sub_imports["helper"] == "utils.helper"
