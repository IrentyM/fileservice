from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

from app.clients.source_api import parse_retry_after


def test_parse_retry_after_seconds() -> None:
    assert parse_retry_after("17") == 17


def test_parse_retry_after_http_date() -> None:
    value = format_datetime(datetime.now(UTC) + timedelta(seconds=30))
    assert 27 <= parse_retry_after(value) <= 30


def test_parse_retry_after_default() -> None:
    assert parse_retry_after(None) == 5
