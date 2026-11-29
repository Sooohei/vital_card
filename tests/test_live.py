from fastapi.testclient import TestClient

from app.db import open_session
from app.disaster import end_disaster, start_disaster
from app.main import app


def device(name: str) -> tuple[TestClient, str]:
    client = TestClient(app)
    client.post("/cards", data={"name": name})
    public_id = client.get("/").text.split('value="/c/')[1].split('"')[0]
    return client, public_id


def live_block(html: str, name: str) -> str:
    """data-live="name" の要素の中身（次の data-live か報告フォームまで）を取り出す。"""
    start = html.index(f'data-live="{name}"')
    rest = html[start:]
    ends = [i for i in (rest.find("data-live", 10), rest.find('class="report-form')) if i > 0]
    return rest[: min(ends)] if ends else rest


def test_各ページは更新する部分にだけdata_liveを付けて報告フォームは含めない():
    me, _ = device("ライブ自分")
    assert 'data-live="held"' in me.get("/cards").text
    html = me.get("/").text
    for name in ("banner", "my-card"):
        assert f'data-live="{name}"' in html
    assert "/static/live.js" in html
    assert 'data-live' not in html[html.index('class="report-form'):html.index("</form>")]


def test_カード詳細は地図を差し替え対象に含めない():
    me, _ = device("ライブ地図の自分")
    _, public_id = device("ライブ地図")
    me.post(f"/c/{public_id}/receive")
    html = me.get(f"/cards/{public_id}").text
    assert 'data-live="card"' in html
    assert 'id="map"' not in live_block(html, "card")


def test_取得し直すと相手の報告と災害状態が反映される():
    me, _ = device("ライブ見守る人")
    other, other_id = device("ライブ相手")
    me.post(f"/c/{other_id}/receive")

    before = live_block(me.get(f"/cards/{other_id}").text, "card")
    assert "公園にいます" not in before

    other.post("/report", data={"vitality": "33", "comment": "公園にいます"})
    with open_session() as session:
        start_disaster(session)
    try:
        html = me.get(f"/cards/{other_id}").text
        assert "公園にいます" in live_block(html, "card")
        assert "災害発生中" in live_block(html, "banner")
    finally:
        with open_session() as session:
            end_disaster(session)
