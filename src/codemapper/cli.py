import argparse
import sys
from pathlib import Path

from codemapper.core.logger import setup_logging, get_logger
from codemapper.config.settings import Config, CodeMapperConfigError
from codemapper.core.engine import CodeMapperEngine
from codemapper.reporters.html import generate_html_report
from codemapper.reporters.mermaid import MermaidGenerator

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
    
    # 1. Load config
    config_path = target_path / args.config
    try:
        config = Config.load(config_path)
        logger.info("Loaded configuration", path=str(config_path))
    except CodeMapperConfigError as e:
        logger.warning(f"Config load warning: {e}. Using defaults.")
        config = Config()
        
    # 2. Run Engine
    logger.info("Starting CodeMapper engine orchestration...", target=str(target_path))
    engine = CodeMapperEngine(target_path, config=config)
    report = engine.run()
    
    logger.info(
        "Analysis complete",
        coverage=f"{report.analysis_coverage:.1%}",
        resolution_rate=f"{report.resolution_rate:.1%}",
        findings=len(report.findings)
    )
        
    # 3. Generate Reports
    logger.info("Generating artifacts...", out=str(out_path))
    generate_html_report(report, out_path)
    
    mermaid_gen = MermaidGenerator(report)
    mermaid_gen.export_all(out_path / "mermaid")
    
    logger.info(f"Reports successfully generated at {out_path}")
    return 0

def handle_diagram(args: argparse.Namespace) -> int:
    logger.info("Diagram command is not fully implemented yet.")
    return 0

def handle_observe(args: argparse.Namespace) -> int:
    logger.info("Observe command is not fully implemented yet.")
    return 0

def handle_test_gen(args: argparse.Namespace) -> int:
    logger.info("Generate-tests command is not fully implemented yet.")
    return 0

def handle_report(args: argparse.Namespace) -> int:
    logger.info("Report command is not fully implemented yet.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
