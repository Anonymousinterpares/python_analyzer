import argparse
import sys
import runpy
import json
import asyncio
import os
from pathlib import Path

from codemapper.core.logger import setup_logging, get_logger
from codemapper.config.settings import Config, CodeMapperConfigError
from codemapper.core.engine import CodeMapperEngine
from codemapper.reporters.html import generate_html_report
from codemapper.reporters.mermaid import MermaidGenerator
from codemapper.runtime.hook import install_hook, get_events
from codemapper.llm.agent import UnifiedLLMClient, LogicChainExtractor, ContextBundleGenerator, TestGenerationAgent

logger = get_logger("codemapper.cli")

def main() -> int:
    parser = argparse.ArgumentParser(
        prog="codemapper",
        description="CodeMapper: Enterprise-grade Python analysis and mapping tool."
    )
    parser.add_argument("--version", action="version", version="codemapper 0.1.0")
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # codemapper scan
    scan_parser = subparsers.add_parser("scan", help="Scan project for architectural and logic findings")
    scan_parser.add_argument("target", type=str, help="Path to project directory")
    scan_parser.add_argument("--config", type=str, default=".codemapper.toml", help="Path to config file")
    scan_parser.add_argument("--out", type=str, default="codemapper_report", help="Output directory")
    scan_parser.add_argument("--format", choices=["html", "json", "text"], default="html", help="Report format")
    scan_parser.add_argument("--phases", type=str, help="Comma-separated phases to run (parse,analyze,diagram)")
    scan_parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    scan_parser.add_argument("--gui-mode", action="store_true", help="Enable JSON-formatted logging for GUI integration")
    scan_parser.add_argument("--provider", type=str, help="LLM provider override")
    scan_parser.add_argument("--model", type=str, help="LLM model override")

    # codemapper diagram
    diag_parser = subparsers.add_parser("diagram", help="Generate architectural diagrams")
    diag_parser.add_argument("target", type=str, help="Path to project directory")
    diag_parser.add_argument("--type", choices=["class", "call", "module", "all"], default="all")
    diag_parser.add_argument("--root", type=str, help="Root symbol for call graph")
    diag_parser.add_argument("--out", type=str, default="codemapper_diagrams")

    # codemapper observe
    obs_parser = subparsers.add_parser("observe", help="Runtime observation of an application")
    obs_parser.add_argument("app_path", type=str, help="Path to the python script to run")
    obs_parser.add_argument("--output", type=str, default="runtime_events.jsonl")

    # codemapper generate-tests
    test_parser = subparsers.add_parser("generate-tests", help="Generate verified unit tests via LLM")
    test_parser.add_argument("target", type=str, help="Path to target file or directory")
    test_parser.add_argument("--model", type=str, help="LLM model to use")
    test_parser.add_argument("--provider", type=str, help="LLM provider override")

    # codemapper report
    report_parser = subparsers.add_parser("report", help="Generate or export analysis reports")
    report_parser.add_argument("data_path", type=str, help="Path to analysis data")

    if len(sys.argv) == 1:
        parser.print_help()
        return 0

    args = parser.parse_args()
    setup_logging(level=10 if getattr(args, "verbose", False) else 20)

    try:
        if args.command == "scan":
            return handle_scan(args)
        elif args.command == "diagram":
            return handle_diagram(args)
        elif args.command == "observe":
            return handle_observe(args)
        elif args.command == "generate-tests":
            return handle_test_gen(args)
        elif args.command == "report":
            return handle_report(args)
        else:
            parser.print_help()
            return 0
    except Exception as e:
        logger.error(f"Command '{args.command}' failed: {e}", exc_info=getattr(args, "verbose", False))
        return 1

def handle_scan(args: argparse.Namespace) -> int:
    target_path = Path(args.target).resolve()
    out_path = Path(args.out).resolve()
    gui_mode = getattr(args, "gui_mode", False)
    
    def gui_log(msg: str, percent: int = 0, type: str = "progress"):
        if gui_mode:
            print(json.dumps({"type": type, "message": msg, "percent": percent}), flush=True)

    gui_log("Loading configuration...", 5)
    # 1. Load config
    config_path = target_path / args.config
    try:
        config = Config.load(config_path)
        if not gui_mode:
            logger.info("Loaded configuration", path=str(config_path))
    except CodeMapperConfigError as e:
        if not gui_mode:
            logger.warning(f"Config load warning: {e}. Using defaults.")
        config = Config()
        
    # 2. Run Engine
    gui_log("Starting CodeMapper engine orchestration...", 10)
    if not gui_mode:
        logger.info("Starting CodeMapper engine orchestration...", target=str(target_path))
    
    # Provider overrides via CLI
    if args.provider:
        os.environ["CODEMAPPER_LLM_PROVIDER"] = args.provider
    if args.model:
        os.environ["CODEMAPPER_LLM_MODEL"] = args.model

    engine = CodeMapperEngine(target_path, config=config)
    
    # We could theoretically inject a progress callback into engine.run() 
    # but for now we'll just emit some standard points.
    report = engine.run()
    
    gui_log("Analysis complete", 90)
    if not gui_mode:
        logger.info(
            "Analysis complete",
            coverage=f"{report.analysis_coverage:.1%}",
            resolution_rate=f"{report.resolution_rate:.1%}",
            findings=len(report.findings)
        )
        
    # 3. Generate Reports
    gui_log("Generating artifacts...", 95)
    if not gui_mode:
        logger.info("Generating artifacts...", out=str(out_path))
    
    out_path.mkdir(parents=True, exist_ok=True)
    
    if args.format == "json":
        json_path = out_path / "codemapper_data.json"
        json_path.write_text(report.to_json(indent=2), encoding="utf-8")
        if not gui_mode:
            logger.info(f"JSON report saved to {json_path}")
    
    if args.format == "html" or not gui_mode:
        generate_html_report(report, out_path)
    
    mermaid_gen = MermaidGenerator(report)
    mermaid_gen.export_all(out_path / "mermaid")
    
    gui_log("Scan finished successfully", 100, type="complete")
    if not gui_mode:
        logger.info(f"Reports successfully generated at {out_path}")
    return 0

def handle_diagram(args: argparse.Namespace) -> int:
    target_path = Path(args.target).resolve()
    out_path = Path(args.out).resolve()
    
    # Diagram only requires the engine to run its core scan and resolve phases.
    logger.info("Generating architectural diagrams...", target=str(target_path))
    engine = CodeMapperEngine(target_path)
    report = engine.run()
    
    mermaid_gen = MermaidGenerator(report)
    out_path.mkdir(parents=True, exist_ok=True)
    
    if args.type in ("class", "all"):
        class_mmd = mermaid_gen.generate_class_diagram()
        (out_path / "classes.mermaid").write_text(class_mmd, encoding="utf-8")
        logger.info(f"Exported class diagram to {out_path / 'classes.mermaid'}")
        
    if args.type in ("call", "all"):
        call_mmd = mermaid_gen.generate_call_diagram()
        (out_path / "calls.mermaid").write_text(call_mmd, encoding="utf-8")
        logger.info(f"Exported call flowchart to {out_path / 'calls.mermaid'}")
        
    return 0

def handle_observe(args: argparse.Namespace) -> int:
    app_path = Path(args.app_path).resolve()
    if not app_path.exists():
        logger.error(f"Application path does not exist: {app_path}")
        return 1
    
    # Identify instrumentation targets by doing a quick scan.
    project_root = app_path.parent
    logger.info("Scanning project for instrumentation targets...", project=str(project_root))
    engine = CodeMapperEngine(project_root)
    report = engine.run()
    
    targets = set(report.symbols.keys())
    logger.info(f"Instrumenting {len(targets)} symbols...")
    
    install_hook(targets)
    
    logger.info(f"Executing application: {app_path}")
    try:
        # We use runpy to stay in the same process for instrumentation to work easily
        runpy.run_path(str(app_path), run_name="__main__")
    except SystemExit as e:
        logger.info(f"Application exited with code: {e.code}")
    except KeyboardInterrupt:
        logger.warning("Observation interrupted by user")
    except Exception as e:
        logger.error(f"Application crashed during observation: {e}")
    finally:
        events = get_events()
        output_path = Path(args.output).resolve()
        with open(output_path, "w", encoding="utf-8") as f:
            for event in events:
                f.write(json.dumps(event) + "\n")
        logger.info(f"Observation complete. Recorded {len(events)} events to {output_path}")
            
    return 0

async def _async_handle_test_gen(args: argparse.Namespace) -> int:
    target_path = Path(args.target).resolve()
    if not target_path.exists():
        logger.error(f"Target path does not exist: {target_path}")
        return 1
    
    project_root = target_path if target_path.is_dir() else target_path.parent
    
    # 1. Run engine to get context
    logger.info("Gathering context for test generation...", target=str(target_path))
    engine = CodeMapperEngine(project_root)
    report = engine.run()
    
    if not report.graph:
        logger.error("No graph data available. Test generation requires a valid call graph.")
        return 1

    # 2. Extract logic chains
    extractor = LogicChainExtractor(report.graph, report.symbols)
    chains = extractor.extract_chains()
    
    if not chains:
        logger.warning("No logic chains found for test generation.")
        return 0
        
    # Filter chains if target is a file
    if target_path.is_file():
        chains = [
            c for c in chains 
            if any(report.symbols.get(n) and report.symbols[n].file_path.resolve() == target_path for n in c.nodes)
        ]

    if not chains:
        logger.warning(f"No logic chains found for target file: {target_path}")
        return 0

    # 3. Setup LLM Client
    provider = args.provider or os.getenv("CODEMAPPER_LLM_PROVIDER", "openai")
    model = args.model or os.getenv("CODEMAPPER_LLM_MODEL", "gpt-4")
    client = UnifiedLLMClient(provider=provider, model=model)
    
    bundle_gen = ContextBundleGenerator(report.symbols, report.findings)
    agent = TestGenerationAgent(client, project_root)
    
    # 4. Generate tests for top chains
    max_chains = 3
    logger.info(f"Generating tests for up to {max_chains} logic chains...")
    for chain in chains[:max_chains]:
        bundle = bundle_gen.generate(chain)
        logger.info(f"Generating tests for chain: {chain.name} targeting {chain.target_node}...")
        try:
            test_code = await agent.generate_tests(chain, bundle)
            
            out_file = project_root / f"test_gen_{chain.name}.py"
            out_file.write_text(test_code, encoding="utf-8")
            logger.info(f"Generated and saved test file: {out_file}")
        except Exception as e:
            logger.error(f"Failed to generate tests for {chain.name}: {e}")
        
    return 0

def handle_test_gen(args: argparse.Namespace) -> int:
    return asyncio.run(_async_handle_test_gen(args))

def handle_report(args: argparse.Namespace) -> int:
    data_path = Path(args.data_path).resolve()
    if not data_path.exists():
        logger.error(f"Data path does not exist: {data_path}")
        return 1
    
    # If data_path is a directory, assume we want to re-render HTML from it if possible.
    # For now, we'll just log that this command is for future report management.
    logger.info(f"Report management for {data_path} is coming soon.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
