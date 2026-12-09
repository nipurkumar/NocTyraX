import pytest

from noctyrax.intelligence_domain import TECHNIQUES, normalize_indicator


@pytest.mark.parametrize(("kind", "value", "expected"), [
    ("ip", "192.0.2.1", "192.0.2.1"),
    ("ip", "2001:0DB8:0:0:0:0:0:1", "2001:db8::1"),
    ("domain", " EXAMPLE.INVALID. ", "example.invalid"),
    ("sha256", "A" * 64, "a" * 64),
])
def test_indicator_normalization(kind, value, expected):
    assert normalize_indicator(kind, value) == expected


@pytest.mark.parametrize(("kind", "value"), [
    ("ip", "192.0.2.1/24"),
    ("ip", "fe80::1%eth0"),
    ("ip", "999.0.0.1"),
    ("domain", "https://example.invalid"),
    ("domain", "example.invalid/path"),
    ("domain", "*.example.invalid"),
    ("domain", "a..invalid"),
    ("domain", "192.0.2.1"),
    ("domain", "-bad.invalid"),
    ("domain", "é.invalid"),
    ("sha256", "a" * 63),
    ("sha256", "z" * 64),
    ("url", "https://example.invalid"),
])
def test_invalid_indicator_rejected(kind, value):
    with pytest.raises(ValueError):
        normalize_indicator(kind, value)


def test_curated_reference_is_bounded():
    assert set(TECHNIQUES) == {"T1110", "T1078", "T1059", "T1046", "T1071", "T1562"}
    assert all(name and tactics for name, tactics in TECHNIQUES.values())
