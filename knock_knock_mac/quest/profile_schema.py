"""同伴任务 JSON 档案的手写校验器：只用标准库，不用 jsonschema。"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

MAX_PROFILE_BYTES = 65536
MAX_PROFILE_READ_BYTES = MAX_PROFILE_BYTES + 1
MAX_DEPTH = 6
MAX_STEPS = 100
MAX_STRING_CHARS = 200
MAX_LIST_ITEMS = 100
SCHEMA_VERSION = 1

_ID_RE = re.compile(r'^[a-z0-9_]{1,40}$')
_COORD_RE = re.compile(r'(?<!\d)\d{1,4}\s*,\s*\d{1,4}(?!\d)')
_URL_RE = re.compile(r'(?i)(?:https?://|www\.)')
_CODE_RE = re.compile(r'(?i)(?:\bimport\s+|(?:eval|exec)\s*\(|subprocess|os\.|sys\.)')

_PROFILE_KEYS = frozenset({
    'schema_version', 'character_id', 'event_id', 'contact_names', 'full_names',
    'card_title', 'meet_tracker_anchors', 'arrival_intertitles', 'steps',
    'exit_confirm_patterns', 'notes', 'trust_task',
})
_NAME_KEYS = frozenset({'text', 'source', 'origin'})
_STEP_KEYS = frozenset({'step_id', 'kind', 'prompt_anchors', 'answers', 'notes'})
_TRUST_TASK_KEYS = frozenset({'event_id', 'title_texts', 'objective_name_texts', 'reward_labels'})
_ANSWER_KEYS = frozenset({'text', 'preferred', 'source', 'origin'})
_SOURCES = frozenset({'observed', 'guide', 'imported', 'unknown'})
_STEP_KINDS = frozenset({'choice', 'single', 'advance'})


class ProfileValidationError(ValueError):
    """档案 JSON 形状或内容不合法。"""


def _fail(path: str, message: str) -> None:
    raise ProfileValidationError(f'{path}: {message}')


def _check_string(value: Any, path: str) -> str:
    if not isinstance(value, str):
        _fail(path, '必须是字符串')
    if len(value) > MAX_STRING_CHARS:
        _fail(path, f'字符串超过 {MAX_STRING_CHARS} 字符')
    for ch in value:
        if unicodedata.category(ch).startswith('C'):
            _fail(path, '含控制、隐藏或方向控制字符')
    if _URL_RE.search(value):
        _fail(path, '含 URL')
    if '/' in value or '\\' in value:
        _fail(path, '含路径分隔符')
    if _COORD_RE.search(value):
        _fail(path, '含疑似坐标')
    if _CODE_RE.search(value):
        _fail(path, '含疑似代码或命令')
    return value


def _check_string_list(value: Any, path: str, allow_empty: bool = True) -> list[str]:
    if not isinstance(value, list):
        _fail(path, '必须是数组')
    if len(value) > MAX_LIST_ITEMS:
        _fail(path, f'数组超过 {MAX_LIST_ITEMS} 项')
    if not allow_empty and not value:
        _fail(path, '数组不能为空')
    return [_check_string(item, f'{path}[{index}]') for index, item in enumerate(value)]


def _check_depth(value: Any, depth: int, path: str) -> None:
    if depth > MAX_DEPTH:
        _fail(path, f'JSON 深度超过 {MAX_DEPTH}')
    if isinstance(value, dict):
        for key, item in value.items():
            _check_depth(item, depth + 1, f'{path}.{key}' if path else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_depth(item, depth + 1, f'{path}[{index}]')


def _check_numbers(value: Any, path: str) -> None:
    """schema_version 以外禁止一切数字；bool 不算数字。"""
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        if path != 'schema_version':
            _fail(path, 'schema_version 以外禁止数字')
        return
    if isinstance(value, dict):
        for key, item in value.items():
            child = f'{path}.{key}' if path else str(key)
            _check_numbers(item, child)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_numbers(item, f'{path}[{index}]')


def _check_keys(data: dict[str, Any], allowed: frozenset[str], required: frozenset[str], path: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        _fail(path, f'未知键 {unknown[0]}')
    missing = sorted(required - set(data))
    if missing:
        _fail(path, f'缺少键 {missing[0]}')


def _check_id(value: Any, path: str) -> str:
    text = _check_string(value, path)
    if not _ID_RE.fullmatch(text):
        _fail(path, '必须匹配 ^[a-z0-9_]{1,40}$')
    return text


def _check_name(value: Any, path: str) -> None:
    if not isinstance(value, dict):
        _fail(path, '必须是对象')
    _check_keys(value, _NAME_KEYS, _NAME_KEYS, path)
    _check_string(value['text'], f'{path}.text')
    if value['source'] not in _SOURCES:
        _fail(f'{path}.source', '来源不合法')
    _check_string(value['origin'], f'{path}.origin')


def _check_answer(value: Any, path: str) -> None:
    if not isinstance(value, dict):
        _fail(path, '必须是对象')
    _check_keys(value, _ANSWER_KEYS, _ANSWER_KEYS, path)
    _check_string(value['text'], f'{path}.text')
    if not isinstance(value['preferred'], bool):
        _fail(f'{path}.preferred', '必须是布尔值')
    if value['source'] not in _SOURCES:
        _fail(f'{path}.source', '来源不合法')
    _check_string(value['origin'], f'{path}.origin')


def _check_step(value: Any, path: str) -> None:
    if not isinstance(value, dict):
        _fail(path, '必须是对象')
    _check_keys(value, _STEP_KEYS, frozenset({'step_id', 'kind', 'prompt_anchors', 'answers'}), path)
    _check_id(value['step_id'], f'{path}.step_id')
    kind = value['kind']
    if kind not in _STEP_KINDS:
        _fail(f'{path}.kind', '步骤类型不合法')
    anchors = _check_string_list(value['prompt_anchors'], f'{path}.prompt_anchors')
    if kind in ('choice', 'single') and not anchors:
        _fail(f'{path}.prompt_anchors', 'CHOICE/SINGLE 必须有锚点')
    if not isinstance(value['answers'], list):
        _fail(f'{path}.answers', '必须是数组')
    if len(value['answers']) > MAX_LIST_ITEMS:
        _fail(f'{path}.answers', f'数组超过 {MAX_LIST_ITEMS} 项')
    if kind in ('choice', 'single') and not value['answers']:
        _fail(f'{path}.answers', 'CHOICE/SINGLE 答案不能为空')
    if kind == 'advance' and value['answers']:
        _fail(f'{path}.answers', 'ADVANCE 不能带答案')
    for index, answer in enumerate(value['answers']):
        _check_answer(answer, f'{path}.answers[{index}]')
    if 'notes' in value:
        _check_string(value['notes'], f'{path}.notes')


def validate_profile_data(data: Any) -> None:
    """校验解析后的档案对象；不合法时抛 ProfileValidationError。"""
    if not isinstance(data, dict):
        _fail('$', '根必须是对象')
    _check_depth(data, 1, '$')
    _check_numbers(data, '')
    _check_keys(data, _PROFILE_KEYS, _PROFILE_KEYS - {'notes', 'trust_task'}, '$')

    version = data['schema_version']
    if isinstance(version, bool) or not isinstance(version, int) or version != SCHEMA_VERSION:
        _fail('schema_version', f'必须等于 {SCHEMA_VERSION}')
    _check_id(data['character_id'], 'character_id')
    _check_id(data['event_id'], 'event_id')

    for field in ('contact_names', 'full_names'):
        if not isinstance(data[field], list) or not data[field]:
            _fail(field, '必须是非空数组')
        if len(data[field]) > MAX_LIST_ITEMS:
            _fail(field, f'数组超过 {MAX_LIST_ITEMS} 项')
        for index, item in enumerate(data[field]):
            _check_name(item, f'{field}[{index}]')

    _check_string(data['card_title'], 'card_title')
    _check_string_list(data['meet_tracker_anchors'], 'meet_tracker_anchors', allow_empty=False)
    _check_string_list(data['arrival_intertitles'], 'arrival_intertitles')

    if not isinstance(data['steps'], list):
        _fail('steps', '必须是数组')
    if len(data['steps']) > MAX_STEPS:
        _fail('steps', f'步骤超过 {MAX_STEPS} 个')
    step_ids: set[str] = set()
    for index, step in enumerate(data['steps']):
        _check_step(step, f'steps[{index}]')
        step_id = step['step_id']
        if step_id in step_ids:
            _fail(f'steps[{index}].step_id', '步骤 ID 重复')
        step_ids.add(step_id)

    patterns = _check_string_list(data['exit_confirm_patterns'], 'exit_confirm_patterns', allow_empty=False)
    for index, pattern in enumerate(patterns):
        if pattern.count('<name>') != 1:
            _fail(f'exit_confirm_patterns[{index}]', '必须恰好一个 <name>')
    if 'trust_task' in data:
        task = data['trust_task']
        if not isinstance(task, dict):
            _fail('trust_task', '必须是对象')
        _check_keys(task, _TRUST_TASK_KEYS, frozenset({'event_id', 'title_texts', 'objective_name_texts'}), 'trust_task')
        _check_id(task['event_id'], 'trust_task.event_id')
        _check_string_list(task['title_texts'], 'trust_task.title_texts', allow_empty=False)
        _check_string_list(task['objective_name_texts'], 'trust_task.objective_name_texts', allow_empty=False)
        if 'reward_labels' in task:
            _check_string_list(task['reward_labels'], 'trust_task.reward_labels')
    if 'notes' in data:
        _check_string(data['notes'], 'notes')
