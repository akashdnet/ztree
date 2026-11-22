import re
import unicodedata

# 1. Zero-width code points
ZERO_WIDTH_CHARS = {"\u200b", "\u200c", "\u200d", "\ufeff"}

# 2. Bengali digit translation table (০-৯ -> 0-9)
BN_DIGITS_TABLE = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# 3. Bengali phonetic folding table (§7.2) - MUST be 1 char -> 1 char (length-preserving)
FOLD_MAPPING = {
    "ণ": "ন",  # U+09A3 -> U+09A8
    "শ": "স",  # U+09B6 -> U+09B8
    "ষ": "স",  # U+09B7 -> U+09B8
    "ী": "ি",  # U+09C0 -> U+09BF
    "ূ": "ু",  # U+09C2 -> U+09C1
    "ঈ": "ই",  # U+0988 -> U+0987
    "ঊ": "উ",  # U+098A -> U+0989
    "য": "জ",  # U+09AF -> U+099C
    "ৎ": "ত",  # U+09CE -> U+09A4
}
# Also include Latin lowercase in table
for code in range(ord("A"), ord("Z") + 1):
    FOLD_MAPPING[chr(code)] = chr(code).lower()

FOLD_TABLE = str.maketrans(FOLD_MAPPING)

# Regexp for dropping h after s, c, t, d, g, b, k, p (§7.2)
H_AFTER_CONSONANTS_REGEX = re.compile(r"([sctdgbkp])h+", re.IGNORECASE)


def strip_zw(text: str) -> str:
    """Remove ZWJ, ZWNJ, ZWSP, and BOM."""
    if not text:
        return ""
    for ch in ZERO_WIDTH_CHARS:
        text = text.replace(ch, "")
    return text


def normalize(text: str) -> str:
    """Canonical normalization (§7.1).

    1. Unicode NFC decomposition/composition.
    2. Remove ZWJ, ZWNJ, zero-width space, BOM.
    3. Convert Bengali digits ০-৯ to 0-9.
    4. Collapse whitespace and strip.
    """
    if not text:
        return ""

    # Step 1: NFC
    res = unicodedata.normalize("NFC", text)

    # Step 2: Strip zero-width chars
    res = strip_zw(res)

    # Step 3: Digits conversion
    res = res.translate(BN_DIGITS_TABLE)

    # Step 4: Whitespace collapse
    return " ".join(res.split())


def fold(text: str) -> str:
    """Length-preserving phonetic/loose key (§7.2).

    1 char -> 1 char mapping so snippet offsets map 1:1 onto normalize(text).
    """
    norm = normalize(text)
    if not norm:
        return ""
    return norm.translate(FOLD_TABLE)


def fold_latin(text: str) -> str:
    """Phonetic loose key for English location/name matching (§7.2).

    1. Lowercase
    2. Strip non-alphanumerics
    3. ph->f, z->j, w->v, q->k
    4. Drop 'h' after s, c, t, d, g, b, k, p
    5. Collapse repeated letters (e.g. ll -> l)
    """
    if not text:
        return ""

    res = text.lower()
    # Strip non-alphanumerics
    res = re.sub(r"[^a-z0-9]", "", res)

    # Substitutions
    res = res.replace("ph", "f")
    res = res.replace("z", "j")
    res = res.replace("w", "v")
    res = res.replace("q", "k")

    # Drop h after s, c, t, d, g, b, k, p
    res = H_AFTER_CONSONANTS_REGEX.sub(r"\1", res)

    # Collapse repeated consecutive letters (e.g. tt -> t, ll -> l, oo -> o)
    res = re.sub(r"([a-z0-9])\1+", r"\1", res)

    return res


def search_key(text: str) -> str:
    """Unified search key used for search_text columns and search queries (§7.2)."""
    return fold(normalize(text))


def generate_char_trigrams(text: str) -> list[str]:
    """Generate space-padded character trigrams for fallback indexing."""
    sk = search_key(text)
    if not sk:
        return []
    padded = f"  {sk} "
    return [padded[i : i + 3] for i in range(len(padded) - 2)]
