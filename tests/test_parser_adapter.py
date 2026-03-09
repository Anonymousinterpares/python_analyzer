from codemapper.parser.adapter import PythonASTParser
from codemapper.core.models import SymbolType

def test_parser_valid_file(tmp_path):
    test_file = tmp_path / "test_module.py"
    test_file.write_text("def my_func(): pass", encoding="utf-8")
    
    parser = PythonASTParser()
    result = parser.parse_file(test_file)
    
    assert not result.parse_errors
    assert len(result.symbols) == 2
    assert result.symbols[1].name == "my_func"
    assert result.symbols[1].symbol_type == SymbolType.FUNCTION

def test_parser_invalid_syntax(tmp_path):
    test_file = tmp_path / "test_invalid.py"
    test_file.write_text("def my_func( : pass", encoding="utf-8")
    
    parser = PythonASTParser()
    result = parser.parse_file(test_file)
    
    assert len(result.parse_errors) == 1
    assert "invalid syntax" in result.parse_errors[0].message.lower()

def test_parser_missing_file(tmp_path):
    missing_file = tmp_path / "does_not_exist.py"
    
    parser = PythonASTParser()
    result = parser.parse_file(missing_file)
    
    assert len(result.parse_errors) == 1
    assert "Failed to read" in result.parse_errors[0].message
