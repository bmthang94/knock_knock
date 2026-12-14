import math
from dataclasses import replace
from itertools import chain, repeat
from pathlib import Path

import cv2
import numpy as np
import pytest

from knock_knock_mac.quest.focus import (
    FocusState,
    can_click_interact,
    interact_lit,
    interact_lit_score,
    interact_match,
    interact_ready,
    label_has_arrows,
)
from knock_knock_mac.quest.minimap import MarkerStyle, as_minimap, find_marker, marker_stable
from knock_knock_mac.quest.navigator import NavConfig, Navigator, NavSensors, NavStatus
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


def story_profile() -> QuestProfile:
    npc = QuestContactName(NAME, QuestSource.OBSERVED, 'saved main-quest footage')
    return QuestProfile(
        character_id='story_npc', event_id='story_visit', contact_names=(npc,), full_names=(npc,),
        card_title='Story visit', meet_tracker_anchors=(ANCHOR,), arrival_intertitles=(), steps=(),
        exit_confirm_patterns=(),
    )


def test_story_navigator_replays_a_pulse_on_plain_world() -> None:
    pre, after = read_frame('pre_pulse'), read_frame('post_pulse')
    profile = story_profile()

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


def test_ready_pose_dim_pair_needs_opt_in_and_clicks() -> None:
    frame = read_frame('ready_pose')
    items = [OcrItem(NAME, 1166, 220)]
    assert label_has_arrows(frame, items, (NAME,)) is FocusState.AMBIGUOUS
    assert label_has_arrows(frame, items, (NAME,), allow_dim_arrow=True) is FocusState.ARROWS
    assert can_click_interact(frame, [FocusState.ARROWS, FocusState.ARROWS])
    score, cx, cy = interact_match(frame)
    assert score == pytest.approx(0.88036, abs=0.001) and (cx, cy) == (1576, 801)
    marker = find_marker(frame, style=MarkerStyle.MAIN_QUEST)
    assert marker is not None and marker.kind == 'inside'
    assert (marker.x, marker.y) == pytest.approx((116.5, 101.5), abs=1.0)
    assert frame[1010:, 1380:].max() == 0


def replay_ready_pose(focus, config, label_x=1166, **sensor_overrides):
    """Replay the saved focused pose: real frame, real marker/template, scripted focus evidence."""
    frame = read_frame('ready_pose')
    inputs = []
    sleeps = []
    events = []
    items = [OcrItem(ANCHOR, 170, 194), OcrItem(NAME, label_x, 220)]

    def joystick(*args):
        inputs.append(args)
        return True

    def camera_drag(dx):
        inputs.append(('drag', dx))
        return True

    ports = QuestPorts(
        screenshot=lambda: frame,
        ocr=lambda f, rect: list(items),
        joystick=joystick,
        camera_drag=camera_drag,
        is_stopped=lambda: False,
        sleep=lambda seconds: sleeps.append(seconds),
    )
    ports.input_context['_event_sink'] = lambda kind, fields: events.append((kind, fields))
    nav = Navigator(ports, config, NavSensors(focus=focus, **sensor_overrides))
    return nav.navigate(story_profile()), inputs, sleeps, events


def ready_config(**overrides):
    base = {
        'allowed_world_screens': (QuestScreen.WORLD_PLAIN,),
        'marker_style': MarkerStyle.MAIN_QUEST,
        'allow_dim_focus_arrow': True,
        'hold_plausible_focus': True,
        'close_joy_radius': 45.0,
    }
    return NavConfig(**{**base, **overrides})


def focus_states(events):
    return [fields['focus_state'] for kind, fields in events if kind == 'nav_round']


def hold_events(events):
    return [fields for kind, fields in events if kind == 'focus_hold']


def test_ready_pose_hold_confirms_focus_without_input() -> None:
    calls = []

    def focus(frame, items, names):
        calls.append(1)
        # The first normal round reads the frame at the default level (unresolved
        # evidence on the actual capture); later reads allow the dim pair.
        return label_has_arrows(frame, items, names, allow_dim_arrow=len(calls) > 3)

    result, inputs, sleeps, events = replay_ready_pose(focus, ready_config())
    assert result.status is NavStatus.FOCUSED
    assert focus_states(events) == ['ambiguous', 'arrows', 'arrows']
    assert [row['read'] for row in hold_events(events)] == [1, 2]
    assert sleeps.count(0.4) == 2
    assert inputs == []


@pytest.mark.parametrize('state', [FocusState.AMBIGUOUS, FocusState.ARROWS])
def test_ready_pose_unresolved_focus_stops_without_input(state) -> None:
    """Unconfirmed focus evidence never falls back to steering, even for ARROWS
    whose interact template never matches (no effective-plain fallback)."""
    result, inputs, sleeps, events = replay_ready_pose(
        lambda frame, items, names: state,
        ready_config(),
        can_click=lambda frame, states: False,
    )
    assert result.status is NavStatus.FOCUS_EXHAUSTED
    assert result.note == 'focus_unresolved'
    assert [row['read'] for row in hold_events(events)] == [1, 2, 3]
    assert sleeps.count(0.4) == 3
    assert inputs == []


def test_ready_pose_plain_resume_faces_once_with_close_radius() -> None:
    calls = []

    def focus(frame, items, names):
        calls.append(1)
        count = len(calls)
        if count <= 3:
            return label_has_arrows(frame, items, names, allow_dim_arrow=False)
        if count == 4:
            return FocusState.PLAIN
        return FocusState.ARROWS

    result, inputs, _, events = replay_ready_pose(focus, ready_config())
    assert result.status is NavStatus.FOCUSED
    assert focus_states(events)[:2] == ['ambiguous', 'plain']
    face_rows = [row for row in result.log if row['kind'] == 'face']
    assert len(face_rows) == 1
    assert face_rows[0]['radius'] == pytest.approx(45.0)
    assert len(inputs) == 1
    x2, y2 = inputs[0][0], inputs[0][1]
    assert math.hypot(x2 - 381.0, y2 - 779.0) == pytest.approx(45.0, abs=0.5)


@pytest.mark.parametrize(('label_x', 'expected', 'holds'), [
    (1000, NavStatus.FOCUS_EXHAUSTED, 3),
    (1400, NavStatus.LOST_TARGET, 0),
])
def test_ambiguous_hold_requires_close_marker_or_central_plate(label_x, expected, holds) -> None:
    result, inputs, _, events = replay_ready_pose(
        lambda frame, items, names: FocusState.AMBIGUOUS,
        ready_config(),
        label_x=label_x,
        marker=lambda frame: None,
    )
    assert result.status is expected
    assert len(hold_events(events)) == holds
    assert inputs == []


def flicker_marker(name: str):
    frame = cv2.imread(str(FIXTURES / 'main_quest' / 'flicker' / f'{name}.png'))
    assert frame is not None
    return find_marker(frame, style=MarkerStyle.MAIN_QUEST)


@pytest.mark.parametrize(('name', 'x', 'y'), [
    ('dry_0009', 98.5, 92.5),
    ('dry_0012', 100.5, 91.5),
    ('dry_0013', 100.0, 94.0),
    ('dry_0015', 100.0, 94.0),
    ('dry_0016', 101.5, 96.5),
    ('dry_0018', 101.5, 96.5),
    ('dry_0019', 100.0, 94.0),
    ('dry_0021', 100.0, 94.0),
    ('dry_0022', 100.0, 94.0),
    ('move_0006', 104.5, 93.5),
    ('move_0008', 105.5, 97.5),
    ('move_0016', 113.5, 105.5),
    ('move_0052', 98.5, 86.5),
    ('move_0056', 100.5, 88.5),
    ('move_0057', 114.5, 107.5),
    ('move_0058', 114.5, 107.5),
    ('move_0059', 114.5, 107.5),
    ('move_0060', 114.5, 107.5),
    ('move_0061', 114.5, 107.5),
])
def test_main_quest_marker_survives_halo_flicker(name, x, y) -> None:
    marker = flicker_marker(name)
    assert marker is not None and marker.kind == 'inside'
    assert (marker.x, marker.y) == pytest.approx((x, y), abs=3)


@pytest.mark.parametrize(('first', 'second'), [
    ('dry_0012', 'dry_0013'),
    ('dry_0021', 'dry_0022'),
])
def test_flicker_markers_stay_stable_across_frames(first, second) -> None:
    assert marker_stable(flicker_marker(first), flicker_marker(second))


def test_halo_rules_reject_post_dialogue_free_minimap() -> None:
    frame = cv2.imread(str(FIXTURES / 'minimap' / 'extra_nangong_post_dialogue_free_no_marker.png'))
    assert frame is not None
    assert find_marker(frame, style=MarkerStyle.MAIN_QUEST) is None


def test_close_camera_bearing_replays_move_0008() -> None:
    """Saved minimap frame: real marker, real camera heading, real observation.

    The pipeline reads heading 272 with the configured PLAYER_CENTER sampling
    (a default-center single read gives 288); goal bearing 148.27, signed
    error -123.73, drag displacement +244.
    """
    frame = cv2.imread(str(FIXTURES / 'main_quest' / 'flicker' / 'move_0008.png'))
    assert frame is not None
    inputs = []
    drags = []

    def joystick(*args):
        inputs.append(args)
        return True

    def camera_drag(dx):
        drags.append(dx)
        return True

    ports = QuestPorts(
        screenshot=lambda: frame,
        ocr=lambda f, rect: [OcrItem(ANCHOR, 170, 194)],
        joystick=joystick,
        camera_drag=camera_drag,
        is_stopped=lambda: False,
        sleep=lambda seconds: None,
    )
    result = Navigator(
        ports, ready_config(close_camera_bearing_m=2.0, max_rounds=1),
    ).navigate(story_profile())
    assert drags == [244]
    assert inputs == []
    assert result.log[0]['kind'] == 'camera_bearing'


LIT_FRACTION = 0.035


def read_lit_frame(name: str) -> np.ndarray:
    frame = cv2.imread(str(FIXTURES / 'main_quest' / 'lit' / f'{name}.png'))
    assert frame is not None
    return frame


@pytest.mark.parametrize(('name', 'lit'), [
    ('arrival_0008', False),
    ('arrival_0009', False),
    ('arrival_0010', True),
    ('arrival_0011', True),
    ('arrival_0013', True),
    ('arrival_0016', True),
    ('click_0001', True),
    ('click_0002', True),
    ('click_0003', True),
    ('click_0004', True),
    ('click_0005', False),
    ('click_0042', True),
    ('click_0043', True),
    ('click_0046', True),
    ('click_0047', True),
    ('click_0052', False),
    ('click_0053', True),
    ('click_0054', True),
    ('click_0057', True),
    ('click_0058', False),
])
def test_interact_lit_brightness_and_template(name, lit) -> None:
    frame = read_lit_frame(name)
    score = interact_lit_score(frame)
    assert score is not None
    if lit:
        assert score > LIT_FRACTION
        assert interact_lit(frame)
    else:
        # Template-positive unlit samples still fail the brightness gate.
        assert score < LIT_FRACTION
        assert interact_ready(frame)
        assert not interact_lit(frame)


def test_interact_lit_rejects_covered_bright_patch() -> None:
    frame = read_lit_frame('click_0001').copy()
    frame[740:870, 1500:1650] = 255
    assert interact_lit_score(frame) > LIT_FRACTION
    assert not interact_lit(frame)


@pytest.mark.parametrize('shape', [(100, 100, 3), (1080, 1920)])
def test_interact_lit_score_none_on_invalid_or_cropped(shape) -> None:
    assert interact_lit_score(np.zeros(shape, dtype=np.uint8)) is None
    assert not interact_lit(np.zeros(shape, dtype=np.uint8))


def lit_config(**overrides):
    base = {
        'allowed_world_screens': (QuestScreen.WORLD_PLAIN,),
        'marker_style': MarkerStyle.MAIN_QUEST,
        'allow_dim_focus_arrow': True,
        'hold_plausible_focus': True,
        'close_joy_radius': 45.0,
        'use_lit_interact': True,
    }
    return NavConfig(**{**base, **overrides})


def replay_lit_frames(frames, config, sensors=None):
    """Replay an explicit frame queue with tracker-only OCR; collect all input."""
    inputs = []
    events = []
    queue = chain(frames, repeat(frames[-1]))

    ports = QuestPorts(
        screenshot=lambda: next(queue),
        ocr=lambda f, rect: [OcrItem(ANCHOR, 170, 194)],
        joystick=lambda *args: inputs.append(('joystick', args)) or True,
        camera_drag=lambda dx: inputs.append(('drag', dx)) or True,
        is_stopped=lambda: False,
        sleep=lambda seconds: None,
    )
    ports.input_context['_event_sink'] = lambda kind, fields: events.append((kind, fields))
    result = Navigator(ports, config, sensors).navigate(story_profile())
    return result, inputs, events


@pytest.mark.parametrize('force_focus', [None, FocusState.AMBIGUOUS])
def test_lit_button_focuses_without_input_on_click_run_frames(force_focus) -> None:
    frames = [read_lit_frame(f'click_{n:04d}') for n in (1, 2, 3, 4)]
    sensors = None
    if force_focus is not None:
        sensors = NavSensors(focus=lambda frame, items, names: force_focus)
    result, inputs, events = replay_lit_frames(frames, lit_config(), sensors)
    assert result.status is NavStatus.FOCUSED
    assert inputs == []
    rounds = [fields for kind, fields in events if kind == 'nav_round']
    assert rounds
    assert rounds[0]['focus_state'] in ('absent', 'ambiguous')
    assert rounds[0]['interact_lit'] and rounds[0]['interact_lit_score'] > LIT_FRACTION
    assert any(kind == 'interact_confirmed' for kind, _fields in events)


def test_lit_confirmed_after_single_pulse_stops_without_shift() -> None:
    from knock_knock_mac.quest.shift import Shift

    frames = [read_lit_frame(f'arrival_{n:04d}') for n in (8, 9, 8, 8, 10, 11)]
    shift_calls = []

    def shift(a, b):
        shift_calls.append(1)
        return Shift(0, 0, 1, 0, 0, 1, 4)

    sensors = NavSensors(shift=shift, facing=lambda frame: 0.0)
    result, inputs, events = replay_lit_frames(frames, lit_config(), sensors)
    assert result.status is NavStatus.FOCUSED
    assert len(inputs) == 1 and inputs[0][0] == 'joystick'
    assert result.pulses == 1
    assert result.log[0]['kind'] == 'face'
    assert 'interact_lit_after_pulse' in result.log[0]['note']
    assert shift_calls == []
    phases = [fields['phase'] for kind, fields in events if kind == 'interact_check_read']
    assert 'post_pulse' in phases and 'post_pulse_confirm' in phases


def test_lone_lit_on_last_round_read_holds_and_confirms_without_moving() -> None:
    frames = [read_lit_frame('arrival_0008'), read_lit_frame('arrival_0008'),
              read_lit_frame('arrival_0010'), read_lit_frame('arrival_0011')]
    result, inputs, events = replay_lit_frames(frames, lit_config())
    assert result.status is NavStatus.FOCUSED
    assert inputs == []
    holds = hold_events(events)
    assert len(holds) == 1 and holds[0]['interact_lit'] is True


def test_lit_positives_interrupted_by_dim_are_not_consecutive() -> None:
    frames = [
        read_lit_frame('arrival_0010'), read_lit_frame('arrival_0008'),
        read_lit_frame('arrival_0011'), read_lit_frame('arrival_0008'),
    ]
    result, inputs, events = replay_lit_frames(frames, lit_config(max_rounds=1))
    assert result.status is not NavStatus.FOCUSED
    assert not any(kind == 'interact_confirmed' for kind, _fields in events)


def test_interact_lit_rejects_bright_leak_beside_button() -> None:
    """Solid white patch in the corner of the outer crop: template still centered,
    outer fraction passes, but the inner rect stays dark."""
    frame = read_lit_frame('arrival_0008').copy()
    frame[840:867, 1618:1645] = 255
    assert interact_ready(frame)
    assert interact_lit_score(frame) > LIT_FRACTION
    assert not interact_lit(frame)


def test_lit_detected_before_pulse_stops_without_input() -> None:
    """Button already lit on the pre-pulse read: confirm and stop, never send input."""
    frames = [read_lit_frame(f'arrival_{n:04d}') for n in (8, 9, 8, 10, 11)]
    sensors = NavSensors(facing=lambda frame: 0.0)
    result, inputs, events = replay_lit_frames(frames, lit_config(), sensors)
    assert result.status is NavStatus.FOCUSED
    assert result.pulses == 0
    assert inputs == []
    phases = [fields['phase'] for kind, fields in events if kind == 'interact_check_read']
    assert phases == ['pre_pulse', 'pre_pulse_confirm']
