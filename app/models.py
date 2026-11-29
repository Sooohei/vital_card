from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Card(Base):
    __tablename__ = "cards"

    id: Mapped[int] = mapped_column(primary_key=True)
    public_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    owner_token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(30))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # 本人が申告した元気度（0〜100）。既存行のために DB 側にも初期値を持たせる
    vitality: Mapped[int] = mapped_column(Integer, default=100, server_default=text("100"))
    comment: Mapped[str | None] = mapped_column(String(140), nullable=True)
    # 最後に送られた位置（本人が許可したときだけ）
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    located_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def has_location(self) -> bool:
        return self.lat is not None and self.lng is not None


class DisasterState(Base):
    """アプリ全体の災害状態。行は id=1 の 1 行だけ持つ。"""

    __tablename__ = "disaster_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CardLink(Base):
    """手持ちカード。holder（持っている人）が held（相手）のカードを持っている。"""

    __tablename__ = "card_links"
    __table_args__ = (UniqueConstraint("holder_card_id", "held_card_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    holder_card_id: Mapped[int] = mapped_column(ForeignKey("cards.id", ondelete="CASCADE"), index=True)
    held_card_id: Mapped[int] = mapped_column(ForeignKey("cards.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
