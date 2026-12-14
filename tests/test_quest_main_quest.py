from dataclasses import replace
from itertools import chain, repeat
from pathlib import Path

import cv2
import numpy as np
import pytest

from knock_knock_mac.quest.focus import FocusState, label_has_arrows
from knock_knock_mac.quest.minimap import MarkerStyle, as_minimap, find_marker
from knock_knock_mac.quest.navigator import NavConfig, Navigator, NavStatus
from knock_knock_mac.quest.ports import QuestPorts
from knock_knock_mac.quest.profiles import QuestContactName, QuestProfile, QuestSource
from knock_knock_mac.quest.screens import QuestScreen
from knock_knock_mac.trust.decisions import OcrItem

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
NAME = '\u6bd4\u5229'
ANCHOR = f'\u548c{NAME}\u4ea4\u8c08'


def read_frame(name: str) -> np.ndarray:
    frame = cv2.imread(str(FIXTURES / 'main_quest' / f'{name}.png'))
    assert frame is not None
    return frame


@pytest.mark.parametrize(('name', 'x', 'y'), [
    ('pre_pulse', 118, 85),
    ('plain', 115, 100),
    ('pinned', 113, 110),
    ('pinned_later', 116, 112),
])
def test_main_quest_marker_reuses_minimap_coordinates(name, x, y) -> None:
    frame = read_frame(name)
    assert find_marker(frame) is None
    marker = find_marker(frame, style=MarkerStyle.MAIN_QUEST)
    assert marker is not None and marker.kind == 'inside'
    assert (marker.x, marker.y) == pytest.approx((x, y), abs=3)
    assert find_marker(as_minimap(frame), style=MarkerStyle.MAIN_QUEST) == marker


def test_main_quest_marker_at_edge() -> None:
    mini = as_minimap(read_frame('pre_pulse'))
    shifted = cv2.warpAffine(mini, np.float32([[1, 0, -85], [0, 1, 0]]), (201, 201))
    marker = find_marker(shifted, style=MarkerStyle.MAIN_QUEST)
    assert marker is not None and marker.kind == 'edge'
    assert (marker.x, marker.y) == pytest.approx((33, 85), abs=3)


def test_orange_shop_marker_is_not_a_main_quest_marker() -> None:
    assert find_marker(read_frame('shop_minimap'), style=MarkerStyle.MAIN_QUEST) is None


@pytest.mark.parametrize(('name', 'default'), [
    ('arrows_dim', FocusState.AMBIGUOUS),
    ('arrows_bright', FocusState.ARROWS),
])
def test_arrow_pair_positive_on_saved_frames(name, default) -> None:
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    frame[278:322, 810:1190] = read_frame(name)
    items = [OcrItem(NAME, 1000, 300)]
    assert label_has_arrows(frame, items, (NAME,)) is default
    assert label_has_arrows(frame, items, (NAME,), allow_dim_arrow=True) is FocusState.ARROWS


@pytest.mark.parametrize(('name', 'item', 'expected'), [
    ('plain', OcrItem(NAME, 1245, 216), FocusState.PLAIN),
    ('pinned', OcrItem(NAME, 1268, 243), FocusState.PLAIN),
    ('plain', OcrItem(NAME, 350, 190), FocusState.ABSENT),
])
def test_plain_and_tracker_text_are_not_arrows(name, item, expected) -> None:
    assert label_has_arrows(
        read_frame(name), [item], (NAME,), allow_dim_arrow=True,
    ) is expected


def test_shop_text_is_not_a_nameplate() -> None:
    frame = cv2.imread(str(FIXTURES / 'focus' / 'ben_nameplate_arrows_masked.png'))
    assert frame is not None
    assert label_has_arrows(
        frame, [OcrItem('\u672c\u6708\u4e0a\u65b0', 1198, 382)], ('\u672c',), allow_dim_arrow=True,
    ) is FocusState.ABSENT


def test_story_navigator_replays_a_pulse_on_plain_world() -> None:
    pre, after = read_frame('pre_pulse'), read_frame('post_pulse')
    npc = QuestContactName(NAME, QuestSource.OBSERVED, 'saved main-quest footage')
    profile = QuestProfile(
        character_id='story_npc', event_id='story_visit', contact_names=(npc,), full_names=(npc,),
        card_title='Story visit', meet_tracker_anchors=(ANCHOR,), arrival_intertitles=(), steps=(),
        exit_confirm_patterns=(),
    )

    def replay(config):
        frames = chain((read_frame('start'), pre, pre, pre), repeat(after))
        inputs = []

        def joystick(*args):
            inputs.append(args)
            return True

        ports = QuestPorts(
            screenshot=lambda: next(frames),
            ocr=lambda frame, rect: [OcrItem(ANCHOR, 170, 194)],
            joystick=joystick,
            is_stopped=lambda: False,
            sleep=lambda seconds: None,
        )
        return Navigator(ports, config).navigate(profile), inputs

    base = NavConfig(max_pulses=1, lost_rounds=2)
    result, inputs = replay(base)
    assert result.status is NavStatus.UNSAFE_SCREEN and not inputs
    plain = replace(base, allowed_world_screens=(QuestScreen.WORLD_PLAIN,))
    result, inputs = replay(plain)
    assert result.status is NavStatus.LOST_TARGET and result.note == 'marker_absent' and not inputs
    result, inputs = replay(replace(plain, marker_style=MarkerStyle.MAIN_QUEST, allow_dim_focus_arrow=True))
    assert result.status is NavStatus.TIMEOUT_NAV and result.note == 'limit'
    assert result.pulses == len(inputs) == 1
    assert result.log[0]['kind'] == 'face'
    assert result.log[0]['b'] is not None
