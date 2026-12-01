import time
from collections import defaultdict
from json import dumps

from fastapi import Request

_windows: dict[str, list[float]] = defaultdict(list)


def reset_rate_limiter() -> None:
    _windows.clear()


def _client_key(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    if request.client is not None:
        return request.client.host
    return "unknown"


def _allow(key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
    now = time.monotonic()
    cutoff = now - window_seconds
    hits = [timestamp for timestamp in _windows[key] if timestamp > cutoff]
    if len(hits) >= limit:
        oldest = min(hits)
        retry_after = max(1, int(window_seconds - (now - oldest) + 0.999))
        _windows[key] = hits
        return False, retry_after
    hits.append(now)
    _windows[key] = hits
    return True, 0


def check_register_rate_limit(request: Request) -> tuple[bool, int]:
    key = f"register:{_client_key(request)}"
    return _allow(key, 5)


class RateLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "").upper()
        if path.startswith("/api/v1/") and path != "/api/v1/health":
            from starlette.requests import Request

            request = Request(scope)
            if method == "POST" and path == "/api/v1/users/register":
                await self.app(scope, receive, send)
                return
            key = f"general:{_client_key(request)}"
            limit = 60
            allowed, retry_after = _allow(key, limit)
            if not allowed:
                body = dumps(
                    {"detail": "Rate limit exceeded. Try again later."}
                ).encode()
                await send(
                    {
                        "type": "http.response.start",
                        "status": 429,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode()),
                            (b"retry-after", str(retry_after).encode()),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return

        await self.app(scope, receive, send)


class PayloadSizeLimitMiddleware:
    def __init__(self, app, max_bytes: int = 64 * 1024):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method", "").upper() not in (
            "POST",
            "PUT",
            "PATCH",
        ):
            await self.app(scope, receive, send)
            return

        content_length = scope.get("headers", [])
        length = next(
            (
                int(value.decode("latin-1"))
                for name, value in content_length
                if name.lower() == b"content-length"
            ),
            None,
        )
        if length is not None and length > self.max_bytes:
            await self._send_413(send)
            return

        if length is None:
            body_size = 0

            async def counting_receive():
                nonlocal body_size
                message = await receive()
                if message["type"] == "http.request":
                    body_size += len(message.get("body", b""))
                    if body_size > self.max_bytes:
                        await self._send_413(send)
                        return {"type": "http.disconnect"}
                return message

            await self.app(scope, counting_receive, send)
            return

        await self.app(scope, receive, send)

    async def _send_413(self, send):
        body = b'{"detail":"Request payload too large."}'
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
