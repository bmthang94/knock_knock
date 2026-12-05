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
