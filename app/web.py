"""画面まわりの共通部品（テンプレート・DB セッションの依存性）。"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_session

BASE_DIR = Path(__file__).resolve().parent
JST = timezone(timedelta(hours=9))

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def to_jst(dt: datetime) -> str:
    # SQLite はタイムゾーンを保存しないため、情報が無ければ UTC とみなす
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(JST).strftime("%Y/%m/%d %H:%M")


templates.env.filters["jst"] = to_jst

SessionDep = Annotated[Session, Depends(get_session)]
