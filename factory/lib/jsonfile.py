"""The strict read of a JSON file another program writes."""

import json
import math


class BadJson(ValueError):
    """The file is not JSON this project accepts. Its text is the reason, on one line."""


def number(text):
    """A JSON number, refused beyond a float's range, which the JSON the dashboard sends can't carry."""
    if not math.isfinite(float(text)):
        raise ValueError(f"number {text[:20]} is out of range")
    return int(text) if text.lstrip("-").isdigit() else float(text)


def no_constant(name):
    raise ValueError(f"{name} is not a JSON number")


def read_json(path):
    """The value in a UTF-8 JSON file, with or without a byte-order mark. Raises OSError when the file can't be read,
    and BadJson when it is not UTF-8 or not JSON, nests too deep, or holds NaN or a number beyond a float's range."""
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"),
                          parse_int=number, parse_float=number, parse_constant=no_constant)
    except RecursionError:
        raise BadJson("it nests too deep") from None
    except ValueError as err:
        raise BadJson(str(err)) from None
