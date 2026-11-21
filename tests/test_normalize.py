import pytest

from flashcard_maker.normalize import normalize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Bis Morgen.", "bis morgen"),
        ("  bis   MORGEN!  ", "bis morgen"),
        ("Hallo, wie geht's?", "hallo wie geht s"),
        ("<b>Guten</b> Tag&nbsp;[sound:abc.mp3]", "guten tag"),
        ("Straße", "strasse"),
        ("schön", "schön"),
        ("schon", "schon"),
        ("", ""),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


def test_nfc_equivalence():
    assert normalize("schön") == normalize("schön")
