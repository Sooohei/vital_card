from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import open_session
from app.main import app
from app.models import Card, CardLink


def device_with_card(name: str) -> tuple[TestClient, Card]:
    client = TestClient(app)
    client.post("/cards", data={"name": name})
    with open_session() as session:
        card = session.scalar(select(Card).where(Card.name == name))
    return client, card


def held_names(card: Card) -> set[str]:
    with open_session() as session:
        rows = session.scalars(
            select(Card.name)
            .join(CardLink, CardLink.held_card_id == Card.id)
            .where(CardLink.holder_card_id == card.id)
        )
        return set(rows)


def test_トップに自分の共有URLが出る():
    client, card = device_with_card("共有A")
    assert f"/c/{card.public_id}" in client.get("/").text


def test_共有URLを開くと誰でもカードを見られる():
    _, card = device_with_card("共有B")
    res = TestClient(app).get(f"/c/{card.public_id}")
    assert res.status_code == 200
    assert "共有B" in res.text
    assert "元気度" in res.text


def test_存在しない共有URLは404():
    assert TestClient(app).get("/c/does-not-exist").status_code == 404


def test_受け取るとお互いの手持ちに入り相手の状態が見える():
    a_client, a = device_with_card("交換A")
    b_client, b = device_with_card("交換B")
    a_client.post("/report", data={"vitality": "42", "comment": "公園にいます"})

    page = b_client.get(f"/c/{a.public_id}").text
    assert "このカードを受け取る" in page

    res = b_client.post(f"/c/{a.public_id}/receive")
    assert res.status_code == 200
    assert str(res.url).endswith(f"/cards/{a.public_id}")  # 受け取ると詳細ページへ移る
    assert "42" in res.text and "公園にいます" in res.text
    assert "手持ちに入っています" not in res.text

    assert held_names(b) == {"交換A"}
    assert held_names(a) == {"交換B"}


def test_二回受け取っても重複しない():
    _, a = device_with_card("重複A")
    b_client, b = device_with_card("重複B")
    b_client.post(f"/c/{a.public_id}/receive")
    b_client.post(f"/c/{a.public_id}/receive")
    with open_session() as session:
        count = len(session.scalars(select(CardLink).where(CardLink.holder_card_id == b.id)).all())
    assert count == 1


def test_自分のカードは受け取れない():
    a_client, a = device_with_card("自分A")
    res = a_client.get(f"/c/{a.public_id}", follow_redirects=False)
    assert res.headers["location"] == "/"  # 自分の共有リンクはマイページへ移す
    a_client.post(f"/c/{a.public_id}/receive")
    assert held_names(a) == set()


def test_カードを持っていない人は受け取れない():
    _, a = device_with_card("未作成A")
    stranger = TestClient(app)
    assert "自分のカードを作って" in stranger.get(f"/c/{a.public_id}").text
    assert stranger.post(f"/c/{a.public_id}/receive").status_code == 403


def test_共有URLのページから相手の持ち主トークンや他の情報は漏れない():
    a_client, a = device_with_card("漏洩A")
    page = TestClient(app).get(f"/c/{a.public_id}").text
    assert a.owner_token_hash not in page
    assert "生存報告" not in page  # 報告フォームは持ち主にしか出さない


def test_受け取り済みの共有リンクは詳細ページへ移す():
    _, a = device_with_card("移動A")
    b_client, _ = device_with_card("移動B")
    b_client.post(f"/c/{a.public_id}/receive")
    res = b_client.get(f"/c/{a.public_id}", follow_redirects=False)
    assert res.headers["location"] == f"/cards/{a.public_id}"


def test_手持ちでないカードの詳細は受け取りページへ移す():
    _, a = device_with_card("詳細不可A")
    b_client, _ = device_with_card("詳細不可B")
    res = b_client.get(f"/cards/{a.public_id}", follow_redirects=False)
    assert res.headers["location"] == f"/c/{a.public_id}"
