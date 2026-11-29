import logging
import re
from datetime import datetime, timezone
from typing import Annotated

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app import admin, exchange
from app.burn import DECAY_STEP, compute_vital
from app.db import DatabaseConfigError
from app.disaster import get_disaster
from app.models import Card
from app.owner import current_card, set_owner_cookie
from app.security import OWNER_COOKIE, NoIndexMiddleware, hash_token, new_token
from app.web import BASE_DIR, SessionDep, templates

NAME_MAX = 30
COMMENT_MAX = 140

logger = logging.getLogger(__name__)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(NoIndexMiddleware)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(admin.router)
app.include_router(exchange.router)


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(DatabaseConfigError)
def database_error(request: Request, exc: Exception):
    """DB の設定ミスや接続失敗を、原因が分かる形で画面に出す（パスワードは伏せる）。"""
    logger.exception("DB エラー")
    detail = f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}"
    # 万一メッセージに接続文字列が含まれていても、パスワードは伏せる
    detail = re.sub(r"://([^:/@\s]+):[^@\s]+@", r"://\1:***@", detail)
    return PlainTextResponse(f"DB に接続できません\n{detail}", status_code=503)


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots() -> str:
    return (BASE_DIR / "static" / "robots.txt").read_text()


@app.get("/", response_class=HTMLResponse)
def index(request: Request, session: SessionDep):
    card = current_card(request, session)
    disaster = get_disaster(session)
    vital = compute_vital(card, disaster) if card else None
    response = templates.TemplateResponse(
        request,
        "index.html",
        {
            "card": card,
            "disaster": disaster,
            "vital": vital,
            "decay_step": DECAY_STEP,
            "nav": "mypage",
        },
    )
    if card:
        # 使っている限り Cookie が切れないよう、アクセスのたびに期限を延ばす
        set_owner_cookie(response, request.cookies[OWNER_COOKIE])
    return response


@app.get("/cards", response_class=HTMLResponse)
def cards(request: Request, session: SessionDep):
    """交換した他人のカードの一覧。自分のカードがなければマイページで作ってもらう。"""
    card = current_card(request, session)
    if card is None:
        return RedirectResponse("/", status_code=303)
    disaster = get_disaster(session)
    return templates.TemplateResponse(
        request,
        "cards.html",
        {
            "disaster": disaster,
            "held": exchange.held_cards(session, card, disaster),
            "me": card,
            "nav": "cards",
        },
    )


@app.get("/cards/{public_id}", response_class=HTMLResponse)
def card_detail(request: Request, session: SessionDep, public_id: str):
    return exchange.card_detail(request, session, public_id)


@app.post("/report")
def report(
    request: Request,
    session: SessionDep,
    vitality: Annotated[int, Form(ge=0, le=100)],
    comment: Annotated[str, Form(max_length=COMMENT_MAX)] = "",
    lat: Annotated[float | None, Form(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Form(ge=-180, le=180)] = None,
):
    card = current_card(request, session)
    if card is None:
        raise HTTPException(status_code=403, detail="このカードの持ち主ではありません")

    now = datetime.now(timezone.utc)
    card.vitality = vitality
    card.comment = comment.strip() or None
    card.last_seen_at = now
    # 位置が送られてこなかったとき（許可しなかった・取得に失敗した）は前回の位置を残す
    if lat is not None and lng is not None:
        card.lat, card.lng, card.located_at = lat, lng, now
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
            {
                "card": None,
                "disaster": get_disaster(session),
                "nav": "mypage",
                "error": f"名前は 1〜{NAME_MAX} 文字で入力してください",
            },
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
