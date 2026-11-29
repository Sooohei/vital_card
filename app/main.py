import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import DatabaseConfigError, get_session
from app.models import Card
from app.security import (
    OWNER_COOKIE,
    BasicAuthMiddleware,
    hash_token,
    is_secure_env,
    new_token,
)

BASE_DIR = Path(__file__).resolve().parent
JST = timezone(timedelta(hours=9))
NAME_MAX = 30
COMMENT_MAX = 140
COOKIE_MAX_AGE = 60 * 60 * 24 * 365  # 1 年

logger = logging.getLogger(__name__)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(BasicAuthMiddleware)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def to_jst(dt: datetime) -> str:
    # SQLite はタイムゾーンを保存しないため、情報が無ければ UTC とみなす
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(JST).strftime("%Y/%m/%d %H:%M")


templates.env.filters["jst"] = to_jst

SessionDep = Annotated[Session, Depends(get_session)]


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(DatabaseConfigError)
def database_error(request: Request, exc: Exception):
    """DB の設定ミスや接続失敗を、原因が分かる形で画面に出す（サイトは Basic 認証の内側）。"""
    logger.exception("DB エラー")
    detail = f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}"
    # 万一メッセージに接続文字列が含まれていても、パスワードは伏せる
    detail = re.sub(r"://([^:/@\s]+):[^@\s]+@", r"://\1:***@", detail)
    return PlainTextResponse(f"DB に接続できません\n{detail}", status_code=503)


def current_card(request: Request, session: Session) -> Card | None:
    token = request.cookies.get(OWNER_COOKIE)
    if not token:
        return None
    return session.scalar(select(Card).where(Card.owner_token_hash == hash_token(token)))


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots() -> str:
    return (BASE_DIR / "static" / "robots.txt").read_text()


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


@app.get("/", response_class=HTMLResponse)
def index(request: Request, session: SessionDep):
    card = current_card(request, session)
    response = templates.TemplateResponse(request, "index.html", {"card": card})
    if card:
        # 使っている限り Cookie が切れないよう、アクセスのたびに期限を延ばす
        set_owner_cookie(response, request.cookies[OWNER_COOKIE])
    return response


@app.post("/report")
def report(
    request: Request,
    session: SessionDep,
    vitality: Annotated[int, Form(ge=0, le=100)],
    comment: Annotated[str, Form(max_length=COMMENT_MAX)] = "",
):
    card = current_card(request, session)
    if card is None:
        raise HTTPException(status_code=403, detail="このカードの持ち主ではありません")

    card.vitality = vitality
    card.comment = comment.strip() or None
    card.last_seen_at = datetime.now(timezone.utc)
    session.commit()

    response = RedirectResponse("/", status_code=303)
    set_owner_cookie(response, request.cookies[OWNER_COOKIE])
    return response


@app.post("/cards")
def create_card(request: Request, session: SessionDep, name: Annotated[str, Form()]):
    name = name.strip()
    if not name or len(name) > NAME_MAX:
        return templates.TemplateResponse(
            request,
            "index.html",
            {"card": None, "error": f"名前は 1〜{NAME_MAX} 文字で入力してください"},
            status_code=422,
        )

    # 既にカードを持っている端末では新しく作らない
    if current_card(request, session):
        return RedirectResponse("/", status_code=303)

    token = new_token()
    session.add(Card(public_id=new_token(), owner_token_hash=hash_token(token), name=name))
    session.commit()

    response = RedirectResponse("/", status_code=303)
    set_owner_cookie(response, token)
    return response
