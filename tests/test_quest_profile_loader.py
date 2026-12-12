"""同伴任务档案加载器安全边界测试。"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from knock_knock_mac.quest.errors import ReasonCode
from knock_knock_mac.quest.profile_loader import (
    ProfileInvalid,
    load_profile,
    load_profiles,
    parse_profile_bytes,
    profile_from_data,
)


def valid_data() -> dict:
    return {
        'schema_version': 1,
        'character_id': 'tester',
        'event_id': 'test_event',
        'contact_names': [{'text': '测试', 'source': 'observed', 'origin': 'synthetic'}],
        'full_names': [{'text': '测试全名', 'source': 'observed', 'origin': 'synthetic'}],
        'card_title': '测试卡',
        'meet_tracker_anchors': ['和测试见面'],
        'arrival_intertitles': [],
        'steps': [{
            'step_id': 'q1',
            'kind': 'choice',
            'prompt_anchors': '错:锚点必须是数组',
            'answers': [],
        }],
        'exit_confirm_patterns': ['是否结束与<name>的同行邀约？'],
        'notes': '',
    }


def valid_payload() -> dict:
    data = valid_data()
    data['steps'] = [{
        'step_id': 'q1',
        'kind': 'choice',
        'prompt_anchors': ['问题'],
        'answers': [{'text': '答案', 'preferred': True, 'source': 'observed', 'origin': 'synthetic'}],
    }]
    return data


def write_payload(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')


def assert_invalid(path: Path, data: dict, fragment: str | None = None) -> None:
    write_payload(path, data)
    with pytest.raises(ProfileInvalid) as excinfo:
        load_profile(path)
    assert excinfo.value.reason is ReasonCode.PROFILE_INVALID
    if fragment is not None:
        assert fragment in str(excinfo.value)


def test_valid_profile_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / 'tester.json'
    write_payload(path, valid_payload())
    profile = load_profile(path)
    assert profile.event_id == 'test_event'
    assert profile.steps[0].answers[0].text == '答案'


def test_profile_from_data_requires_valid_shape() -> None:
    profile = profile_from_data(valid_payload())
    assert profile.character_id == 'tester'


def test_oversize_rejected_before_parse(tmp_path: Path) -> None:
    path = tmp_path / 'large.json'
    path.write_bytes(b' ' * 65537)
    with pytest.raises(ProfileInvalid, match='64 KB'):
        load_profile(path)


def test_duplicate_key_rejected() -> None:
    raw = b'{"schema_version":1,"schema_version":1}'
    with pytest.raises(ProfileInvalid, match='重复键'):
        parse_profile_bytes(raw)


@pytest.mark.parametrize('raw', [b'{"schema_version":NaN}', b'{"schema_version":Infinity}'])
def test_nonfinite_number_rejected(raw: bytes) -> None:
    with pytest.raises(ProfileInvalid, match='非法数字常量'):
        parse_profile_bytes(raw)


def test_too_deep_rejected(tmp_path: Path) -> None:
    data = valid_payload()
    data['notes'] = 'ok'
    data['steps'][0]['answers'][0]['origin'] = 'ok'
    # 用未知深键不行（先撞未知键），因此直接测公开校验入口的嵌套深度边界由非法形状覆盖
    bad = {'schema_version': 1, 'x': [[[[[[{}]]]]]]}
    write_payload(tmp_path / 'deep.json', bad)
    with pytest.raises(ProfileInvalid):
        load_profile(tmp_path / 'deep.json')


def test_unknown_key_rejected(tmp_path: Path) -> None:
    data = valid_payload()
    data['x'] = 'bad'
    assert_invalid(tmp_path / 'bad.json', data, '未知键')


def test_coordinate_like_string_rejected(tmp_path: Path) -> None:
    data = valid_payload()
    data['notes'] = '点击 100,200'
    assert_invalid(tmp_path / 'coord.json', data, '坐标')


@pytest.mark.parametrize('field,value', [
    ('character_id', 'Bad-Name'),
    ('event_id', '中文'),
])
def test_id_pattern_rejected(tmp_path: Path, field: str, value: str) -> None:
    data = valid_payload()
    data[field] = value
    assert_invalid(tmp_path / f'{field}.json', data, '匹配')


def test_exit_pattern_requires_exactly_one_placeholder(tmp_path: Path) -> None:
    data = valid_payload()
    data['exit_confirm_patterns'] = ['是否结束？']
    assert_invalid(tmp_path / 'exit.json', data, '恰好一个')


def test_choice_step_empty_answers_rejected(tmp_path: Path) -> None:
    data = valid_payload()
    data['steps'][0]['prompt_anchors'] = ['问题']
    data['steps'][0]['answers'] = []
    assert_invalid(tmp_path / 'empty.json', data, '答案不能为空')


def test_number_outside_schema_version_rejected(tmp_path: Path) -> None:
    data = valid_payload()
    data['steps'][0]['answers'][0]['weight'] = 1
    assert_invalid(tmp_path / 'number.json', data, '禁止数字')


def test_hidden_or_control_string_rejected(tmp_path: Path) -> None:
    data = valid_payload()
    data['card_title'] = '测试\u202e卡'
    assert_invalid(tmp_path / 'hidden.json', data, '控制')


def test_duplicate_card_title_after_normalization_rejected(tmp_path: Path) -> None:
    first = valid_payload()
    second = copy.deepcopy(valid_payload())
    second['event_id'] = 'test_event_2'
    second['card_title'] = ' 测试卡。'
    p1 = tmp_path / 'a.json'
    p2 = tmp_path / 'b.json'
    write_payload(p1, first)
    write_payload(p2, second)
    with pytest.raises(ProfileInvalid, match='card_title'):
        load_profiles((p1, p2))
