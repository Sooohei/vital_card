from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_認証なしでトップが表示される(monkeypatch):
    # 以前の Basic 認証の環境変数が残っていても、認証は求めない
    monkeypatch.setenv("BASIC_AUTH_USER", "user")
    monkeypatch.setenv("BASIC_AUTH_PASSWORD", "pass")
    res = client.get("/")
    assert res.status_code == 200
    assert "VITAL CARD" in res.text
    assert "WWW-Authenticate" not in res.headers


def test_すべてのレスポンスにnoindexを付ける():
    for path in ("/", "/robots.txt", "/static/style.css"):
        assert client.get(path).headers["X-Robots-Tag"] == "noindex, nofollow"


def test_robots_txtは全拒否を返す():
    res = client.get("/robots.txt")
    assert res.status_code == 200
    assert "Disallow: /" in res.text
