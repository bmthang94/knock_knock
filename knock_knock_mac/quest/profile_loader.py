"""同伴任务 JSON 档案加载器：大小、重复键、特殊数字和形状全部失败关闭。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..trust.textnorm import normalize
from .errors import ReasonCode
from .profile_schema import MAX_PROFILE_READ_BYTES, ProfileValidationError, validate_profile_data
from .profiles import QuestAnswer, QuestContactName, QuestProfile, QuestSource, QuestStep, QuestStepKind, TrustTaskSpec


class ProfileInvalid(ValueError):
    """档案不合法；reason 固定为 profile_invalid，供上层写入 RunResult。"""

    reason = ReasonCode.PROFILE_INVALID

    def __init__(self, path: str, errors: list[str]) -> None:
        self.path = path
        self.errors = tuple(errors)
        super().__init__(f'{path}: {"; ".join(errors)}')


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProfileValidationError(f'重复键 {key}')
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ProfileValidationError(f'非法数字常量 {value}')


def parse_profile_bytes(raw: bytes, path: str = '<bytes>') -> dict[str, Any]:
    """把原始字节解析并校验成一个档案对象。"""
    errors: list[str] = []
    if len(raw) >= MAX_PROFILE_READ_BYTES:
        raise ProfileInvalid(path, [f'文件超过 64 KB: {len(raw)} bytes'])
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ProfileInvalid(path, [f'不是合法 UTF-8: {exc}']) from exc
    try:
        data = json.loads(
            text,
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_constant,
        )
        validate_profile_data(data)
    except ProfileValidationError as exc:
        errors.append(str(exc))
    except json.JSONDecodeError as exc:
        errors.append(f'JSON 解析失败: {exc}')
    if errors:
        raise ProfileInvalid(path, errors)
    if not isinstance(data, dict):
        raise ProfileInvalid(path, ['根必须是对象'])
    return data


def _quest_source(value: str) -> QuestSource:
    return QuestSource(value)


def _contact_from_data(data: dict[str, Any]) -> QuestContactName:
    return QuestContactName(
        text=data['text'],
        source=_quest_source(data['source']),
        origin=data['origin'],
    )


def profile_from_data(data: dict[str, Any]) -> QuestProfile:
    """把已校验字典转成内存档案。调用前必须再过 validate_profile_data。"""
    validate_profile_data(data)
    steps: list[QuestStep] = []
    for step_data in data['steps']:
        answers = tuple(
            QuestAnswer(
                text=answer['text'],
                preferred=answer['preferred'],
                source=_quest_source(answer['source']),
                origin=answer['origin'],
            )
            for answer in step_data['answers']
        )
        steps.append(QuestStep(
            step_id=step_data['step_id'],
            kind=QuestStepKind(step_data['kind']),
            prompt_anchors=tuple(step_data['prompt_anchors']),
            answers=answers,
            notes=step_data.get('notes', ''),
        ))
    return QuestProfile(
        character_id=data['character_id'],
        event_id=data['event_id'],
        contact_names=tuple(_contact_from_data(item) for item in data['contact_names']),
        full_names=tuple(_contact_from_data(item) for item in data['full_names']),
        card_title=data['card_title'],
        meet_tracker_anchors=tuple(data['meet_tracker_anchors']),
        arrival_intertitles=tuple(data['arrival_intertitles']),
        steps=tuple(steps),
        exit_confirm_patterns=tuple(data['exit_confirm_patterns']),
        notes=data.get('notes', ''),
        trust_task=None if 'trust_task' not in data else TrustTaskSpec(
            event_id=data['trust_task']['event_id'],
            title_texts=tuple(data['trust_task']['title_texts']),
            objective_name_texts=tuple(data['trust_task']['objective_name_texts']),
            reward_labels=tuple(data['trust_task'].get('reward_labels', [])),
        ),
    )


def load_profile(path: Path) -> QuestProfile:
    """读取并校验一个 JSON 档案。"""
    profile_path = Path(path)
    try:
        with profile_path.open('rb') as file:
            raw = file.read(MAX_PROFILE_READ_BYTES)
    except OSError as exc:
        raise ProfileInvalid(str(profile_path), [f'读取失败: {exc}']) from exc
    return profile_from_data(parse_profile_bytes(raw, str(profile_path)))


def load_profiles(paths: list[Path] | tuple[Path, ...]) -> dict[str, QuestProfile]:
    """加载多个档案；事件 ID 或归一化卡标题重复即整批失败。"""
    profiles: dict[str, QuestProfile] = {}
    titles: dict[str, str] = {}
    for path in paths:
        profile = load_profile(Path(path))
        if profile.event_id in profiles:
            raise ProfileInvalid(str(path), [f'event_id 重复: {profile.event_id}'])
        title_key = normalize(profile.card_title)
        if title_key in titles:
            raise ProfileInvalid(str(path), [f'card_title 归一化后重复: {profile.card_title}'])
        titles[title_key] = profile.event_id
        profiles[profile.event_id] = profile
    return profiles


def load_profile_directory(directory: Path) -> dict[str, QuestProfile]:
    """按文件名顺序加载一个目录里的全部 .json 档案。"""
    root = Path(directory)
    return load_profiles(tuple(sorted(root.glob('*.json'))))


def load_bundled_profiles() -> dict[str, QuestProfile]:
    """加载邀约同行运行器使用的默认档案；无对话步骤的 Trust 专用档案不进入邀约扫描。"""
    profiles = load_profile_directory(Path(__file__).parent / 'profiles')
    return {event_id: profile for event_id, profile in profiles.items() if profile.steps}


def load_trust_profiles() -> dict[str, QuestProfile]:
    """按文件顺序加载所有带 trust_task 的随包档案，包括 Trust 专用无对话档案。"""
    profiles = load_profile_directory(Path(__file__).parent / 'profiles')
    return {event_id: profile for event_id, profile in profiles.items() if profile.trust_task is not None}
