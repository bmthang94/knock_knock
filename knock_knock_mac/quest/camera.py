"""镜头转向纯函数；数值来自 2026-12-04 live 标定，仍需每次重新测量。"""
from __future__ import annotations

DRAG_SLOPE = 0.57
DRAG_DEAD_PX = 27.0
MIN_DRAG_PX = 65
MAX_DRAG_PX = 260
MARKER_PX_PER_DEG = 19.5
CENTER_X = 960.0
CENTER_TOLERANCE_PX = 120.0


def camera_dx_for_degrees(deg: float) -> int:
    """期望镜头转角换算为水平拖动像素；正数 = 镜头向右/触点向右。"""
    if deg == 0.0:
        return 0
    magnitude = abs(deg) / DRAG_SLOPE + DRAG_DEAD_PX
    magnitude = max(float(MIN_DRAG_PX), min(float(MAX_DRAG_PX), magnitude))
    return int(round(magnitude if deg > 0 else -magnitude))


def facing_error_deg(marker_screen_x: float) -> float:
    """目标屏幕 x 与画面中心的偏航误差；正数表示应向右转。"""
    return (marker_screen_x - CENTER_X) / MARKER_PX_PER_DEG
