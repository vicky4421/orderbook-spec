class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        is_api = path.startswith("/api/v1/")

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = dict(message.setdefault("headers", []))
                headers.update({
                    b"x-content-type-options": b"nosniff",
                    b"x-frame-options": b"DENY",
                    b"referrer-policy": b"strict-origin-when-cross-origin",
                    b"permissions-policy": b"geolocation=(), microphone=(), camera=()",
                })
                if is_api:
                    headers.update({
                        b"cache-control": b"no-store",
                        b"content-security-policy": b"default-src 'none'; frame-ancestors 'none'",
                    })
                message["headers"] = list(headers.items())
            await send(message)

        await self.app(scope, receive, send_with_headers)
