"""2 地点間の距離と方角の計算。"""

import math
from dataclasses import dataclass

from app.models import Card

EARTH_RADIUS_KM = 6371.0
DIRECTIONS = ["北", "北東", "東", "南東", "南", "南西", "西", "北西"]


@dataclass(frozen=True)
class Relative:
    distance_km: float
    bearing: float  # 北を 0 度とした時計回りの角度
    direction: str  # 8 方位

    @property
    def dx(self) -> float:
        """北を上にした画面での、相手の方向の横成分（右が正）。"""
        return round(math.sin(math.radians(self.bearing)), 3)

    @property
    def dy(self) -> float:
        """北を上にした画面での、相手の方向の縦成分（下が正。画面の座標に合わせる）。"""
        return round(-math.cos(math.radians(self.bearing)), 3)

    @property
    def distance_label(self) -> str:
        if self.distance_km < 1:
            return f"{round(self.distance_km * 1000)} m"
        return f"{self.distance_km:.1f} km"


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """ハバーサイン公式で、地球を球とみなした 2 地点間の距離を求める。"""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def bearing(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """地点 1 から見た地点 2 の方角（北 0 度、時計回り）。"""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lng2 - lng1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def direction_of(degrees: float) -> str:
    return DIRECTIONS[round(degrees / 45) % 8]


def relative(me: Card | None, other: Card) -> Relative | None:
    """自分から見た相手の距離と方角。どちらかの位置が無ければ None。"""
    if me is None or not me.has_location or not other.has_location:
        return None
    b = bearing(me.lat, me.lng, other.lat, other.lng)
    return Relative(distance_km(me.lat, me.lng, other.lat, other.lng), b, direction_of(b))
