"""End-to-end invoice extraction from PDF via LLM."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from llm_client import complete_extraction, load_system_prompt, select_provider
from models import InvoiceData
from utils import (
    clean_invoice_text,
    extract_pdf_text,
    normalize_invoice_record,
    parse_json_loose,
)

_PROMPT_FILE = Path(__file__).resolve().parent / "prompts" / "invoice_extraction_prompt.txt"

REQUIRED_KEYS = ("supplier", "invoice_number", "invoice_date", "iban", "vat_id")


def extract_from_pdf(
    pdf_path: str | Path,
    *,
    prompt_path: Path | None = None,
) -> InvoiceData:
    """Read PDF, call LLM, validate and normalize to InvoiceData."""
    pdf_path = Path(pdf_path)
    prompt_path = prompt_path or _PROMPT_FILE

    raw_text = extract_pdf_text(pdf_path)
    text = clean_invoice_text(raw_text)

    system_prompt = load_system_prompt(prompt_path)
    raw_response = complete_extraction(system_prompt, text)

    try:
        data = parse_json_loose(raw_response)
    except json.JSONDecodeError as e:
        raise RuntimeError(
            f"LLM did not return valid JSON after repair attempt. Provider: {select_provider()}. "
            f"First 500 chars of response: {raw_response[:500]!r}"
        ) from e

    if not isinstance(data, dict):
        raise RuntimeError("Parsed JSON root must be an object.")

    # Keep only known keys; missing -> None; then strict post-processing (not LLM-only)
    raw_record: dict[str, Any] = {key: data.get(key) for key in REQUIRED_KEYS}
    filtered = normalize_invoice_record(raw_record)

    try:
        return InvoiceData.model_validate(filtered)
    except Exception as e:
        raise RuntimeError(f"Pydantic validation failed: {e}") from e


def to_output_dict(inv: InvoiceData) -> dict[str, str | None]:
    """Strict output shape for CLI / JSON serialization."""
    d = inv.model_dump()
    return {k: d.get(k) for k in REQUIRED_KEYS}
