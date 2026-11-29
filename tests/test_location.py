import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import open_session
from app.geo import bearing, direction_of, distance_km
from app.main import app
from app.models import Card

TOKYO = (35.6812, 139.7671)  # 東京駅
YOKOHAMA = (35.4658, 139.6223)  # 横浜駅
SHINJUKU = (35.6896, 139.7006)  # 新宿駅


def test_東京駅から横浜駅まではおよそ27km():
    assert distance_km(*TOKYO, *YOKOHAMA) == pytest.approx(27, abs=1.5)


def test_同じ地点の距離は0():
    assert distance_km(*TOKYO, *TOKYO) == pytest.approx(0)


@pytest.mark.parametrize(
    "to, expected",
    [((36.0, 139.0), "北"), ((35.0, 139.0), "南"), ((35.5, 140.0), "東"), ((35.5, 138.0), "西")],
)
def test_方角(to, expected):
    assert direction_of(bearing(35.5, 139.0, *to)) == expected


def test_東京駅から見た横浜駅は南西で新宿駅は西():
    assert direction_of(bearing(*TOKYO, *YOKOHAMA)) == "南西"
    assert direction_of(bearing(*TOKYO, *SHINJUKU)) == "西"


def device(name: str) -> tuple[TestClient, str]:
    client = TestClient(app)
    client.post("/cards", data={"name": name})
    public_id = client.get("/").text.split('value="/c/')[1].split('"')[0]
    return client, public_id


def report(client: TestClient, place: tuple[float, float] | None = None, vitality: int = 80):
    data = {"vitality": str(vitality)}
    if place:
        data |= {"lat": str(place[0]), "lng": str(place[1])}
    return client.post("/report", data=data)


def load(name: str) -> Card:
    with open_session() as session:
        return session.scalar(select(Card).where(Card.name == name))


def test_位置付きで報告すると保存される():
    client, _ = device("位置A")
    report(client, TOKYO)
    card = load("位置A")
    assert (card.lat, card.lng) == TOKYO
    assert card.located_at is not None


def test_位置なしで報告すると前回の位置を残す():
    client, _ = device("位置B")
    report(client, TOKYO)
    report(client, None, vitality=30)
    card = load("位置B")
    assert (card.lat, card.lng) == TOKYO
    assert card.vitality == 30


def test_範囲外の緯度経度は弾く():
    client, _ = device("位置C")
    assert client.post("/report", data={"vitality": "50", "lat": "91", "lng": "0"}).status_code == 422
    assert client.post("/report", data={"vitality": "50", "lat": "0", "lng": "181"}).status_code == 422
    assert load("位置C").lat is None


def test_一覧に相手の方角と距離が出る():
    me, _ = device("位置の自分")
    other, other_id = device("横浜の人")
    report(me, TOKYO)
    report(other, YOKOHAMA)
    me.post(f"/c/{other_id}/receive")
    text = me.get("/").text
    assert "南西へ" in text
    assert " km" in text


def test_自分の位置がなければ方角と距離は出さない():
    me, _ = device("位置なしの自分")
    other, other_id = device("位置ありの相手")
    report(other, YOKOHAMA)
    me.post(f"/c/{other_id}/receive")
    assert "へ " not in me.get("/").text.split("持っているカード")[1].split("カードを交換する")[0]


def test_カードページに地図と方角が出る():
    me, _ = device("地図の自分")
    other, other_id = device("地図の相手")
    report(me, TOKYO)
    report(other, SHINJUKU)
    text = me.get(f"/c/{other_id}").text
    assert 'id="map"' in text
    assert "leaflet" in text
    assert "あなたから西へ" in text


def test_位置を送っていないカードには地図を出さない():
    _, other_id = device("地図なし")
    text = TestClient(app).get(f"/c/{other_id}").text
    assert 'id="map"' not in text
    assert "位置情報はまだ送られていません" in text
