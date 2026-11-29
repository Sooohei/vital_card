import pytest
from fastapi.testclient import TestClient

from app.db import open_session
from app.disaster import end_disaster, get_disaster
from app.main import app
from app.security import ADMIN_COOKIE

BANNER = "class=\"disaster-banner\""


@pytest.fixture(autouse=True)
def admin_env(monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-pass")
    yield
    with open_session() as session:
        end_disaster(session)


def admin_client() -> TestClient:
    client = TestClient(app)
    res = client.post("/admin/login", data={"password": "admin-pass"})
    assert res.status_code == 200
    return client


def disaster_active() -> bool:
    with open_session() as session:
        return get_disaster(session).active


def test_平常時はバナーが出ない():
    assert BANNER not in TestClient(app).get("/").text


def test_管理者が災害発生にすると一般画面にバナーが出て解除で消える():
    admin = admin_client()
    admin.post("/admin/disaster", data={"action": "start"})
    assert disaster_active()
    assert BANNER in TestClient(app).get("/").text

    admin.post("/admin/disaster", data={"action": "end"})
    assert not disaster_active()
    assert BANNER not in TestClient(app).get("/").text


def test_災害発生時刻を記録し二重に押しても変わらない():
    admin = admin_client()
    admin.post("/admin/disaster", data={"action": "start"})
    with open_session() as session:
        first = get_disaster(session).started_at
    admin.post("/admin/disaster", data={"action": "start"})
    with open_session() as session:
        assert get_disaster(session).started_at == first
    assert first is not None


def test_一般画面に管理画面へのリンクや切替ボタンはない():
    text = TestClient(app).get("/").text
    assert "/admin" not in text
    assert "災害発生にする" not in text


def test_ログインしていないと切り替えられない():
    res = TestClient(app).post("/admin/disaster", data={"action": "start"})
    assert res.status_code == 403
    assert not disaster_active()


def test_偽の管理者Cookieでは切り替えられない():
    client = TestClient(app, cookies={ADMIN_COOKIE: "forged"})
    assert client.post("/admin/disaster", data={"action": "start"}).status_code == 403
    assert not disaster_active()


def test_パスワードが違うとログインできない():
    client = TestClient(app)
    res = client.post("/admin/login", data={"password": "wrong"})
    assert res.status_code == 401
    assert ADMIN_COOKIE not in client.cookies


def test_管理者CookieはSameSite_Strictでパスワードそのものではない():
    res = TestClient(app).post(
        "/admin/login", data={"password": "admin-pass"}, follow_redirects=False
    )
    cookie = res.headers["set-cookie"]
    assert "SameSite=strict" in cookie
    assert "HttpOnly" in cookie
    assert "admin-pass" not in cookie


def test_パスワードを変えると発行済みの管理者Cookieは無効になる(monkeypatch):
    admin = admin_client()
    monkeypatch.setenv("ADMIN_PASSWORD", "new-pass")
    assert admin.post("/admin/disaster", data={"action": "start"}).status_code == 403


def test_ADMIN_PASSWORDが未設定なら管理画面は存在しない(monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD")
    client = TestClient(app)
    assert client.get("/admin").status_code == 404
    assert client.post("/admin/login", data={"password": ""}).status_code == 404
