"""Check README prose for the requested punctuation and contrast phrases."""

from __future__ import annotations

import re
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"


def prose_only(markdown: str) -> str:
    """Remove code and link destinations so technical syntax is not treated as prose."""
    markdown = re.sub(r"```[\s\S]*?```", " ", markdown)
    markdown = re.sub(r"`[^`]*`", " ", markdown)
    markdown = re.sub(r"!?\[[^\]]*\]\([^)]*\)", " ", markdown)
    markdown = re.sub(r"(?m)^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$", " ", markdown)
    markdown = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", " ", markdown)
    return markdown


def findings(markdown: str) -> list[tuple[str, int]]:
    text = prose_only(markdown)
    rules = {
        "emoji": r"[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF\u2600-\u27BF\u20E3]",
        "em or en dash": r"[\u2013\u2014]",
        "double hyphen": r"--",
        "spaced hyphen": r"\s-\s",
        "hyphen between letters": r"(?<=[A-Za-z])[-\u2010-\u2015\u2212](?=[A-Za-z])",
        "banned contrast phrase": (r"\b(?:not just|it's not|it is not|isn't|more than just)\b"),
    }
    output = []
    for label, pattern in rules.items():
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            line = text.count("\n", 0, match.start()) + 1
            output.append((label, line))
    return sorted(output, key=lambda finding: (finding[1], finding[0]))


def main() -> int:
    issues = findings(README.read_text(encoding="utf-8"))
    if issues:
        for label, line in issues:
            print(f"{README}:{line}: {label}")
        print(f"{len(issues)} finding(s)")
        return 1
    print("README prose check passed: zero findings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
