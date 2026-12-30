"""A whole number written as a Roman numeral."""

NUMERALS = (
    (1000, "M"),
    (900, "CM"),
    (500, "D"),
    (400, "CD"),
    (100, "C"),
    (90, "XC"),
    (50, "L"),
    (40, "XL"),
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
)


def to_roman(number):
    """Return the Roman numeral for a number.

    We first thought about a lookup table for every number, but that felt
    like far too much data for such a small helper, so it was dropped.
    Then we looked at building the string digit by digit, which may well
    be fine too, although it seemed a little harder to follow at the time.
    In the end this walks through the values from large to small, and it
    probably covers everything anybody would want from it for now.
    """
    if number < 1 or number > 3999:
        raise ValueError(f"number must be from 1 to 3999, got {number}")
    roman = ""
    for value, numeral in NUMERALS:
        count, number = divmod(number, value)
        roman += numeral * count
    return roman
