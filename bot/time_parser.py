from __future__ import annotations

import re


_DURATION_PATTERN = re.compile(r"(\d+)\s*([smhdw])", re.IGNORECASE)
_LEADING_DURATION_PATTERN = re.compile(r"^\s*((?:\d+\s*[smhdw]\s*)+)\s+(.+)$", re.IGNORECASE)

_UNIT_SECONDS = {
    "s": 1,
    "m": 60,
    "h": 60 * 60,
    "d": 60 * 60 * 24,
    "w": 60 * 60 * 24 * 7,
}


def parse_duration(value: str) -> int | None:
    text = value.strip()
    if not text:
        return None

    matches = list(_DURATION_PATTERN.finditer(text))
    if not matches:
        return None

    consumed = "".join(match.group(0) for match in matches)
    normalized_source = re.sub(r"\s+", "", text.lower())
    normalized_consumed = re.sub(r"\s+", "", consumed.lower())
    if normalized_source != normalized_consumed:
        return None

    total = 0
    for match in matches:
        amount = int(match.group(1))
        unit = match.group(2).lower()
        total += amount * _UNIT_SECONDS[unit]
    return total


def split_duration_and_text(value: str) -> tuple[int, str] | None:
    match = _LEADING_DURATION_PATTERN.match(value.strip())
    if not match:
        return None

    duration = parse_duration(match.group(1))
    text = match.group(2).strip()
    if duration is None or not text:
        return None
    return duration, text


def humanize_duration(total_seconds: int) -> str:
    if total_seconds <= 0:
        return "0s"

    parts: list[str] = []
    remainder = total_seconds
    for unit, factor in (("w", 604800), ("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        amount, remainder = divmod(remainder, factor)
        if amount:
            parts.append(f"{amount}{unit}")
    return " ".join(parts)
