"""English → Persian for stored briefs.

llama3.2:3b is a weak Farsi *writer*. This module uses a real MT engine:

1. Argos Translate (en→fa) — ``bash deploy/install_translate.sh``
2. Helsinki-NLP opus-mt-en-fa if transformers/torch are present
3. Ollama last, as a sentence translator (not a Persian author)

Technical acronyms (6G, RIS, ISAC, …) are frozen during MT so they stay Latin.
"""
from __future__ import annotations

import argparse
import logging
import re
import sys
from typing import Any

from backend.fa_brief import looks_persian
from backend.textutil import safe_str

logger = logging.getLogger(__name__)
logging.getLogger("argostranslate.utils").setLevel(logging.WARNING)
logging.getLogger("stanza").setLevel(logging.ERROR)

_ACRONYMS = (
    "UM-MIMO", "O-RAN", "3GPP", "URLLC", "ISAC", "JCAS", "MIMO", "NTN",
    "THz", "RIS", "FR3", "ITU", "6G", "5G", "AI", "NR",
)

_argos = None
_argos_ready: bool | None = None
_marian = None


def _protect(text: str) -> tuple[str, dict[str, str]]:
    """Swap Latin telecom acronyms for tokens that Marian/Ollama tend to leave alone.

    Argos SentencePiece splits tokens like ZXC12ZXC, so the Argos path skips this.
    """
    table: dict[str, str] = {}
    out = text
    for index, term in enumerate(_ACRONYMS):
        token = f"AA{index}AA"
        pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.IGNORECASE)
        if pattern.search(out):
            table[token] = term
            out = pattern.sub(token, out)
    return out, table


def _restore(text: str, table: dict[str, str]) -> str:
    out = text
    for token, term in table.items():
        loose = r"\s*".join(re.escape(ch) for ch in token)
        out = re.sub(loose, term, out, flags=re.IGNORECASE)
        out = out.replace(token, term)
        out = out.replace(token.lower(), term)
        out = out.replace(token.upper(), term)
    return out


def _sentences(text: str) -> list[str]:
    blob = re.sub(r"\s+", " ", safe_str(text)).strip()
    if not blob:
        return []
    parts = re.split(r"(?<=[.!?])\s+", blob)
    return [p.strip() for p in parts if p.strip()]


def _argos_installed() -> bool:
    global _argos_ready, _argos
    if _argos_ready is not None:
        return _argos_ready
    try:
        import argostranslate.translate  # noqa: F401
        langs = argostranslate.translate.get_installed_languages()
        english = next((lang for lang in langs if lang.code == "en"), None)
        persian = next((lang for lang in langs if lang.code == "fa"), None)
        if english and persian:
            _argos = english.get_translation(persian)
            _argos_ready = _argos is not None
        else:
            _argos_ready = False
    except Exception:
        _argos_ready = False
    return bool(_argos_ready)


def _transformers_available() -> bool:
    try:
        import transformers  # noqa: F401
        return True
    except Exception:
        return False


def _argos_translate(text: str) -> str:
    if not _argos_installed():
        raise RuntimeError("Argos en→fa is not installed")
    return safe_str(_argos.translate(text))


def _marian_translate(text: str) -> str:
    global _marian
    if _marian is None:
        from transformers import MarianMTModel, MarianTokenizer
        name = "Helsinki-NLP/opus-mt-en-fa"
        tokenizer = MarianTokenizer.from_pretrained(name)
        model = MarianMTModel.from_pretrained(name)
        _marian = (tokenizer, model)
    tokenizer, model = _marian
    encoded = tokenizer([text], return_tensors="pt", truncation=True, max_length=512)
    generated = model.generate(**encoded, max_new_tokens=512)
    return safe_str(tokenizer.decode(generated[0], skip_special_tokens=True))


def _ollama_translate(text: str) -> str:
    from backend.summarizer import _llama_chat
    prompt = (
        "Translate the following English into fluent Persian (فارسی).\n"
        "Write complete Persian sentences. Keep tokens like AA0AA unchanged.\n"
        "Keep Latin acronyms that appear as placeholders. Do not add extra facts.\n"
        "Reply with the Persian only, no quotes and no English commentary.\n\n"
        f"{text}"
    )
    return safe_str(_llama_chat(prompt, num_predict=600))


def backend_name() -> str:
    if _argos_installed():
        return "argos-en-fa"
    if _transformers_available():
        return "marian-en-fa"
    try:
        from backend.summarizer import ollama_available
        if ollama_available():
            return "ollama-translate"
    except Exception:
        pass
    return "none"


def mt_available() -> bool:
    """True when a dedicated MT engine is installed (Argos or Helsinki)."""
    return _argos_installed() or _transformers_available()


def translator_available() -> bool:
    if mt_available():
        return True
    try:
        from backend.summarizer import ollama_available
        return ollama_available()
    except Exception:
        return False


def _translate_chunk(text: str) -> str:
    # Argos already keeps 6G/RIS/ISAC/THz in Latin. Placeholders make it worse.
    use_protect = not _argos_installed()
    protected, table = _protect(text) if use_protect else (text, {})
    translated = ""
    try:
        if _argos_installed():
            translated = _argos_translate(protected)
        elif _transformers_available():
            translated = _marian_translate(protected)
        else:
            from backend.summarizer import ollama_available
            if not ollama_available():
                return ""
            translated = _ollama_translate(protected)
    except Exception as exc:
        logger.warning("Persian translation failed (%s)", exc)
        return ""
    return _restore(translated, table) if table else safe_str(translated)


def translate_en_to_fa(text: str) -> str:
    """Translate one English string to Persian. Empty in → empty out."""
    text = safe_str(text)
    if not text:
        return ""
    if looks_persian(text, min_fa=20):
        return text
    parts = _sentences(text)
    if len(parts) <= 1 or backend_name() == "ollama-translate":
        return _translate_chunk(text)
    rendered = [_translate_chunk(part) for part in parts]
    return " ".join(p for p in rendered if p)


def fill_persian(article: dict[str, Any], force: bool = False) -> dict[str, Any]:
    """Fill summary_fa / key_points_fa / operator_takeaway_fa from English fields."""
    existing = safe_str(article.get("summary_fa"))
    if not force and looks_persian(existing, min_fa=20):
        article.setdefault("translate_method", backend_name())
        return article
    article["summary_fa"] = translate_en_to_fa(article.get("summary") or "")
    points = article.get("key_points") or []
    if isinstance(points, str):
        points = [points]
    article["key_points_fa"] = [translate_en_to_fa(p) for p in points if safe_str(p)]
    article["operator_takeaway_fa"] = translate_en_to_fa(article.get("operator_takeaway") or "")
    article["translate_method"] = backend_name()
    return article


def _reset_argos_cache() -> None:
    global _argos_ready, _argos
    _argos_ready = None
    _argos = None


def install_argos(model_path: str | None = None) -> str:
    import argostranslate.package

    if model_path:
        print(f"Installing Argos package from {model_path}")
        argostranslate.package.install_from_path(model_path)
    else:
        print("Updating Argos package index…")
        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()
        pkg = next((p for p in available if p.from_code == "en" and p.to_code == "fa"), None)
        if pkg is None:
            raise RuntimeError(
                "Argos index has no en→fa package. Download translate-en_fa.argosmodel "
                "from https://github.com/argosopentech/argos-translate and run "
                "python -m backend.translate --install-from /path/to/translate-en_fa.argosmodel"
            )
        print(f"Downloading {pkg} …")
        path = pkg.download()
        argostranslate.package.install_from_path(path)
        model_path = str(path)
    _reset_argos_cache()
    if not _argos_installed():
        raise RuntimeError("Argos package installed but en→fa translation is still unavailable")
    sample = translate_en_to_fa("This paper studies 6G RIS and ISAC in the THz band.")
    print("Sample:", sample)
    return str(model_path or "installed")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install / test English→Persian translation")
    parser.add_argument("--install", action="store_true", help="Download the Argos en→fa model")
    parser.add_argument("--install-from", dest="install_from", help="Install a local .argosmodel file")
    parser.add_argument("--test", nargs="?", const="This paper studies 6G RIS and ISAC for operators.", help="Translate a sample sentence")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.install or args.install_from:
        install_argos(args.install_from)
        print("Translator:", backend_name())
        return 0
    if args.test is not None:
        print("backend:", backend_name())
        print("FA:", translate_en_to_fa(args.test))
        return 0
    print("backend:", backend_name())
    print("available:", translator_available())
    print("machine-translation:", mt_available())
    return 0 if translator_available() else 1


if __name__ == "__main__":
    sys.exit(main())
