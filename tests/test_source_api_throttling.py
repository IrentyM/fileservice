from unittest.mock import patch

from app.clients.source_api import SourceAPIClient


def test_throttle_waits_for_remaining_interval() -> None:
    client = SourceAPIClient("http://example.test", "candidate", request_interval=1.25)
    client._last_request_started = 10.0
    with (
        patch("app.clients.source_api.time.monotonic", side_effect=[10.25, 11.25]),
        patch("app.clients.source_api.time.sleep") as sleep,
    ):
        client._throttle()
    sleep.assert_called_once_with(1.0)
    client._client.close()


def test_first_request_does_not_sleep() -> None:
    client = SourceAPIClient("http://example.test", "candidate", request_interval=1.25)
    with (
        patch("app.clients.source_api.time.monotonic", return_value=10.0),
        patch("app.clients.source_api.time.sleep") as sleep,
    ):
        client._throttle()
    sleep.assert_not_called()
    client._client.close()
