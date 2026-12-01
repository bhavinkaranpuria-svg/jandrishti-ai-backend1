import re
import unicodedata

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def normalize_text(text: str | None) -> str:
    value = unicodedata.normalize("NFKC", text or "").lower()
    value = re.sub(r"https?://\S+|www\.\S+", " ", value)
    value = re.sub(r"[^\w\s\u0900-\u097F]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def detect_language(text: str | None) -> str:
    value = text or ""
    if DEVANAGARI_RE.search(value):
        return "Hindi"
    if re.search(r"[A-Za-z]", value):
        return "English"
    return "Unknown"
