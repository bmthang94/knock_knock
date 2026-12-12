"""同伴任务实机端口适配器：把 app/controller 能力收成 QuestPorts。

这里只做最后一层安全包装：暂停/停止时绝不发输入；摇杆每次重新确认仍是
同行大世界画面。点击消费/错人之类语义门禁仍由 guard.gated_click 负责。
"""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from .navigator import NavConfig
from .observer import build_observation
from .ports import QuestPorts
from .screens import QuestScreen, classify


def make_quest_ports(
    *,
    screenshot: Callable[[], Any],
    ocr: Callable[..., Any],
    controller: Any,
    is_stopped: Callable[[], bool],
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], float] = time.monotonic,
    make_point: Callable[[int, int], Any],
    joy_center: tuple[float, float] | None = None,
    pc_alt_for: Callable[[int, int], bool] | None = None,
    joystick_screens: tuple[QuestScreen, ...] = (QuestScreen.WORLD_COMPANION,),
) -> QuestPorts:
    """组装同伴任务端口。不 import 一条龙类型，Point 工厂由调用方传入。"""
    center = joy_center if joy_center is not None else NavConfig().joy_center

    def click(x: int, y: int, wait: float = 0.0) -> bool:
        """端口点击；用户暂停/停止时 fail-closed。"""
        if is_stopped():
            return False
        pc_alt = bool(pc_alt_for(x, y)) if pc_alt_for is not None else False
        ok = bool(controller.click(make_point(x, y), pc_alt=pc_alt))
        if ok and wait > 0:
            sleep(wait)
        return ok

    def hold(x: int, y: int, seconds: float) -> bool:
        """按住不动若干秒；暂停/停止时 fail-closed；秒数钳制在 (0.2, 3.0]。"""
        if is_stopped():
            return False
        seconds = max(0.2, min(3.0, float(seconds)))
        pc_alt = bool(pc_alt_for(x, y)) if pc_alt_for is not None else False
        try:
            return bool(controller.click(make_point(x, y), press_time=seconds, pc_alt=pc_alt))
        except Exception:
            return False

    def camera_drag(dx: int) -> bool:
        """镜头拖动端口；暂停/停止时 fail-closed。使用 controller.drag_to(duration=0.2)。"""
        if is_stopped() or dx == 0 or not hasattr(controller, 'drag_to'):
            return False
        start = make_point(960, 459)
        end = make_point(960 + int(dx), 459)
        try:
            controller.drag_to(end, start=start, duration=0.2)
        except Exception:
            return False
        return True

    def joystick(x2: float, y2: float, move_time: float, hold_time: float) -> bool:
        """发摇杆前重新观察；不在允许的大世界画面集合里就不发输入。"""
        if is_stopped():
            return False
        frame = screenshot()
        if frame is None or getattr(frame, 'size', 0) == 0:
            return False
        observation = build_observation(frame, ocr(frame, None))
        screen, _ = classify(observation)
        if screen not in joystick_screens:
            return False
        start = make_point(round(center[0]), round(center[1]))
        end = make_point(round(x2), round(y2))
        return bool(controller.touch_drag_hold(start, end, move_time, hold_time))

    return QuestPorts(
        screenshot=screenshot,
        ocr=ocr,
        click=click,
        hold=hold,
        joystick=joystick,
        camera_drag=camera_drag,
        sleep=sleep,
        is_stopped=is_stopped,
        now=now,
    )
