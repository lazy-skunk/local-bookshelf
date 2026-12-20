class BookError(Exception):
    pass


class InvalidIsbnError(BookError):
    pass


class BookNotFoundError(BookError):
    pass


class BookAlreadyExistsError(BookError):
    pass


class BookLookupError(BookError):
    pass


class BookLookupTimeoutError(BookLookupError):
    pass


class BookLookupUnavailableError(BookLookupError):
    pass


class BookSearchError(BookError):
    pass
