"""Offline PDF text extraction with page-level provenance and strict safety limits."""

from __future__ import annotations

import io
from pypdf import PdfReader
from pydantic import BaseModel, Field

from backend.app.core.audit import AuditLog, get_audit_log
from backend.app.services.sanitization import SanitizationResult, sanitize_untrusted_text

MAX_PDF_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PDF_PAGES = 25


class PDFExtractionError(ValueError):
    """Raised when an untrusted PDF cannot be safely or cleanly extracted."""


class PDFPageExtract(BaseModel):
    """Extracted and sanitized text for a single PDF page."""

    page_number: int
    raw_text: str
    sanitization: SanitizationResult


class PDFExtractionResult(BaseModel):
    """Full offline PDF extraction result with page-level provenance."""

    filename: str
    page_count: int
    pages: list[PDFPageExtract] = Field(default_factory=list)
    combined_sanitized_text: str
    injection_detected: bool = False
    removed_instruction_count: int = 0


def extract_pdf_text_offline(
    data: bytes,
    *,
    filename: str,
    audit_log: AuditLog | None = None,
) -> PDFExtractionResult:
    """Strictly offline pypdf extraction; rejects encrypted, malformed, or image-only PDFs."""
    if not data:
        raise PDFExtractionError("Uploaded PDF file is empty.")
    if len(data) > MAX_PDF_BYTES:
        raise PDFExtractionError(
            f"PDF exceeds maximum allowed size ({MAX_PDF_BYTES // (1024 * 1024)} MB)."
        )

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
    except Exception as exc:
        raise PDFExtractionError(f"Malformed or corrupted PDF '{filename}': {exc}") from exc

    if reader.is_encrypted:
        raise PDFExtractionError(
            f"PDF '{filename}' is encrypted/password-protected and cannot be extracted."
        )

    try:
        num_pages = len(reader.pages)
    except Exception as exc:
        raise PDFExtractionError(f"Malformed PDF page tree in '{filename}': {exc}") from exc

    if num_pages == 0:
        raise PDFExtractionError(f"PDF '{filename}' contains 0 pages.")
    if num_pages > MAX_PDF_PAGES:
        raise PDFExtractionError(
            f"PDF '{filename}' has {num_pages} pages (max allowed: {MAX_PDF_PAGES})."
        )

    log = audit_log or get_audit_log()
    pages: list[PDFPageExtract] = []
    any_injection = False
    removed_count = 0

    for idx, page in enumerate(reader.pages, start=1):
        try:
            raw_page_text = page.extract_text() or ""
        except Exception as exc:
            raise PDFExtractionError(
                f"Failed to extract text from page {idx} of '{filename}': {exc}"
            ) from exc

        if not raw_page_text.strip():
            continue

        san = sanitize_untrusted_text(
            raw_page_text,
            source=f"pdf:{filename}#page{idx}",
            audit_log=log,
        )
        if san.injection_detected:
            any_injection = True
            removed_count += len(san.removed_instructions)
        pages.append(
            PDFPageExtract(
                page_number=idx,
                raw_text=raw_page_text,
                sanitization=san,
            )
        )

    if not pages:
        raise PDFExtractionError(
            f"PDF '{filename}' has no extractable text (likely image-only/scanned without OCR; "
            "no text fabricated)."
        )

    combined = " ".join(p.sanitization.sanitized_text for p in pages if p.sanitization.sanitized_text).strip()
    return PDFExtractionResult(
        filename=filename,
        page_count=num_pages,
        pages=pages,
        combined_sanitized_text=combined,
        injection_detected=any_injection,
        removed_instruction_count=removed_count,
    )
