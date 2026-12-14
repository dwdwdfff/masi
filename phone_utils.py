from __future__ import annotations


def normalize_phone(phone: str) -> str:
    s = phone.strip().replace(" ", "").replace("-", "")
    if not s:
        return s
    if s.startswith("+"):
        return s
    if s.startswith("00"):
        return "+" + s[2:]
    digits = "".join(c for c in s if c.isdigit())
    if not digits:
        return s
    if digits.startswith("20") and len(digits) >= 11:
        return "+" + digits
    if digits.startswith("0") and len(digits) >= 10:
        return "+20" + digits[1:]
    return "+" + digits