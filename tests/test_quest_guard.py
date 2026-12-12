"""点击前门测试：消费文字、错名、未知画面和端口失败全部失败关闭。"""
from __future__ import annotations

import numpy as np

from knock_knock_mac.quest.guard import ClickExpectation, deny_click, gated_click
from knock_knock_mac.quest.errors import ReasonCode
from knock_knock_mac.quest.observer import QuestObservation
from knock_knock_mac.quest.ports import QuestPorts
from knock_knock_mac.quest.screens import QuestScreen
from knock_knock_mac.trust.decisions import OcrItem


def item(text: str, x: int, y: int) -> OcrItem:
    return OcrItem(text=text, x=x, y=y)


def obs(items: tuple[OcrItem, ...], arrow: tuple[int, int] | None = None) -> QuestObservation:
    return QuestObservation(items, (), arrow, None, None, False)


def card_items(extra: OcrItem | None = None) -> tuple[OcrItem, ...]:
    items = [
        item('knock knock', 350, 138),
        item('赴约对象：', 1150, 530),
        item('开始邀约同行', 1150, 749),
    ]
    if extra is not None:
        items.append(extra)
    return tuple(items)


def test_consume_count_and_yen_are_denied_in_card_area() -> None:
    expect = ClickExpectation(QuestScreen.CARD, '开始邀约同行', ('卢西娅·艾洛温',))
    for text in ('剩余次数 1', '¥ 6'):
        assert deny_click(obs(card_items(item(text, 1150, 500))), expect) == ReasonCode.CONSUME_TEXT


def test_dialogue_containing_consume_keyword_is_not_blocked() -> None:
    observation = obs((item('这句话提到次数但不是按钮', 900, 880),), arrow=(1539, 979))
    expect = ClickExpectation(QuestScreen.DIALOGUE, None, ('卢西娅·艾洛温',))
    assert deny_click(observation, expect) is None


def test_unknown_screen_denied() -> None:
    expect = ClickExpectation(QuestScreen.UNKNOWN, None, ('卢西娅·艾洛温',))
    assert deny_click(obs(()), expect) == ReasonCode.FORBIDDEN_SCREEN


def test_screen_mismatch_denied() -> None:
    expect = ClickExpectation(QuestScreen.CONTACT_LIST, None, ('卢西娅·艾洛温',))
    assert deny_click(obs(card_items()), expect) == ReasonCode.FORBIDDEN_SCREEN


def test_confirm_name_mismatch() -> None:
    observation = obs((
        item('是否向陌生人发出邀约同行？', 950, 500),
        item('确认', 1150, 650),
    ))
    expect = ClickExpectation(QuestScreen.INVITE_CONFIRM, '确认', ('卢西娅·艾洛温',))
    assert deny_click(observation, expect) == ReasonCode.CONFIRM_NAME_MISMATCH


def test_exit_name_mismatch() -> None:
    observation = obs((
        item('是否结束与陌生人的同行邀约？', 950, 500),
        item('确认', 1150, 650),
    ))
    expect = ClickExpectation(QuestScreen.EXIT_CONFIRM, '确认', ('卢西娅·艾洛温',))
    assert deny_click(observation, expect) == ReasonCode.EXIT_NAME_MISMATCH


def test_correct_names_pass() -> None:
    invite = obs((
        item('是否向卢西娅·艾洛温发出邀约同行？', 950, 500),
        item('确认', 1150, 650),
    ))
    invite_expect = ClickExpectation(QuestScreen.INVITE_CONFIRM, '确认', ('卢西娅·艾洛温',))
    assert deny_click(invite, invite_expect) is None
    exit_obs = obs((
        item('是否结束与卢西娅·艾洛温的同行邀约？', 950, 500),
        item('确认', 1150, 650),
    ))
    exit_expect = ClickExpectation(QuestScreen.EXIT_CONFIRM, '确认', ('卢西娅·艾洛温',))
    assert deny_click(exit_obs, exit_expect) is None


class FakePorts:
    def __init__(self, ocr_items: list[OcrItem], click_result: bool = True) -> None:
        self.ocr_items = ocr_items
        self.click_result = click_result
        self.clicks: list[tuple[int, int, float]] = []
        self.ports = QuestPorts(
            screenshot=lambda: np.zeros((1080, 1920, 3), dtype=np.uint8),
            ocr=lambda frame, rect=None: list(self.ocr_items),
            click=self.click,
        )

    def click(self, x: int, y: int, wait: float = 0.0) -> bool:
        self.clicks.append((x, y, wait))
        return self.click_result


def test_gated_click_denied_never_calls_port_click() -> None:
    fake = FakePorts(list(card_items(item('剩余次数 1', 1150, 500))))
    expect = ClickExpectation(QuestScreen.CARD, '开始邀约同行', ('卢西娅·艾洛温',))
    assert gated_click(fake.ports, expect, 1150, 749) == ReasonCode.CONSUME_TEXT
    assert fake.clicks == []


def test_gated_click_success_calls_port() -> None:
    fake = FakePorts(list(card_items()))
    expect = ClickExpectation(QuestScreen.CARD, '开始邀约同行', ('卢西娅·艾洛温',))
    assert gated_click(fake.ports, expect, 1150, 749, 0.2) is None
    assert fake.clicks == [(1150, 749, 0.2)]


def test_gated_click_false_is_input_failed() -> None:
    fake = FakePorts(list(card_items()), click_result=False)
    expect = ClickExpectation(QuestScreen.CARD, '开始邀约同行', ('卢西娅·艾洛温',))
    assert gated_click(fake.ports, expect, 1150, 749) == ReasonCode.INPUT_FAILED


def test_missing_port_is_input_failed() -> None:
    expect = ClickExpectation(QuestScreen.CARD, '开始邀约同行', ('卢西娅·艾洛温',))
    assert gated_click(QuestPorts(), expect, 1, 1) == ReasonCode.INPUT_FAILED


def test_exit_panel_click_not_blocked_by_missing_name() -> None:
    """退出同行面板上没有角色名；只有确认框才校验名字。"""
    import json
    from pathlib import Path

    data = json.loads((Path(__file__).parent / 'fixtures/quest/ocr/nangong/exit_after_exit_click.json').read_text(encoding='utf-8'))
    items = tuple(OcrItem(text=o['text'], x=o['x'], y=o['y']) for o in data['ocr_texts'])
    expect = ClickExpectation(QuestScreen.EXIT_PANEL, '退出同行', ('南宫羽',))
    assert deny_click(obs(items), expect) is None
