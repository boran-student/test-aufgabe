"""PDF text extraction, light cleaning, JSON recovery, and output normalization."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import fitz


def extract_pdf_text(pdf_path: str | Path) -> str:
    """Extract plain text from a PDF using PyMuPDF."""
    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")

    try:
        doc = fitz.open(path)
    except Exception as e:
        raise RuntimeError(
            f"Could not open PDF '{path}': {e}. "
            "Check that the file is a valid PDF and not corrupted."
        ) from e

    try:
        parts: list[str] = []
        for page in doc:
            parts.append(page.get_text())
        text = "\n".join(parts)
    finally:
        doc.close()

    if not text or not text.strip():
        raise RuntimeError(
            f"No extractable text from '{path}'. The PDF may be image-only or protected."
        )
    return text


def clean_invoice_text(text: str) -> str:
    """Light normalization: collapse excessive blank lines and spaces."""
    lines = [ln.rstrip() for ln in text.splitlines()]
    out: list[str] = []
    prev_empty = False
    for ln in lines:
        empty = not ln.strip()
        if empty and prev_empty:
            continue
        prev_empty = empty
        out.append(ln)
    return "\n".join(out).strip()


_JSON_BLOCK = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)
_BRACE_OBJECT = re.compile(r"\{[\s\S]*\}")


def extract_json_candidate(raw: str) -> str | None:
    """Pull the most likely JSON object string from an LLM response."""
    raw = raw.strip()
    m = _JSON_BLOCK.search(raw)
    if m:
        return m.group(1).strip()
    # Try first {...} span (greedy from first { to last })
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        return raw[start : end + 1]
    m2 = _BRACE_OBJECT.search(raw)
    return m2.group(0) if m2 else None


def repair_json_once(text: str) -> str | None:
    """Single repair pass: extract candidate and fix common trailing issues."""
    cand = extract_json_candidate(text)
    if not cand:
        return None
    cand = cand.strip()
    # Remove trailing commas before } or ]
    cand = re.sub(r",(\s*[}\]])", r"\1", cand)
    return cand


def parse_json_loose(raw: str) -> dict[str, Any]:
    """Parse JSON from model output; raise json.JSONDecodeError if not fixable."""
    candidates: list[str] = []
    s = raw.strip()
    candidates.append(s)
    extracted = extract_json_candidate(raw)
    if extracted and extracted not in candidates:
        candidates.append(extracted)
    fixed = repair_json_once(raw)
    if fixed and fixed not in candidates:
        candidates.append(fixed)

    last_err: json.JSONDecodeError | None = None
    for cand in candidates:
        try:
            return json.loads(cand)
        except json.JSONDecodeError as e:
            last_err = e
    if last_err:
        raise last_err
    raise json.JSONDecodeError("Could not parse JSON from model response", raw, 0)


# --- Post-extraction normalization (single standard for all invoices) ---


def _empty_sentinel_to_none(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        if not s or s.lower() in ("null", "none", "n/a", "-"):
            return None
        return s
    return v


def normalize_supplier_name(value: Any) -> str | None:
    """Trim, collapse internal whitespace to one space; preserve casing and legal suffixes."""
    v = _empty_sentinel_to_none(value)
    if v is None or not isinstance(v, str):
        return None
    s = re.sub(r"\s+", " ", v.strip())
    return s if s else None


def normalize_invoice_number(value: Any) -> str | None:
    """Trim only; preserve dashes, slashes, letters, and prefixes."""
    v = _empty_sentinel_to_none(value)
    if v is None or not isinstance(v, str):
        return None
    s = v.strip()
    return s if s else None


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d.%m.%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d-%m-%Y",
    "%d. %m. %Y",
)


def normalize_invoice_date(value: Any) -> str | None:
    """Return YYYY-MM-DD if parseable; otherwise None (no guessing)."""
    v = _empty_sentinel_to_none(value)
    if v is None or not isinstance(v, str):
        return None
    s = v.strip()
    if not s:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", s.replace(" ", ""))
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(y, mo, d).date().isoformat()
        except ValueError:
            pass
    return None


# IBAN: ISO 13616 length 15–34, two letters + two check digits + up to 30 alnum
_IBAN_BODY = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$")


def normalize_iban(value: Any) -> str | None:
    """Uppercase, alphanumeric only; machine-friendly compact form. Invalid → null."""
    v = _empty_sentinel_to_none(value)
    if v is None or not isinstance(v, str):
        return None
    compact = "".join(c for c in v.upper() if c.isalnum())
    if not compact:
        return None
    if not _IBAN_BODY.fullmatch(compact):
        return None
    return compact


# EU VAT: country code + national part (alphanumeric), no spaces; DE is typically DE + 9 digits
_VAT_ID_RE = re.compile(r"^[A-Z]{2}[0-9A-Z]{6,12}$")


def normalize_vat_id(value: Any) -> str | None:
    """Uppercase, no spaces; keep country prefix. Invalid → null."""
    v = _empty_sentinel_to_none(value)
    if v is None or not isinstance(v, str):
        return None
    compact = "".join(c for c in v.upper() if c.isalnum())
    if not compact:
        return None
    if not _VAT_ID_RE.fullmatch(compact):
        return None
    return compact


def normalize_invoice_record(data: dict[str, Any]) -> dict[str, str | None]:
    """Apply all field normalizers after LLM extraction, before Pydantic."""
    return {
        "supplier": normalize_supplier_name(data.get("supplier")),
        "invoice_number": normalize_invoice_number(data.get("invoice_number")),
        "invoice_date": normalize_invoice_date(data.get("invoice_date")),
        "iban": normalize_iban(data.get("iban")),
        "vat_id": normalize_vat_id(data.get("vat_id")),
    }
