import pytest

from app.utils.phone import is_valid_bd_mobile, normalize_phone, normalize_phones


@pytest.mark.parametrize(
    ("raw", "expected", "is_valid_bd"),
    [
        # Standard 11 digit mobile
        ("01711223344", "+8801711223344", True),
        ("01812345678", "+8801812345678", True),
        ("01912345678", "+8801912345678", True),
        ("01512345678", "+8801512345678", True),
        ("01612345678", "+8801612345678", True),
        ("01312345678", "+8801312345678", True),
        ("01412345678", "+8801412345678", True),
        # Bengali digits
        ("০১৭১১২২৩৩৪৪", "+8801711223344", True),
        ("০১৮১২৩৪৫৬৭৮", "+8801812345678", True),
        # With spaces, dashes, dots, brackets
        ("017-11 (22) 33.44", "+8801711223344", True),
        ("+880 1811-223344", "+8801811223344", True),
        # 880 prefix
        ("8801711223344", "+8801711223344", True),
        ("+8801711223344", "+8801711223344", True),
        # 00880 prefix
        ("008801711223344", "+8801711223344", True),
        # Invalid BD prefixes (010, 011, 012 are invalid/closed)
        ("01012345678", "+8801012345678", False),
        ("01112345678", "+8801112345678", False),
        # Short / invalid length for BD mobile
        ("0171122", "+880171122" if False else "0171122", False),
        # Dhaka Landline (kept with digits, not rejected per §7.3)
        ("02-9661234", "029661234", False),
        ("+88029661234", "+88029661234", False),
        # International numbers (kept with +, not rejected)
        ("+1 (555) 123-4567", "+15551234567", False),
        ("+44 20 7946 0958", "+442079460958", False),
    ],
)
def test_normalize_phone(raw, expected, is_valid_bd):
    normalized = normalize_phone(raw)
    assert normalized == expected
    assert is_valid_bd_mobile(normalized) is is_valid_bd


def test_normalize_phones_list_deduplication():
    raw_list = [
        "01711223344",
        "০১৭১১২২৩৩৪৪",  # duplicate of first in Bengali digits
        "+880 1711-223344",  # duplicate of first with formatting
        "01812345678",
        "",  # empty should be dropped
        "   ",
        "+15551234567",
    ]
    result = normalize_phones(raw_list)
    assert result == [
        "+8801711223344",
        "+8801812345678",
        "+15551234567",
    ]
