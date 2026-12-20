import logging
from datetime import datetime
from zoneinfo import ZoneInfo

_JST = ZoneInfo("Asia/Tokyo")


class _JSTFormatter(logging.Formatter):
    def formatTime(
        self, record: logging.LogRecord, datefmt: str | None = None
    ) -> str:
        timestamp = datetime.fromtimestamp(record.created, _JST)
        if datefmt:
            return timestamp.strftime(datefmt)
        return (
            f"{timestamp:%Y-%m-%d %H:%M:%S},"
            f"{int(record.msecs):03d} {timestamp:%Z}"
        )


def configure_logging(level: str) -> None:
    logger = logging.getLogger("local_bookshelf")
    logger.setLevel(level)
    if not logger.hasHandlers():
        handler = logging.StreamHandler()
        handler.setFormatter(
            _JSTFormatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        logger.addHandler(handler)
