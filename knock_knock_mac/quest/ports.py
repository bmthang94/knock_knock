"""同伴任务外部能力端口：缺省 None 表示能力不存在，调用方必须失败关闭。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class QuestPorts:
    """可注入的实机能力。坐标全是 1920×1080 全图坐标，frame 是 BGR 图。"""

    screenshot: Callable[[], Any] | None = None
    ocr: Callable[..., Any] | None = None  # ocr(frame, rect=None)，rect 是 (x1,y1,x2,y2)
    click: Callable[[int, int, float], bool] | None = None
    hold: Callable[[int, int, float], bool] | None = None  # hold(x, y, seconds) press-and-hold
    joystick: Callable[[float, float, float, float], bool] | None = None
    camera_drag: Callable[[int], bool] | None = None
    sleep: Callable[[float], None] | None = None
    is_stopped: Callable[[], bool] | None = None
    now: Callable[[], float] | None = None
    # Navigator 在下一次输入前写入的轻量上下文；包装层共享同一 dict，不扩展端口调用签名。
    input_context: dict[str, Any] = field(default_factory=dict)
