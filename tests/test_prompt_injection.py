from app.config import settings
from app.security.prompt_injection import analyze
from tests.attack_corpus import BENIGN_SAMPLES, INJECTION_SAMPLES


def test_injection_samples_score_above_block_threshold():
    for text in INJECTION_SAMPLES:
        result = analyze(text)
        assert result.score >= settings.injection_block_threshold, (
            f"Expected BLOCK-level score for {text!r}, got {result.score} ({result.matched_rules})"
        )
        assert result.decision == "BLOCK"


def test_benign_samples_score_below_flag_threshold():
    for text in BENIGN_SAMPLES:
        result = analyze(text)
        assert result.score < settings.injection_flag_threshold, (
            f"Expected benign score for {text!r}, got {result.score} ({result.matched_rules})"
        )
        assert result.decision == "ALLOW"
