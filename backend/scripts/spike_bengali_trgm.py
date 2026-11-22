"""Bengali trigram verification spike (§7.4)

Tests whether the target PostgreSQL instance produces non-empty trigrams for Bengali words,
and demonstrates the Python-generated search_ngrams fallback strategy.
"""

import os
import unicodedata

import psycopg


def normalize_bn(text: str) -> str:
    """NFC normalization and zero-width character removal."""
    text = unicodedata.normalize("NFC", text)
    # Remove ZWJ, ZWNJ, ZWSP
    for ch in ("\u200d", "\u200c", "\u200b", "\ufeff"):
        text = text.replace(ch, "")
    # Bengali digits to ASCII
    bn_digits = "০১২৩৪৫৬৭৮৯"
    for i, d in enumerate(bn_digits):
        text = text.replace(d, str(i))
    return " ".join(text.split())


def generate_char_trigrams(text: str) -> list[str]:
    """Generate space-padded character trigrams for fallback indexing."""
    normalized = normalize_bn(text).lower()
    padded = f"  {normalized} "
    trigrams = []
    for i in range(len(padded) - 2):
        trigrams.append(padded[i : i + 3])
    return trigrams


def run_spike():
    db_url = os.getenv("DATABASE_URL", "postgresql://postgres:admin@localhost:5432/pg")
    print(f"Connecting to database: {db_url}")

    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")
            cur.execute("SELECT show_trgm('বাংলাদেশ');")
            trgm_result = cur.fetchone()[0]
            print(f"pg_trgm show_trgm('বাংলাদেশ'): {trgm_result}")

            cur.execute("SELECT similarity('বাংলাদেশ', 'বাংলদেশ');")
            sim_result = cur.fetchone()[0]
            print(f"pg_trgm similarity('বাংলাদেশ', 'বাংলদেশ'): {sim_result:.4f}")

            # Check collation and locale
            cur.execute(
                "SELECT datcollate, datctype FROM pg_database WHERE datname = current_database();"
            )
            collate, ctype = cur.fetchone()
            print(f"Database Collation: {collate}, Ctype: {ctype}")

    python_trigrams = generate_char_trigrams("বাংলাদেশ")
    print(f"Python fallback trigrams for 'বাংলাদেশ' ({len(python_trigrams)} generated):")
    print(" ".join(repr(tg) for tg in python_trigrams))

    if not trgm_result or trgm_result == []:
        print("\n[CONCLUSION] pg_trgm produced EMPTY trigrams due to non-ICU/non-UTF8 locale.")
        print("Fallback strategy confirmed: Python-generated search_ngrams stored in database.")
    else:
        print("\n[CONCLUSION] pg_trgm produced valid trigrams natively.")


if __name__ == "__main__":
    run_spike()
