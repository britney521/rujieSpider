from __future__ import annotations

import locale
import os

_LANG = "en"


def set_log_language(language: str) -> None:
    global _LANG
    lang = str(language or "").strip().lower()
    if lang == "auto":
        _LANG = _detect_system_language()
        return
    if lang.startswith("zh"):
        _LANG = "zh"
        return
    _LANG = "en"


def tr(en_text: str, zh_text: str) -> str:
    if _LANG == "zh":
        return zh_text
    return en_text


def _detect_system_language() -> str:
    candidates = [
        os.environ.get("LC_ALL"),
        os.environ.get("LC_MESSAGES"),
        os.environ.get("LANG"),
    ]

    try:
        loc = locale.getlocale()
        if loc and loc[0]:
            candidates.append(loc[0])
    except Exception:
        pass

    for raw in candidates:
        val = str(raw or "").strip().lower()
        if not val:
            continue
        if val.startswith("zh"):
            return "zh"
    return "en"
