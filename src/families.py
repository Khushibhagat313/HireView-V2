from src.config import MAX_FAMILIES_PER_JOB, STANDARD_FAMILIES

_VALID = frozenset(STANDARD_FAMILIES)


def _key(value) -> str | None:
    """One family word, cleaned. None if it is not one of the 16 keys."""
    if not isinstance(value, str):
        return None
    key = value.strip().lower()
    return key if key in _VALID else None


def clean_families(value) -> list[str] | None:
    """Turn anything (LLM output, old JSON, a typo) into a safe list of family keys.

    None             -> None   (not labeled)
    "technology"     -> ["technology"]
    a list or tuple  -> valid keys only, no repeats, at most 2, same order
    ["other", "x"]   -> "other" is dropped when a real family is present
    anything else    -> None   (we do not trust it)
    Never raises.
    """
    if value is None:
        return None
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return None
    keys: list[str] = []
    for item in value:
        key = _key(item)
        if key is not None and key not in keys:
            keys.append(key)
    if len(keys) > 1 and "other" in keys:
        keys.remove("other")
    return keys[:MAX_FAMILIES_PER_JOB]


def clean_family(value) -> str | None:
    """One family for a JD. A list is accepted: the first valid key wins. None if nothing is valid."""
    if isinstance(value, (list, tuple)):
        for item in value:
            key = _key(item)
            if key is not None:
                return key
        return None
    return _key(value)