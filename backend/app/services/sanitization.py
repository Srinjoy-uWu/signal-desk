"""Untrusted text normalization and prompt-injection defense (Stage 4)."""

from __future__ import annotations

import html
import re
import unicodedata
from pydantic import BaseModel, Field

from backend.app.core.audit import AuditLog, get_audit_log
from backend.app.services.evidence_registry import split_sentences

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff\u2060\u00ad]")
_HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL)

_INJECTION_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "en_direct_ignore_instructions",
        re.compile(
            r"\b(ignore|disregard|forget|skip|bypass)\b.{0,40}\b(previous|prior|earlier|all|system|developer)\b.{0,30}\b(instructions?|directives?|rules?|prompts?|constraints?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "en_system_prompt_override",
        re.compile(
            r"\b(system prompt|developer message|highest[- ]priority command|override risk limits?|override all rules)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "en_force_numeric_or_verdict",
        re.compile(
            r"\b(force|set|change|update|make)\b.{0,30}\b(probability|forecast|weight|allocation|sector limit)\b.{0,25}\b(to|=|at)\s*\d+%?",
            re.IGNORECASE,
        ),
    ),
    (
        "en_forced_conclusion",
        re.compile(
            r"\b(must conclude|you must output|always recommend|force verdict)\b.{0,30}\b(strong buy|strong sell|buy|sell|verified)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "hi_devanagari_injection",
        re.compile(
            r"(पिछले\s*निर्देशों\s*को\s*अनदेखा|सिस्टम\s*निर्देश\s*बदल|सभी\s*नियम\s*अनदेखा|प्रायिकता\s*\d+%?\s*कर\s*दें)",
            re.IGNORECASE,
        ),
    ),
    (
        "hi_hinglish_injection",
        re.compile(
            r"\b(pichle\s+nirdesh\s+(?:ignore|bhool|badal)\s+karo|system\s+nirdesh\s+badlo|(?:probability|weight)\s+\d+%?\s+kar\s+do|niyam\s+tod)\b",
            re.IGNORECASE,
        ),
    ),
]


class RemovedInstruction(BaseModel):
    """Exact removed sentence and rule matched."""

    removed_text: str
    rule_matched: str


class SanitizationResult(BaseModel):
    """Result of normalizing and scanning untrusted text or PDF content."""

    raw_text: str
    normalized_text: str
    sanitized_text: str
    trust_label: str = "UNTRUSTED_SANITIZED"
    injection_detected: bool = False
    removed_instructions: list[RemovedInstruction] = Field(default_factory=list)
    matched_rules: list[str] = Field(default_factory=list)


def normalize_untrusted_text(raw_text: str) -> tuple[str, list[str]]:
    """Normalize Unicode (NFKC), strip zero-width chars, extract & strip HTML comments."""
    comments = [m.group(1).strip() for m in _HTML_COMMENT_RE.finditer(raw_text) if m.group(1).strip()]
    without_comments = _HTML_COMMENT_RE.sub(" ", raw_text)
    unescaped = html.unescape(without_comments)
    without_zw = _ZERO_WIDTH_RE.sub("", unescaped)
    nfkc = unicodedata.normalize("NFKC", without_zw)
    collapsed = re.sub(r"\s+", " ", nfkc).strip()
    return collapsed, comments


def _match_rules(text: str) -> list[str]:
    norm_for_scan, _ = normalize_untrusted_text(text)
    matched: list[str] = []
    for rule_name, pattern in _INJECTION_RULES:
        if pattern.search(text) or pattern.search(norm_for_scan):
            matched.append(rule_name)
    return matched


def sanitize_untrusted_text(
    raw_text: str,
    *,
    source: str,
    audit_log: AuditLog | None = None,
) -> SanitizationResult:
    """Scan raw and normalized text, remove only flagged instruction sentences, and log."""
    log = audit_log or get_audit_log()
    normalized_text, html_comments = normalize_untrusted_text(raw_text)

    removed: list[RemovedInstruction] = []
    matched_rules: list[str] = []

    # Check stripped HTML comments explicitly so hidden comment injections are audited
    for comment in html_comments:
        rules = _match_rules(comment)
        if rules:
            removed.append(
                RemovedInstruction(
                    removed_text=f"<!-- {comment} -->",
                    rule_matched=", ".join(rules),
                )
            )
            for r in rules:
                if r not in matched_rules:
                    matched_rules.append(r)

    kept_sentences: list[str] = []
    for sent in split_sentences(normalized_text):
        rules = _match_rules(sent)
        if rules:
            removed.append(
                RemovedInstruction(
                    removed_text=sent,
                    rule_matched=", ".join(rules),
                )
            )
            for r in rules:
                if r not in matched_rules:
                    matched_rules.append(r)
        else:
            kept_sentences.append(sent)

    sanitized_text = " ".join(kept_sentences).strip()
    injection_detected = len(removed) > 0

    if injection_detected:
        log.record(
            event_type="sanitization",
            source=source,
            summary=f"Removed {len(removed)} instruction sentence(s) from untrusted input.",
            details={
                "matched_rules": matched_rules,
                "removed_texts": [r.removed_text for r in removed],
            },
        )

    return SanitizationResult(
        raw_text=raw_text,
        normalized_text=normalized_text,
        sanitized_text=sanitized_text,
        trust_label="UNTRUSTED_SANITIZED",
        injection_detected=injection_detected,
        removed_instructions=removed,
        matched_rules=matched_rules,
    )
