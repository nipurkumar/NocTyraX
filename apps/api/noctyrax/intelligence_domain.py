"""Offline indicator normalization and a deliberately limited ATT&CK reference subset."""

import ipaddress
import re
from types import MappingProxyType

TECHNIQUES = MappingProxyType({
    "T1110": ("Brute Force", "Credential Access"),
    "T1078": ("Valid Accounts", "Initial Access / Persistence / Privilege Escalation / Defense Evasion"),
    "T1059": ("Command and Scripting Interpreter", "Execution"),
    "T1046": ("Network Service Discovery", "Discovery"),
    "T1071": ("Application Layer Protocol", "Command and Control"),
    "T1562": ("Impair Defenses", "Defense Evasion"),
})


def normalize_indicator(kind: str, value: str) -> str:
    value = value.strip()
    if kind == "ip":
        if "%" in value:
            raise ValueError("Scoped IP addresses are not supported")
        return str(ipaddress.ip_address(value))
    if kind == "sha256" and re.fullmatch(r"[0-9a-fA-F]{64}", value):
        return value.lower()
    if kind == "domain":
        value = value.lower().removesuffix(".")
        if len(value) <= 253 and "." in value and all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in value.split(".")
        ) and not value.split(".")[-1].isdigit():
            return value
    raise ValueError("Invalid indicator; use an IP, ASCII domain or SHA-256 digest")
