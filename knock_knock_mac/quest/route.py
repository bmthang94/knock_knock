"""紫色路线点读取与前瞻选择。纯函数，不碰游戏。

阈值来自 2026-12-04 屋顶路线 264 张离线裁剪：路线点 H=143–144，组件面积中位数 46 px，
间距约 15 px；``PX_PER_M=5.3`` 是 57 帧真人实测中位数，含上层目标造成的 3D 距离偏差。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from .geometry import wrap180
from .minimap import PLAYER_CENTER, as_minimap

PX_PER_M = 5.3
_DOT_HUE_RANGE = (136, 152)
_DOT_SAT_MIN = 60
_DOT_VAL_MIN = 70
_DOT_AREA_RANGE = (10, 90)
_DOT_SIZE_RANGE = (4, 14)
_CHAIN_GAP_PX = 22.0
_HYSTERESIS_DEG = 60.0


@dataclass(frozen=True)
class RouteDot:
    """路线点在小地图 201×201 坐标里的位置。"""

    x: float
    y: float
    area: int


@dataclass(frozen=True)
class RouteTarget:
    """沿路线约 30 px 的前瞻点及其相对玩家的小地图方位。"""

    x: float
    y: float
    bearing: float
    chain_distance: float
    index: int


def bearing_from_player(x: float, y: float, start: tuple[float, float] = PLAYER_CENTER) -> float:
    """小地图方位：0=右，逆时针增加。"""
    return math.degrees(math.atan2(-(y - start[1]), x - start[0])) % 360.0


def find_route_dots(img: Any) -> list[RouteDot]:
    """找紫色路线圆点；头像环碎片、图标和圆盘外噪声都会被尺寸/位置过滤。"""
    try:
        mini = as_minimap(img)
    except ValueError:
        return []
    hsv = cv2.cvtColor(mini, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(
        hsv,
        np.array((_DOT_HUE_RANGE[0], _DOT_SAT_MIN, _DOT_VAL_MIN)),
        np.array((_DOT_HUE_RANGE[1], 255, 255)),
    )
    yy, xx = np.ogrid[:201, :201]
    mask[((xx - PLAYER_CENTER[0]) ** 2 + (yy - PLAYER_CENTER[1]) ** 2) > 96.0 ** 2] = 0
    count, _, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
    dots: list[RouteDot] = []
    for index in range(1, count):
        x, y, width, height, area = stats[index]
        if not (_DOT_AREA_RANGE[0] <= area <= _DOT_AREA_RANGE[1]):
            continue
        if not (_DOT_SIZE_RANGE[0] <= width <= _DOT_SIZE_RANGE[1] and _DOT_SIZE_RANGE[0] <= height <= _DOT_SIZE_RANGE[1]):
            continue
        dots.append(RouteDot(float(centroids[index][0]), float(centroids[index][1]), int(area)))
    return dots


def _dist(a: RouteDot, b: RouteDot) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _endpoint(dots: list[RouteDot], graph: dict[int, list[int]], first: int, second: int) -> RouteDot:
    """沿一个分支贪心地走到末端，用来估计它是否通向头像。"""
    prev, cur = first, second
    seen = {first, second}
    while True:
        nxts = [i for i in graph[cur] if i != prev and i not in seen]
        if not nxts:
            return dots[cur]
        nxt = min(nxts, key=lambda i: _dist(dots[cur], dots[i]))
        seen.add(nxt)
        prev, cur = cur, nxt


def order_chain(
    dots: list[RouteDot],
    start: tuple[float, float] = PLAYER_CENTER,
    *,
    stair_flag: bool = False,
    marker: tuple[float, float] | None = None,
    prev_bearing: float | None = None,
) -> list[RouteDot]:
    """把路线点排成从玩家附近出发的链；分叉时尽量沿原方向，楼梯场景避开终点在头像的分支。"""
    if not dots:
        return []
    graph: dict[int, list[int]] = {i: [] for i in range(len(dots))}
    for i in range(len(dots)):
        for j in range(i + 1, len(dots)):
            if _dist(dots[i], dots[j]) <= _CHAIN_GAP_PX:
                graph[i].append(j)
                graph[j].append(i)
    first = min(range(len(dots)), key=lambda i: math.hypot(dots[i].x - start[0], dots[i].y - start[1]))
    used = {first}
    order = [first]
    incoming = prev_bearing
    while True:
        cur = order[-1]
        candidates = [i for i in graph[cur] if i not in used and _dist(dots[cur], dots[i]) <= _CHAIN_GAP_PX]
        if not candidates:
            break

        def cost(index: int) -> float:
            bearing = math.degrees(math.atan2(-(dots[index].y - dots[cur].y), dots[index].x - dots[cur].x)) % 360.0
            value = _dist(dots[cur], dots[index])
            if incoming is not None:
                value += 8.0 * abs(wrap180(bearing - incoming)) / 180.0
            if stair_flag and marker is not None and len(candidates) > 1:
                end = _endpoint(dots, graph, cur, index)
                # 终点越靠近头像越像上层直达分支；楼梯分支应离头像更远。
                value += 30.0 / (1.0 + math.hypot(end.x - marker[0], end.y - marker[1]))
            return value

        nxt = min(candidates, key=cost)
        incoming = math.degrees(math.atan2(-(dots[nxt].y - dots[cur].y), dots[nxt].x - dots[cur].x)) % 360.0
        used.add(nxt)
        order.append(nxt)
    return [dots[i] for i in order]


def lookahead(
    chain: list[RouteDot],
    px: float = 30.0,
    prev_bearing: float | None = None,
    stair_flag: bool = False,
    *,
    start: tuple[float, float] = PLAYER_CENTER,
) -> RouteTarget | None:
    """取链上累计约 ``px`` 的点；歧义时优先保持与上一方位差 ≤60°。"""
    if not chain:
        return None
    cumulative = 0.0
    best_index = 0
    for index in range(1, len(chain)):
        cumulative += _dist(chain[index - 1], chain[index])
        best_index = index
        if cumulative >= px:
            break
    candidates = list(range(max(0, best_index - 1), min(len(chain), best_index + 2)))
    if stair_flag:
        # 楼梯场景宁可选远一格，避免在上层直达分支的局部最优点前停下。
        candidates = list(range(max(0, best_index - 1), min(len(chain), best_index + 2)))

    def cost(index: int) -> float:
        bearing = bearing_from_player(chain[index].x, chain[index].y, start)
        value = 0.0 if index == best_index else 0.5
        if prev_bearing is not None and abs(wrap180(bearing - prev_bearing)) > _HYSTERESIS_DEG:
            value += 10.0
        return value

    chosen = min(candidates, key=cost)
    dot = chain[chosen]
    distance = sum(_dist(chain[i - 1], chain[i]) for i in range(1, chosen + 1))
    return RouteTarget(dot.x, dot.y, bearing_from_player(dot.x, dot.y, start), distance, chosen)
