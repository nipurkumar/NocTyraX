import pytest
from cryptography.fernet import Fernet, InvalidToken

from noctyrax import mfa


@pytest.mark.parametrize(
    "counter,expected",
    enumerate(
        [
            "755224",
            "287082",
            "359152",
            "969429",
            "338314",
            "254676",
            "287922",
            "162583",
            "399871",
            "520489",
        ]
    ),
)
def test_rfc4226_vectors(counter, expected):
    assert mfa.hotp(b"12345678901234567890", counter) == expected


def test_totp_window_and_replay():
    seed = b"12345678901234567890"
    assert mfa.hotp(seed, 1, digits=8) == "94287082"  # RFC 6238 at t=59
    assert mfa.matching_counter(seed, "287082", -1, now=59) == 1
    assert mfa.matching_counter(seed, "287082", 1, now=59) is None
    assert mfa.matching_counter(seed, "755224", -1, now=90) is None
    assert mfa.matching_counter(seed, "１２３４５６", -1, now=59) is None


def test_seed_encryption_and_recovery():
    seed = mfa.new_seed()
    assert len(seed) == 20
    assert len(mfa.display_seed(seed)) == 32
    cipher = mfa.seed_cipher(Fernet.generate_key().decode())
    encrypted = cipher.encrypt(seed)
    assert cipher.decrypt(encrypted) == seed
    with pytest.raises(InvalidToken):
        mfa.seed_cipher(Fernet.generate_key().decode()).decrypt(encrypted)
    codes = mfa.recovery_codes()
    assert len(set(codes)) == 10
    assert all(len(code) == 32 for code in codes)
    assert len({mfa.recovery_digest(code) for code in codes}) == 10
    assert mfa.recovery_digest(codes[0]) == mfa.recovery_digest(codes[0].upper())


def test_mfa_key_is_optional_but_must_be_separate_and_valid():
    from pydantic import ValidationError

    from noctyrax.config import Settings

    values = {
        "database_url": "postgresql+psycopg://noctyrax_runtime:synthetic@localhost/noctyrax_test",
        "redis_url": "redis://:synthetic@localhost:6379/0",
        "auth_mail_key": Fernet.generate_key().decode(),
        "auth_mfa_key": None,
    }
    assert Settings(**values).auth_mfa_key is None
    with pytest.raises(ValidationError):
        Settings(**{**values, "auth_mfa_key": "invalid"})
    with pytest.raises(ValidationError):
        Settings(**{**values, "auth_mfa_key": values["auth_mail_key"]})
    assert Settings(**{**values, "auth_mfa_key": Fernet.generate_key().decode()}).auth_mfa_key
