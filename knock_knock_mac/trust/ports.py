"""信赖邀约的「端口」：所有需要实机证据的能力，都以可注入依赖表达。

未注入的能力不可用，依赖它们的动作按缺失证据处理。
光映广场的 PlayCover 识别由调用方启用专用适配器。

这里没有任何探测器/识别器实现 —— 只有类型约定。实机标定完成后由调用方注入。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from .decisions import ScheduleEntry, ScheduleObservation, ScreenRecognizer
from .ocr_observer import EncounterRegions


class PeriodState(str, Enum):
    """时段按钮状态。DISABLED 的时段绝不能点。"""

    DISABLED = 'disabled'
    ENABLED = 'enabled'
    SELECTED = 'selected'


@dataclass(frozen=True)
class PeriodButton:
    """一个时段按钮的实机证据：文字 + 位置 + 状态。全部由注入方读出。"""

    label: str
    x: int
    y: int
    state: PeriodState


@dataclass
class TrustPorts:
    """信赖流程的外部能力注入口。"""

    # 读当前帧的日程页观察（不导航，只看当前画面）；None = 日程读不出
    read_schedule: Callable[[Any], 'ScheduleObservation | None'] | None = None
    # 画面身份识别器（每帧重问）；None = 身份永远未知
    screen_recognizer: ScreenRecognizer | None = None
    # 赴约对话的 OCR 区域几何；None = 观察失败关闭
    encounter_regions: EncounterRegions | None = None
    # ADVANCE 推进对话的点击点；None = 不能 ADVANCE
    advance_point: tuple[int, int] | None = None
    # 赴约时间闸门（游戏时钟/约定时间证据）：entry -> 是否该出发；None = 不出门
    travel_gate: Callable[[ScheduleEntry], bool] | None = None
    # 导航到日程页（邀约结果核对用）；None = 不会导航，核对失败关闭
    open_schedule: Callable[[], bool] | None = None
    # 读时段面板的按钮列表（文字+位置+选中态）；None = 时段证据缺失，绝不点
    period_buttons: Callable[[Any], 'list[PeriodButton]'] | None = None
    # PlayCover calibration for the supported Ben Schedule route.
    playcover_ben_route: bool = False


# 赴约对话循环两次观察之间的等待秒数（实机 sleep 用；测试注入空操作不走它）
TRUST_LOOP_WAIT = 0.5
