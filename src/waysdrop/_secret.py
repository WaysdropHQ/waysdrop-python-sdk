"""Keeps keys and tokens out of printed objects, logs and error messages."""

from __future__ import annotations

import re
from typing import NoReturn

# What may go into a header: printable ASCII without spaces. A line break or a
# space makes the HTTP library refuse the header, with the value in its message.
_HEADER_TOKEN = re.compile(r"[\x21-\x7e]+")


class Secret:
    """A key or client secret. Only `reveal()` gives the text: printing, `vars()`
    and logging show `***`, and it can't be pickled."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "Secret(***)"

    def __copy__(self) -> Secret:
        return self

    def __deepcopy__(self, memo: object) -> Secret:
        return self

    def __reduce__(self) -> NoReturn:
        raise TypeError("an object that holds an API key or client secret can't be pickled: make a new one instead")


def check_header_token(value: object, name: str) -> str:
    """`value` when it can be sent in a header, else a `ValueError` that does not repeat it."""
    if not isinstance(value, str) or _HEADER_TOKEN.fullmatch(value) is None:
        raise ValueError(f"{name} is empty or has a space, a line break or another character that can't be sent")
    return value
