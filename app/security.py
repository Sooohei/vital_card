import base64
import os
import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response

# クローラーが拒否指示を読めるよう、robots.txt だけは認証なしで返す
PUBLIC_PATHS = {"/robots.txt"}


class BasicAuthMiddleware(BaseHTTPMiddleware):
    """サイト全体に Basic 認証をかけ、Bot が中に入れないようにする。

    Vercel 上で認証情報が未設定のときは、公開状態にならないよう 503 を返す。
    ローカルで未設定のときだけ認証を省略する。
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await self._authorize(request, call_next)
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    async def _authorize(self, request: Request, call_next) -> Response:
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)

        user = os.environ.get("BASIC_AUTH_USER")
        password = os.environ.get("BASIC_AUTH_PASSWORD")
        if not user or not password:
            if os.environ.get("VERCEL"):
                return PlainTextResponse("Basic 認証が未設定です", status_code=503)
            return await call_next(request)

        if _credentials_match(request.headers.get("Authorization"), user, password):
            return await call_next(request)

        return PlainTextResponse(
            "認証が必要です",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="vital_card"'},
        )


def _credentials_match(header: str | None, user: str, password: str) -> bool:
    if not header or not header.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(header[6:]).decode()
    except ValueError:
        return False
    given_user, _, given_password = decoded.partition(":")
    return secrets.compare_digest(given_user, user) & secrets.compare_digest(
        given_password, password
    )
