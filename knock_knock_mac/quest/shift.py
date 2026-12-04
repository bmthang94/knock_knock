"""小地图背景位移：相位相关 + 模板匹配交叉验证。纯函数，不碰游戏。

已测常量（来源：本项目原型 `.od-test/nav_proto/minimap_shift.py` 与 `plans/reports/prototype-261203-minimap-navigator.md` 步骤 A）：

- 输入统一为 201×201 BGR 小地图（见 ``minimap.as_minimap``）；位移结果换算成原始 210×255 裁剪的像素：
  ``x * 210/201``、``y * 255/201``（``ORIG_SCALE``）。
- 预处理：灰度 + 3×3 高斯模糊；只保留半径 ≤ 92 的圆盘；屏蔽中心半径 28（``CENTER_MASK_RADIUS``，
  玩家与扇区）、紫色星标与虚线（膨胀 7×7）、右下角信号按钮（圆心 (183,178)，半径 31）；被屏蔽像素
  用 Telea 修补，避免固定遮罩边界把相位峰拉回 0。中心半径 20 会残留扇区、信号变 0；28 与 36 结果几乎一致。
- 相位相关：Hanning 窗，峰值抛物线亚像素；约定"B 的内容相对 A 平移 (+dx,+dy)"。
- 模板匹配：灰度 25/35/45 的方块在 B 中做 TM_CCOEFF_NORMED，位移相差 ≤ 2.5 px 的归为一簇，取最大簇的中位数；
  单个模板在重复纹理上不可信（静止对照曾误配 (+56,+77)），所以用多块共识。
- 阈值：``MOVE_THRESHOLD = 3.0``（原始像素）才算走动；只转镜头的位移 ≤ 0.09 px，静止 ≤ 0.05 px。
  ``AGREE_TOLERANCE = 1.5``（201 小地图坐标下相位与模板的差，与原型测量同一尺度）。
- 小地图是玩家居中、朝北：玩家真实移动向量与背景位移反号。
- ~6 px/m 只是单样本估计，不用于主逻辑。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any

import cv2
import numpy as np

from .minimap import CENTER, MINIMAP_SIZE, as_minimap, purple_mask

MOVE_THRESHOLD = 3.0
AGREE_TOLERANCE = 1.5
CENTER_MASK_RADIUS = 28
ORIG_SCALE: tuple[float, float] = (210.0 / 201.0, 255.0 / 201.0)

_DISC_RADIUS = 92
_SIGNAL_BUTTON = (183, 178, 31)
_PATCH_SIZES = (25, 35, 45)
_PATCH_STEP = 10
_PATCH_MAX_CENTER_DIST = 72
_PATCH_MIN_STD = 8.0
_PATCH_MAX_INVALID = 0.10
_CLUSTER_RADIUS = 2.5


class MoveState(str, Enum):
    MOVED = 'moved'
    STILL = 'still'
    AMBIGUOUS = 'ambiguous'


@dataclass(frozen=True)
class Shift:
    """两帧小地图的背景位移（原始 210×255 裁剪像素）。

    dx/dy/response 来自相位相关；template_dx/template_dy 来自模板共识；
    template_score 为共识簇平均相关分，template_cluster 为簇内块数（0 表示没有可用模板块）。
    """

    dx: float
    dy: float
    response: float
    template_dx: float
    template_dy: float
    template_score: float = 0.0
    template_cluster: int = 0


def _to_201(dx: float, dy: float) -> tuple[float, float]:
    return dx / ORIG_SCALE[0], dy / ORIG_SCALE[1]


def _to_orig(dx: float, dy: float) -> tuple[float, float]:
    return dx * ORIG_SCALE[0], dy * ORIG_SCALE[1]


def _preprocess(mini: np.ndarray, center_mask_radius: int = CENTER_MASK_RADIUS) -> np.ndarray:
    gray = cv2.GaussianBlur(cv2.cvtColor(mini, cv2.COLOR_BGR2GRAY).astype(np.float32), (3, 3), 0)
    yy, xx = np.ogrid[:MINIMAP_SIZE, :MINIMAP_SIZE]
    radius = np.sqrt((xx - CENTER[0]) ** 2 + (yy - CENTER[1]) ** 2)
    keep = (radius <= _DISC_RADIUS).astype(np.uint8) * 255
    keep[radius <= center_mask_radius] = 0
    keep[cv2.dilate(purple_mask(mini), np.ones((7, 7), np.uint8)) > 0] = 0
    bx, by, br = _SIGNAL_BUTTON
    keep[((xx - bx) ** 2 + (yy - by) ** 2) <= br ** 2] = 0
    occluded = (keep == 0).astype(np.uint8) * 255
    return cv2.inpaint(np.clip(gray, 0, 255).astype(np.uint8), occluded, 3, cv2.INPAINT_TELEA).astype(np.float32)


def _subpixel(r: np.ndarray, y: int, x: int) -> tuple[float, float]:
    def fit(vm: float, v0: float, vp: float) -> float:
        den = vm - 2 * v0 + vp
        return 0.0 if abs(den) < 1e-9 else max(-0.5, min(0.5, 0.5 * (vm - vp) / den))

    if 0 < y < r.shape[0] - 1 and 0 < x < r.shape[1] - 1:
        return fit(r[y, x - 1], r[y, x], r[y, x + 1]), fit(r[y - 1, x], r[y, x], r[y + 1, x])
    return 0.0, 0.0


def _phase_shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    window = np.outer(np.hanning(MINIMAP_SIZE), np.hanning(MINIMAP_SIZE)).astype(np.float32)
    spectrum = np.fft.fft2(b * window) * np.conj(np.fft.fft2(a * window))
    spectrum /= np.maximum(np.abs(spectrum), 1e-9)
    surface = np.fft.fftshift(np.real(np.fft.ifft2(spectrum)))
    y, x = np.unravel_index(int(np.argmax(surface)), surface.shape)
    sx, sy = _subpixel(surface, int(y), int(x))
    return float((x - 100) + sx), float((y - 100) + sy), float(surface[y, x])


def _template_shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float, int]:
    gray_a = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    gray_b = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    purple = cv2.dilate(purple_mask(a), np.ones((5, 5), np.uint8)) > 0
    bx, by, br = _SIGNAL_BUTTON
    votes: list[tuple[float, float, float, float]] = []
    for size in _PATCH_SIZES:
        for cy in range(35, 166, _PATCH_STEP):
            for cx in range(35, 166, _PATCH_STEP):
                if math.hypot(cx - CENTER[0], cy - CENTER[1]) > _PATCH_MAX_CENTER_DIST:
                    continue
                x0, y0 = cx - size // 2, cy - size // 2
                if x0 < 0 or y0 < 0 or x0 + size > MINIMAP_SIZE or y0 + size > MINIMAP_SIZE:
                    continue
                patch = gray_a[y0:y0 + size, x0:x0 + size]
                if patch.std() < _PATCH_MIN_STD:
                    continue
                py, px = np.ogrid[y0:y0 + size, x0:x0 + size]
                dist = np.sqrt((px - CENTER[0]) ** 2 + (py - CENTER[1]) ** 2)
                invalid = (dist > 91) | (dist < 31) | (((px - bx) ** 2 + (py - by) ** 2) <= br ** 2) | purple[y0:y0 + size, x0:x0 + size]
                if float(np.mean(invalid)) > _PATCH_MAX_INVALID:
                    continue
                result = cv2.matchTemplate(gray_b, patch, cv2.TM_CCOEFF_NORMED)
                _, score, _, loc = cv2.minMaxLoc(result)
                second_map = result.copy()
                lx, ly = loc
                second_map[max(0, ly - 7):ly + 8, max(0, lx - 7):lx + 8] = -1
                _, second, _, _ = cv2.minMaxLoc(second_map)
                uniqueness = float(score / max(second, 1e-6)) if score > 0 else 0.0
                votes.append((float(loc[0] - x0), float(loc[1] - y0), float(score), uniqueness))
    if not votes:
        return 0.0, 0.0, 0.0, 0

    def weight(group: list[tuple[float, float, float, float]]) -> tuple[int, float]:
        return len(group), sum(v[2] * min(v[3], 2.0) for v in group)

    best: list[tuple[float, float, float, float]] = []
    for vote in votes:
        group = [v for v in votes if math.hypot(v[0] - vote[0], v[1] - vote[1]) <= _CLUSTER_RADIUS]
        if weight(group) > weight(best):
            best = group
    return (
        float(np.median([v[0] for v in best])),
        float(np.median([v[1] for v in best])),
        float(np.mean([v[2] for v in best])),
        len(best),
    )


def measure(a: Any, b: Any, center_mask_radius: int = CENTER_MASK_RADIUS) -> Shift:
    """测量 b 相对 a 的背景位移；a、b 可为整屏画面、210×255 原始裁剪或 201×201 小地图。

    center_mask_radius 只用来在测试里检查对遮罩半径的敏感度，正式调用用默认值 28。
    """
    mini_a, mini_b = as_minimap(a), as_minimap(b)
    px, py, response = _phase_shift(_preprocess(mini_a, center_mask_radius), _preprocess(mini_b, center_mask_radius))
    tx, ty, score, cluster = _template_shift(mini_a, mini_b)
    dx, dy = _to_orig(px, py)
    tdx, tdy = _to_orig(tx, ty)
    return Shift(dx, dy, response, tdx, tdy, score, cluster)


def agree(shift: Shift) -> bool:
    """相位与模板位移相差 ≤ 1.5 px（201 坐标）；没有可用模板块视为不一致。"""
    if shift.template_cluster <= 0:
        return False
    px, py = _to_201(shift.dx, shift.dy)
    tx, ty = _to_201(shift.template_dx, shift.template_dy)
    return math.hypot(px - tx, py - ty) <= AGREE_TOLERANCE


def classify_move(shift: Shift) -> MoveState:
    """两种测量不一致 → AMBIGUOUS；否则位移 ≥ 3 px 为 MOVED，其余为 STILL。"""
    if not agree(shift):
        return MoveState.AMBIGUOUS
    return MoveState.MOVED if math.hypot(shift.dx, shift.dy) >= MOVE_THRESHOLD else MoveState.STILL


def theta_move(shift: Shift) -> float | None:
    """玩家真实移动方向（度，0=右，逆时针，北向小地图）；位移小于阈值返回 None。

    玩家居中，移动向量与背景位移反号，所以 ``atan2(dy, -dx)``（图像 y 向下）。
    """
    if math.hypot(shift.dx, shift.dy) < MOVE_THRESHOLD:
        return None
    return math.degrees(math.atan2(shift.dy, -shift.dx)) % 360.0


def rotation_angle(a: Any, b: Any) -> float:
    """背景旋转角（度，cv2 正向旋转为正），用来区分旋转与平移；游戏里小地图不旋转，读数应≈0。"""
    pa = cv2.warpPolar(_preprocess(as_minimap(a)), (90, 360), CENTER, 95, cv2.WARP_FILL_OUTLIERS)
    pb = cv2.warpPolar(_preprocess(as_minimap(b)), (90, 360), CENTER, 95, cv2.WARP_FILL_OUTLIERS)
    (_, dy), _ = cv2.phaseCorrelate(pa, pb)
    return float(-dy)
