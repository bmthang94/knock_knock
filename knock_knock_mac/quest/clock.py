"""游戏内时钟的纯感知与计划：只读 OCR 观察，不点击、不接线。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

from ..trust.textnorm import contains, equals, normalize
from .observer import QuestObservation

# 2026-12-04 实测：世界 HUD 的时段按钮位置。Stage 1 只记录，尚无任何点击代码使用。
HUD_CLOCK_ICON: tuple[int, int] = (396, 92)
# 2026-12-04 实测：时段选择界面的返回按钮位置。Stage 1 只记录，尚无任何点击代码使用。
SWITCH_BACK_POINT: tuple[int, int] = (116, 55)

_WEEKDAY_RE = re.compile(r'星期[一二三四五六日天]')
_MERIDIEM_RE = re.compile(r'\b(AM|PM)\b', re.IGNORECASE)
_BRACKET_RE = re.compile(r'\[([^\[\]]+)\]')

class Period(str, Enum):
    """游戏内四个时段。未知时段不放进枚举，统一用 None 表示，避免猜测。"""

    MORNING = '上午'
    AFTERNOON = '下午'
    NIGHT = '夜晚'
    DAWN = '凌晨'

class ChangeAction(str, Enum):
    """Stage 1 只产出计划；CHANGE 不代表已经可以执行。"""

    NOOP = 'noop'
    CHANGE = 'change'
    UNKNOWN = 'unknown'

@dataclass(frozen=True)
class PeriodTile:
    """时段选择界面的一块时段磁贴；坐标来自 OCR 中心点。"""

    period: Period
    label: str
    x: int
    y: int
    next_day: bool

@dataclass(frozen=True)
class SwitchScreen:
    """时段选择界面的纯观察结果。adjust_enabled 的视觉状态尚未验证。"""

    current_period: Period | None
    location_text: str | None
    tiles: tuple[PeriodTile, ...]
    adjust_xy: tuple[int, int] | None
    adjust_enabled: bool | None = None

@dataclass(frozen=True)
class HudClock:
    """世界 HUD 的纯时钟文字；AM/PM 不能推出四时段，所以不填 Period。"""

    weekday: str | None
    meridiem: str | None

@dataclass(frozen=True)
class ChangePlan:
    """换时段计划。day_effect_known 在 Stage 1 永远是 False。"""

    action: ChangeAction
    target: Period | None
    day_effect_known: bool
    reason: str

def _period_from_label(text: str) -> Period | None:
    key = normalize(text)
    for period in Period:
        if key == normalize(period.value):
            return period
    return None

def _tile_from_label(item_text: str, x: int, y: int) -> PeriodTile | None:
    key = normalize(item_text)
    for period in Period:
        base = normalize(period.value)
        if key == base:
            return PeriodTile(period, item_text, x, y, False)
        if key == normalize('次日') + base:
            return PeriodTile(period, item_text, x, y, True)
    return None


def period_from_location_text(text: str | None) -> str | None:
    """从地点行方括号读取时段原文；没有方括号或不是四时段返回 None。"""
    if not text:
        return None
    match = _BRACKET_RE.search(text)
    if match is None:
        return None
    value = normalize(match.group(1))
    return value if value in {normalize(period.value) for period in Period} else None

def read_switch_screen(observation: QuestObservation) -> SwitchScreen | None:
    """识别时段选择界面；三个页签都在场才承认，当前时段只信地点行方括号。"""
    items = observation.items
    if not all(any(equals(item.text, tab) for item in items) for tab in ('时段选择', '角色选择', '绳匠时装')):
        return None
    location_text: str | None = None
    current: Period | None = None
    for item in items:
        match = _BRACKET_RE.search(item.text)
        if match:
            location_text = item.text
            current = _period_from_label(match.group(1))
            break
    tiles: list[PeriodTile] = []
    for item in items:
        tile = _tile_from_label(item.text, item.x, item.y)
        if tile is not None:
            tiles.append(tile)
    adjust = next((item for item in items if equals(item.text, '调整时段')), None)
    return SwitchScreen(
        current_period=current,
        location_text=location_text,
        tiles=tuple(tiles),
        adjust_xy=(adjust.x, adjust.y) if adjust is not None else None,
        adjust_enabled=None,
    )

def read_hud(observation: QuestObservation) -> HudClock:
    """读取世界 HUD 的星期和 AM/PM；仅 AM/PM 不足以判断上午/下午/夜晚/凌晨。"""
    weekday: str | None = None
    meridiem: str | None = None
    for item in observation.items:
        if weekday is None:
            match = _WEEKDAY_RE.search(item.text)
            if match:
                weekday = match.group(0)
        if meridiem is None:
            match = _MERIDIEM_RE.search(item.text)
            if match and contains(item.text, 'New Eridu'):
                meridiem = match.group(1).upper()
    return HudClock(weekday, meridiem)

def plan_change(current: Period | None, required: Sequence[Period]) -> ChangePlan:
    """给出是否应换时段的计划；绝不猜测未知当前时段，也不声称知道跨日效果。"""
    if not required:
        return ChangePlan(ChangeAction.NOOP, None, False, '没有必需时段')
    if current is None:
        return ChangePlan(ChangeAction.UNKNOWN, None, False, '当前时段未知，不能猜测')
    if current in required:
        return ChangePlan(ChangeAction.NOOP, current, False, '当前时段已满足要求')
    target = required[0]
    return ChangePlan(ChangeAction.CHANGE, target, False, '当前时段不满足要求；跨日和每日限制影响未验证')
