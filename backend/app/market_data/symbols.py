import re


def normalize_mt5_symbol(value: str) -> str:
    normalized = value.strip()
    if re.fullmatch(r"[A-Za-z0-9._-]{1,32}", normalized) is None:
        raise ValueError("Symbol contains unsupported characters")
    if not any(character.isalpha() for character in normalized):
        raise ValueError("Symbol must contain at least one letter")
    if len(normalized) >= 6 and normalized[:6].isalpha():
        return normalized[:6].upper() + normalized[6:]
    return normalized.upper()
