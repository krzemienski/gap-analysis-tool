"""CLI for Gap Analysis Tool."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import run_analysis, format_report


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="gap-analysis",
        description="Automated spec-vs-implementation gap analysis with remediation planning",
    )
    parser.add_argument("spec_file", help="Path to specification document (markdown)")
    parser.add_argument("codebase_dir", help="Path to codebase directory to scan")
    parser.add_argument("--name", default="spec", help="Spec name for report")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    parser.add_argument("--extensions", nargs="+", default=[".py", ".ts", ".js", ".tsx", ".jsx"], help="File extensions to scan")

    args = parser.parse_args()

    spec_content = Path(args.spec_file).read_text(encoding="utf-8")
    report = run_analysis(spec_content, args.codebase_dir, spec_name=args.name)

    if args.format == "text":
        print(format_report(report))
    else:
        print(json.dumps(report.to_dict(), indent=2))

    sys.exit(1 if report.gap_count > 0 else 0)


if __name__ == "__main__":
    main()
