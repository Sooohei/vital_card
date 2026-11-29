from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import DisasterState

STATE_ID = 1


def get_disaster(session: Session) -> DisasterState:
    """災害状態を返す。まだ行が無ければ平常時として扱う（DB には書き込まない）。"""
    return session.get(DisasterState, STATE_ID) or DisasterState(id=STATE_ID, active=False)


def start_disaster(session: Session) -> None:
    state = session.get(DisasterState, STATE_ID) or DisasterState(id=STATE_ID)
    if not state.active:
        state.active = True
        state.started_at = datetime.now(timezone.utc)
    session.add(state)
    session.commit()


def end_disaster(session: Session) -> None:
    state = session.get(DisasterState, STATE_ID)
    if state:
        state.active = False
        state.started_at = None
        session.commit()
