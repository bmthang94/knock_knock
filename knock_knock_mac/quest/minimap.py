"""小地图读数：裁剪、镜头朝向（黄色扇区）、目标星标（紫色）。纯函数，不碰游戏。

已测常量（来源：本项目 `.od-test/nav_proto` 原型与 Phase 1 fixture，见 `plans/reports/prototype-261203-minimap-navigator.md`）：

- ``MINIMAP_RECT = (1552, 153, 1762, 408)``：1920×1080 画面里的小地图外接矩形（210×255），
  再非均匀缩放到 201×201（``MINIMAP_SIZE``）。
- ``CENTER = (100, 100)``：默认采样圆心（计划里的假设值，原型也用它）。**实测它不是玩家位置**：7 张 fixture 里
  橙色玩家箭头的质心为 ``PLAYER_CENTER ≈ (113.1, 102.2)``（标准差 1.7/1.0 px），偏右约 13 px。
  以 PLAYER_CENTER 为圆心时半径 23/28 两圈读数 7/7 一致（≤3°），以 CENTER 为圆心只有 1/7，且朝向相差最多约 16°。
  本模块的默认值保持 CENTER（与原型和计划一致），``camera_heading``/``target_bearing`` 接受 ``center`` 参数；
  是否改用 PLAYER_CENTER 由后续阶段决定（见 plans/reports/phase-03-contract.md）。
- 小地图固定朝北，不随镜头旋转（14 组只转镜头的对照，背景位移 ≤ 0.09 px，旋转 ≤ 0.09°）。
- 朝向读法的思路与数值参数取自 Bagel 文档 ``docs/heading.md`` 的算法描述（只用思路和数字，没有复制其代码）：
  HSV 色相 14..34 且按 S*V 加权；以 CENTER 为圆心、半径 23/28 的圆各按 1° 步长采 360 点；
  117 点滑窗取最大和，并列时取连续并列段中点，再加 58°；两圈相差 ≤ 3° 才采信，
  否则依次加半径 24、30、22、26、25、27、29、31、32、33，至少三个读数落在同一候选 4° 内才采信。
  与该文档不同：读不出一致结果时返回 ``None``，不输出"全部读数平均值"；另加"能量集中度"和"对比度"检查，
  避免整圈同色的墙面被当成扇区。
- 标记点：紫色 HSV (135..179, S≥70, V≥90)，限制在半径 96 的圆盘内；霍夫圆半径 6..18，取最大者；
  半径 <7 视为小圆点（导航虚线）不采用；距圆心 ≥ 62 记为 ``edge``，否则 ``inside``（原型实测值）。
- 角度统一：正右 0°，逆时针增加，范围 [0, 360)。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, Literal

import cv2
import numpy as np


class HudLayout(str, Enum):
    """大世界 HUD 变体；普通界面的 minmap 比同行界面靠左约 66 px。"""

    NORMAL = 'normal'
    ACCOMPANY = 'accompany'
    UNKNOWN = 'unknown'


MINIMAP_RECT: tuple[int, int, int, int] = (1552, 153, 1762, 408)
MINIMAP_RECTS: dict[HudLayout, tuple[int, int, int, int]] = {
    HudLayout.NORMAL: (1486, 153, 1696, 408),
    HudLayout.ACCOMPANY: (1552, 153, 1762, 408),
}
MINIMAP_SIZE = 201
CENTER: tuple[float, float] = (100.0, 100.0)
PLAYER_CENTER: tuple[float, float] = (113.1, 102.2)

HEADING_MAX_SPREAD = 8.0
MARKER_STABLE_PX = 6.0
MARKER_EDGE_RADIUS = 62.0

_HUE_RANGE = (14, 34)
# 扇形半透明 cone 比橙褐色地面/箭头体更偏黄。只用高色相通道做反向歧义裁决，
# 不直接替代宽通道：旧fixture里部分cone内圈色相偏低，直接硬切会丢失真实信号。
_CONE_HUE_RANGE = (23, 32)
_OPPOSITE_CONE_OVERRIDE_DEG = 150.0
_WINDOW = 117
_HALF_WINDOW = 58
_FIRST_RADII = (23, 28)
_EXTRA_RADII = (24, 30, 22, 26, 25, 27, 29, 31, 32, 33)
_PAIR_TOLERANCE = 3.0
_GROUP_TOLERANCE = 4.0
_MIN_CONCENTRATION = 0.4
_MIN_CONTRAST = 1.5
_MIN_MEDIAN_READINGS = 3

_PURPLE_LOW = (135, 70, 90)
_PURPLE_HIGH = (179, 255, 255)
_DISC_RADIUS = 96
_MARKER_MIN_RADIUS = 6
_MARKER_MAX_RADIUS = 18
_MARKER_MIN_ACCEPT_RADIUS = 7

# 2026-12-04 本「吟游唱针」实机样本：目标圆形头像外圈即使被遮挡，
# 仍可能有少量紫色环像素；玩家箭头/地图线条的伪圆没有这个证据。
_AVATAR_CIRCLE_RADIUS_RANGE = (17, 22)
_AVATAR_RING_PURPLE_MIN = 8


@dataclass(frozen=True)
class Marker:
    """目标星标在 201×201 小地图里的位置；kind 为 ``inside`` 或 ``edge``（贴边）。"""

    x: float
    y: float
    kind: Literal['inside', 'edge']


class MarkerStyle(str, Enum):
    VIOLET = 'violet'
    MAIN_QUEST = 'main_quest'


def angle_delta(a: float, b: float) -> float:
    """从 a 转到 b 的最短有向角差，范围 [-180, 180)。"""
    return (b - a + 180.0) % 360.0 - 180.0


def _orange_centroid_near(frame: np.ndarray, expected: tuple[float, float]) -> tuple[float, float] | None:
    """在期望点 25 px 搜索窗内求橙色玩家箭头质心；质心必须在 ±12 px 内。"""
    ex, ey = expected
    x1 = max(0, int(round(ex)) - 25)
    y1 = max(0, int(round(ey)) - 25)
    x2 = min(frame.shape[1], int(round(ex)) + 26)
    y2 = min(frame.shape[0], int(round(ey)) + 26)
    if x2 <= x1 or y2 <= y1:
        return None
    hsv = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    mask = ((hue >= 10) & (hue <= 32) & (sat >= 120) & (val >= 130)).astype(np.uint8)
    count, _labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
    best: tuple[int, float, float] | None = None
    for index in range(1, count):
        x, y, width, height, area = stats[index]
        if area < 5:
            continue
        # 碰到搜索窗边界的橙色大块是场景招牌/广告，不是小地图里的玩家箭头。
        if x == 0 or y == 0 or x + width >= x2 - x1 or y + height >= y2 - y1:
            continue
        pixels = hsv[_labels == index]
        if float(pixels[:, 1].mean()) < 140.0 or float(pixels[:, 2].mean()) < 150.0:
            continue
        if best is None or int(area) > best[0]:
            best = (int(area), x1 + float(centroids[index][0]), y1 + float(centroids[index][1]))
    if best is None:
        return None
    cx, cy = best[1], best[2]
    if abs(cx - ex) <= 12.0 and abs(cy - ey) <= 12.0:
        return cx, cy
    return None


def detect_hud_layout(frame: Any) -> HudLayout:
    """按玩家箭头质心识别普通/同行 HUD；两者都命中或都不命中返回 UNKNOWN。"""
    if frame is None or getattr(frame, 'ndim', 0) != 3 or frame.shape[0] < 320 or frame.shape[1] < 1700:
        return HudLayout.UNKNOWN
    normal = _orange_centroid_near(frame, (1603.0, 283.0))
    accompany = _orange_centroid_near(frame, (1668.0, 284.0))
    if normal is not None and accompany is None:
        return HudLayout.NORMAL
    if accompany is not None and normal is None:
        return HudLayout.ACCOMPANY
    return HudLayout.UNKNOWN


def crop_minimap(frame: Any, layout: HudLayout | None = None) -> np.ndarray:
    """从 1920×1080 BGR 画面裁出小地图并缩放为 201×201（BGR）。

    layout 为 None 时自动识别；识别不出保持旧的 ACCOMPANY 行为，避免历史同行用例回退。
    """
    actual = detect_hud_layout(frame) if layout is None else layout
    if actual is HudLayout.UNKNOWN:
        actual = HudLayout.ACCOMPANY
    x1, y1, x2, y2 = MINIMAP_RECTS[actual]
    if frame is None or getattr(frame, 'ndim', 0) != 3 or frame.shape[0] < y2 or frame.shape[1] < x2:
        raise ValueError('需要 1920×1080 的 BGR 画面')
    return resize_minimap(frame[y1:y2, x1:x2])


def resize_minimap(raw: np.ndarray) -> np.ndarray:
    """把 210×255 的原始裁剪缩放为 201×201；已经是 201×201 则原样返回。"""
    if raw.shape[:2] == (MINIMAP_SIZE, MINIMAP_SIZE):
        return raw
    return cv2.resize(raw, (MINIMAP_SIZE, MINIMAP_SIZE), interpolation=cv2.INTER_LINEAR)


def as_minimap(image: Any, layout: HudLayout | None = None) -> np.ndarray:
    """接受整屏画面、210×255 原始裁剪或 201×201 小地图，统一成 201×201 BGR。"""
    if image is None or getattr(image, 'ndim', 0) != 3:
        raise ValueError('需要 BGR 三通道图像')
    height, width = image.shape[:2]
    if (height, width) == (MINIMAP_SIZE, MINIMAP_SIZE):
        return image
    if height >= MINIMAP_RECT[3] and width >= MINIMAP_RECT[2]:
        return crop_minimap(image, layout=layout)
    return resize_minimap(image)


def _ring_scores(score: np.ndarray, radius: int, center: tuple[float, float] = CENTER) -> np.ndarray | None:
    theta = np.deg2rad(np.arange(360))
    xs = np.round(center[0] + radius * np.cos(theta)).astype(int)
    ys = np.round(center[1] - radius * np.sin(theta)).astype(int)
    if xs.min() < 0 or ys.min() < 0 or xs.max() >= MINIMAP_SIZE or ys.max() >= MINIMAP_SIZE:
        return None
    return score[ys, xs]


def _ring_reading(ring: np.ndarray | None) -> float | None:
    """一圈采样的扇区中线朝向；整圈无分、能量不集中或对比不足时返回 None。"""
    if ring is None:
        return None
    total = float(ring.sum())
    if total <= 0.0:
        return None
    wrapped = np.concatenate([ring, ring[:_WINDOW - 1]])
    cumulative = np.concatenate([[0.0], np.cumsum(wrapped)])
    sums = cumulative[_WINDOW:_WINDOW + 360] - cumulative[:360]
    best = float(sums.max())
    if best <= 0.0:
        return None
    tied = np.flatnonzero(sums >= best - 1e-9)
    if len(tied) == 360:
        start = 0
    else:
        tied_set = {int(v) for v in tied}
        first = int(tied[0])
        while (first - 1) % 360 in tied_set:
            first = (first - 1) % 360
        length = 0
        while (first + length) % 360 in tied_set:
            length += 1
        start = (first + length // 2) % 360
    if best / total < _MIN_CONCENTRATION:
        return None
    outside = (total - best) / (360 - _WINDOW)
    if (best / _WINDOW) < _MIN_CONTRAST * outside:
        return None
    return float((start + _HALF_WINDOW) % 360)


def _vector_mean(angles: Iterable[float]) -> float:
    values = list(angles)
    x = sum(math.cos(math.radians(a)) for a in values)
    y = sum(math.sin(math.radians(a)) for a in values)
    return math.degrees(math.atan2(y, x)) % 360.0


def _yellow_score(mini: np.ndarray, hue_range: tuple[int, int]) -> np.ndarray:
    hsv = cv2.cvtColor(mini, cv2.COLOR_BGR2HSV)
    hue = hsv[:, :, 0]
    mask = (hue >= hue_range[0]) & (hue <= hue_range[1])
    return np.where(mask, hsv[:, :, 1].astype(np.float64) * hsv[:, :, 2].astype(np.float64), 0.0)


def _heading_from_score(score: np.ndarray, center: tuple[float, float]) -> float | None:
    if not score.any():
        return None
    readings: list[float] = []
    for radius in _FIRST_RADII:
        reading = _ring_reading(_ring_scores(score, radius, center))
        if reading is not None:
            readings.append(reading)
    if len(readings) == 2 and abs(angle_delta(readings[0], readings[1])) <= _PAIR_TOLERANCE:
        return _vector_mean(readings)
    for radius in _EXTRA_RADII:
        reading = _ring_reading(_ring_scores(score, radius, center))
        if reading is not None:
            readings.append(reading)
        for candidate in readings:
            group = [r for r in readings if abs(angle_delta(candidate, r)) <= _GROUP_TOLERANCE]
            if len(group) >= 3:
                return _vector_mean(group)
    return None


def camera_heading(img: Any, center: tuple[float, float] = CENTER) -> float | None:
    """镜头朝向（度，0=右，逆时针）；读不到或不可信返回 None。

    img 可以是整屏画面、210×255 原始裁剪或 201×201 小地图（BGR）；center 为采样圆心（201 坐标）。
    宽黄色通道是历史读法；当它与高色相cone通道几乎反向时，宽通道通常被橙褐色地面主导，
    此时采用高色相cone通道。除此之外不改变旧读数，避免在cone色相偏低的场景丢信号。
    """
    try:
        mini = as_minimap(img)
    except ValueError:
        return None
    base = _heading_from_score(_yellow_score(mini, _HUE_RANGE), center)
    if base is None:
        return None
    cone = _heading_from_score(_yellow_score(mini, _CONE_HUE_RANGE), center)
    if cone is not None and abs(angle_delta(base, cone)) >= _OPPOSITE_CONE_OVERRIDE_DEG:
        return cone
    return base


def heading_median(frames: Iterable[Any], center: tuple[float, float] = CENTER) -> tuple[float, float] | None:
    """多帧朝向的圆周中位数 ``(heading, spread)``；少于 3 个有效读数或 spread > 8° 返回 None。"""
    readings: list[float] = []
    for frame in frames:
        reading = camera_heading(frame, center)
        if reading is None:
            return None
        readings.append(reading)
    if len(readings) < _MIN_MEDIAN_READINGS:
        return None
    anchor = _vector_mean(readings)
    deltas = sorted(angle_delta(anchor, r) for r in readings)
    spread = deltas[-1] - deltas[0]
    if spread > HEADING_MAX_SPREAD:
        return None
    middle = len(deltas) // 2
    median = deltas[middle] if len(deltas) % 2 else (deltas[middle - 1] + deltas[middle]) / 2.0
    return (anchor + median) % 360.0, float(spread)


def purple_mask(mini: np.ndarray) -> np.ndarray:
    """紫色星标与导航虚线的掩码（只在小地图圆盘内）。"""
    hsv = cv2.cvtColor(mini, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array(_PURPLE_LOW), np.array(_PURPLE_HIGH))
    yy, xx = np.ogrid[:MINIMAP_SIZE, :MINIMAP_SIZE]
    mask[((xx - CENTER[0]) ** 2 + (yy - CENTER[1]) ** 2) > _DISC_RADIUS ** 2] = 0
    return mask



def _find_ringed_avatar(mini: np.ndarray) -> tuple[float, float] | None:
    """用灰度霍夫圆找圆形头像，再要求外圈/近外圈有少量紫色证据。"""
    gray = cv2.cvtColor(mini, cv2.COLOR_BGR2GRAY)
    circles = cv2.HoughCircles(
        gray, cv2.HOUGH_GRADIENT, dp=1, minDist=18, param1=80, param2=20,
        minRadius=_AVATAR_CIRCLE_RADIUS_RANGE[0], maxRadius=_AVATAR_CIRCLE_RADIUS_RANGE[1],
    )
    if circles is None:
        return None
    hsv = cv2.cvtColor(mini, cv2.COLOR_BGR2HSV)
    yy, xx = np.ogrid[:MINIMAP_SIZE, :MINIMAP_SIZE]
    best: tuple[int, float, float] | None = None
    for raw_x, raw_y, radius in circles[0]:
        x = float(raw_x)
        y = float(raw_y)
        r = float(radius)
        center_distance = math.hypot(x - CENTER[0], y - CENTER[1])
        if center_distance > _DISC_RADIUS:
            continue
        distance_map = np.sqrt((xx - x) ** 2 + (yy - y) ** 2)
        annulus = (distance_map >= r - 3.0) & (distance_map <= r + 4.0)
        purple = (
            annulus
            & (hsv[:, :, 0] >= 135) & (hsv[:, :, 0] <= 179)
            & (hsv[:, :, 1] >= 30) & (hsv[:, :, 2] >= 80)
        )
        count = int(purple.sum())
        if count < _AVATAR_RING_PURPLE_MIN:
            continue
        if best is None or count > best[0]:
            best = (count, x, y)
    if best is None:
        return None
    return best[1], best[2]

def _circle_purple_score(mini: np.ndarray, x: float, y: float, radius: float) -> float:
    """圆形候选的发光强度：用内部平均饱和度和亮度，暗色残环得分低。"""
    hsv = cv2.cvtColor(mini, cv2.COLOR_BGR2HSV)
    yy, xx = np.ogrid[:MINIMAP_SIZE, :MINIMAP_SIZE]
    distance_map = np.sqrt((xx - x) ** 2 + (yy - y) ** 2)
    inside = distance_map <= radius
    if not inside.any():
        return 0.0
    values = hsv[inside]
    return float(values[:, 1].mean() + values[:, 2].mean())


def _find_main_quest_marker(mini: np.ndarray) -> Marker | None:
    hsv = cv2.cvtColor(mini, cv2.COLOR_BGR2HSV)
    # The story star's orange ring is redder than the player's yellow arrow.
    mask = cv2.inRange(hsv, (3, 185, 140), (13, 255, 255))
    circles = cv2.HoughCircles(
        mask, cv2.HOUGH_GRADIENT, dp=1, minDist=16,
        param1=75, param2=6, minRadius=10, maxRadius=16,
    )
    if circles is None:
        return None

    yy, xx = np.ogrid[:MINIMAP_SIZE, :MINIMAP_SIZE]
    hue, sat, val = cv2.split(hsv)
    best: tuple[int, float, float, float] | None = None
    for raw_x, raw_y, raw_radius in circles[0]:
        x, y, radius = float(raw_x), float(raw_y), float(raw_radius)
        from_center = math.hypot(x - CENTER[0], y - CENTER[1])
        if from_center > _DISC_RADIUS:
            continue
        distance = np.hypot(xx - x, yy - y)
        ring = (mask != 0) & (abs(distance - radius) <= 2.5)
        ring_pixels = int(np.count_nonzero(ring))
        dark_outline = int(np.count_nonzero((val < 70) & (distance >= radius) & (distance <= radius + 3)))
        # The animated halo can brighten the outline; a strong red ring needs less dark support.
        if ring_pixels < 45 or dark_outline < (11 if ring_pixels >= 90 else 16):
            continue
        white = (sat < 65) & (val > 185) & (distance < 17)
        if np.count_nonzero(white) > 90:
            # The player's white wings are separate from the red ring, unlike a shop's white trim.
            px, py = PLAYER_CENTER
            if math.hypot(x - px, y - py) > 10:
                continue
            yellow_arrow = (
                (hue >= 19) & (hue <= 38) & (sat >= 90) & (val >= 180)
                & ((xx - px) ** 2 + (yy - py) ** 2 <= 10 ** 2) & (distance < 13)
            )
            near_ring = cv2.dilate(ring.astype(np.uint8), np.ones((5, 5), dtype=np.uint8)) != 0
            if np.count_nonzero(yellow_arrow) < 50 or np.count_nonzero(white & near_ring) > 12:
                continue
        if best is None or ring_pixels > best[0]:
            best = (ring_pixels, x, y, from_center)
    if best is None:
        return None
    _, x, y, from_center = best
    return Marker(x, y, 'edge' if from_center >= MARKER_EDGE_RADIUS else 'inside')


def find_marker(img: Any, *, style: MarkerStyle = MarkerStyle.VIOLET) -> Marker | None:
    """找目标星标；多个紫色圆并列时优先路线末端附近的亮色发光圆，暗色残环不盖过它。"""
    try:
        mini = as_minimap(img)
    except ValueError:
        return None
    if style is MarkerStyle.MAIN_QUEST:
        return _find_main_quest_marker(mini)
    circles = cv2.HoughCircles(
        purple_mask(mini), cv2.HOUGH_GRADIENT, dp=1, minDist=20,
        param1=100, param2=10, minRadius=_MARKER_MIN_RADIUS, maxRadius=_MARKER_MAX_RADIUS,
    )
    candidates: list[tuple[float, float, float, float]] = []
    if circles is not None:
        for raw_x, raw_y, raw_radius in circles[0]:
            x, y, radius = float(raw_x), float(raw_y), float(raw_radius)
            if radius >= _MARKER_MIN_ACCEPT_RADIUS:
                candidates.append((x, y, radius, _circle_purple_score(mini, x, y, radius)))
    if candidates:
        # 无路线证据时保持原来的大圆优先；只有尺寸接近最大圆、且明显更亮更饱和时，
        # 才让发光证据盖过半径。很小的高亮圆点/碎片不能因此取代大头像。
        chosen = max(candidates, key=lambda item: item[2])
        max_radius = chosen[2]
        bright = max(
            (item for item in candidates if max_radius - item[2] <= 2.0),
            key=lambda item: item[3],
        )
        if bright is not chosen and bright[3] >= 1.5 * max(chosen[3], 1.0):
            chosen = bright
        # 路线点是系统给出的主动引导。链尾明显只接近一个候选时，它比圆形半径/亮度更可靠；
        # 要求第二名至少再远 15 px，避免两个候选都贴在线路附近时乱换目标。
        try:
            from .route import find_route_dots, order_chain
            dots = find_route_dots(mini)
            chain = order_chain(dots) if dots else []
        except Exception:
            chain = []
        if len(chain) >= 3:
            end = chain[-1]
            distances = sorted(
                (math.hypot(x - end.x, y - end.y), index)
                for index, (x, y, _radius, _score) in enumerate(candidates)
            )
            nearest_distance, nearest_index = distances[0]
            second_distance = distances[1][0] if len(distances) > 1 else float('inf')
            if nearest_distance <= 45.0 and second_distance - nearest_distance >= 15.0:
                chosen = candidates[nearest_index]
        x, y = chosen[0], chosen[1]
        distance = math.hypot(float(x) - CENTER[0], float(y) - CENTER[1])
        return Marker(float(x), float(y), 'edge' if distance >= MARKER_EDGE_RADIUS else 'inside')
    avatar = _find_ringed_avatar(mini)
    if avatar is None:
        return None
    x, y = avatar
    distance = math.hypot(float(x) - CENTER[0], float(y) - CENTER[1])
    return Marker(float(x), float(y), 'edge' if distance >= MARKER_EDGE_RADIUS else 'inside')



class MarkerElevation(str, Enum):
    """目标头像标记的层级箭头；只有向上已实测，向下从未见过，绝不猜测。"""

    UP = 'up'
    NONE = 'none'
    UNKNOWN = 'unknown'


# 下列阈值只用 2026-12-04 的 6 张可确定标签裁剪校准；样本很少，宁可 UNKNOWN 也不猜 UP。
_AVATAR_RING_MIN_COVERAGE = 32
_AVATAR_RING_MIN_PIXELS = 200
_AVATAR_RING_MIN_RADIUS = 16
_AVATAR_RING_MAX_RADIUS = 40
_AVATAR_COMPONENT_MIN_AREA = 1500
_AVATAR_COMPONENT_MIN_PURPLE = 300
_ARROW_SAT_MAX = 60
_ARROW_VAL_MIN = 200
_ARROW_AREA_MIN = 25
_ARROW_WIDTH_RANGE = (4, 10)
_ARROW_HEIGHT_RANGE = (7, 15)
_ARROW_X_RANGE = (12, 32)
_ARROW_Y_RANGE = (8, 32)
_ARROW_CENTROID_X_MIN = 14.0
_ARROW_CENTROID_Y_MIN = 13.0


def _avatar_component_center(mask: np.ndarray, hx: float, hy: float) -> tuple[float, float] | None:
    """用膨胀后的紫色连通块修正霍夫圆心；碎片被玩家箭头挡住时允许没有。"""
    dilated = cv2.dilate(mask, np.ones((7, 7), np.uint8))
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(dilated, 8)
    best: tuple[float, float, float] | None = None
    for index in range(1, count):
        x, y, width, height, area = stats[index]
        if not (35 <= width <= 90 and 35 <= height <= 90 and area >= _AVATAR_COMPONENT_MIN_AREA):
            continue
        if not 0.65 <= width / height <= 1.4:
            continue
        component = labels == index
        purple = int((component & (mask > 0)).sum())
        if purple < _AVATAR_COMPONENT_MIN_PURPLE:
            continue
        cx, cy = centroids[index]
        distance = math.hypot(float(cx) - hx, float(cy) - hy)
        if distance <= 20.0 and (best is None or distance < best[0]):
            best = (distance, float(cx), float(cy))
    if best is None:
        return None
    return best[1], best[2]


def _find_avatar_ring(img: np.ndarray) -> tuple[float, float, float] | None:
    """在任意大小裁剪里找紫色头像环；证据不足返回 None。"""
    if img is None or getattr(img, 'ndim', 0) != 3 or img.shape[0] < 40 or img.shape[1] < 40:
        return None
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array(_PURPLE_LOW), np.array(_PURPLE_HIGH))
    circles = cv2.HoughCircles(
        mask, cv2.HOUGH_GRADIENT, dp=1, minDist=30,
        param1=100, param2=10,
        minRadius=_AVATAR_RING_MIN_RADIUS, maxRadius=_AVATAR_RING_MAX_RADIUS,
    )
    if circles is None:
        return None
    height, width = mask.shape
    yy, xx = np.ogrid[:height, :width]
    best: tuple[float, float, float, float] | None = None
    for raw_x, raw_y, raw_radius in circles[0]:
        x, y, radius = float(raw_x), float(raw_y), float(raw_radius)
        hits = 0
        samples = 0
        for degree in range(0, 360, 5):
            sx = int(round(x + radius * math.cos(math.radians(degree))))
            sy = int(round(y + radius * math.sin(math.radians(degree))))
            if 0 <= sx < width and 0 <= sy < height:
                samples += 1
                hits += int(mask[max(0, sy - 1):sy + 2, max(0, sx - 1):sx + 2].max() > 0)
        distance_map = np.sqrt((xx - x) ** 2 + (yy - y) ** 2)
        annulus_pixels = int(((distance_map >= radius - 4) & (distance_map <= radius + 4) & (mask > 0)).sum())
        if hits < _AVATAR_RING_MIN_COVERAGE or annulus_pixels < _AVATAR_RING_MIN_PIXELS:
            continue
        score = float(hits * 10 + annulus_pixels)
        if best is None or score > best[0]:
            best = (score, x, y, radius)
    if best is None:
        return None
    _, x, y, radius = best
    component_center = _avatar_component_center(mask, x, y)
    if component_center is not None:
        x, y = component_center
    return x, y, radius


def _has_lower_right_up_arrow(img: np.ndarray, center_x: float, center_y: float) -> bool:
    """检查头像右下角的白色小箭头；脸的大片白色因位置不符合而被排除。"""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    height, width = img.shape[:2]
    yy, xx = np.ogrid[:height, :width]
    dx = xx - center_x
    dy = yy - center_y
    region = (
        (dx >= _ARROW_X_RANGE[0]) & (dx <= _ARROW_X_RANGE[1])
        & (dy >= _ARROW_Y_RANGE[0]) & (dy <= _ARROW_Y_RANGE[1])
    )
    white = (hsv[:, :, 1] < _ARROW_SAT_MAX) & (hsv[:, :, 2] >= _ARROW_VAL_MIN) & region
    count, _, stats, centroids = cv2.connectedComponentsWithStats(white.astype(np.uint8), 8)
    for index in range(1, count):
        x, y, blob_width, blob_height, area = stats[index]
        if area < _ARROW_AREA_MIN:
            continue
        if not (_ARROW_WIDTH_RANGE[0] <= blob_width <= _ARROW_WIDTH_RANGE[1]):
            continue
        if not (_ARROW_HEIGHT_RANGE[0] <= blob_height <= _ARROW_HEIGHT_RANGE[1]):
            continue
        cx = float(centroids[index][0]) - center_x
        cy = float(centroids[index][1]) - center_y
        if cx >= _ARROW_CENTROID_X_MIN and cy >= _ARROW_CENTROID_Y_MIN:
            return True
    return False


def read_marker_elevation(img: Any) -> MarkerElevation:
    """读取目标头像标记的层级箭头。

    只有“目标高于玩家”的白色上箭头有一次以上实测；找不到紫色头像环、图像不可用或证据不确定时
    返回 ``UNKNOWN``。同层无箭头返回 ``NONE``。向下箭头从未出现，本函数绝不返回 DOWN。
    """
    if img is None or getattr(img, 'ndim', 0) != 3 or img.shape[2] != 3:
        return MarkerElevation.UNKNOWN
    ring = _find_avatar_ring(img)
    if ring is None:
        return MarkerElevation.UNKNOWN
    x, y, _ = ring
    if _has_lower_right_up_arrow(img, x, y):
        return MarkerElevation.UP
    return MarkerElevation.NONE


def marker_stable(m1: Marker | None, m2: Marker | None) -> bool:
    """两次读数都有且相距小于 6 px。"""
    if m1 is None or m2 is None:
        return False
    return math.hypot(m1.x - m2.x, m1.y - m2.y) < MARKER_STABLE_PX


def target_bearing(marker: Marker, center: tuple[float, float] = CENTER) -> float:
    """目标方位（度，0=右，逆时针，范围 [0,360)），小地图朝北且 y 轴向下。"""
    return math.degrees(math.atan2(-(marker.y - center[1]), marker.x - center[0])) % 360.0


def estimate_player_center(img: Any) -> tuple[float, float] | None:
    """玩家箭头（橙黄色、饱和度高、带黑边）质心，201 坐标；找不到返回 None。

    只在 CENTER 附近的窗口 (x 80..145, y 70..135) 里找最大的连通块，色相 10..32、S≥140、V≥170。
    """
    try:
        mini = as_minimap(img)
    except ValueError:
        return None
    hsv = cv2.cvtColor(mini, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    mask = ((hue >= 10) & (hue <= 32) & (sat >= 140) & (val >= 170)).astype(np.uint8)
    window = np.zeros_like(mask)
    window[70:135, 80:145] = 1
    count, _, stats, centroids = cv2.connectedComponentsWithStats(mask * window)
    if count < 2:
        return None
    best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[best, cv2.CC_STAT_AREA] < 100:
        return None
    return float(centroids[best][0]), float(centroids[best][1])


FACING_MIN_DICE = 0.90
FACING_MIN_MARGIN = 0.04
FACING_CALIBRATION_OFFSET_DEG = 10.0


@dataclass(frozen=True)
class FacingReading:
    """玩家箭头朝向估计；deg 使用小地图方位（0=右，逆时针）。"""

    deg: float
    dice: float
    margin: float


_FACING_TEMPLATE_ROWS = (
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '....................####.................',
    '..................#######................',
    '.................#########...............',
    '...............############..............',
    '.............##############..............',
    '............################.............',
    '...........##################............',
    '...........###################...........',
    '...........###################...........',
    '...........####################..........',
    '...........####################..........',
    '...........####################..........',
    '............##################...........',
    '............##################...........',
    '............#################............',
    '.............###############.............',
    '.............##############..............',
    '.............#############...............',
    '..............###########................',
    '..............##########.................',
    '..............#########..................',
    '..............########...................',
    '...............######....................',
    '.................###.....................',
    '..................#......................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
    '.........................................',
)



def _rotate_mask(mask: np.ndarray, angle: float) -> np.ndarray:
    matrix = cv2.getRotationMatrix2D((20, 20), angle, 1.0)
    return cv2.warpAffine(mask, matrix, (41, 41), flags=cv2.INTER_NEAREST)


def _mask_dice(a: np.ndarray, b: np.ndarray) -> float:
    aa = a > 0
    bb = b > 0
    total = int(aa.sum() + bb.sum())
    return 0.0 if total == 0 else float(2.0 * np.logical_and(aa, bb).sum() / total)


def _facing_template() -> np.ndarray:
    return np.array([[1 if ch == '#' else 0 for ch in row] for row in _FACING_TEMPLATE_ROWS], dtype=np.uint8) * 255


def _player_arrow_mask(mini: np.ndarray) -> np.ndarray | None:
    x0, y0 = int(PLAYER_CENTER[0]) - 25, int(PLAYER_CENTER[1]) - 25
    crop = mini[y0:int(PLAYER_CENTER[1]) + 26, x0:int(PLAYER_CENTER[0]) + 26]
    if crop.shape[0] != 51 or crop.shape[1] != 51:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([15, 80, 130]), np.array([35, 255, 255]))
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask)
    best = None
    for index in range(1, count):
        dist2 = (centroids[index][0] - 25) ** 2 + (centroids[index][1] - 25) ** 2
        if stats[index, 4] >= 20 and (best is None or dist2 < best[0]):
            best = (dist2, index)
    if best is None:
        return None
    ys, xs = np.where(labels == best[1])
    out = np.zeros((41, 41), np.uint8)
    dx, dy = int(round(20 - xs.mean())), int(round(20 - ys.mean()))
    for x, y in zip(xs, ys):
        xx, yy = x + dx, y + dy
        if 0 <= xx < 41 and 0 <= yy < 41:
            out[yy, xx] = 255
    return out


def player_facing(img: Any) -> FacingReading | None:
    """读玩家箭头朝向；模板来自 2026-12-05 实机箭头裁剪，5°旋转匹配。"""
    try:
        mini = as_minimap(img)
    except ValueError:
        return None
    mask = _player_arrow_mask(mini)
    if mask is None:
        return None
    template = _facing_template()
    scores = []
    for delta in range(0, 360, 5):
        scores.append((_mask_dice(mask, _rotate_mask(template, float(delta))), delta))
    scores.sort(reverse=True)
    best_score, delta = scores[0]
    far = [item for item in scores if min(abs(item[1] - delta), 360 - abs(item[1] - delta)) > 30]
    margin = best_score - (far[0][0] if far else 0.0)
    if best_score < FACING_MIN_DICE or margin < FACING_MIN_MARGIN:
        return None
    return FacingReading(deg=(270.0 + delta - FACING_CALIBRATION_OFFSET_DEG) % 360.0, dice=float(best_score), margin=float(margin))
