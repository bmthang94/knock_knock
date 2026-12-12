"""点击前门：每次点击前重新观察，先禁消费/错人/禁画面，再允许端口点击。"""
from __future__ import annotations

from dataclasses import dataclass

from ..trust.decisions import OcrItem
from ..trust.textnorm import contains
from .errors import ReasonCode
from .observer import QuestObservation, build_observation
from .ports import QuestPorts
from .screens import QuestScreen, choice_options, classify

CONSUME_KEYWORDS: tuple[str, ...] = (
    '次数',
    '¥',
    '购买',
    '充值',
    '支付',
    '付款',
    '礼包',
    '月卡',
    '商城',
)

_FORBIDDEN_MARKERS: tuple[str, ...] = (
    '充值中心',
    '支付订单',
    '商城',
    '调频记录',
    '战斗结算',
    '战斗',
    '小游戏',
    '迷你游戏',
    '抽卡',
    '调频',
)


@dataclass(frozen=True)
class ClickExpectation:
    """一次点击前必须具备的画面、目标文字和允许姓名。"""

    screen: QuestScreen
    target_text: str | None
    full_names: tuple[str, ...]


def _guarded_text_area(item: OcrItem) -> bool:
    """确认框中央区和卡片右栏；普通对话底部文字不算消费证据。"""
    in_center_modal = 450 <= item.x <= 1450 and 250 <= item.y <= 800
    in_card_right = 950 <= item.x <= 1900 and 180 <= item.y <= 820
    return in_center_modal or in_card_right


def _target_visible(observation: QuestObservation, target_text: str | None, screen: QuestScreen) -> bool:
    if target_text is None or not target_text:
        return True
    candidates = list(observation.items)
    if screen is QuestScreen.CHOICE:
        candidates.extend(choice_options(observation))
    return any(contains(item.text, target_text) for item in candidates)


def _screen_forbidden(observation: QuestObservation, screen: QuestScreen) -> bool:
    if screen == QuestScreen.UNKNOWN:
        return True
    ui_items = [item for item in observation.items if _guarded_text_area(item)]
    return any(
        contains(item.text, marker)
        for item in ui_items
        for marker in _FORBIDDEN_MARKERS
    )


def deny_click(observation: QuestObservation, expect: ClickExpectation) -> ReasonCode | None:
    """纯函数门禁；返回 None 才允许点击。"""
    screen, _ = classify(observation)

    for item in observation.items:
        if not _guarded_text_area(item):
            continue
        if any(contains(item.text, keyword) for keyword in CONSUME_KEYWORDS):
            return ReasonCode.CONSUME_TEXT

    if screen != expect.screen or _screen_forbidden(observation, screen):
        return ReasonCode.FORBIDDEN_SCREEN

    if not _target_visible(observation, expect.target_text, screen):
        return ReasonCode.FORBIDDEN_SCREEN

    if screen == QuestScreen.INVITE_CONFIRM:
        if not any(
            contains(item.text, name)
            for item in observation.items
            for name in expect.full_names
        ):
            return ReasonCode.CONFIRM_NAME_MISMATCH
    if screen == QuestScreen.EXIT_CONFIRM:
        if not any(
            contains(item.text, name)
            for item in observation.items
            for name in expect.full_names
        ):
            return ReasonCode.EXIT_NAME_MISMATCH
    return None


def gated_click(
    ports: QuestPorts,
    expect: ClickExpectation,
    x: int,
    y: int,
    wait: float = 0.0,
    hold_s: float | None = None,
) -> ReasonCode | None:
    """点击前重新截图/OCR/分类；被门禁拒绝或端口失败时绝不视为成功。

    hold_s 不为 None 时发按住输入（ports.hold），门禁语义与点击完全一致。
    """
    if ports.screenshot is None or ports.ocr is None:
        return ReasonCode.INPUT_FAILED
    use_hold = hold_s is not None
    if use_hold and ports.hold is None:
        return ReasonCode.INPUT_FAILED
    if not use_hold and ports.click is None:
        return ReasonCode.INPUT_FAILED
    frame = ports.screenshot()
    ocr_result = ports.ocr(frame, None)
    observation = build_observation(frame, ocr_result)
    denied = deny_click(observation, expect)
    if denied is not None:
        return denied
    if use_hold:
        assert ports.hold is not None and hold_s is not None
        if not ports.hold(x, y, hold_s):
            return ReasonCode.INPUT_FAILED
        return None
    assert ports.click is not None
    if not ports.click(x, y, wait):
        return ReasonCode.INPUT_FAILED
    return None
