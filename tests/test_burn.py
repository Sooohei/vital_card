from datetime import datetime, timedelta, timezone

import pytest

from app.burn import compute_vital, stage_of
from app.models import Card, DisasterState

T0 = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
H = timedelta(hours=1)


@pytest.fixture(autouse=True)
def interval_1h(monkeypatch):
    monkeypatch.setenv("BURN_INTERVAL_MINUTES", "60")


def card(vitality=100, last_seen_at=T0) -> Card:
    return Card(name="x", vitality=vitality, last_seen_at=last_seen_at)


def disaster(started_at=T0) -> DisasterState:
    return DisasterState(active=True, started_at=started_at)


PEACE = DisasterState(active=False, started_at=None)


def test_平常時は時間が経っても報告した元気度のまま():
    v = compute_vital(card(80, T0), PEACE, now=T0 + 100 * H)
    assert (v.current, v.reported, v.next_decay_at) == (80, 80, None)


@pytest.mark.parametrize(
    "elapsed, expected",
    [(0, 100), (0.99, 100), (1, 90), (2, 80), (5, 50), (9, 10), (10, 0), (30, 0)],
)
def test_災害中は間隔ごとに10ずつ減り0で止まる(elapsed, expected):
    v = compute_vital(card(100, T0), disaster(T0), now=T0 + elapsed * H)
    assert v.current == expected


def test_報告した元気度を起点に減る():
    assert compute_vital(card(65, T0), disaster(T0), now=T0 + 1 * H).current == 55
    assert compute_vital(card(65, T0), disaster(T0), now=T0 + 7 * H).current == 0


def test_災害前の報告は数えず災害発生時刻から減り始める():
    long_ago = T0 - 100 * H
    v = compute_vital(card(100, long_ago), disaster(T0), now=T0 + 0.5 * H)
    assert v.current == 100


def test_災害中に報告すると報告時刻から数え直す():
    reported_at = T0 + 3 * H
    v = compute_vital(card(90, reported_at), disaster(T0), now=reported_at + 0.5 * H)
    assert v.current == 90


def test_次に減る時刻を返し燃え尽きたらNone():
    v = compute_vital(card(100, T0), disaster(T0), now=T0 + 1.5 * H)
    assert v.next_decay_at == T0 + 2 * H
    assert compute_vital(card(100, T0), disaster(T0), now=T0 + 10 * H).next_decay_at is None


def test_タイムゾーンなしの日時はUTCとして扱う():
    naive = T0.replace(tzinfo=None)
    v = compute_vital(card(100, naive), disaster(naive), now=T0 + 1 * H)
    assert v.current == 90


@pytest.mark.parametrize(
    "vitality, stage",
    [(100, 10), (91, 10), (90, 9), (81, 9), (55, 6), (50, 5), (11, 2), (10, 1), (1, 1), (0, 0)],
)
def test_元気度を10刻みの段階にする_91以上は無傷で0は灰(vitality, stage):
    assert stage_of(vitality) == stage


def test_画面に燃焼段階のクラスと次に減る時刻が出る(monkeypatch):
    from fastapi.testclient import TestClient

    from app.db import open_session
    from app.disaster import end_disaster, start_disaster
    from app.main import app

    client = TestClient(app)
    client.post("/cards", data={"name": "燃焼"})
    client.post("/report", data={"vitality": "60"})
    assert "burn-6" in client.get("/").text

    with open_session() as session:
        start_disaster(session)
    try:
        text = client.get("/").text
        assert "burn-6" in text
        assert "元気度が 10 減ります" in text
    finally:
        with open_session() as session:
            end_disaster(session)
