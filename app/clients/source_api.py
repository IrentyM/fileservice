import email.utils
import time
from datetime import UTC, datetime

import httpx


class SourceAPIError(RuntimeError):
    pass


class SourceAPIRetryableError(SourceAPIError):
    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after


def parse_retry_after(value: str | None, default: int = 5) -> int:
    if not value:
        return default
    try:
        return max(1, int(value))
    except ValueError:
        parsed = email.utils.parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return max(1, int((parsed - datetime.now(UTC)).total_seconds()))


class SourceAPIClient:
    def __init__(self, base_url: str, candidate_id: str, request_interval: float = 1.25) -> None:
        self._request_interval = max(0.0, request_interval)
        self._last_request_started: float | None = None
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"X-Candidate-Id": candidate_id},
            timeout=httpx.Timeout(connect=5, read=30, write=30, pool=5),
            limits=httpx.Limits(max_connections=5, max_keepalive_connections=2),
        )

    def __enter__(self) -> "SourceAPIClient":
        return self

    def __exit__(self, *args: object) -> None:
        self._client.close()

    def _check(self, response: httpx.Response) -> None:
        if response.status_code in (403, 429) or response.status_code >= 500:
            raise SourceAPIRetryableError(
                f"Source API returned {response.status_code}",
                parse_retry_after(response.headers.get("Retry-After")),
            )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise SourceAPIError(f"Source API returned {response.status_code}") from exc

    def _throttle(self) -> None:
        if self._last_request_started is not None:
            elapsed = time.monotonic() - self._last_request_started
            remaining = self._request_interval - elapsed
            if remaining > 0:
                time.sleep(remaining)
        self._last_request_started = time.monotonic()

    def get_names(self) -> list[str]:
        self._throttle()
        response = self._client.get("/api/files/names")
        self._check(response)
        payload = response.json()
        names = payload.get("file_names")
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise SourceAPIError("Invalid names response")
        return names

    def download(self, names: list[str]) -> bytes:
        if not 1 <= len(names) <= 3:
            raise ValueError("A download batch must contain between 1 and 3 files")
        self._throttle()
        response = self._client.post("/api/files/download", json={"file_names": names})
        self._check(response)
        if "application/zip" not in response.headers.get("Content-Type", ""):
            raise SourceAPIError("Source API returned a non-ZIP response")
        if len(response.content) > 10 * 1024 * 1024:
            raise SourceAPIError("ZIP response exceeds size limit")
        return response.content

    def acknowledge(self, names: list[str]) -> None:
        self._throttle()
        response = self._client.post("/api/files/downloaded", json={"file_names": names})
        self._check(response)
