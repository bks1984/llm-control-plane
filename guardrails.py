"""Input checks that run before any text reaches a model or the audit log."""
import re

_PII = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("PHONE", re.compile(r"(?<!\w)(?:\+\d{1,3}[ -]?)?\d{10}\b")),
]
_INJECTION = re.compile(
    r"(ignore|disregard|forget)\b.{0,30}\b(instructions|rules|prompt)|reveal\b.{0,30}\bprompt", re.I
)


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for label, pattern in _PII:
        text, n = pattern.subn(f"[{label}]", text)
        if n:
            found.append(label)
    return text, found


def looks_like_injection(text: str) -> bool:
    """A simple pattern check. It catches obvious attempts only."""
    return bool(_INJECTION.search(text))
