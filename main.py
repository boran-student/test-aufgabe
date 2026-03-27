#!/usr/bin/env python3
"""CLI: extract supplier invoice fields from a PDF using an LLM."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the project directory (next to main.py), not only from CWD.
# Must run before imports that read API keys (e.g. llm_client).
# override=True: if the shell has OPENAI_API_KEY="" (empty), still use values from .env
load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

from extractor import extract_from_pdf, to_output_dict


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract supplier fields from an invoice PDF (supplier, invoice number, date, IBAN, VAT ID)."
    )
    parser.add_argument(
        "pdf",
        type=str,
        help="Path to the invoice PDF file",
    )
    parser.add_argument(
        "--save",
        "-s",
        type=str,
        default=None,
        metavar="PATH",
        help="Optional path to write JSON output (e.g. output/result.json)",
    )
    parser.add_argument(
        "--prompt",
        type=str,
        default=None,
        help="Override path to invoice_extraction_prompt.txt",
    )
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    prompt_path = Path(args.prompt) if args.prompt else None

    try:
        inv = extract_from_pdf(pdf_path, prompt_path=prompt_path)
        out = to_output_dict(inv)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    text = json.dumps(out, ensure_ascii=False, indent=2)
    print(text)

    if args.save:
        out_path = Path(args.save)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
