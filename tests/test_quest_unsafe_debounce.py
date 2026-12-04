"""非世界画面复核：瞬时 HUD 动画/误识别不能立刻停，强对话证据仍立即停。"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import cv2

from knock_knock_mac.quest.navigator import NavConfig, Navigator, NavStatus
from knock_knock_mac.quest.observer import QuestObservation, build_observation
from knock_knock_mac.quest.screens import QuestScreen, classify
from knock_knock_mac.trust.decisions import OcrItem
from tests.sim_world import SimWorld
from tests.test_quest_navigator import profile


def test_remiel_world_controls_do_not_turn_accompany_hud_into_dialogue() -> None:
    """2026-12-04 Remiel frame：右下双箭头按钮曾误配 dialogue arrow；动画 NE  logo不参与分类。"""
    path = Path(__file__).parent / 'fixtures' / 'quest' / 'observer' / 'remiel_world_accompany_masked.png'
    frame = cv2.imread(str(path))
    assert frame is not None
    obs = build_observation(frame, (OcrItem('邀约同行', 500, 92), OcrItem('和蕾米埃尔在厄匹斯港见面', 240, 190), OcrItem('M', 700, 880)))
    assert obs.continue_arrow is not None  # fixture 确实含有误配源；分类不能因此变成 dialogue
    screen, _ = classify(obs)
    assert screen is QuestScreen.WORLD_COMPANION


def unknown_observation() -> QuestObservation:
    return QuestObservation(
        items=(), option_icon_rows=(), continue_arrow=None,
        tracker_text=None, toast_text=None, hud_accompany=False,
    )


def strong_dialogue_observation() -> QuestObservation:
    return QuestObservation(
        items=(OcrItem('……', 700, 880),), option_icon_rows=(), continue_arrow=(1500, 930),
        tracker_text=None, toast_text=None, hud_accompany=False,
    )


def test_flaky_unknown_first_frame_is_debounced_and_navigation_continues() -> None:
    world = SimWorld(npc_x=80.0)
    calls = {'n': 0}
    real_observe = world.observe

    def flaky(frame):
        calls['n'] += 1
        if calls['n'] == 1:
            return unknown_observation()
        return real_observe(frame)

    result = Navigator(world.ports(), NavConfig(), replace(world.sensors(), observe=flaky)).navigate(profile())
    assert result.status is NavStatus.FOCUSED
    assert calls['n'] >= 2


def test_persistent_unknown_nonworld_stops_after_three_looks() -> None:
    world = SimWorld(npc_x=80.0)
    screenshots = {'n': 0}
    real_shot = world.screenshot

    def shot():
        screenshots['n'] += 1
        return real_shot()

    ports = world.ports()
    ports.screenshot = shot
    result = Navigator(ports, NavConfig(), replace(world.sensors(), observe=lambda frame: unknown_observation())).navigate(profile())
    assert result.status is NavStatus.UNSAFE_SCREEN
    assert result.note == QuestScreen.UNKNOWN.value
    assert screenshots['n'] == 3


def test_strong_dialogue_signal_stops_immediately_without_debounce() -> None:
    world = SimWorld(npc_x=80.0)
    screenshots = {'n': 0}
    real_shot = world.screenshot

    def shot():
        screenshots['n'] += 1
        return real_shot()

    ports = world.ports()
    ports.screenshot = shot
    result = Navigator(ports, NavConfig(), replace(world.sensors(), observe=lambda frame: strong_dialogue_observation())).navigate(profile())
    assert result.status is NavStatus.UNSAFE_SCREEN
    assert result.note == QuestScreen.DIALOGUE.value
    assert screenshots['n'] == 1
