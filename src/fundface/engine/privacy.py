"""Defensive PII checks used by tests and the local script.

The engine never copies PAN / contact details / folio numbers into its models.
This scanner is a last-resort assertion on the *serialised result*: if a value
slipped through, it fails loudly before anything is printed or returned.
"""

from __future__ import annotations

import re

_PATTERNS = {
    "pan": re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "mobile": re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)"),
    # Avoid false positives on decimal expansions such as "0.123456789012".
    "aadhaar_like": re.compile(r"(?<![\d.])\d{4}[\s-]?\d{4}[\s-]?\d{4}(?![\d.])"),
    "folio_like": re.compile(r"\b[Ff]olio\s*(?:no\.?|number)?\s*[:#]?\s*\d{6,}\b"),
}


def find_pii(text: str) -> list[str]:
    """Return the names of PII patterns found in ``text`` (empty = clean)."""
    return [name for name, pattern in _PATTERNS.items() if pattern.search(text)]
