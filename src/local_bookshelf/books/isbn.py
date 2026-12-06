import re
from unicodedata import normalize


def _isbn13_sum(value: str) -> int:
    return sum(
        int(digit) * (3 if index % 2 else 1)
        for index, digit in enumerate(value)
    )


def normalize_isbn(value: str) -> str:
    isbn = re.sub(r"[\s-]", "", normalize("NFKC", value)).upper()

    if re.fullmatch(r"[0-9]{9}[0-9X]", isbn):
        weighted_sum = sum(
            (10 if digit == "X" else int(digit)) * (10 - index)
            for index, digit in enumerate(isbn)
        )
        if weighted_sum % 11 == 0:
            isbn13_body = "978" + isbn[:-1]
            return isbn13_body + str(-_isbn13_sum(isbn13_body) % 10)

    if re.fullmatch(r"97[89][0-9]{10}", isbn) and _isbn13_sum(isbn) % 10 == 0:
        return isbn

    raise ValueError("ISBN が不正です。")
