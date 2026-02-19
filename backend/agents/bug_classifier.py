import re


def classify_failure(failure: dict) -> dict:
    msg = (failure.get("message") or "").lower()
    tb = (failure.get("traceback") or "").lower()

    if "modulenotfounderror" in msg or "no module named" in msg or "importerror" in msg:
        return {"type": "IMPORT", "confidence": 0.95, "reason": msg}
    if "syntaxerror" in msg or "invalid syntax" in tb:
        return {"type": "SYNTAX", "confidence": 0.9, "reason": msg}
    if "indentationerror" in msg or "unexpected indent" in tb:
        return {"type": "INDENTATION", "confidence": 0.95, "reason": msg}
    if "typeerror" in msg:
        return {"type": "TYPE_ERROR", "confidence": 0.85, "reason": msg}
    if "nameerror" in msg:
        return {"type": "LOGIC", "confidence": 0.6, "reason": msg}
    if "assert" in tb or "assertionerror" in msg:
        return {"type": "LOGIC", "confidence": 0.8, "reason": msg}
    if re.search(r"flake|lint|style", tb):
        return {"type": "LINTING", "confidence": 0.6, "reason": msg}

    # fallback to logic
    return {"type": "LOGIC", "confidence": 0.4, "reason": msg}
