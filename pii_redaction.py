import re
from dataclasses import dataclass

# Conservative pattern-based redaction. This is not a complete PII detector.
PATTERNS = [
    (re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"), "[PHONE_REDACTED]"),
    (re.compile(r"(?<!\d)\d{12}(?!\d)"), "[ID_NUMBER_REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL_REDACTED]"),
]


@dataclass
class RedactionResult:
    text: str
    redacted_fields: int


def redact_pii(text: str | None) -> RedactionResult:
    cleaned = text or ""
    count = 0
    for pattern, replacement in PATTERNS:
        cleaned, n = pattern.subn(replacement, cleaned)
        count += n
    return RedactionResult(cleaned.strip(), count)
