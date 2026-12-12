"""游戏时钟 Stage 1 的离线测试。"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from knock_knock_mac.quest.clock import (
    ChangeAction,
    Period,
    plan_change,
    read_hud,
    read_switch_screen,
)
from knock_knock_mac.quest.observer import build_observation

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest' / 'clock'


def load_observation(name: str):
    data = json.loads((FIXTURES / name).read_text(encoding='utf-8'))
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    return build_observation(frame, data)


def test_switch_screen_fixture_is_recognized() -> None:
    screen = read_switch_screen(load_observation('switch_mode_afternoon_ocr.json'))
    assert screen is not None
    assert screen.current_period is Period.AFTERNOON
    assert screen.location_text == 'HIA俱乐部[下午]'
    assert len(screen.tiles) == 4
    assert [(tile.label, tile.x, tile.y, tile.next_day) for tile in screen.tiles] == [
        ('次日上午', 797, 832, True),
        ('下午', 1030, 832, False),
        ('夜晚', 1262, 832, False),
        ('凌晨', 1494, 832, False),
    ]
    assert screen.adjust_xy == (961, 920)
    assert screen.adjust_enabled is None


def test_hud_fixture_parses_weekday_and_meridiem_only() -> None:
    hud = read_hud(load_observation('hud_world_afternoon_ocr.json'))
    assert hud.weekday == '星期二'
    assert hud.meridiem == 'PM'
    assert not hasattr(hud, 'period')


def test_hud_and_switch_screen_are_not_confused() -> None:
    assert read_switch_screen(load_observation('hud_world_afternoon_ocr.json')) is None
    switch_hud = read_hud(load_observation('switch_mode_afternoon_ocr.json'))
    assert switch_hud.weekday is None
    assert switch_hud.meridiem == 'PM'


def test_plan_change_cases() -> None:
    assert plan_change(Period.AFTERNOON, [Period.AFTERNOON]).action is ChangeAction.NOOP
    plan = plan_change(Period.NIGHT, [Period.MORNING, Period.DAWN])
    assert plan.action is ChangeAction.CHANGE
    assert plan.target is Period.MORNING
    assert plan.day_effect_known is False
    unknown = plan_change(None, [Period.MORNING])
    assert unknown.action is ChangeAction.UNKNOWN
    assert unknown.target is None
    assert plan_change(Period.NIGHT, []).action is ChangeAction.NOOP


def test_garbage_ocr_is_not_switch_screen() -> None:
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    observation = build_observation(frame, {'ocr': [{'text': '无关文字', 'x': 100, 'y': 100}]})
    assert read_switch_screen(observation) is None


def test_fixtures_have_no_uid_like_long_digit_strings() -> None:
    for path in FIXTURES.glob('*_ocr.json'):
        assert not re.search(r'\d{9,}', path.read_text(encoding='utf-8')), path.name


def test_clock_module_has_no_click_or_port_calls() -> None:
    source = Path('knock_knock_mac/quest/clock.py').read_text(encoding='utf-8')
    forbidden = ('ports.click', '.click(', 'QuestPorts', 'touch_drag', 'key_tap')
    assert all(word not in source for word in forbidden)
