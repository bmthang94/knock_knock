"""TrustPorts 默认值 + act_allowed 闸门的纯测试。不依赖 OD。"""
from __future__ import annotations

import dataclasses

from knock_knock_mac.trust.decisions import (
    EncounterAction,
    EncounterDecision,
    OcrItem,
)
from knock_knock_mac.trust.encounter_runner import EncounterRunner
from knock_knock_mac.trust.ports import TrustPorts
from knock_knock_mac.trust.profiles import BEN, Source, Step
from knock_knock_mac.trust.progress import ProgressStore

# SYNTHETIC 档案：测试用 prompt 锚点，非真实游戏文字
SYN = dataclasses.replace(
    BEN,
    steps=(Step('q1', ('测试答案',), Source.GUIDE, prompt_anchors=('测试提示',), required=True),),
    terminal_anchors=('测试结束',),
)

OBS_KW = dict(
    dialogue_visible=True,
    options=(OcrItem('测试答案', 100, 100),),
    terminal_texts=(),
    trust_increase_seen=False,
    prompt_texts=('测试提示',),
)


def _obs():
    from knock_knock_mac.trust.decisions import EncounterObservation, ScreenKind
    return EncounterObservation(screen_kind=ScreenKind.ENCOUNTER_DIALOGUE, **OBS_KW)


def _obs_after():
    from knock_knock_mac.trust.decisions import EncounterObservation, ScreenKind
    return EncounterObservation(
        screen_kind=ScreenKind.TERMINAL, dialogue_visible=False, options=(),
        terminal_texts=('测试结束',), trust_increase_seen=False, prompt_texts=(),
    )


def test_ports_all_default_none():
    ports = TrustPorts()
    assert ports.read_schedule is None
    assert ports.screen_recognizer is None
    assert ports.encounter_regions is None
    assert ports.advance_point is None
    assert ports.travel_gate is None


def test_act_allowed_blocks_click(tmp_path):
    """act_allowed 返回原因 => stopped(原因)，零 act。"""
    acts = []
    observations = iter([_obs()])
    runner = EncounterRunner(
        observe=lambda: next(observations),
        act=lambda d: acts.append(d),
        store=ProgressStore(tmp_path / 'p.json'),
        profile=SYN,
        key='k',
        act_allowed=lambda d: 'advance_point_unavailable',
    )
    result = runner.run()
    assert result.status == 'stopped'
    assert result.reason == 'advance_point_unavailable'
    assert len(acts) == 0


def test_act_allowed_none_passes(tmp_path):
    """act_allowed 返回 None => 正常点击推进。"""
    acts = []
    seq = [_obs()] + [_obs_after()] * 8
    observations = iter(seq)
    runner = EncounterRunner(
        observe=lambda: next(observations),
        act=lambda d: acts.append(d),
        store=ProgressStore(tmp_path / 'p.json'),
        profile=SYN,
        key='k',
        act_allowed=lambda d: None,
    )
    result = runner.run()
    assert result.status == 'completed'
    assert len(acts) == 1
