import secrets

from redis import Redis

_RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('del', KEYS[1])
end
return 0
"""


class RedisLock:
    def __init__(self, client: Redis, key: str, ttl_seconds: int) -> None:
        self.client = client
        self.key = key
        self.ttl_seconds = ttl_seconds
        self.token = secrets.token_urlsafe(24)
        self.acquired = False

    def acquire(self) -> bool:
        self.acquired = bool(self.client.set(self.key, self.token, ex=self.ttl_seconds, nx=True))
        return self.acquired

    def extend(self) -> None:
        if self.client.get(self.key) == self.token.encode():
            self.client.expire(self.key, self.ttl_seconds)

    def release(self) -> None:
        if self.acquired:
            self.client.eval(_RELEASE_SCRIPT, 1, self.key, self.token)
            self.acquired = False

    def __enter__(self) -> "RedisLock":
        if not self.acquire():
            raise RuntimeError("Download lock is already held")
        return self

    def __exit__(self, *args: object) -> None:
        self.release()
