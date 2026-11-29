import base64
import hashlib
import hmac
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


# --- 持ち主トークン（ログインなしで「本人」を見分ける仕組み） ---

OWNER_COOKIE = "vital_owner"


def new_token() -> str:
    """推測できない 256bit の乱数を URL に使える文字列で返す。"""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """DB には持ち主トークンそのものではなくハッシュ値を保存する。

    トークンは十分長い乱数なので、パスワードと違いソルトや低速ハッシュは不要。
    """
    return hashlib.sha256(token.encode()).hexdigest()


def is_secure_env() -> bool:
    """本番（Vercel・HTTPS）では Cookie に Secure 属性を付ける。"""
    return bool(os.environ.get("VERCEL"))


# --- 管理者認証（災害トリガーを切り替えられるのは管理者だけ） ---

ADMIN_COOKIE = "vital_admin"


def admin_password() -> str | None:
    """未設定なら管理画面そのものを無効にする。"""
    return os.environ.get("ADMIN_PASSWORD") or None


def admin_session_value(password: str) -> str:
    """管理者 Cookie に入れる値。パスワードそのものではなく、そこから作った署名を入れる。

    パスワードを変えると、発行済みの管理者 Cookie はすべて無効になる。
    """
    return hmac.new(password.encode(), b"vital_card_admin", hashlib.sha256).hexdigest()


def is_admin(cookie: str | None) -> bool:
    password = admin_password()
    if not password or not cookie:
        return False
    return secrets.compare_digest(cookie, admin_session_value(password))


def check_admin_password(given: str) -> bool:
    password = admin_password()
    return bool(password) and secrets.compare_digest(given.encode(), password.encode())
