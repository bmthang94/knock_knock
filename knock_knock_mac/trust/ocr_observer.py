"""把真实 OCR 结果转成 EncounterObservation 的适配层。失败关闭两道闸：

1. 区域没配齐（regions None / options None / dialogue None）→ 不跑 OCR，直接 unknown。
2. **区域几何不是画面身份**：还必须由调用方注入的 recognizer 对当前帧给出
   ENCOUNTER_DIALOGUE / TERMINAL 证据，否则不跑 OCR，直接 unknown。
   recognizer 每帧重问，绝不缓存。

画面内文字严格按种类切分：
- ENCOUNTER_DIALOGUE：options / prompt_texts / dialogue_visible 按区域填充；
  terminal_texts 恒空（结束证据只认 TERMINAL 画面）。
- TERMINAL：只有 terminal_texts（按结束区）；options/prompt/dialogue 恒空 ——
  结束画面只能完成，绝不能点击或推进。

本模块是通用端口的适配器。光映广场的 PlayCover 专用画面由 lumina 模块提供。

OD 依赖（cv2/one_dragon）全部在使用方注入的 ocr_service 里，本模块保持纯 python 可导入。
坐标区域用 (x1, y1, x2, y2) 全图坐标元组，不依赖 OD 的 Rect 类型。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .decisions import (
    EncounterObservation,
    OcrItem,
    ScreenKind,
    ScreenRecognizer,
)

Rect4 = tuple[int, int, int, int]


@dataclass(frozen=True)
class EncounterRegions:
    """观察用的画面区域配置。options/dialogue 缺一即失败关闭。"""

    options: Rect4 | None
    dialogue: Rect4 | None
    terminal: tuple[Rect4, ...] = ()


def _inside(x: int, y: int, region: Rect4) -> bool:
    return region[0] <= x <= region[2] and region[1] <= y <= region[3]


def _unknown(kind: ScreenKind = ScreenKind.UNKNOWN) -> EncounterObservation:
    return EncounterObservation(
        dialogue_visible=False,
        options=(),
        terminal_texts=(),
        trust_increase_seen=False,
        prompt_texts=(),
        screen_kind=kind,
    )


def observe_encounter(
    ocr_service: Any,
    screen: Any,
    regions: EncounterRegions | None,
    recognizer: ScreenRecognizer | None = None,
) -> EncounterObservation:
    """对一帧画面做一次识别 + OCR，按画面种类和区域拆成对话观察。

    Args:
        ocr_service: OD 的 OcrService（由使用方注入，本模块不导入 OD）。
        screen: 游戏画面（当前帧）。
        regions: 区域配置；不齐 = 失败关闭，不跑 OCR。
        recognizer: 画面身份证据来源；没有或认不出 = 失败关闭，不跑 OCR。

    Returns:
        EncounterObservation；选项中心点为全图坐标。
    """
    if regions is None or regions.options is None or regions.dialogue is None:
        return _unknown()

    evidence = recognizer(screen) if recognizer is not None else None
    if evidence is None:
        return _unknown()
    if evidence.kind not in (ScreenKind.ENCOUNTER_DIALOGUE, ScreenKind.TERMINAL):
        # 证据种类保留在观察里（WORLD/OTHER/UNKNOWN），便于上层诊断
        return _unknown(evidence.kind)

    results = ocr_service.get_ocr_result_list(screen, crop_first=False)

    options: list[OcrItem] = []
    prompt_texts: list[str] = []
    terminal_texts: list[str] = []
    dialogue_visible = False
    is_dialogue = evidence.kind == ScreenKind.ENCOUNTER_DIALOGUE

    for item in results:
        cx, cy = int(item.center.x), int(item.center.y)
        if is_dialogue:
            if _inside(cx, cy, regions.options):
                options.append(OcrItem(text=item.data, x=cx, y=cy))
            if _inside(cx, cy, regions.dialogue):
                prompt_texts.append(item.data)
                dialogue_visible = True
        else:
            if any(_inside(cx, cy, r) for r in regions.terminal):
                terminal_texts.append(item.data)

    return EncounterObservation(
        dialogue_visible=dialogue_visible,
        options=tuple(options),
        terminal_texts=tuple(terminal_texts),
        trust_increase_seen=False,
        prompt_texts=tuple(prompt_texts),
        screen_kind=evidence.kind,
    )
