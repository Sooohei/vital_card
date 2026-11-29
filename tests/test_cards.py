from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import open_session
from app.main import app
from app.models import Card
from app.security import OWNER_COOKIE, hash_token


def new_client() -> TestClient:
    """端末 1 台ぶん（Cookie を独立して持つ）のクライアントを作る。"""
    return TestClient(app)


def test_カードがない端末には作成フォームが出る():
    res = new_client().get("/")
    assert res.status_code == 200
    assert "カードを作る" in res.text


def test_名前を入れるとカードが発行されリロードしても残る():
    client = new_client()
    res = client.post("/cards", data={"name": "ルフィ"})
    assert res.status_code == 200  # 303 のリダイレクト先まで追従している
    assert "ルフィ" in res.text

    # リロード相当
    res = client.get("/")
    assert "ルフィ" in res.text
    assert "カードを作る" not in res.text


def test_DBには持ち主トークンそのものではなくハッシュを保存する():
    client = new_client()
    client.post("/cards", data={"name": "ゾロ"})
    token = client.cookies[OWNER_COOKIE]

    with open_session() as session:
        card = session.scalar(select(Card).where(Card.name == "ゾロ"))
    assert card.owner_token_hash == hash_token(token)
    assert card.owner_token_hash != token
    assert card.public_id != token


def test_持ち主トークンはHttpOnlyのCookieに保存される():
    res = new_client().post("/cards", data={"name": "ナミ"}, follow_redirects=False)
    assert res.status_code == 303
    cookie = res.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie


def test_別の端末からは他人のカードが見えない():
    new_client().post("/cards", data={"name": "ウソップ"})
    res = new_client().get("/")
    assert "ウソップ" not in res.text


def test_同じ端末で2枚目は作られない():
    client = new_client()
    client.post("/cards", data={"name": "サンジ"})
    client.post("/cards", data={"name": "サンジ2"})
    with open_session() as session:
        assert session.scalar(select(Card).where(Card.name == "サンジ2")) is None


def test_空の名前や長すぎる名前は弾く():
    client = new_client()
    assert client.post("/cards", data={"name": "   "}).status_code == 422
    assert client.post("/cards", data={"name": "あ" * 31}).status_code == 422


def test_名前のHTMLはエスケープされる():
    client = new_client()
    res = client.post("/cards", data={"name": "<script>x</script>"})
    assert "<script>x</script>" not in res.text
    assert "&lt;script&gt;" in res.text


def test_DBにつながらないときは原因を503で表示しパスワードは伏せる(monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app import db

    def broken():
        raise OperationalError(
            "connect", {}, Exception("failed for postgresql://user:secret@host:6543/postgres")
        )

    monkeypatch.setattr(db, "get_engine", broken)
    res = new_client().get("/")
    assert res.status_code == 503
    assert "OperationalError" in res.text
    assert "secret" not in res.text


def test_DBが壊れていてもrobots_txtは返る(monkeypatch):
    from app import db

    monkeypatch.setattr(db, "get_engine", lambda: (_ for _ in ()).throw(RuntimeError()))
    assert new_client().get("/robots.txt").status_code == 200


def test_ハニーポットが埋まっていたらカードを作らない():
    client = new_client()
    res = client.post("/cards", data={"name": "ボット", "website": "http://spam.example"})
    assert res.status_code == 200
    assert OWNER_COOKIE not in client.cookies
    with open_session() as session:
        assert session.scalar(select(Card).where(Card.name == "ボット")) is None


def test_作成フォームにハニーポット欄がある():
    assert 'name="website"' in new_client().get("/").text
