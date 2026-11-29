from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import open_session
from app.main import app
from app.models import Card
from app.security import OWNER_COOKIE


def client_with_card(name: str) -> TestClient:
    client = TestClient(app)
    client.post("/cards", data={"name": name})
    return client


def load(name: str) -> Card:
    with open_session() as session:
        return session.scalar(select(Card).where(Card.name == name))


def test_新しいカードの元気度は100():
    client_with_card("報告A")
    card = load("報告A")
    assert card.vitality == 100
    assert card.comment is None


def test_元気度とコメントを報告すると保存され表示される():
    client = client_with_card("報告B")
    before = load("報告B").last_seen_at

    res = client.post("/report", data={"vitality": "37", "comment": "避難所にいます"})
    assert res.status_code == 200
    assert "37" in res.text
    assert "避難所にいます" in res.text

    card = load("報告B")
    assert card.vitality == 37
    assert card.comment == "避難所にいます"
    assert card.last_seen_at >= before


def test_コメントは任意で空なら消える():
    client = client_with_card("報告C")
    client.post("/report", data={"vitality": "80", "comment": "元気"})
    client.post("/report", data={"vitality": "90"})
    card = load("報告C")
    assert card.vitality == 90
    assert card.comment is None


def test_範囲外の元気度や長すぎるコメントは弾く():
    client = client_with_card("報告D")
    assert client.post("/report", data={"vitality": "101"}).status_code == 422
    assert client.post("/report", data={"vitality": "-1"}).status_code == 422
    assert client.post("/report", data={"vitality": "50", "comment": "あ" * 141}).status_code == 422
    assert load("報告D").vitality == 100


def test_持ち主トークンがないと報告できない():
    client_with_card("報告E")
    assert TestClient(app).post("/report", data={"vitality": "10"}).status_code == 403
    assert load("報告E").vitality == 100


def test_アクセスと報告のたびにCookieの期限を延ばす():
    client = client_with_card("報告F")
    for res in (
        client.get("/"),
        client.post("/report", data={"vitality": "50"}, follow_redirects=False),
    ):
        assert OWNER_COOKIE in res.headers.get("set-cookie", "")
        assert "Max-Age=31536000" in res.headers["set-cookie"]


def test_既存テーブルに足りない列を追加する(tmp_path):
    from sqlalchemy import create_engine, inspect, text

    from app.db import _add_missing_columns

    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE cards (id INTEGER PRIMARY KEY, public_id VARCHAR(64), "
            "owner_token_hash VARCHAR(64), name VARCHAR(30), last_seen_at DATETIME)"
        ))
        conn.execute(text("INSERT INTO cards (public_id, owner_token_hash, name) VALUES ('p', 'h', '旧')"))

    _add_missing_columns(engine)

    columns = {c["name"] for c in inspect(engine).get_columns("cards")}
    assert {"vitality", "comment"} <= columns
    with engine.connect() as conn:
        assert conn.execute(text("SELECT vitality FROM cards")).scalar() == 100
