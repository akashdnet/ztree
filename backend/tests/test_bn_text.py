import unicodedata

import pytest

from app.utils.bn_text import (
    fold,
    fold_latin,
    generate_char_trigrams,
    normalize,
    search_key,
    strip_zw,
)


# ==============================================================================
# 1. Normalization & Zero-width tests
# ==============================================================================
def test_strip_zw_characters():
    # ZWJ (U+200D), ZWNJ (U+200C), ZWSP (U+200B), BOM (U+FEFF)
    raw = "\ufeffবাংলা\u200dদেশ\u200cএর\u200bমানুষ"
    cleaned = strip_zw(raw)
    assert cleaned == "বাংলাদেশএরমানুষ"
    assert "\u200d" not in cleaned
    assert "\u200c" not in cleaned
    assert "\u200b" not in cleaned
    assert "\ufeff" not in cleaned


def test_nfc_nukta_canonical_forms():
    # ড়, ঢ়, য়
    word1 = "বাড়ি"
    assert normalize(word1) == unicodedata.normalize("NFC", word1)

    word2 = "আষাঢ়"
    assert normalize(word2) == unicodedata.normalize("NFC", word2)

    word3 = "সময়"
    assert normalize(word3) == unicodedata.normalize("NFC", word3)


def test_bengali_digits_conversion():
    assert normalize("ফোন: ০১৭০০০১১২২২") == "ফোন: 01700011222"
    assert normalize("সাল ১৯৫০-২০২৪") == "সাল 1950-2024"
    assert normalize("১২৩৪৫৬৭৮৯০") == "1234567890"


def test_whitespace_collapsing():
    assert normalize("   ঢাকা    শহর   ") == "ঢাকা শহর"
    assert normalize("উত্তর   \t\n  খান") == "উত্তর খান"
    assert normalize("  বগুড়া   সদর  ") == "বগুড়া সদর"


# ==============================================================================
# 2. Length-preservation property tests (§7.2)
# ==============================================================================
@pytest.mark.parametrize(
    "text",
    [
        "বাংলাদেশ আমার অহংকার",
        "ঈশ্বরচন্দ্র বিদ্যাসাগর",
        "শহর ও সহর এবং ষহর",
        "যমুনা নদীর তীরে নদীটি বহমান",
        "ঢাকা চট্টগ্রাম সিলেট বরিশাল রাজশাহী খুলনা",
        "Complex 1234 text with @#$ symbols!",
        "ঋণ ও বাণী এবং পূজা ও উৎসব",
        "যশোরের বিখ্যাত জাম",
        "আষাঢ়ের মেঘলা আকাশ",
        "পদ্মা সেতু প্রকল্প",
    ],
)
def test_fold_length_preservation(text):
    norm = normalize(text)
    fld = fold(text)
    assert len(fld) == len(norm), f"Length mismatch: {len(fld)} != {len(norm)} for '{text}'"


# ==============================================================================
# 3. Bengali phonetic folding pairs tests (§7.2)
# ==============================================================================
def test_fold_sibilants_sh_shh_s():
    # শ -> স, ষ -> স
    assert fold("শহর") == fold("সহর")
    assert fold("শহর") == fold("ষহর")
    assert fold("ভাষা") == fold("ভাশা")
    assert fold("সন্দেশ") == fold("সন্দেস")
    assert fold("বিশেষ") == fold("বিসেস")


def test_fold_vowels_i_ee():
    # ী -> ি, ঈ -> ই
    assert fold("নদী") == fold("নদি")
    assert fold("ঈশ্বর") == fold("ইশ্বর")
    assert fold("ধনী") == fold("ধনি")
    assert fold("ঈদ") == fold("ইদ")
    assert fold("সতী") == fold("সতি")


def test_fold_vowels_u_oo():
    # ূ -> ু, ঊ -> উ
    assert fold("সূর্য") == fold("সুর্জ")
    assert fold("ঊনবিংশ") == fold("উনবিংস")
    assert fold("পূজা") == fold("পুজা")
    assert fold("দূর") == fold("দুর")


def test_fold_nasal_n():
    # ণ -> ন
    assert fold("বাণী") == fold("বানি")
    assert fold("ঋণ") == fold("ঋন")
    assert fold("গণনা") == fold("গননা")
    assert fold("কল্যাণ") == fold("কল্যান")
    assert fold("লাবণ্য") == fold("লাবন্য")


def test_fold_ja_ya():
    # য -> জ
    assert fold("যমুনা") == fold("জমুনা")
    assert fold("যশোরে") == fold("জসোরে")
    assert fold("যাত্রা") == fold("জাত্রা")
    assert fold("যৌথ") == fold("জৌথ")


def test_fold_khanda_ta():
    # ৎ -> ত
    assert fold("উৎসব") == fold("উতসব")
    assert fold("হঠাৎ") == fold("হঠাত")
    assert fold("বিদ্যুৎ") == fold("বিদ্যুত")
    assert fold("উৎকর্ষ") == fold("উতকর্স")


def test_retained_distinctions():
    # Spec §7.2: ঢ->ড? NO (keep), ঁ->ং? NO (keep)
    assert fold("ঢোল") != fold("ডোল")
    assert "ঢ" in fold("ঢোল")
    assert fold("চাঁদ") != fold("চাংদ")
    assert "ঁ" in fold("চাঁদ")


# ==============================================================================
# 4. Latin loose keys tests (§7.2)
# ==============================================================================
def test_fold_latin_h_dropping_and_repeated_letters():
    # Barishal vs Barisal
    assert fold_latin("Barishal") == fold_latin("Barisal")

    # Chattogram vs Chittagong
    assert fold_latin("Chattogram") == "catogram"  # ch->c, tt->t
    assert fold_latin("Chittagong") == "citagong"  # ch->c, tt->t

    # Dhaka -> daka (dh -> d)
    assert fold_latin("Dhaka") == "daka"

    # Repeated letters collapse
    assert fold_latin("Cumilla") == "cumila"
    assert fold_latin("Jessore") == "jesore"
    assert fold_latin("Khulna") == "kulna"
    assert fold_latin("Mymensingh") == "mymensing"


def test_fold_latin_phonetic_substitutions():
    # ph -> f
    assert fold_latin("Pharmacy") == "farmacy"
    assert fold_latin("Stephen") == "stefen"

    # z -> j
    assert fold_latin("Zoo") == "jo"
    assert fold_latin("Bazar") == "bajar"

    # w -> v
    assert fold_latin("Water") == "vater"

    # q -> k
    assert fold_latin("Quick") == "kuick"


# ==============================================================================
# 5. Search key and Trigrams tests
# ==============================================================================
def test_search_key_pipeline():
    sk1 = search_key("  শ্রীপুর,  গাজীপুর  ")
    sk2 = search_key("শ্রীপুর, গাজিপুর")
    assert sk1 == sk2
    assert "স্রিপুর" in sk1
    assert "গাজিপুর" in sk1


def test_generate_char_trigrams():
    trigrams = generate_char_trigrams("ঢাকা")
    assert len(trigrams) == 5
    assert "  ঢ" in trigrams
    assert "ঢাক" in trigrams
    assert "কা " in trigrams
