"""持ち主トークンの Cookie から「この端末のカード」を特定する。"""

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Card
from app.security import OWNER_COOKIE, hash_token, is_secure_env

COOKIE_MAX_AGE = 60 * 60 * 24 * 365  # 1 年


def current_card(request: Request, session: Session) -> Card | None:
    token = request.cookies.get(OWNER_COOKIE)
    if not token:
        return None
    return session.scalar(select(Card).where(Card.owner_token_hash == hash_token(token)))


def set_owner_cookie(response: Response, token: str) -> None:
    """持ち主トークンを Cookie に入れる。呼ぶたびに有効期限が延びる。"""
    response.set_cookie(
        OWNER_COOKIE,
        token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,  # JS から読めないようにする
        samesite="lax",  # 他サイトからのフォーム送信に Cookie を付けない
        secure=is_secure_env(),
    )
