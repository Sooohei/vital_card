"""燃焼度の計算。災害中は、報告した元気度から時間とともに減っていく。"""

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.models import Card, DisasterState

DECAY_STEP = 10  # 1 回に減る元気度
DEFAULT_INTERVAL_MINUTES = 144  # 2 時間 24 分ごとに減る（100 から 24 時間で 0 になる）


@dataclass(frozen=True)
class Vital:
    current: int  # 現在の元気度
    reported: int  # 本人が報告した元気度
    stage: int  # 見た目の段階（燃え残っている割合を 10% 単位で表す 0〜10。10＝無傷、0＝灰）
    next_decay_at: datetime | None  # 次に減る時刻（減らない状況なら None）


def decay_interval() -> timedelta:
    """減る間隔。デモ用に BURN_INTERVAL_MINUTES で短くできる。"""
    minutes = float(os.environ.get("BURN_INTERVAL_MINUTES", DEFAULT_INTERVAL_MINUTES))
    return timedelta(minutes=max(minutes, 0.1))


def stage_of(vitality: int) -> int:
    """元気度を 10 刻みの段階にする。91〜100 は無傷（10）、1〜10 は 1 割だけ残る（1）、0 は灰（0）。"""
    return -(-max(vitality, 0) // 10)  # 切り上げ


def _as_utc(dt: datetime) -> datetime:
    # SQLite はタイムゾーンを保存しないため、情報が無ければ UTC とみなす
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def compute_vital(card: Card, disaster: DisasterState, now: datetime | None = None) -> Vital:
    reported = card.vitality
    if not disaster.active or disaster.started_at is None:
        return Vital(reported, reported, stage_of(reported), None)

    now = now or datetime.now(timezone.utc)
    # 災害前の報告は数えない。災害発生後に報告していれば、その時刻から数える
    since = max(_as_utc(disaster.started_at), _as_utc(card.last_seen_at))
    interval = decay_interval()
    steps = max(int((now - since) / interval), 0)
    current = max(reported - DECAY_STEP * steps, 0)
    next_decay_at = since + interval * (steps + 1) if current > 0 else None
    return Vital(current, reported, stage_of(current), next_decay_at)
