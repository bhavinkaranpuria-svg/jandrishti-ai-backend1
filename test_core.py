from app.utils.pii_redaction import redact_pii
from app.utils.text import detect_language, normalize_text


def test_pii_redaction_masks_mobile_email_and_aadhaar_like_number():
    result = redact_pii("Call 9876543210 or mail demo@example.com. ID 123456789012")
    assert "9876543210" not in result.text
    assert "demo@example.com" not in result.text
    assert "123456789012" not in result.text
    assert result.redacted_fields == 3


def test_language_detection_hindi_and_english():
    assert detect_language("हमारे गांव में पानी नहीं आता") == "Hindi"
    assert detect_language("No water supply in our area") == "English"


def test_normalization_preserves_devanagari():
    assert "पानी" in normalize_text("पानी !!!  नहीं आ रहा")
