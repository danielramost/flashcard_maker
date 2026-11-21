"""Spelling out integers in German.

Only 0-100 is supported for now (the Zahlen pilot). Larger ranges, with their
own rules (hunderteins, tausendeins, ...), come in a later iteration.
"""

MAX_SUPPORTED = 100

_BELOW_TWENTY = (
    "null",
    "eins",
    "zwei",
    "drei",
    "vier",
    "fünf",
    "sechs",
    "sieben",
    "acht",
    "neun",
    "zehn",
    "elf",
    "zwölf",
    "dreizehn",
    "vierzehn",
    "fünfzehn",
    "sechzehn",
    "siebzehn",
    "achtzehn",
    "neunzehn",
)
# Index is the tens digit; entries 0 and 1 are unused.
_TENS = (
    "",
    "",
    "zwanzig",
    "dreißig",
    "vierzig",
    "fünfzig",
    "sechzig",
    "siebzig",
    "achtzig",
    "neunzig",
)


def to_german(number: int) -> str:
    """Returns the German word for an integer, units before tens.

    Examples: 0 -> "null", 21 -> "einundzwanzig", 100 -> "einhundert".

    Args:
        number: An integer from 0 to 100 inclusive.

    Returns:
        The number spelled out, in lowercase.

    Raises:
        ValueError: If `number` is outside 0-100.
    """
    if not 0 <= number <= MAX_SUPPORTED:
        raise ValueError(f"Only 0-{MAX_SUPPORTED} is supported, got {number}")
    if number == MAX_SUPPORTED:
        return "einhundert"
    if number < 20:
        return _BELOW_TWENTY[number]
    tens, units = divmod(number, 10)
    if units == 0:
        return _TENS[tens]
    # "ein" (not "eins") before "und": einundzwanzig.
    unit_word = "ein" if units == 1 else _BELOW_TWENTY[units]
    return f"{unit_word}und{_TENS[tens]}"
