from fastapi.testclient import TestClient

from app.db import open_session
from app.disaster import end_disaster, start_disaster
from app.main import app


def device(name: str) -> TestClient:
    client = TestClient(app)
    client.post("/cards", data={"name": name})
    return client


def block(html: str, start: str, end: str) -> str:
    a = html.index(start)
    return html[a : html.index(end, a)]


def test_マイページのボタンから報告と交換リンクのモーダルを開ける():
    html = device("モーダル自分").get("/").text
    assert 'data-open-dialog="report-dialog"' in html
    assert 'data-open-dialog="share-dialog"' in html
    assert '<dialog id="report-dialog"' in html
    assert '<dialog id="share-dialog"' in html
    assert "/static/modal.js" in html


def test_報告フォームは報告モーダルの中にある():
    html = device("モーダル報告").get("/").text
    dialog = block(html, '<dialog id="report-dialog"', "</dialog>")
    assert 'action="/report"' in dialog
    assert 'name="vitality"' in dialog and 'name="comment"' in dialog


def test_モーダルはリアルタイム更新の差し替え対象に含めない():
    html = device("モーダルライブ").get("/").text
    live = block(html, 'data-live="my-card"', '<div class="actions">')
    assert "<dialog" not in live


def test_モーダルから報告すると反映される():
    client = device("モーダル送信")
    res = client.post("/report", data={"vitality": "42", "comment": "避難所"})
    assert res.status_code == 200
    assert "42" in res.text and "避難所" in res.text


def test_カード一覧が0件なら交換リンクのモーダルを開ける():
    html = device("モーダル一覧").get("/cards").text
    assert 'data-open-dialog="share-dialog"' in html
    assert '<dialog id="share-dialog"' in html


def test_災害中は報告ボタンを目立たせる():
    client = device("モーダル災害")
    assert "is-urgent" not in client.get("/").text
    with open_session() as session:
        start_disaster(session)
    try:
        assert "is-urgent" in client.get("/").text
    finally:
        with open_session() as session:
            end_disaster(session)
