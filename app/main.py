import logging
import re
from datetime import timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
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
COOKIE_MAX_AGE = 60 * 60 * 24 * 365  # 1 年

logger = logging.getLogger(__name__)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(BasicAuthMiddleware)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

templates = Jinja2Templates(directory=BASE_DIR / "templates")
templates.env.filters["jst"] = lambda dt: dt.astimezone(JST).strftime("%Y/%m/%d %H:%M")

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


@app.get("/", response_class=HTMLResponse)
def index(request: Request, session: SessionDep):
    card = current_card(request, session)
    return templates.TemplateResponse(request, "index.html", {"card": card})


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
    response.set_cookie(
        OWNER_COOKIE,
        token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,  # JS から読めないようにする
        samesite="lax",  # 他サイトからのフォーム送信に Cookie を付けない
        secure=is_secure_env(),
    )
    return response
