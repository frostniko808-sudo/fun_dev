from __future__ import annotations

import re


def list_operations() -> list[str]:
    return ["upper", "lower", "title", "clean", "reverse", "slug", "stats"]


def run_text_tool(operation: str, text: str) -> str:
    op = operation.strip().lower()
    if not text.strip():
        raise ValueError("Text is required for the selected tool.")

    if op == "upper":
        return text.upper()
    if op == "lower":
        return text.lower()
    if op == "title":
        return text.title()
    if op == "clean":
        return re.sub(r"\s+", " ", text).strip()
    if op == "reverse":
        return text[::-1]
    if op == "slug":
        lowered = text.strip().lower()
        slug = re.sub(r"[^\w\s-]", "", lowered, flags=re.UNICODE)
        slug = re.sub(r"[\s_]+", "-", slug, flags=re.UNICODE)
        slug = re.sub(r"-{2,}", "-", slug)
        return slug.strip("-")
    if op == "stats":
        cleaned = text.strip("\n")
        words = len([part for part in re.split(r"\s+", cleaned.strip()) if part]) if cleaned.strip() else 0
        lines = len(cleaned.splitlines()) if cleaned else 0
        characters = len(text)
        non_space = len(re.sub(r"\s", "", text))
        return "\n".join(
            [
                "Text stats",
                f"- characters: {characters}",
                f"- non-space characters: {non_space}",
                f"- words: {words}",
                f"- lines: {lines}",
            ]
        )

    raise ValueError(f"Unknown text tool: {operation}")
