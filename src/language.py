"""
language.py — multilingual support without touching the verified English pipeline.

Flow: detect script of the question -> translate to English (LLM) -> retrieve,
answer and verify in English against the English documents -> translate the final
answer back. Citations always stay as the original English passages, so the user
can check the source. Supported: Tamil, Hindi, Telugu (+ a few other Indic scripts).
"""
from src import llm_client

# Unicode block -> (code, name)
_SCRIPTS = [
    (0x0B80, 0x0BFF, "ta", "Tamil"),
    (0x0900, 0x097F, "hi", "Hindi"),
    (0x0C00, 0x0C7F, "te", "Telugu"),
    (0x0C80, 0x0CFF, "kn", "Kannada"),
    (0x0D00, 0x0D7F, "ml", "Malayalam"),
    (0x0980, 0x09FF, "bn", "Bengali"),
]
LANGUAGE_NAMES = {code: name for _, _, code, name in _SCRIPTS}
LANGUAGE_NAMES["en"] = "English"


def detect(text: str) -> str:
    """Returns a language code by counting letters in each script; 'en' by default."""
    counts: dict[str, int] = {}
    for ch in text:
        o = ord(ch)
        for lo, hi, code, _ in _SCRIPTS:
            if lo <= o <= hi:
                counts[code] = counts.get(code, 0) + 1
    return max(counts, key=counts.get) if counts else "en"


# Fixed, pre-written refusal messages: a small model must never be trusted to translate
# "Not in the library" (it can loop or invent text), and this message matters most.
NOT_IN_LIBRARY = {
    "en": "Not in the library: none of the documents contain this information.",
    "hi": "लाइब्रेरी में नहीं मिला: किसी भी दस्तावेज़ में यह जानकारी नहीं है।",
    "ta": "நூலகத்தில் இல்லை: எந்த ஆவணத்திலும் இந்தத் தகவல் இல்லை.",
    "te": "లైబ్రరీలో లేదు: ఏ పత్రంలోనూ ఈ సమాచారం లేదు.",
}

_TRANSLATE_SYSTEM = ("You are a translation engine. You only translate; you never answer questions, "
                     "explain, add notes or list steps. Output the translation and nothing else.")


def to_english(text: str, lang: str) -> str:
    """Translates a question to English. If the output does not look like a translation
    (much longer than the input, multi-line, or still non-Latin) the ORIGINAL is used,
    so a bad translation can never send retrieval off in the wrong direction."""
    if lang == "en":
        return text
    out = llm_client.generate(
        f"Translate this {LANGUAGE_NAMES.get(lang, lang)} sentence into English:\n{text}",
        system=_TRANSLATE_SYSTEM, temperature=0.0, max_tokens=60, repeat_penalty=1.2,
    ).strip().strip('"')
    n_in = max(len(text.split()), 3)
    looks_ok = (out and "\n" not in out and len(out.split()) <= 3 * n_in + 8
                and detect(out) == "en" and sum(ch.isascii() for ch in out) > 0.9 * len(out))
    return out if looks_ok else text


def from_english(text: str, lang: str, declined: bool = False) -> str:
    """Translates a final answer back. Refusals use the fixed messages above; otherwise the
    LLM translation is used only if it is sane, else the English answer is kept (never garbage)."""
    if lang == "en":
        return text
    if declined and lang in NOT_IN_LIBRARY:
        return NOT_IN_LIBRARY[lang]
    out = llm_client.generate(
        f"Translate into {LANGUAGE_NAMES.get(lang, lang)}. Keep numbers, article numbers, units, names "
        f"and every [n] marker unchanged:\n{text}",
        system=_TRANSLATE_SYSTEM, temperature=0.0, max_tokens=500, repeat_penalty=1.2,
    ).strip()
    words = out.split()
    repetitive = len(words) > 20 and len(set(words)) < 0.25 * len(words)
    sane = out and not repetitive and len(out) <= 6 * len(text) + 80
    return out if sane else text + "\n(Translation unavailable on this device; English shown.)"
