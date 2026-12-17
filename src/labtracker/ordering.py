"""Порядок за українською абеткою без урахування регістру (REQ-F-023)."""

ALPHABET = "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя"
_POSITION = {ch: i for i, ch in enumerate(ALPHABET)}


def ukr_key(text: str) -> tuple:
    """Ключ сортування: літери абетки — за абеткою, інші символи — після них за кодом Unicode."""
    return tuple((0, _POSITION[ch]) if ch in _POSITION else (1, ord(ch)) for ch in text.casefold())
