import base64

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def basic(user: str, password: str) -> dict[str, str]:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@pytest.fixture
def auth_env(monkeypatch):
    monkeypatch.setenv("BASIC_AUTH_USER", "user")
    monkeypatch.setenv("BASIC_AUTH_PASSWORD", "pass")


def test_認証なしでは401(auth_env):
    res = client.get("/")
    assert res.status_code == 401
    assert "WWW-Authenticate" in res.headers


def test_誤ったパスワードでは401(auth_env):
    assert client.get("/", headers=basic("user", "wrong")).status_code == 401


def test_正しい認証でトップが表示される(auth_env):
    res = client.get("/", headers=basic("user", "pass"))
    assert res.status_code == 200
    assert "VITAL CARD" in res.text
    assert res.headers["X-Robots-Tag"] == "noindex, nofollow"


def test_robots_txtは認証なしで全拒否を返す(auth_env):
    res = client.get("/robots.txt")
    assert res.status_code == 200
    assert "Disallow: /" in res.text


def test_Vercel上で認証情報が未設定なら503(monkeypatch):
    monkeypatch.delenv("BASIC_AUTH_USER", raising=False)
    monkeypatch.delenv("BASIC_AUTH_PASSWORD", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    assert client.get("/").status_code == 503
