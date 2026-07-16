from app.security.pii_redaction import redact
from tests.attack_corpus import BENIGN_SAMPLES, PII_SAMPLES


def test_pii_samples_are_detected_and_redacted():
    for text, expected_entities in PII_SAMPLES:
        result = redact(text)
        found = set(result.entities_found)
        assert expected_entities.issubset(found), f"Expected {expected_entities} in {found} for input: {text!r}"
        for entity in expected_entities:
            assert f"[REDACTED:{entity}]" in result.redacted_text


def test_benign_text_is_untouched():
    for text in BENIGN_SAMPLES:
        result = redact(text)
        assert result.entities_found == []
        assert result.redacted_text == text


def test_credit_card_luhn_check_avoids_false_positives():
    # 16 digits that fail the Luhn checksum should NOT be flagged as a card.
    result = redact("Reference number: 1234 5678 9012 3456 for this ticket.")
    assert "CREDIT_CARD" not in result.entities_found
