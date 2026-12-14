"""Navigator 状态机测试：确定性二维假世界，不触碰游戏与真实睡眠。"""
from __future__ import annotations

import math
from dataclasses import replace
from itertools import chain, repeat
from pathlib import Path
from unittest.mock import Mock

import pytest

from knock_knock_mac.quest.errors import ReasonCode
from knock_knock_mac.quest.focus import FocusState
from knock_knock_mac.quest.geometry import move_progress
from knock_knock_mac.quest.minimap import Marker
from knock_knock_mac.quest.navigator import NavConfig, Navigator, NavSensors, NavStatus, _Look, _Round
from knock_knock_mac.quest.observer import QuestObservation
from knock_knock_mac.quest.ports import QuestPorts
from knock_knock_mac.quest.profiles import QuestContactName, QuestProfile, QuestSource
from knock_knock_mac.quest.screens import QuestScreen, classify
from knock_knock_mac.quest.shift import Shift
from knock_knock_mac.trust.decisions import OcrItem
from tests.sim_world import Rect, SimWorld


def profile() -> QuestProfile:
    name = QuestContactName(text='露西', source=QuestSource.OBSERVED, origin='test')
    return QuestProfile(
        character_id='lucia',
        event_id='event',
        contact_names=(name,),
        full_names=(name,),
        card_title='',
        meet_tracker_anchors=(),
        arrival_intertitles=(),
        steps=(),
        exit_confirm_patterns=(),
    )


def run_world(world: SimWorld, config: NavConfig | None = None, sensors: object | None = None):
    return Navigator(world.ports(), config=config, sensors=sensors or world.sensors()).navigate(profile())


def assert_limits(result, config: NavConfig) -> None:
    assert result.pulses <= config.max_pulses
    assert result.elapsed <= config.max_seconds
    assert worst_no_progress(result) <= config.max_no_progress


def worst_no_progress(result) -> int:
    worst = 0
    count = 0
    for row in result.log:
        if row['kind'] not in ('primary', 'retry', 'forward', 'escape'):
            continue
        progress = 0.0
        if row['status'] == 'moved' and row['theta_move'] is not None and row['b'] is not None:
            progress = move_progress(row['d_px'], row['theta_move'], row['b'])
        count = 0 if progress >= 1.5 else count + 1
        worst = max(worst, count)
    return worst


def test_minimal_observation_is_world_companion() -> None:
    observation = QuestObservation(
        items=(),
        option_icon_rows=(),
        continue_arrow=None,
        tracker_text='邀约同行',
        toast_text=None,
        hud_accompany=True,
    )
    assert classify(observation)[0] is QuestScreen.WORLD_COMPANION


def test_straight_line_to_static_npc_focuses() -> None:
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=80.0), cfg)
    assert result.status is NavStatus.FOCUSED
    assert_limits(result, cfg)


def test_diagonal_wall_slide_still_reaches_npc() -> None:
    """阶梯墙近似斜墙；日志前四脉冲位移 27.2/16.1/11.1/5.0，确实发生贴墙滑动。"""
    walls = [Rect(25 + i * 3, 8 + i * 3, 28 + i * 3, 11 + i * 3) for i in range(10)]
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=85.0, npc_y=35.0, walls=walls), cfg)
    assert result.status is NavStatus.FOCUSED
    assert any(row['kind'] == 'sweep' for row in result.log)
    assert_limits(result, cfg)


def test_l_corridor_oscillation_finishes_focused_within_limits() -> None:
    """该场景按实际行为应 focused：直接走廊线被横墙挡住，但贴墙位移可绕到开口。"""
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0, npc_y=-80.0, walls=[Rect(-50, -20, 70, -15)])
    result = run_world(world, cfg)
    assert result.status is NavStatus.FOCUSED
    assert_limits(result, cfg)


def test_kiosk_blocking_straight_line_escapes_by_sweep_then_focuses() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=100.0, walls=[Rect(40, -10, 55, 10)])
    result = run_world(world, cfg)
    assert result.status is NavStatus.FOCUSED
    assert ReasonCode.PULSE_BLOCKED in result.signals
    assert any(row['kind'] == 'sweep' and row['status'] == 'moved' for row in result.log)
    assert_limits(result, cfg)


def test_sealed_walls_end_blocked() -> None:
    cfg = NavConfig()
    world = SimWorld(
        npc_x=100.0,
        walls=[Rect(2, -500, 5, 500), Rect(-5, -500, -2, 500)],
        sliding=False,
    )
    result = run_world(world, cfg)
    assert result.status is NavStatus.BLOCKED
    assert_limits(result, cfg)


def test_different_level_is_level_mismatch_not_focus_exhausted() -> None:
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=10.0, level_mismatch=True), cfg)
    assert result.status is NavStatus.LEVEL_MISMATCH
    assert len(result.focus_table) == 10
    assert_limits(result, cfg)


def test_scripted_npc_route_then_stop_focuses() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=60.0, npc_route=[(90.0, 0.0)], npc_speed=2.0)
    result = run_world(world, cfg)
    assert result.status is NavStatus.FOCUSED
    assert_limits(result, cfg)


def test_npc_behind_camera_focuses_not_level_mismatch() -> None:
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=40.0, heading=180.0, facing=180.0), cfg)
    assert result.status is NavStatus.FOCUSED
    assert result.status is not NavStatus.LEVEL_MISMATCH
    assert_limits(result, cfg)


def test_marker_missing_ten_seconds_once_waits_and_then_focuses() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0, marker_gaps=[(0.0, 9.5)], offscreen_meters=10.0)
    result = run_world(world, cfg)
    assert result.status is NavStatus.FOCUSED
    assert ReasonCode.WAIT_NPC_SCRIPTED in result.signals
    assert_limits(result, cfg)


def test_marker_missing_forever_with_label_waits_three_ten_second_rounds() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0, marker_gaps=[(0.0, 999.0)], offscreen_meters=10.0)
    result = run_world(world, cfg)
    assert result.status is NavStatus.LOST_TARGET
    assert result.signals.count(ReasonCode.WAIT_NPC_SCRIPTED) == 3
    assert result.pulses == 0
    assert_limits(result, cfg)


def test_marker_missing_forever_without_label_lost_after_three_rounds() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0, marker_gaps=[(0.0, 999.0)])
    result = run_world(world, cfg)
    assert result.status is NavStatus.LOST_TARGET
    assert result.pulses == 0
    assert ReasonCode.WAIT_NPC_SCRIPTED not in result.signals
    assert_limits(result, cfg)


def test_correlated_heading_outlier_uses_h_est_and_still_focuses() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=60.0, npc_y=20.0, heading=180.0, facing=180.0, heading_noise=5.0, heading_outliers=True)
    result = run_world(world, cfg)
    assert result.status is NavStatus.FOCUSED
    assert any(row['h_est'] is not None for row in result.log)
    assert any(row['source'] == 'est' for row in result.log)
    assert_limits(result, cfg)


def test_twenty_percent_inertia_still_focuses() -> None:
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=80.0, inertia=True), cfg)
    assert result.status is NavStatus.FOCUSED
    assert_limits(result, cfg)


def test_foreign_screen_stops_without_any_later_joystick_pulse() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=100.0, foreign_after_calls=1)
    result = run_world(world, cfg)
    assert result.status is NavStatus.UNSAFE_SCREEN
    assert result.note == QuestScreen.DIALOGUE.value
    assert world.joystick_calls == 1
    assert_limits(result, cfg)


def test_user_stop_at_pulse_n_prevents_more_pulses() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=100.0, stop_after_calls=1)
    result = run_world(world, cfg)
    assert result.status is NavStatus.USER_STOP
    assert world.joystick_calls == 1
    assert result.pulses == 1
    assert_limits(result, cfg)


def test_heading_unreadable_after_three_failed_probes() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0)
    sensors = replace(world.sensors(), heading=lambda frames: None, shift=lambda a, b: Shift(0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1))
    result = run_world(world, cfg, sensors)
    assert result.status is NavStatus.HEADING_UNREADABLE
    assert [row['kind'] for row in result.log].count('probe') == 3
    assert_limits(result, cfg)


def test_successful_heading_probe_continues_navigation() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0)
    sensors = replace(world.sensors(), heading=lambda frames: None)
    result = run_world(world, cfg, sensors)
    assert result.status is NavStatus.FOCUSED
    assert any(row['kind'] == 'probe' and row['status'] == 'moved' for row in result.log)
    assert_limits(result, cfg)


def test_small_max_pulses_times_out_without_exceeding() -> None:
    cfg = NavConfig(max_pulses=2)
    result = run_world(SimWorld(npc_x=150.0), cfg)
    assert result.status is NavStatus.TIMEOUT_NAV
    assert result.pulses == 2
    assert_limits(result, cfg)


def test_small_max_seconds_times_out_without_exceeding() -> None:
    cfg = NavConfig(max_seconds=2.5)
    result = run_world(SimWorld(npc_x=150.0), cfg)
    assert result.status is NavStatus.TIMEOUT_NAV
    assert result.elapsed <= 2.5
    assert_limits(result, cfg)


def test_plain_label_forever_exhausts_ten_focus_entries() -> None:
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=10.0, label_mode='plain'), cfg)
    assert result.status is NavStatus.FOCUS_EXHAUSTED
    assert len(result.focus_table) == 10
    assert [item['family'] for item in result.focus_table] == ['A'] * 6 + ['B'] * 4
    assert_limits(result, cfg)


def test_joystick_false_is_input_failed() -> None:
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=80.0, force_input_failure=True), cfg)
    assert result.status is NavStatus.INPUT_FAILED
    assert result.pulses == 0
    assert_limits(result, cfg)


def test_missing_required_port_raises_value_error() -> None:
    world = SimWorld()
    ports = world.ports()
    ports.joystick = None
    with pytest.raises(ValueError):
        Navigator(ports, sensors=world.sensors())


def test_ambiguous_once_remeasured_as_moved_counts_as_movement() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0)
    calls = {'n': 0}

    def shift_once(a, b):
        calls['n'] += 1
        if calls['n'] == 1:
            return Shift(0.0, 0.0, 1.0, 12.0, 0.0, 1.0, 1)
        return world.shift_sensor(a, b)

    result = run_world(world, cfg, replace(world.sensors(), shift=shift_once))
    assert result.status is NavStatus.FOCUSED
    assert result.log[0]['status'] == 'moved'
    assert ReasonCode.SHIFT_AMBIGUOUS in result.signals
    assert_limits(result, cfg)


def test_ambiguous_twice_is_not_counted_as_movement() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=80.0)
    calls = {'n': 0}

    def shift_twice(a, b):
        calls['n'] += 1
        if calls['n'] <= 2:
            return Shift(0.0, 0.0, 1.0, 12.0, 0.0, 1.0, 1)
        return world.shift_sensor(a, b)

    result = run_world(world, cfg, replace(world.sensors(), shift=shift_twice))
    assert result.log[0]['status'] == 'still'
    assert result.log[0]['note'] == 'ambiguous_twice'
    assert result.log[0]['d_px'] == 0.0
    assert ReasonCode.SHIFT_AMBIGUOUS in result.signals
    assert_limits(result, cfg)


def test_every_log_row_has_required_columns() -> None:
    result = run_world(SimWorld(npc_x=100.0, walls=[Rect(40, -10, 55, 10)]), NavConfig())
    required = {
        'pulse', 'kind', 'h', 'h_est', 'b', 'phi', 'joy_x2', 'joy_y2',
        'd_px', 'theta_move', 'status', 'note', 'hold', 'radius', 'alpha', 'source',
    }
    assert result.log
    assert all(required <= set(row) for row in result.log)
    assert all(row['status'] in ('moved', 'still', 'ambiguous', 'sent') for row in result.log)


def test_dropped_first_input_emits_retry_exactly_once_before_escape() -> None:
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=80.0, drop_first=True), cfg)
    assert result.status is NavStatus.FOCUSED
    assert ReasonCode.PULSE_NOT_MOVED in result.signals
    kinds = [row['kind'] for row in result.log]
    assert kinds[:2] == ['primary', 'retry']
    assert kinds.count('retry') == 1
    assert 'sweep' not in kinds
    assert_limits(result, cfg)


def test_click_and_now_ports_are_never_called() -> None:
    world = SimWorld(npc_x=80.0)
    ports = world.ports()
    ports.click = Mock(return_value=True)
    ports.now = Mock(return_value=0.0)
    result = Navigator(ports, sensors=world.sensors()).navigate(profile())
    assert result.status is NavStatus.FOCUSED
    ports.click.assert_not_called()
    ports.now.assert_not_called()


def test_route_dots_flag_uses_lookahead_bearing() -> None:
    """路线开关只改变目标方位来源；无图 SimWorld 用注入传感器。"""
    from dataclasses import replace as dc_replace

    from knock_knock_mac.quest.route import RouteDot

    world = SimWorld(npc_x=80.0)
    cx, cy = 113.1, 102.2
    route = [RouteDot(cx + 10, cy, 40), RouteDot(cx + 25, cy, 40), RouteDot(cx + 40, cy, 40)]
    sensors = dc_replace(world.sensors(), route=lambda frame: route)
    result = run_world(world, NavConfig(use_route_dots=True), sensors)
    assert result.status is NavStatus.FOCUSED
    assert any(row['kind'] == 'primary' and row['b'] is not None for row in result.log)


def test_blocked_memory_flag_wall_side_step_still_focuses() -> None:
    cfg = NavConfig(use_blocked_memory=True)
    world = SimWorld(npc_x=100.0, walls=[Rect(40, -10, 55, 10)])
    result = run_world(world, cfg)
    assert result.status is NavStatus.FOCUSED
    assert any(row['kind'] == 'sweep' for row in result.log)


def run_world_seeded(world: SimWorld, config: NavConfig | None = None, sensors: object | None = None):
    """像同一场景中已经推过一次摇杆一样，预置 Navigator 的面向估计。"""
    nav = Navigator(world.ports(), config=config, sensors=sensors or world.sensors())
    original_reset = nav._reset

    def seeded_reset() -> None:
        original_reset()
        nav.facing_world = world.facing

    nav._reset = seeded_reset
    return nav.navigate(profile())


@pytest.mark.parametrize(
    ('npc_x', 'npc_y', 'case'),
    [
        (0.0, -10.6, 'left'),
        (0.0, 10.6, 'right'),
        (-10.6, 0.0, 'behind'),
    ],
)
def test_close_target_left_right_behind_turns_before_focus(npc_x: float, npc_y: float, case: str) -> None:
    """2 m 左右近距目标：面向不对时先 short turn，不超过 4 次。"""
    del case
    cfg = NavConfig()
    world = SimWorld(npc_x=npc_x, npc_y=npc_y, heading=0.0, facing=0.0)
    result = run_world_seeded(world, cfg)
    assert result.status is NavStatus.FOCUSED
    face_rows = [row for row in result.log if row['kind'] == 'face']
    assert 1 <= len(face_rows) <= cfg.face_max_turns
    assert all(row['hold'] == pytest.approx(cfg.face_turn_hold) for row in face_rows)
    assert face_rows[-1]['facing_error'] is not None
    assert face_rows[-1]['facing_error'] > cfg.face_tolerance_deg
    assert_limits(result, cfg)


def test_close_target_already_ahead_needs_no_turn() -> None:
    cfg = NavConfig()
    world = SimWorld(npc_x=10.6, npc_y=0.0, heading=0.0, facing=0.0)
    result = run_world_seeded(world, cfg)
    assert result.status is NavStatus.FOCUSED
    assert not any(row['kind'] == 'face' for row in result.log)
    assert_limits(result, cfg)


def test_overlapped_marker_uses_nameplate_x_for_face_bearing() -> None:
    """marker 与玩家重叠时不用零向量方位，而用名牌 x 推算世界方位。"""
    cfg = NavConfig()
    world = SimWorld(npc_x=0.0, npc_y=-5.0, heading=0.0, facing=0.0)

    def overlapped_marker(frame):
        marker = world.marker(frame)
        if marker is None:
            return None
        dist = ((marker.x - 113.1) ** 2 + (marker.y - 102.2) ** 2) ** 0.5
        if dist < 8.0:
            from knock_knock_mac.quest.minimap import PLAYER_CENTER, Marker
            return Marker(PLAYER_CENTER[0], PLAYER_CENTER[1], 'inside')
        return marker

    result = run_world_seeded(world, cfg, replace(world.sensors(), marker=overlapped_marker))
    assert result.status is NavStatus.FOCUSED
    face_rows = [row for row in result.log if row['kind'] == 'face']
    assert face_rows
    assert face_rows[0]['target_bearing'] == pytest.approx(90.0, abs=3.0)
    assert_limits(result, cfg)


def test_far_moving_turn_pulse_disables_further_turns() -> None:
    """short turn 若异常走出超过 8 px，只转一次，随后交还正常接近流程。"""
    cfg = NavConfig()
    world = SimWorld(npc_x=0.0, npc_y=-20.0, heading=0.0, facing=0.0, move_scale=5.0)
    result = run_world_seeded(world, cfg)
    face_rows = [row for row in result.log if row['kind'] == 'face']
    assert len(face_rows) == 1
    assert face_rows[0]['d_px'] is not None and face_rows[0]['d_px'] > 8.0
    assert_limits(result, cfg)


def test_unknown_facing_can_focus_when_game_already_shows_valid_arrows() -> None:
    """未知面向不推翻游戏自己的双箭头+按钮证据，但结果注明 facing_unknown。"""
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=10.6, npc_y=0.0, heading=0.0, facing=0.0), cfg)
    assert result.status is NavStatus.FOCUSED
    assert result.note == 'facing_unknown'
    assert result.pulses == 0


def test_adjacent_hidden_marker_uses_last_inside_marker_for_focus() -> None:
    """贴近时 marker 被玩家箭头遮住：沿用最近 inside marker 进入正常 focus 流程。"""
    world = SimWorld(npc_x=20.0, heading=90.0, facing=90.0, marker_gaps=[(0.5, 999.0)])

    def focus(frame, items, names):
        del frame, items, names
        return FocusState.ARROWS if world.joystick_calls >= 2 else FocusState.PLAIN

    def can_click(frame, states):
        del frame
        return len(states) >= 2 and states[-1] is FocusState.ARROWS and states[-2] is FocusState.ARROWS

    result = run_world(world, NavConfig(), replace(world.sensors(), focus=focus, can_click=can_click))
    assert result.status is NavStatus.FOCUSED
    assert result.pulses == 2
    assert [row['kind'] for row in result.log] == ['focus_a', 'focus_a']
    assert result.status is not NavStatus.LOST_TARGET


def test_far_hidden_marker_still_waits_for_scripted_npc() -> None:
    """远处 marker 消失仍是 scripted-NPC 等待/丢失，不当成贴近。"""
    from knock_knock_mac.quest.minimap import Marker
    from knock_knock_mac.quest.navigator import _Look, _Round

    world = SimWorld(npc_x=80.0)
    cfg = NavConfig(center=(100.0, 100.0))
    nav = Navigator(world.ports(), config=cfg, sensors=world.sensors())
    frame = world.capture()
    obs = world.observe(frame)
    look = _Look(frame, obs, QuestScreen.WORLD_COMPANION)
    absent = _Round((look, look, look), (0.0, 0.0), None, False,
                    (FocusState.PLAIN,) * 3, True, (False, None))
    rounds = iter([
        _Round((look, look, look), (0.0, 0.0), Marker(160.0, 100.0, 'inside'), False,
               (FocusState.PLAIN,) * 3, True, (False, None)),
        absent, absent, absent, absent,
    ])
    nav._measure_round = lambda names: next(rounds)  # type: ignore[method-assign]
    nav._navigate_step = lambda rd: None  # type: ignore[method-assign]
    nav._focus_step = lambda rd, names, effective_last=None: (_ for _ in ()).throw(AssertionError('focus must not run'))  # type: ignore[method-assign]
    result = nav.navigate(profile())
    assert result.status is NavStatus.LOST_TARGET
    assert result.note == 'marker_absent_npc_seen'
    assert result.signals.count(ReasonCode.WAIT_NPC_SCRIPTED) == 3


def test_nangong_adjacent_hidden_marker_fixture_has_focus_but_no_marker() -> None:
    """实拍 stop frame 的遮蔽 fixture：marker 不在小地图，名牌双箭头与交互按钮却在。"""
    from pathlib import Path

    import cv2

    from knock_knock_mac.quest.focus import can_click_interact, label_has_arrows
    from knock_knock_mac.quest.minimap import find_marker
    from knock_knock_mac.trust.decisions import OcrItem

    path = Path(__file__).parent / 'fixtures' / 'quest' / 'frames' / 'N16_world_adjacent_hidden_marker_masked.png'
    frame = cv2.imread(str(path))
    assert frame is not None
    items = (OcrItem('南宫羽', 1069, 409),)
    state = label_has_arrows(frame, items, ('南宫羽',))
    assert find_marker(frame) is None
    assert state is FocusState.ARROWS
    assert can_click_interact(frame, (state, state))


def test_nav_round_event_reports_round_state_and_nulls() -> None:
    """每个测量轮写一条 nav_round；marker/label 缺失时字段为 null。"""
    from dataclasses import replace as dc_replace

    world = SimWorld(npc_x=20.0)
    events: list[tuple[str, dict]] = []
    ports = world.ports()
    ports.input_context['_event_sink'] = lambda kind, fields: events.append((kind, fields))
    result = Navigator(ports, NavConfig(), world.sensors()).navigate(profile())
    assert result.status is NavStatus.FOCUSED
    rounds = [fields for kind, fields in events if kind == 'nav_round']
    assert rounds
    first = rounds[0]
    assert first['round_index'] == 1
    assert first['pulses'] == 0
    assert first['marker']['kind'] in {'inside', 'edge'}
    assert first['marker_distance_px'] > 0
    assert first['marker_distance_m'] == pytest.approx(first['marker_distance_px'] / 5.3)
    assert first['label'] is not None
    assert {'x', 'y', 'w', 'h'} <= set(first['label'])
    assert first['focus_state'] in {'plain', 'arrows', 'absent', 'ambiguous'}
    assert first['arrows_stable_count'] >= 0
    assert first['camera_heading_deg'] == pytest.approx(0.0)
    assert first['route_dots'] == 0

    away = SimWorld(npc_x=500.0)
    events.clear()
    ports2 = away.ports()
    ports2.input_context['_event_sink'] = lambda kind, fields: events.append((kind, fields))
    sensors = dc_replace(away.sensors(), marker=lambda frame: None, focus=lambda frame, items, names: FocusState.ABSENT)
    Navigator(ports2, NavConfig(max_rounds=1), sensors).navigate(profile())
    row = [fields for kind, fields in events if kind == 'nav_round'][0]
    assert row['marker'] is None
    assert row['marker_distance_px'] is None
    assert row['marker_distance_m'] is None
    assert row['label'] is None
    assert row['focus_state'] == 'absent'


def _fixed_label_sensors(world: SimWorld, label_x: float, focus_state: FocusState = FocusState.PLAIN):
    def observe(frame):
        obs = world.observe(frame)
        if not obs.items:
            return obs
        return replace(obs, items=(type(obs.items[0])(text='露西', x=label_x, y=500),))

    def focus(frame, items, names):
        del frame, items, names
        return focus_state

    return replace(world.sensors(), observe=observe, focus=focus, facing=lambda frame: frame.facing)


def test_close_plain_misfaced_marker_gets_one_face_pulse_then_focuses() -> None:
    """marker 10 px 且视觉面向误差 60°：先发一次 face，对准后走正常 ARROWS 判定。"""
    world = SimWorld(npc_x=10.0, heading=0.0, facing=60.0, move_scale=0.0)
    sensors = replace(world.sensors(), facing=lambda frame: frame.facing)
    result = run_world(world, NavConfig(), sensors)
    face_rows = [row for row in result.log if row['kind'] == 'face']
    assert result.status is NavStatus.FOCUSED
    assert len(face_rows) == 1
    assert face_rows[0]['phi'] == pytest.approx(0.0)
    assert face_rows[0]['b'] == pytest.approx(0.0)


def test_close_plain_overlap_label_right_gets_servo_pulse() -> None:
    """marker 重叠不可用时，名牌在右 servo 带外：发一次 phi=-90 的 servo。"""
    world = SimWorld(npc_x=4.0, heading=0.0, facing=0.0, move_scale=0.0)
    sensors = _fixed_label_sensors(world, 1250.0)
    result = run_world(world, NavConfig(), sensors)
    servo_rows = [row for row in result.log if row['kind'] == 'servo']
    assert servo_rows
    assert servo_rows[0]['phi'] == pytest.approx(-90.0)
    assert len(servo_rows) <= NavConfig().close_servo_max_pulses


def test_close_plain_overlap_label_in_band_gets_no_servo_pulse() -> None:
    world = SimWorld(npc_x=4.0, heading=0.0, facing=0.0, move_scale=0.0)
    sensors = _fixed_label_sensors(world, 1000.0)
    result = run_world(world, NavConfig(), sensors)
    assert result.status is NavStatus.FOCUS_EXHAUSTED
    assert not [row for row in result.log if row['kind'] == 'servo']


def test_close_arrows_never_gets_servo_pulse() -> None:
    world = SimWorld(npc_x=4.0, heading=0.0, facing=0.0, move_scale=0.0)
    sensors = _fixed_label_sensors(world, 1250.0, FocusState.ARROWS)
    result = run_world(world, NavConfig(), sensors)
    assert result.status is NavStatus.FOCUSED
    assert not [row for row in result.log if row['kind'] == 'servo']


def test_close_servo_budget_exhausted_then_focus_flow_stays_finite() -> None:
    world = SimWorld(npc_x=4.0, heading=0.0, facing=0.0, move_scale=0.0)
    sensors = _fixed_label_sensors(world, 1250.0)
    cfg = NavConfig(close_servo_max_pulses=2)
    result = run_world(world, cfg, sensors)
    assert result.status is NavStatus.FOCUS_EXHAUSTED
    assert len([row for row in result.log if row['kind'] == 'servo']) == 2
    assert_limits(result, cfg)


def test_stable_arrows_are_ground_truth_despite_marker_facing_error() -> None:
    """实拍回归：marker 重叠时误差可达 17-30°，但游戏双箭头+按钮本身就是可交互证据。"""
    import math as _math

    bearing = 20.0
    radius = 10.0
    world = SimWorld(
        npc_x=radius * _math.cos(_math.radians(bearing)),
        npc_y=-radius * _math.sin(_math.radians(bearing)),
        heading=0.0,
        facing=0.0,
        move_scale=0.0,
    )

    def focus(frame, items, names):
        del frame, items, names
        return FocusState.ARROWS

    sensors = replace(world.sensors(), focus=focus, facing=lambda frame: frame.facing)
    result = run_world(world, NavConfig(), sensors)
    assert result.status is NavStatus.FOCUSED
    assert result.pulses == 0
    assert not [row for row in result.log if row['kind'] == 'face']


def test_single_arrows_then_plain_is_not_focused() -> None:
    world = SimWorld(npc_x=10.0, heading=0.0, facing=0.0, move_scale=0.0)
    calls = {'n': 0}

    def focus(frame, items, names):
        del frame, items, names
        calls['n'] += 1
        return FocusState.ARROWS if calls['n'] == 1 else FocusState.PLAIN

    sensors = replace(world.sensors(), focus=focus, facing=lambda frame: frame.facing)
    result = run_world(world, NavConfig(), sensors)
    assert result.status is not NavStatus.FOCUSED
    assert result.status is NavStatus.FOCUS_EXHAUSTED


def test_allowed_world_screens_accepts_plain_world_but_default_rejects_it() -> None:
    """同一个普通世界画面：默认仍不是可导航世界，显式允许后才能导航到取景。"""
    def make_world() -> tuple[SimWorld, object]:
        world = SimWorld(npc_x=80.0)
        base_observe = world.observe

        def plain_observe(frame):
            observed = base_observe(frame)
            if frame.mode == 'dialogue':
                return observed
            hud = OcrItem(text='和露西对话', x=150, y=200)
            return replace(observed, items=(*observed.items, hud), tracker_text=None, hud_accompany=False)

        return world, replace(world.sensors(), observe=plain_observe)

    cfg = NavConfig()
    world, sensors = make_world()
    rejected = run_world(world, cfg, sensors)
    assert rejected.status is NavStatus.UNSAFE_SCREEN
    assert rejected.note == QuestScreen.WORLD_PLAIN.value

    world, sensors = make_world()
    allowed = run_world(world, replace(cfg, allowed_world_screens=(QuestScreen.WORLD_PLAIN,)), sensors)
    assert allowed.status is NavStatus.FOCUSED
    assert_limits(allowed, cfg)

    # 默认 WORLD_COMPANION 行为不变：未改 allowed_world_screens 时同一个普通模拟世界仍可 focused。
    companion = run_world(SimWorld(npc_x=80.0), NavConfig())
    assert companion.status is NavStatus.FOCUSED


# ---------------------------------------------------------------- 近而无路脱困（12 follow-up B）


def test_escape_trigger_fires_on_flat_stuck_window() -> None:
    from knock_knock_mac.quest.navigator import escape_triggered

    cfg = NavConfig(escape_enabled=True)
    history = [(5.0 + (0.4 if i % 2 else -0.4), False) for i in range(6)]
    assert escape_triggered(history, 8, cfg) is True
    assert escape_triggered(history, 4, cfg) is False
    improving = [(6.0 - i * 0.5, False) for i in range(6)]
    assert escape_triggered(improving, 10, cfg) is False
    labelled = [(5.0, False)] * 5 + [(5.0, True)]
    assert escape_triggered(labelled, 10, cfg) is False
    sparse = [(5.0, False), (None, False)] * 6
    assert escape_triggered(sparse, 10, cfg) is True


def test_escape_trigger_no_fire_slow_steady_approach() -> None:
    """慢但稳定推进不触发：6 轮净降 1.0m（前 3 均值 - 后 3 均值 = 1.0 >= 0.5），叠加 ±0.4 交替噪声。"""
    from knock_knock_mac.quest.navigator import escape_triggered

    cfg = NavConfig(escape_enabled=True)
    base = [7.0, 6.8, 6.6, 6.4, 6.2, 6.0]
    noise = [-1.5, 1.5, 0.0, -1.5, 1.5, 0.0]  # 两半窗口内各自抵消，不影响均值差
    history = [(d + noise[i], False) for i, d in enumerate(base)]
    assert escape_triggered(history, 10, cfg) is False


def test_escape_trigger_no_fire_far_target() -> None:
    """均值超过 12m 的远目标永不触发。"""
    from knock_knock_mac.quest.navigator import escape_triggered

    cfg = NavConfig(escape_enabled=True)
    history = [(15.0 + (0.3 if i % 2 else -0.3), False) for i in range(6)]
    assert escape_triggered(history, 10, cfg) is False


def test_escape_trigger_on_run_599edc8c_replay() -> None:
    """599edc8c 实测序列回放：新抗噪声谓词首次在 round_index=13 触发（脉冲数 8）。"""
    import json as _json
    import pathlib

    from knock_knock_mac.quest.navigator import escape_triggered

    rows = _json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'quest' / 'nav_csv' / 'nav_rounds_599edc8c.json').read_text())['rounds']
    cfg = NavConfig(escape_enabled=True)
    history: list = []
    first = None
    fires_after_reset = []
    for row in rows:
        focus = row['focus_state'] != 'absent'
        dist = row['marker_distance_m'] if row['marker_kind'] == 'inside' else None
        history.append((dist, focus))
        if escape_triggered(history, row['pulses'], cfg):
            if first is None:
                first = row['round_index']
            fires_after_reset.append(row['round_index'])
            history = []
    assert first == 13
    assert len(fires_after_reset) <= 2


def test_escape_trigger_does_not_fire_on_converging_approach() -> None:
    from knock_knock_mac.quest.navigator import escape_triggered

    cfg = NavConfig(escape_enabled=True)
    history = [(30.0 - i * 3.0, False) for i in range(6)]
    assert escape_triggered(history, 10, cfg) is False


def test_escape_disabled_matches_default() -> None:
    assert NavConfig().escape_enabled is False


def test_escape_wiring_forced_trigger_sends_sweep_pulses(monkeypatch) -> None:
    """接线测试：强制触发后脱困循环确实发出 (+90,-90,180) 扫角脉冲并记入日志。"""
    import knock_knock_mac.quest.navigator as nav_module

    monkeypatch.setattr(nav_module, 'escape_triggered', lambda history, pulses, cfg: True)
    cfg = NavConfig(max_pulses=30, max_seconds=300.0, escape_enabled=True)
    world = SimWorld(npc_x=80.0)
    result = run_world(world, cfg)
    sweep_alphas = {row.get('alpha') for row in result.log if row.get('kind') == 'sweep'}
    assert sweep_alphas & {90.0, -90.0, 180.0}


def test_escape_disabled_never_triggers_even_when_forced_off() -> None:
    """默认配置 escape_enabled=False：同样的直线场景输出与之前一致。"""
    cfg = NavConfig()
    result = run_world(SimWorld(npc_x=80.0), cfg)
    assert result.status is NavStatus.FOCUSED
    assert not any(row.get('kind') == 'sweep' for row in result.log)


def test_navigator_focused_on_topedge_arrows_video_frame() -> None:
    """Navigator focused on topedge arrows video frame."""
    import json as _json

    import cv2 as _cv2

    from knock_knock_mac.quest.navigator import Navigator, NavSensors
    from knock_knock_mac.quest.observer import build_observation

    frame = _cv2.imread('tests/fixtures/quest/frames/B256_topedge_arrows.png')
    dump = _json.loads(Path('tests/fixtures/quest/ocr/trust_ui/B256_topedge_arrows.json').read_text(encoding='utf-8'))
    obs = build_observation(frame, dump)
    clicks: list = []

    def fake_click(x: int, y: int, wait: float = 0.0) -> bool:
        clicks.append((x, y))
        return True

    ports = QuestPorts(
        screenshot=lambda: frame,
        ocr=lambda f, rect=None: dump,
        click=fake_click,
        joystick=lambda x2, y2, mt, ht: True,
        sleep=lambda s: None,
        is_stopped=lambda: False,
        now=lambda: 0.0,
    )
    sensors = NavSensors(observe=lambda fr: obs)
    nangong = QuestContactName(text='南宫羽', source=QuestSource.OBSERVED, origin='test')
    prof = replace(profile(), contact_names=(nangong,), full_names=(nangong,))
    result = Navigator(ports, sensors=sensors).navigate(prof)
    assert result.status is NavStatus.FOCUSED
    assert result.pulses == 0


# ---------------------------------------------------------------- Camera turns using minimap bearing


def _bearing_world(focus, bearing_deg: float, dist_m: float, heading: float = 0.0):
    """Build sensors with a fixed marker, focus state and heading."""
    import math as _math

    import numpy as _np

    from knock_knock_mac.quest.minimap import PLAYER_CENTER as _PC
    from knock_knock_mac.quest.ports import QuestPorts
    cx, cy = _PC
    px = 5.3 * dist_m
    rad = _math.radians(bearing_deg)
    # Bearing zero points right and increases counterclockwise; screen y points down.
    mx = cx + px * _math.cos(rad)
    my = cy - px * _math.sin(rad)
    marker = Marker(mx, my, 'inside')
    obs = QuestObservation(items=(), option_icon_rows=(), continue_arrow=None, tracker_text='', toast_text=None, hud_accompany=False)
    frame = _np.zeros((1080, 1920, 3), dtype='uint8')
    drags: list[int] = []
    pulses: list = []

    def joy(x2, y2, mt, ht):
        pulses.append((x2, y2))
        return True

    ports = QuestPorts(
        screenshot=lambda: frame,
        ocr=lambda f, rect=None: {'ocr_texts': []},
        click=lambda x, y, wait=0.0: True,
        joystick=joy,
        camera_drag=lambda dx: drags.append(dx) or True,
        sleep=lambda s: None,
        is_stopped=lambda: False,
        now=lambda: 0.0,
    )
    sensors = NavSensors(
        observe=lambda fr: obs,
        heading=lambda frames: (heading, 1.0),
        marker=lambda fr: marker,
        focus=lambda fr, items, names: focus,
        can_click=lambda fr, states: False,
        offscreen=lambda fr, items: (False, None),
        route=lambda fr: [],
        shift=lambda a, b: _shift_zero(),
    )
    return ports, sensors, drags, pulses


def _shift_zero():
    from knock_knock_mac.quest.shift import Shift
    return Shift(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0)


def test_camera_bearing_flag_off_never_drags() -> None:
    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, 90.0, 8.0)
    cfg = NavConfig(max_pulses=4, max_seconds=30.0, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags == []


def test_camera_bearing_error90_drags_once_per_round_no_pulse() -> None:
    """Camera bearing error90 drags once per round no pulse."""
    from knock_knock_mac.quest.navigator import bearing_drag_dx

    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, 90.0, 8.0)
    cfg = NavConfig(max_pulses=10, max_seconds=30.0, camera_bearing_enabled=True, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    result = Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags, 'Expected at least one drag'
    expected = bearing_drag_dx(90.0)
    assert drags[0] == expected
    assert expected < 0, 'Positive error requires a left drag'
    assert 65 <= abs(expected) <= 260
    assert result.log[0]['kind'] == 'camera_bearing'


def test_camera_bearing_small_error_no_drag() -> None:
    """Camera bearing small error no drag."""
    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, 20.0, 8.0)
    cfg = NavConfig(max_pulses=3, max_seconds=20.0, camera_bearing_enabled=True, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags == []


def test_camera_bearing_close_distance_no_drag() -> None:
    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, 90.0, 4.0)
    cfg = NavConfig(max_pulses=3, max_seconds=20.0, camera_bearing_enabled=True, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags == []


def test_camera_bearing_label_visible_precedence_no_drag() -> None:
    ports, sensors, drags, pulses = _bearing_world(FocusState.PLAIN, 90.0, 8.0)
    cfg = NavConfig(max_pulses=3, max_seconds=20.0, camera_bearing_enabled=True, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags == []


def test_camera_bearing_dead_drags_disable() -> None:
    """Camera bearing dead drags disable."""
    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, 90.0, 8.0)
    cfg = NavConfig(max_pulses=6, max_seconds=120.0, camera_bearing_enabled=True, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert len(drags) <= 2, f'Drags continued after disabling: {drags}'


def test_camera_bearing_twelve_cap() -> None:
    """Camera bearing twelve cap."""
    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, 90.0, 8.0)
    state = {'h': 0.0}
    def varying_heading(frames):
        state['h'] = (state['h'] + 10.0) % 360.0
        return (state['h'], 1.0)
    sensors = NavSensors(
        observe=sensors.observe, heading=varying_heading, marker=sensors.marker,
        focus=sensors.focus, can_click=sensors.can_click, offscreen=sensors.offscreen,
        route=sensors.route, shift=sensors.shift,
    )
    cfg = NavConfig(max_pulses=200, max_seconds=1500.0, camera_bearing_enabled=True, max_rounds=40, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert len(drags) <= 12


def test_camera_bearing_missing_port_no_crash() -> None:
    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, 90.0, 8.0)
    object.__setattr__(ports, 'camera_drag', None)
    cfg = NavConfig(max_pulses=3, max_seconds=20.0, camera_bearing_enabled=True, allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN))
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags == []


@pytest.mark.parametrize(('close_joy_radius', 'expected'), [(None, 80.0), (45.0, 45.0)])
def test_close_face_pulse_radius_honors_close_joy_radius(close_joy_radius, expected) -> None:
    cfg = NavConfig(close_joy_radius=close_joy_radius)
    world = SimWorld(npc_x=0.0, npc_y=-8.0, heading=0.0, facing=0.0)
    result = run_world_seeded(world, cfg)
    assert result.status is NavStatus.FOCUSED
    face_rows = [row for row in result.log if row['kind'] == 'face']
    assert face_rows
    for row in face_rows:
        assert row['radius'] == pytest.approx(expected)
        assert math.hypot(row['joy_x2'] - 381.0, row['joy_y2'] - 779.0) == pytest.approx(expected, abs=0.5)
    assert_limits(result, cfg)


# ---------------------------------------------------------------- marker gap coast + close camera bearing


def _gap_round(look, marker, state=FocusState.PLAIN):
    return _Round((look, look, look), (0.0, 0.0), marker, False, (state,) * 3, True, (False, None))


@pytest.mark.parametrize(('shift', 'ages', 'waits'), [
    (Shift(0, 0, 1, 0, 0, 1, 4), [1, 2], 0),
    (Shift(5, 0, 1, 5, 0, 1, 4), [], 2),
    (Shift(0, 0, 1, 0, 0, 0, 0), [], 2),
])
def test_marker_gap_coast_requires_stationary_evidence(shift, ages, waits) -> None:
    world = SimWorld(npc_x=80.0)
    cfg = NavConfig(marker_gap_rounds=2, max_rounds=4)
    nav = Navigator(world.ports(), config=cfg, sensors=replace(world.sensors(), shift=lambda a, b: shift))
    frame = world.capture()
    obs = world.observe(frame)
    look = _Look(frame, obs, QuestScreen.WORLD_COMPANION)
    present = _gap_round(look, Marker(165.0, 102.2, 'inside'))
    absent = _gap_round(look, None)
    scripted = chain(iter([present, absent, absent]), repeat(present))
    nav._measure_round = lambda names: next(scripted)  # type: ignore[method-assign]
    nav._face_target = lambda rd, marker: True  # type: ignore[method-assign]
    events = []
    nav.ports.input_context['_event_sink'] = lambda kind, fields: events.append((kind, fields))
    result = nav.navigate(profile())
    hold_ages = [fields['age_rounds'] for kind, fields in events if kind == 'marker_gap_hold']
    assert hold_ages == ages
    assert result.pulses == 0
    assert world.joystick_calls == 0
    assert result.signals.count(ReasonCode.WAIT_NPC_SCRIPTED) == waits


def test_marker_gap_expiry_resumes_scripted_npc_wait() -> None:
    world = SimWorld(npc_x=80.0)
    cfg = NavConfig(marker_gap_rounds=2)
    shift = Shift(0, 0, 1, 0, 0, 1, 4)
    nav = Navigator(world.ports(), config=cfg, sensors=replace(world.sensors(), shift=lambda a, b: shift))
    frame = world.capture()
    obs = world.observe(frame)
    look = _Look(frame, obs, QuestScreen.WORLD_COMPANION)
    present = _gap_round(look, Marker(165.0, 102.2, 'inside'))
    absent = _gap_round(look, None)
    scripted = chain(iter([present]), repeat(absent))
    nav._measure_round = lambda names: next(scripted)  # type: ignore[method-assign]
    nav._navigate_step = lambda rd: None  # type: ignore[method-assign]
    events = []
    nav.ports.input_context['_event_sink'] = lambda kind, fields: events.append((kind, fields))
    result = nav.navigate(profile())
    hold_ages = [fields['age_rounds'] for kind, fields in events if kind == 'marker_gap_hold']
    assert hold_ages == [1, 2]
    assert result.status is NavStatus.LOST_TARGET
    assert result.note == 'marker_absent_npc_seen'
    assert result.signals.count(ReasonCode.WAIT_NPC_SCRIPTED) == 3
    assert result.pulses == 0


@pytest.mark.parametrize(('bearing', 'expected'), [(90.0, -185), (-90.0, 185)])
def test_close_camera_bearing_drags_toward_close_marker(bearing, expected) -> None:
    ports, sensors, drags, pulses = _bearing_world(FocusState.ABSENT, bearing, 1.4)
    sensors = replace(sensors, facing=lambda fr: 0.0)
    cfg = NavConfig(
        max_rounds=1, close_camera_bearing_m=2.0,
        allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN),
    )
    result = Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags == [expected]
    assert pulses == []
    assert result.log[0]['kind'] == 'camera_bearing'


@pytest.mark.parametrize(('focus', 'dist_m'), [
    (FocusState.ABSENT, 2.1),
    (FocusState.PLAIN, 1.4),
    (FocusState.ABSENT, 0.3),
])
def test_close_camera_bearing_negative_cases_no_drag(focus, dist_m) -> None:
    """No close drag beyond the opt-in radius, with a visible plate, or overlapping the player."""
    ports, sensors, drags, pulses = _bearing_world(focus, 90.0, dist_m)
    sensors = replace(sensors, facing=lambda fr: 0.0)
    cfg = NavConfig(
        max_rounds=1, close_camera_bearing_m=2.0,
        allowed_world_screens=(QuestScreen.UNKNOWN, QuestScreen.WORLD_PLAIN),
    )
    Navigator(ports, config=cfg, sensors=sensors).navigate(profile())
    assert drags == []
