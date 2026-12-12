"""导航几何：角度归一、摇杆拖动向量、由位移反推镜头朝向。纯函数，不碰游戏。

约定（与 `plans/reports/prototype-261203-minimap-navigator.md` 实测公式一致）：

- 角度 0=右，逆时针增加；小地图固定朝北（x 向右，y 向下）。
- 摇杆相对镜头：``phi = wrap180(b - h)``，``b`` 为目标方位，``h`` 为镜头朝向。
- 拖动向量 ``off = R * (-sin(phi), -cos(phi))``，终点 = 摇杆中心 + off。
- 实际移动方向（小地图坐标）= ``h_true + phi``，所以 ``h_est = wrap360(theta_move - phi)``。
"""
from __future__ import annotations

import math


def wrap180(angle: float) -> float:
    """归一到 [-180, 180)。"""
    return (angle + 180.0) % 360.0 - 180.0


def wrap360(angle: float) -> float:
    """归一到 [0, 360)。"""
    return angle % 360.0


def joystick_phi(bearing: float, heading: float) -> float:
    """目标方位相对镜头朝向的摇杆角。"""
    return wrap180(bearing - heading)


def drag_offset(phi: float, radius: float) -> tuple[float, float]:
    """摇杆拖动向量 (x 向右, y 向下)；phi=0 表示向上（镜头前方）。"""
    rad = math.radians(phi)
    return -radius * math.sin(rad), -radius * math.cos(rad)


def drag_target(center: tuple[float, float], phi: float, radius: float) -> tuple[float, float]:
    """摇杆拖动终点（1920×1080 全图坐标）。"""
    dx, dy = drag_offset(phi, radius)
    return center[0] + dx, center[1] + dy


def expected_theta(heading: float, phi: float) -> float:
    """按读到的镜头朝向，预期的移动方向（小地图坐标）。"""
    return wrap360(heading + phi)


def heading_from_move(theta: float, phi: float) -> float:
    """由实测移动方向反推镜头朝向 ``h_est``。"""
    return wrap360(theta - phi)


def move_progress(distance: float, theta: float, bearing: float) -> float:
    """沿目标方位的前进量 ``d * cos(theta - b)``（px）。"""
    return distance * math.cos(math.radians(theta - bearing))
