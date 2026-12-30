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
    """Return the whole number `number` as a Roman numeral, in capitals and in the short form: 4 is `IV`.
    A `number` below 1 or above 3999 raises `ValueError`."""
    if number < 1 or number > 3999:
        raise ValueError(f"number must be from 1 to 3999, got {number}")
    roman = ""
    for value, numeral in NUMERALS:
        count, number = divmod(number, value)
        roman += numeral * count
    return roman
