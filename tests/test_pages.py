from fastapi.testclient import TestClient

from app.main import app


def device(name: str) -> tuple[TestClient, str]:
    client = TestClient(app)
    client.post("/cards", data={"name": name})
    public_id = client.get("/").text.split('id="share-url"')[1].split("/c/")[1].split('"')[0]
    return client, public_id


def test_サイドバーにマイページとカード一覧があり現在のページを強調する():
    me, _ = device("ページ自分")
    mypage = me.get("/").text
    assert 'href="/" aria-current="page"' in mypage
    assert 'href="/cards" aria-current' not in mypage

    cards = me.get("/cards").text
    assert 'href="/cards" aria-current="page"' in cards
    assert 'href="/" aria-current' not in cards


def test_サイドバーに管理画面へのリンクはない():
    me, _ = device("ページ管理")
    assert "/admin" not in me.get("/").text


def test_マイページには手持ち一覧を出さない():
    me, _ = device("ページ一覧なし")
    assert "持っているカード" not in me.get("/").text


def test_カード未作成でカード一覧を開くとマイページへ戻す():
    res = TestClient(app).get("/cards", follow_redirects=False)
    assert res.status_code == 303
    assert res.headers["location"] == "/"


def test_手持ちのカードの詳細ではカード一覧を強調し未受け取りでは強調しない():
    me, _ = device("詳細の自分")
    _, other_id = device("詳細の相手")
    assert "aria-current" not in me.get(f"/c/{other_id}").text
    me.post(f"/c/{other_id}/receive")
    assert 'href="/cards" aria-current="page"' in me.get(f"/c/{other_id}").text


def test_スマホ用のメニュー開閉ボタンがある():
    html = TestClient(app).get("/").text
    assert 'class="nav-toggle"' in html
    assert 'aria-controls="sidebar"' in html
    assert "/static/nav.js" in html


def test_各ページのタイトルにHTMLが混ざらずモーダルは1つだけ():
    me, _ = device("タイトル確認")
    for path in ("/", "/cards"):
        html = me.get(path).text
        title = html.split("<title>")[1].split("</title>")[0]
        assert "<" not in title
        assert html.count('id="share-dialog"') == 1


def test_マイページの2つのボタンは同じ見た目():
    me, _ = device("ボタン確認")
    html = me.get("/").text
    actions = html.split('<div class="actions">')[1].split("</div>")[0]
    assert actions.count('class="button-primary"') == 2


def test_カード詳細と受け取りページには名前入りの見出しを出さない():
    me, _ = device("見出しの自分")
    _, other_id = device("見出しの相手")
    assert "さんのカード</h1>" not in TestClient(app).get(f"/c/{other_id}").text
    me.post(f"/c/{other_id}/receive")
    assert "さんのカード</h1>" not in me.get(f"/cards/{other_id}").text
