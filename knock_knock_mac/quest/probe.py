"""同伴感知探针：只截屏/OCR/测量，绝不点击或推摇杆。"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .errors import ReasonCode
from .minimap import camera_heading, find_marker
from .observer import build_observation
from .ports import QuestPorts
from .screens import classify
from .shift import agree, classify_move, measure


def run_probe(
    ports: QuestPorts,
    *,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
    interval_s: float = 1.0,
    max_seconds: float = 300.0,
) -> ReasonCode:
    """按固定间隔观察画面，输出 probe 事件；超时 DRY_RUN，用户停止 USER_STOP。"""
    if ports.screenshot is None or ports.ocr is None or ports.sleep is None or ports.is_stopped is None:
        return ReasonCode.DRY_RUN

    start = ports.now() if ports.now is not None else None
    elapsed = 0.0
    previous: Any = None
    count = 0

    while elapsed < max_seconds:
        if ports.is_stopped():
            return ReasonCode.USER_STOP
        frame = ports.screenshot()
        observation = build_observation(frame, ports.ocr(frame, None))
        screen, _ = classify(observation)

        shift_data: dict[str, Any] | None = None
        if previous is not None:
            try:
                delta = measure(previous, frame)
                shift_data = {
                    'dx': delta.dx,
                    'dy': delta.dy,
                    'response': delta.response,
                    'agree': agree(delta),
                    'state': classify_move(delta).value,
                }
            except ValueError:
                shift_data = None
        heading = camera_heading(frame)
        marker = find_marker(frame)
        marker_data = None if marker is None else {
            'x': marker.x,
            'y': marker.y,
            'kind': marker.kind,
        }
        count += 1
        if on_event is not None:
            on_event('probe', {
                'n': count,
                't': elapsed,
                'screen': screen.value,
                'heading': heading,
                'marker': marker_data,
                'shift': shift_data,
            })
        previous = frame
        ports.sleep(interval_s)
        if ports.now is not None and start is not None:
            elapsed = ports.now() - start
        else:
            elapsed += interval_s
        if ports.is_stopped():
            return ReasonCode.USER_STOP
    return ReasonCode.DRY_RUN
