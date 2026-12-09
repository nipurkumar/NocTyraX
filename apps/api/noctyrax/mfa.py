"""TOTP and recovery-code primitives. No database or HTTP side effects."""

import base64
import hashlib
import hmac
import re
import secrets
import time

from cryptography.fernet import Fernet


def new_seed() -> bytes:
    return secrets.token_bytes(20)


def display_seed(seed: bytes) -> str:
    return base64.b32encode(seed).decode("ascii").rstrip("=")


def hotp(seed: bytes, counter: int, digits: int = 6) -> str:
    # RFC 4226 dynamic truncation using the standard library HMAC primitive.
    mac = hmac.digest(seed, counter.to_bytes(8, "big"), "sha1")
    offset = mac[-1] & 15
    number = int.from_bytes(mac[offset : offset + 4], "big") & 0x7FFFFFFF
    return str(number % (10**digits)).zfill(digits)


def matching_counter(seed: bytes, code: str, last: int, *, now: float | None = None) -> int | None:
    if not re.fullmatch(r"[0-9]{6}", code):
        return None
    current = int((time.time() if now is None else now) // 30)
    # Check all candidates; choose the greatest unused match.
    matches = [
        counter
        for counter in range(max(0, current - 1), current + 2)
        if hmac.compare_digest(hotp(seed, counter), code) and counter > last
    ]
    return max(matches, default=None)


def recovery_codes() -> list[str]:
    # 128 random bits per code; no low-entropy human-generated secrets.
    return [secrets.token_hex(16) for _ in range(10)]


def recovery_digest(code: str) -> str:
    return hashlib.sha256(code.lower().encode("ascii")).hexdigest()


def seed_cipher(key: str) -> Fernet:
    return Fernet(key.encode("ascii"))
