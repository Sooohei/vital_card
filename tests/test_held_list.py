from fastapi.testclient import TestClient

from app.main import app


def device(name: str, vitality: int | None = None) -> tuple[TestClient, str]:
    client = TestClient(app)
    client.post("/cards", data={"name": name})
    if vitality is not None:
        client.post("/report", data={"vitality": str(vitality), "comment": f"{name}のコメント"})
    public_id = client.get("/").text.split('value="/c/')[1].split('"')[0]
    return client, public_id


def test_手持ちがなければ案内を出す():
    me, _ = device("一覧なし")
    text = me.get("/cards").text
    assert "まだカードを持っていません" in text


def test_交換したカードが元気度の低い順に一覧で見える():
    me, _ = device("一覧の自分")
    for name, vitality in [("元気な人", 90), ("危ない人", 10), ("普通の人", 50)]:
        _, public_id = device(name, vitality)
        me.post(f"/c/{public_id}/receive")

    text = me.get("/cards").text
    assert text.count('class="card-tile"') == 3
    positions = [text.index(n) for n in ("危ない人", "普通の人", "元気な人")]
    assert positions == sorted(positions)
    assert "burn-1" in text and "burn-5" in text and "burn-9" in text


def test_一覧にはカード本体と名前と更新時間だけを出す():
    me, _ = device("一覧簡素の自分")
    _, public_id = device("一覧簡素の相手", 40)
    me.post(f"/c/{public_id}/receive")
    grid = me.get("/cards").text.split('class="card-grid"')[1].split("</ul>")[0]
    assert "一覧簡素の相手" in grid
    assert "一覧簡素の相手のコメント" not in grid  # コメントは詳細でだけ見せる
    assert "へ " not in grid  # 方角も詳細でだけ見せる
    assert "<strong>40</strong>" not in grid


def test_一覧から相手のカードページへ移動できる():
    me, _ = device("リンクの自分")
    _, public_id = device("リンク先", 70)
    me.post(f"/c/{public_id}/receive")
    assert f'href="/cards/{public_id}"' in me.get("/cards").text


def test_交換した相手の一覧にも自分が出る():
    me, my_id = device("相互の自分", 80)
    other, other_id = device("相互の相手")
    me.post(f"/c/{other_id}/receive")
    assert "相互の自分" in other.get("/cards").text
