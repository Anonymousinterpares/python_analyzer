import PyInstaller.__main__
import os
from pathlib import Path

def bundle_engine():
    # Define paths
    root = Path(__file__).parent.parent
    cli_path = root / "src" / "codemapper" / "cli.py"
    
    # Bundle options
    # --onefile: Create a single executable
    # --name: Name of the executable
    # --add-data: Include non-python files (if any)
    # --hidden-import: Ensure dynamic imports are included
    
    args = [
        str(cli_path),
        "--onefile",
        "--name=codemapper-engine",
        "--clean",
        "--workpath=build/pyinstaller",
        "--distpath=dist/engine",
        # Add necessary hidden imports for the core engine
        "--hidden-import=rustworkx",
        "--hidden-import=astroid",
        "--hidden-import=structlog",
        "--hidden-import=pydantic",
        "--hidden-import=tomli",
    ]
    
    print(f"Bundling CodeMapper engine from {cli_path}...")
    PyInstaller.__main__.run(args)
    print("Bundling complete. Executable located in dist/engine/")

if __name__ == "__main__":
    bundle_engine()
