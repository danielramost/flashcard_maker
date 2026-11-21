import pytest

from flashcard_maker import numbers


@pytest.mark.parametrize(
    ("number", "word"),
    [
        (0, "null"),
        (1, "eins"),
        (2, "zwei"),
        (3, "drei"),
        (6, "sechs"),
        (7, "sieben"),
        (11, "elf"),
        (12, "zwölf"),
        (16, "sechzehn"),
        (17, "siebzehn"),
        (19, "neunzehn"),
        (20, "zwanzig"),
        (21, "einundzwanzig"),
        (22, "zweiundzwanzig"),
        (30, "dreißig"),
        (31, "einunddreißig"),
        (40, "vierzig"),
        (60, "sechzig"),
        (66, "sechsundsechzig"),
        (70, "siebzig"),
        (77, "siebenundsiebzig"),
        (87, "siebenundachtzig"),
        (99, "neunundneunzig"),
        (100, "einhundert"),
    ],
)
def test_known_values(number, word):
    assert numbers.to_german(number) == word


def test_all_words_are_distinct_lowercase_letters():
    words = [numbers.to_german(n) for n in range(101)]
    assert len(set(words)) == 101
    assert all(w == w.lower() and w.isalpha() for w in words)


def test_compound_numbers_put_units_before_tens():
    tens = {2: "zwanzig", 3: "dreißig", 9: "neunzig"}
    for ten, word in tens.items():
        for unit in range(2, 10):
            spelled = numbers.to_german(ten * 10 + unit)
            assert spelled.endswith(f"und{word}")
            assert spelled.startswith(numbers.to_german(unit))


@pytest.mark.parametrize("bad", [-1, 101, 1000])
def test_out_of_range_raises(bad):
    with pytest.raises(ValueError, match="0-100"):
        numbers.to_german(bad)
