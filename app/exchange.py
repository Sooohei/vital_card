"""カード交換。共有 URL（/c/{公開 ID}）を開いた人が、そのカードを受け取れる。"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.burn import Vital, compute_vital
from app.disaster import get_disaster
from app.geo import Relative, relative
from app.models import Card, CardLink, DisasterState
from app.owner import current_card
from app.web import SessionDep, templates

router = APIRouter(prefix="/c")

MAP_THRESHOLD = 25  # これ以下の元気度のときだけ地図を出す


def find_card(session: Session, public_id: str) -> Card:
    card = session.scalar(select(Card).where(Card.public_id == public_id))
    if card is None:
        raise HTTPException(status_code=404, detail="カードが見つかりません")
    return card


def holds(session: Session, holder: Card, held: Card) -> bool:
    return (
        session.scalar(
            select(CardLink.id).where(
                CardLink.holder_card_id == holder.id, CardLink.held_card_id == held.id
            )
        )
        is not None
    )


def link(session: Session, holder: Card, held: Card) -> None:
    if not holds(session, holder, held):
        session.add(CardLink(holder_card_id=holder.id, held_card_id=held.id))


@router.get("/{public_id}", response_class=HTMLResponse)
def share_page(request: Request, session: SessionDep, public_id: str):
    """共有リンクで開く受け取り専用のページ。受け取り済みなら詳細へ、自分のカードならマイページへ移す。"""
    card = find_card(session, public_id)
    mine = current_card(request, session)
    if mine is not None and mine.id == card.id:
        return RedirectResponse("/", status_code=303)
    if mine is not None and holds(session, mine, card):
        return RedirectResponse(f"/cards/{public_id}", status_code=303)
    disaster = get_disaster(session)
    return templates.TemplateResponse(
        request,
        "receive.html",
        {"card": card, "vital": compute_vital(card, disaster), "disaster": disaster, "mine": mine},
    )


def card_detail(request: Request, session: Session, public_id: str):
    """手持ちのカードの詳細。カードが相手の方角へ動き、元気度が低いときだけ地図を出す。"""
    card = find_card(session, public_id)
    mine = current_card(request, session)
    if mine is None or mine.id == card.id or not holds(session, mine, card):
        # 手持ちでないカードの詳細は見せず、受け取りページへ案内する
        return RedirectResponse(f"/c/{public_id}", status_code=303)
    disaster = get_disaster(session)
    vital = compute_vital(card, disaster)
    return templates.TemplateResponse(
        request,
        "card.html",
        {
            "card": card,
            "vital": vital,
            # 地図は元気度が低い（25 以下）ときだけ出す
            "show_map": card.has_location and vital.current <= MAP_THRESHOLD,
            "disaster": disaster,
            "mine": mine,
            "rel": relative(mine, card),
            "nav": "cards",
        },
    )


@router.post("/{public_id}/receive")
def receive_card(request: Request, session: SessionDep, public_id: str):
    """カードを受け取る。交換なので、相手の手持ちにも自分のカードが入る。"""
    card = find_card(session, public_id)
    mine = current_card(request, session)
    if mine is None:
        raise HTTPException(status_code=403, detail="先に自分のカードを作ってください")
    if mine.id != card.id:
        link(session, mine, card)
        link(session, card, mine)
        session.commit()
        return RedirectResponse(f"/cards/{public_id}", status_code=303)
    return RedirectResponse("/", status_code=303)


def held_cards(
    session: Session, holder: Card, disaster: DisasterState
) -> list[tuple[Card, Vital, Relative | None]]:
    """手持ちカードを、現在の元気度が低い（危ない）順に返す。自分から見た距離と方角も付ける。"""
    cards = session.scalars(
        select(Card)
        .join(CardLink, CardLink.held_card_id == Card.id)
        .where(CardLink.holder_card_id == holder.id)
    ).all()
    rows = [(c, compute_vital(c, disaster), relative(holder, c)) for c in cards]
    return sorted(rows, key=lambda r: (r[1].current, r[0].name))
