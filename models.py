"""Pydantic models; normalization is delegated to utils (single standard)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, field_validator, model_validator

from utils import (
    normalize_invoice_date,
    normalize_invoice_number,
    normalize_iban,
    normalize_supplier_name,
    normalize_vat_id,
)


def _empty_to_none(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        if not s or s.lower() in ("null", "none", "n/a", "-"):
            return None
        return s
    return v


class InvoiceData(BaseModel):
    supplier: str | None = None
    invoice_number: str | None = None
    invoice_date: str | None = None
    iban: str | None = None
    vat_id: str | None = None

    @field_validator(
        "supplier",
        "invoice_number",
        "invoice_date",
        "iban",
        "vat_id",
        mode="before",
    )
    @classmethod
    def strip_and_empty(cls, v: Any) -> Any:
        return _empty_to_none(v)

    @model_validator(mode="after")
    def normalize_fields(self) -> InvoiceData:
        """Defense-in-depth: same rules as normalize_invoice_record in utils."""
        self.supplier = normalize_supplier_name(self.supplier)
        self.invoice_number = normalize_invoice_number(self.invoice_number)
        self.invoice_date = normalize_invoice_date(self.invoice_date)
        self.iban = normalize_iban(self.iban)
        self.vat_id = normalize_vat_id(self.vat_id)
        return self
