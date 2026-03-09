import sys
from pathlib import Path
from codemapper.runtime.hook import install_hook, get_events, clear_events

def test_instrumentation_hook(tmp_path: Path):
    """Verifies that the import hook correctly instruments targeted functions."""
    # Create a dummy module to instrument
    module_dir = tmp_path / "instrument_test"
    module_dir.mkdir()
    (module_dir / "__init__.py").write_text("")
    
    code = """
def target_func():
    return "secret"

def untargeted_func():
    return "plain"
    """
    (module_dir / "logic.py").write_text(code)
    
    # Add to sys.path
    sys.path.insert(0, str(tmp_path))
    
    try:
        # Install hook for instrument_test.logic.target_func
        target = "instrument_test.logic.target_func"
        install_hook({target})
        
        # Import and call
        import instrument_test.logic
        
        clear_events()
        
        instrument_test.logic.target_func()
        instrument_test.logic.untargeted_func()
        
        events = get_events()
        
        # Should have 1 call event for target_func, 0 for untargeted_func
        target_calls = [e for e in events if e.get("name") == target]
        assert len(target_calls) == 1
        assert target_calls[0]["event"] == "call"
        
        untargeted_calls = [e for e in events if e.get("name") == "instrument_test.logic.untargeted_func"]
        assert len(untargeted_calls) == 0
        
    finally:
        # Cleanup sys.path and sys.modules
        if str(tmp_path) in sys.path:
            sys.path.remove(str(tmp_path))
        if "instrument_test.logic" in sys.modules:
            del sys.modules["instrument_test.logic"]
        if "instrument_test" in sys.modules:
            del sys.modules["instrument_test"]
        # In a real system we'd also remove the hook from sys.meta_path
