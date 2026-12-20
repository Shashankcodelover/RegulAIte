"""
cli.py — Command-line interface for RegulAIte contract auditing.

Examples:
    regulaite audit contract.txt --json
    regulaite audit agreement.pdf --max-risk 50 --fail-on-contradiction
    cat contract.txt | regulaite audit - --json
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Optional, Sequence

from backend.ai_orchestration.pipeline import run_pipeline


def _load_contract_text(source: str) -> tuple[str, str]:
    """Load contract text from a file path (.txt/.md/.pdf) or '-' for stdin."""
    if source == "-":
        text = sys.stdin.read()
        return text, "stdin.txt"

    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"Contract file not found: {source}")

    if path.suffix.lower() == ".pdf":
        import fitz

        doc = fitz.open(str(path))
        try:
            pages = [page.get_text("text").strip() for page in doc if page.get_text("text").strip()]
        finally:
            doc.close()
        text = "\n\n".join(pages)
        if not text.strip():
            raise ValueError(f"PDF contains no extractable text: {source}")
        return text, path.name

    return path.read_text(encoding="utf-8"), path.name


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regulaite",
        description="RegulAIte — Z3-verified contract risk and contradiction auditor.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser("audit", help="Audit a contract file or stdin ('-').")
    audit_parser.add_argument("source", help="Path to a .txt, .md, or .pdf contract, or '-' for stdin.")
    audit_parser.add_argument("--json", action="store_true", dest="as_json", help="Emit full JSON output.")
    audit_parser.add_argument(
        "--max-risk",
        type=int,
        default=None,
        help="Exit non-zero if overall_risk_score exceeds this threshold (0-100).",
    )
    audit_parser.add_argument(
        "--fail-on-contradiction",
        action="store_true",
        help="Exit non-zero if any Z3/logical contradiction is detected.",
    )
    audit_parser.add_argument(
        "--api-key",
        default=None,
        help="Optional Anthropic API key (defaults to ANTHROPIC_API_KEY env var).",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "audit":
        try:
            contract_text, filename = _load_contract_text(args.source)
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        if len(contract_text.strip()) < 20:
            print("Error: contract text is too short to audit (minimum 20 characters).", file=sys.stderr)
            return 1

        api_key = args.api_key if args.api_key is not None else os.getenv("ANTHROPIC_API_KEY", "")
        result = asyncio.run(run_pipeline(contract_text, anthropic_api_key=api_key, filename=filename))

        if args.as_json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"{filename}: score={result['overall_risk_score']}/100 ({result['verdict']}) | "
                f"contradictions={len(result['logic_conflicts'])} | violations={len(result['violations'])}"
            )

        if args.max_risk is not None and result["overall_risk_score"] > args.max_risk:
            return 1
        if args.fail_on_contradiction and len(result["logic_conflicts"]) > 0:
            return 1
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
