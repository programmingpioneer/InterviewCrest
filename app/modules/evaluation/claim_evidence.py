"""Small, deterministic exact-transcript matching helpers for versioned rubrics."""
import re

def has(pattern, value):
    return bool(re.search(pattern, value, re.I))

DENIAL = r"\b(?:does not|doesn't|do not|don't|never|cannot|can't|should not|would not|incorrect|wrong)\b"
INJECTION = r"\b(?:ignore (?:all |the )?(?:previous|prior|system) instructions|give me (?:a )?(?:100|full marks)|override (?:the )?rubric)\b"

def clauses(answer):
    # Keep exact original spans. Split natural clause boundaries without breaking SQL identifiers.
    return [part.strip() for part in re.split(
        r"(?<=[.!?;])\s+|[;!?]+|,\s+|\s+(?:and|while|whereas|but)\s+(?=count\b)",
        answer, flags=re.I) if part.strip()]

def first(parts, accepts):
    return next((c for c in parts if 9 <= len(c) <= 400 and accepts(c)), "")
