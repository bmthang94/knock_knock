"""Navigator 脉冲的 runlog 元数据：不靠坐标反推脉冲种类。"""
from __future__ import annotations

import json
from pathlib import Path

from knock_knock_mac.quest.navigator import NavConfig, Navigator
from knock_knock_mac.quest.runlog import QuestRunLog
from tests.sim_world import SimWorld
from tests.test_quest_navigator import profile


def test_every_navigator_pulse_kind_is_labelled_in_runlog(tmp_path: Path) -> None:
    world = SimWorld(npc_x=80.0)
    log = QuestRunLog(tmp_path, 'nav-meta')
    log.start()
    wrapped = log.wrap_ports(world.ports())
    nav = Navigator(wrapped, NavConfig(), world.sensors())
    rd = nav._measure_round(profile().contact_name_texts)
    assert rd.marker is not None

    kinds = ('primary', 'retry', 'probe', 'sweep', 'forward', 'escape', 'back', 'face', 'focus_a', 'focus_b')
    for index, kind in enumerate(kinds):
        nav._send(kind, 100.0 + index, 20.0 + index, 30.0 + index, 60.0, 0.01, alpha=float(index), source='unit')

    rows = [json.loads(line) for line in log.path.read_text(encoding='utf-8').splitlines()]
    intents = [row for row in rows if row.get('kind') == 'intent' and row.get('input') == 'joystick']
    assert len(intents) == len(kinds)
    assert [row['nav_kind'] for row in intents] == list(kinds)
    for index, row in enumerate(intents):
        assert row['alpha'] == float(index)
        assert row['heading_deg'] == 100.0 + index
        assert row['bearing_deg'] == 20.0 + index
        assert row['phi_deg'] == 30.0 + index
        assert row['source'] == 'unit'
        assert row['marker_x'] == rd.marker.x
        assert row['marker_y'] == rd.marker.y
        assert row['marker_kind'] == rd.marker.kind
        assert row['route_dots'] == 0
        assert isinstance(row['params'], list) and len(row['params']) == 4
    log.close()


def test_unlabelled_direct_joystick_keeps_legacy_shape(tmp_path: Path) -> None:
    world = SimWorld(npc_x=80.0)
    base_ports = world.ports()
    log = QuestRunLog(tmp_path, 'nav-legacy')
    log.start()
    wrapped = log.wrap_ports(base_ports)
    assert wrapped.input_context is base_ports.input_context
    assert wrapped.joystick is not None
    assert wrapped.joystick(100.0, 200.0, 0.1, 0.1)
    rows = [json.loads(line) for line in log.path.read_text(encoding='utf-8').splitlines()]
    intent = next(row for row in rows if row.get('kind') == 'intent' and row.get('input') == 'joystick')
    assert intent['intent_kind'] == 'pulse'
    assert intent['params'] == [100.0, 200.0, 0.1, 0.1]
    assert 'nav_kind' not in intent
    log.close()


def outcome_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if '"pulse_outcome"' in line or '"nav_stop"' in line]


def send_one(tmp_path: Path, name: str, world: SimWorld, kind: str = 'primary') -> list[dict]:
    log = QuestRunLog(tmp_path, name)
    log.start()
    nav = Navigator(log.wrap_ports(world.ports()), NavConfig(), world.sensors())
    nav._measure_round(profile().contact_name_texts)
    nav._send(kind, 0.0, 0.0, 0.0, 60.0, 0.9, source='test')
    if kind == 'focus_a':
        nav._event('nav_stop', {'status': 'focused', 'note': '', 'pulses': nav.pulses, 'pulse_states': {}})
    log.close()
    return outcome_rows(log.path)


def test_pulse_outcome_moved_still_focus_and_stop_counts(tmp_path: Path) -> None:
    moved = [row for row in send_one(tmp_path, 'out-moved', SimWorld(npc_x=80.0)) if row['kind'] == 'pulse_outcome'][0]
    assert moved['nav_kind'] == 'primary'
    assert moved['state'] == 'moved'
    assert moved['shift_d_px'] > 3.0
    assert moved['theta_deg'] is not None
    assert moved['progress_px'] is not None
    assert moved['shift_ok'] is True
    assert moved['ambiguous_retry'] is False
    assert moved['heading_before_deg'] == 0.0
    assert moved['heading_after_deg'] is not None
    assert moved['marker_before'] is not None and moved['marker_after'] is not None
    assert isinstance(moved['intent_id'], int) and moved['pulse_index'] == 1

    still_world = SimWorld(npc_x=80.0, walls=[])
    still_world.move_scale = 0.0
    still = [row for row in send_one(tmp_path, 'out-still', still_world) if row['kind'] == 'pulse_outcome'][0]
    assert still['state'] == 'still'
    assert still['shift_d_px'] == 0.0
    assert still['theta_deg'] is None
    assert still['progress_px'] is None

    focus = [row for row in send_one(tmp_path, 'out-focus', SimWorld(npc_x=80.0), 'focus_a') if row['kind'] == 'pulse_outcome'][0]
    assert focus['state'] is None
    assert focus['shift_d_px'] is None

    world = SimWorld(npc_x=80.0)
    log = QuestRunLog(tmp_path, 'out-stop')
    log.start()
    result = Navigator(log.wrap_ports(world.ports()), NavConfig(), world.sensors()).navigate(profile())
    rows = outcome_rows(log.path)
    stops = [row for row in rows if row['kind'] == 'nav_stop']
    outcomes = [row for row in rows if row['kind'] == 'pulse_outcome']
    assert len(stops) == 1
    assert stops[0]['status'] == result.status.value
    assert stops[0]['pulses'] == result.pulses
    assert sum(sum(v.values()) for v in stops[0]['pulse_states'].values()) == result.pulses
    assert len(outcomes) == result.pulses
    log.close()


def test_pulse_outcome_ambiguous_then_resolved(tmp_path: Path) -> None:
    from dataclasses import replace
    from knock_knock_mac.quest.shift import Shift
    world = SimWorld(npc_x=80.0)
    shifts = iter((Shift(8.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0), Shift(8.0, 0.0, 1.0, 8.0, 0.0, 1.0, 1)))
    sensors = replace(world.sensors(), shift=lambda a, b: next(shifts))
    log = QuestRunLog(tmp_path, 'out-ambig')
    log.start()
    nav = Navigator(log.wrap_ports(world.ports()), NavConfig(), sensors)
    nav._measure_round(profile().contact_name_texts)
    nav._send('primary', 0.0, 0.0, 0.0, 60.0, 0.9, source='test')
    rows = outcome_rows(log.path)
    row = next(row for row in rows if row['kind'] == 'pulse_outcome')
    assert row['state'] == 'moved'
    assert row['ambiguous_retry'] is True
    assert row['shift_ok'] is True
    log.close()
