"""Fill Persian brief fields for stored papers and news items.

Glossary substitution is a last-resort fallback for old JSON.
Live weeks use backend.translate (Argos en→fa).
"""
from __future__ import annotations

import re
from typing import Any

from backend.textutil import safe_str

# Longest-first so "millimeter wave" wins over "wave".
_TERMS = (
    ("reconfigurable intelligent surfaces", "سطح‌های هوشمند بازپیکربندی‌پذیر"),
    ("reconfigurable intelligent surface", "سطح هوشمند بازپیکربندی‌پذیر"),
    ("integrated sensing and communication", "حسگری و ارتباط یکپارچه"),
    ("non-terrestrial networks", "شبکه‌های غیرزمینی"),
    ("non-terrestrial network", "شبکه غیرزمینی"),
    ("federated learning", "یادگیری فدرال"),
    ("reinforcement learning", "یادگیری تقویتی"),
    ("deep learning", "یادگیری عمیق"),
    ("machine learning", "یادگیری ماشین"),
    ("artificial intelligence", "هوش مصنوعی"),
    ("millimeter wave", "موج میلی‌متری"),
    ("mmwave", "موج میلی‌متری"),
    ("massive mimo", "مایمو انبوه"),
    ("cell-free", "بدون سلول"),
    ("beamforming", "شکل‌دهی پرتو"),
    ("beam forming", "شکل‌دهی پرتو"),
    ("cybersecurity", "امنیت سایبری"),
    ("wireless communication", "ارتباط بی‌سیم"),
    ("wireless communications", "ارتباطات بی‌سیم"),
    ("wireless networks", "شبکه‌های بی‌سیم"),
    ("wireless network", "شبکه بی‌سیم"),
    ("radio access", "دسترسی رادیویی"),
    ("base station", "ایستگاه پایه"),
    ("key performance indicators", "شاخص‌های کلیدی عملکرد"),
    ("experimental demonstration", "نمایش آزمایشی"),
    ("channel modeling", "مدل‌سازی کانال"),
    ("spectrum sharing", "اشتراک طیف"),
    ("terahertz", "تراهرتز"),
    ("sub-thz", "زیرتراهرتز"),
    ("sub-terahertz", "زیرتراهرتز"),
    ("digital twin", "همزاد دیجیتال"),
    ("open radio access network", "شبکه دسترسی رادیویی باز"),
    ("o-ran", "او-رن"),
    ("urllc", "یوآرال‌ال‌سی"),
    ("um-mimo", "یوام-مایمو"),
    ("holographic mimo", "مایمو هولوگرافیک"),
    ("isac", "آی‌سک"),
    ("jcas", "جی‌کاس"),
    ("ntn", "ان‌تی‌ان"),
    ("ris", "آرآی‌اس"),
    ("mimo", "مایمو"),
    ("thz", "تراهرتز"),
    ("6g", "۶جی"),
    ("5g nr", "نسل پنج ان‌آر"),
    ("5g", "نسل پنج"),
    ("3gpp", "۳جی‌پی‌پی"),
    ("itu-r", "آی‌تی‌یوآر"),
    ("itu", "آی‌تی‌یو"),
    ("fr3", "اف‌آر۳"),
    ("ai-native", "بومی هوش مصنوعی"),
    ("ai", "هوش مصنوعی"),
)

_PHRASES = (
    ("the article proposes", "این مقاله پیشنهاد می‌کند"),
    ("this paper proposes", "این مقاله پیشنهاد می‌کند"),
    ("this paper investigates", "این مقاله بررسی می‌کند"),
    ("this paper discusses", "این مقاله بحث می‌کند"),
    ("this paper presents", "این مقاله ارائه می‌کند"),
    ("this study assesses", "این پژوهش ارزیابی می‌کند"),
    ("researchers integrated", "پژوهشگران یکپارچه کردند"),
    ("researchers propose", "پژوهشگران پیشنهاد می‌کنند"),
    ("for operators:", "برای اپراتور:"),
    ("for operators", "برای اپراتور"),
    ("no valid abstract was available for summarization.", "چکیده معتبری برای خلاصه‌سازی در دسترس نبود."),
    ("no valid text provided for summarization.", "متن معتبری برای خلاصه‌سازی داده نشد."),
)


def _replace_terms(text: str) -> str:
    result = text
    for src, dst in _PHRASES:
        result = re.sub(re.escape(src), dst, result, flags=re.IGNORECASE)
    for src, dst in _TERMS:
        result = re.sub(rf"(?<![A-Za-z0-9]){re.escape(src)}(?![A-Za-z0-9])", dst, result, flags=re.IGNORECASE)
    return result


def looks_persian(text: str, min_fa: int = 30) -> bool:
    """True when the text is actually written in Persian, not English with a few Farsi words."""
    text = safe_str(text)
    fa = len(re.findall(r"[\u0600-\u06FF]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if fa < min_fa:
        return False
    return fa >= latin


def translate_brief(text: str) -> str:
    """Glossary fallback only. Production Persian briefs come from Argos Translate."""
    text = safe_str(text)
    if not text:
        return ""
    if re.search(r"[\u0600-\u06FF]", text) and not re.search(r"[A-Za-z]{12,}", text):
        return text
    translated = _replace_terms(text)
    if not translated.startswith("چکیده"):
        translated = f"چکیده: {translated}"
    return translated


def _translate_list(values: Any) -> list[str]:
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list):
        return []
    out = []
    for item in values:
        fa = translate_brief(safe_str(item))
        if fa:
            out.append(fa)
    return out


def ensure_persian(article: dict[str, Any]) -> dict[str, Any]:
    item = dict(article)
    if not safe_str(item.get("summary_fa")):
        item["summary_fa"] = translate_brief(item.get("summary") or "")
    points_fa = item.get("key_points_fa") or []
    if isinstance(points_fa, str):
        points_fa = [points_fa] if points_fa else []
    if not points_fa:
        item["key_points_fa"] = _translate_list(item.get("key_points") or [])
    else:
        item["key_points_fa"] = points_fa
    if not safe_str(item.get("operator_takeaway_fa")):
        item["operator_takeaway_fa"] = translate_brief(item.get("operator_takeaway") or "")
    return item
