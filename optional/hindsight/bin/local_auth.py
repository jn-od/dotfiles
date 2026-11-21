"""Fail-closed bearer authentication for EVERY HTTP route on the local pilot."""
import hmac
from starlette.responses import JSONResponse


class LocalBearerAuth:
    def __init__(self, app, token):
        self.app = app
        self.expected = ("Bearer " + token).encode("ascii")

    async def __call__(self, scope, receive, send):
        if scope["type"] in {"http", "websocket"}:
            supplied = [value for name, value in scope.get("headers", []) if name.lower() == b"authorization"]
            valid = len(supplied) == 1 and hmac.compare_digest(supplied[0], self.expected)
            if not valid:
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    response = JSONResponse({"error": "unauthorized"}, status_code=401,
                                            headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"})
                    await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
