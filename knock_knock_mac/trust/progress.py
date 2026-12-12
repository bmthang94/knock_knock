"""单个约会的进度持久化：JSON 文件、原子写、严格校验。

安全底线：文件有任何不对劲 = 状态不可读（load_error）。
此时 get 返回 None、invite_possibly_sent 为 True（绝不重发）、completed_count 为 0，
并且**一切写操作抛 ProgressUnreadable** —— 绝不覆盖可能是证据的坏文件。

与插件的 invite_done 无关——那是「今天邀过谁」，这里是「这一次约会走到哪」。
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
from uuid import uuid4

from .profiles import EventProfile
from .textnorm import normalize


class ProgressUnreadable(Exception):
    """进度文件不可读时的异常：拒绝任何写入，防止覆盖证据。"""


class Stage(str, Enum):
    INVITE_UNCONFIRMED = 'invite_unconfirmed'  # 点了邀约但结果没读出来，永不自动重发
    SCHEDULED = 'scheduled'                    # 日程已确认
    IN_ENCOUNTER = 'in_encounter'              # 赴约对话中
    COMPLETED = 'completed'                    # 已完成（只计一次）


@dataclass(frozen=True)
class AppointmentRecord:
    key: str
    character_id: str
    event_id: str
    slot_text: str
    stage: Stage
    answered_steps: int
    encounter_checkpoint: str | None = None

    def to_dict(self) -> dict:
        data = {
            'key': self.key,
            'character_id': self.character_id,
            'event_id': self.event_id,
            'slot_text': self.slot_text,
            'stage': self.stage.value,
            'answered_steps': self.answered_steps,
        }
        if self.encounter_checkpoint is not None:
            data['encounter_checkpoint'] = self.encounter_checkpoint
        return data


def _parse_record(key: str, data: object) -> AppointmentRecord:
    """严格解析一条记录；任何字段不对都抛 ValueError。"""
    if not isinstance(data, dict):
        raise ValueError('record not a dict')
    if data.get('key') != key or not isinstance(key, str):
        raise ValueError('record key mismatch')
    character_id = data.get('character_id')
    event_id = data.get('event_id')
    stage_raw = data.get('stage')
    answered_steps = data.get('answered_steps')
    if not isinstance(character_id, str) or not isinstance(event_id, str):
        raise ValueError('character_id/event_id not str')
    if not isinstance(stage_raw, str):
        raise ValueError('stage not str')
    stage = Stage(stage_raw)  # 未知值抛 ValueError
    # bool 是 int 的子类，必须单独拒绝
    if isinstance(answered_steps, bool) or not isinstance(answered_steps, int) or answered_steps < 0:
        raise ValueError('answered_steps invalid')
    slot_text = data.get('slot_text', '')
    if not isinstance(slot_text, str):
        raise ValueError('slot_text not str')
    checkpoint = data.get('encounter_checkpoint')
    if checkpoint is not None and not isinstance(checkpoint, str):
        raise ValueError('encounter_checkpoint not str')
    return AppointmentRecord(
        key=key, character_id=character_id, event_id=event_id,
        slot_text=slot_text, stage=stage, answered_steps=answered_steps,
        encounter_checkpoint=checkpoint,
    )


def appointment_key(profile: EventProfile, date_text: str, slot_text: str) -> str | None:
    """约会身份键。日期或时段归一化为空 = 身份不明，返回 None（不允许猜）。"""
    date_n = normalize(date_text)
    slot_n = normalize(slot_text)
    if not date_n or not slot_n:
        return None
    return f'{profile.character_id}|{profile.event_id}|{date_n}|{slot_n}'


def _pending_key(profile: EventProfile) -> str:
    return f'pending|{profile.character_id}|{profile.event_id}'


class ProgressStore:
    """JSON 进度文件，严格加载：

    - 文件不存在 = 合法的空 store；
    - 文件存在但形状不是 {'records': {key: record}} 或任一记录字段不对 = load_error，
      记录清空、只读查询降级、写操作抛 ProgressUnreadable（不碰磁盘）。
    """

    def __init__(self, path: Path) -> None:
        self.path: Path = Path(path)
        self.load_error: bool = False
        self._records: dict[str, AppointmentRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or 'records' not in data:
                raise ValueError('missing records')
            records_raw = data['records']
            if not isinstance(records_raw, dict):
                raise ValueError('records not a dict')
            parsed: dict[str, AppointmentRecord] = {}
            for key, item in records_raw.items():
                if not isinstance(key, str):
                    raise ValueError('key not str')
                parsed[key] = _parse_record(key, item)
            self._records = parsed
        except (ValueError, TypeError, KeyError, json.JSONDecodeError, OSError, UnicodeDecodeError):
            self.load_error = True
            self._records = {}

    def _check_writable(self) -> None:
        if self.load_error:
            raise ProgressUnreadable(f'进度文件不可读，拒绝写入: {self.path}')

    def _save(self) -> None:
        """原子写：先写临时文件再 replace，避免中途断电留半个文件。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {'records': {k: r.to_dict() for k, r in self._records.items()}},
            ensure_ascii=False, indent=2,
        )
        fd, tmp_name = tempfile.mkstemp(dir=str(self.path.parent), suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(payload)
            os.replace(tmp_name, self.path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # ─── 只读查询（坏文件时降级但不抛错） ─────────────────────

    def get(self, key: str) -> AppointmentRecord | None:
        if self.load_error:
            return None
        return self._records.get(key)

    def invite_possibly_sent(self, profile: EventProfile) -> bool:
        """是否可能已发过邀约：有待确认记录，或进度文件本身就是坏的。"""
        if self.load_error:
            return True
        return _pending_key(profile) in self._records

    def completed_count(self, character_id: str, event_id: str) -> int:
        """该角色该事件已完成的 distinct 约会数（不同 key 各计一次）。"""
        if self.load_error:
            return 0
        return sum(
            1 for r in self._records.values()
            if r.stage == Stage.COMPLETED
            and r.character_id == character_id
            and r.event_id == event_id
        )

    # ─── 写操作（坏文件时全部抛 ProgressUnreadable） ─────────

    def put(self, record: AppointmentRecord) -> None:
        self._check_writable()
        self._write_records({**self._records, record.key: record})

    def _write_records(self, records: dict[str, AppointmentRecord]) -> None:
        previous = self._records
        self._records = records
        try:
            self._save()
        except OSError as exc:
            self._records = previous
            self.load_error = True
            raise ProgressUnreadable(f'Cannot write progress: {self.path}') from exc

    def begin_encounter(self, profile: EventProfile, checkpoint: str, key: str | None) -> str:
        """Register a witnessed start. A new visible start can have no game date or slot."""
        self._check_writable()
        if key is None:
            key = f'{profile.character_id}|{profile.event_id}|encounter-{uuid4().hex}'
        rec = self._get_or_create(key)
        if rec.stage == Stage.COMPLETED:
            raise ProgressUnreadable('Encounter already completed')
        records = {
            k: replace(r, encounter_checkpoint=None)
            if r.character_id == profile.character_id and r.event_id == profile.event_id
            and r.encounter_checkpoint is not None else r
            for k, r in self._records.items()
        }
        records[key] = replace(rec, stage=Stage.IN_ENCOUNTER, encounter_checkpoint=checkpoint)
        self._write_records(records)
        return key

    def resume_encounter(self, profile: EventProfile, checkpoint: str) -> str | None:
        hits = [
            r for r in self._records.values()
            if r.character_id == profile.character_id and r.event_id == profile.event_id
            and r.stage == Stage.IN_ENCOUNTER and r.encounter_checkpoint is not None
        ]
        if len(hits) == 1 and checkpoint and hits[0].encounter_checkpoint == checkpoint:
            return hits[0].key
        return None

    def checkpoint_encounter(self, key: str, checkpoint: str, answered: int | None = None) -> None:
        """An empty checkpoint fences off an input whose transition is still unconfirmed."""
        rec = self.get(key)
        if rec is None or rec.stage != Stage.IN_ENCOUNTER or rec.encounter_checkpoint is None:
            raise ProgressUnreadable('Encounter is not active')
        self.put(replace(rec, encounter_checkpoint=checkpoint,
                         answered_steps=max(rec.answered_steps, answered or 0)))

    def mark_invite_unconfirmed(self, profile: EventProfile) -> None:
        """邀约点了但结果读不出来：记下「可能已发过」。"""
        self.put(AppointmentRecord(
            key=_pending_key(profile),
            character_id=profile.character_id,
            event_id=profile.event_id,
            slot_text='',
            stage=Stage.INVITE_UNCONFIRMED,
            answered_steps=0,
        ))

    def clear_pending(self, profile: EventProfile) -> None:
        """日程确认后清除待确认记录（只在确认后调用）。"""
        self._check_writable()
        if _pending_key(profile) in self._records:
            del self._records[_pending_key(profile)]
            self._save()

    def _get_or_create(self, key: str) -> AppointmentRecord:
        rec = self._records.get(key)
        if rec is None:
            parts = key.split('|')
            character_id = parts[0] if len(parts) > 0 else ''
            event_id = parts[1] if len(parts) > 1 else ''
            slot_text = parts[3] if len(parts) > 3 else ''
            rec = AppointmentRecord(
                key=key, character_id=character_id, event_id=event_id,
                slot_text=slot_text, stage=Stage.IN_ENCOUNTER, answered_steps=0,
            )
        return rec

    def record_step(self, key: str, answered_steps: int) -> None:
        """记下已确认推进到的步数（只增不退）。"""
        self._check_writable()
        rec = self._get_or_create(key)
        if rec.stage != Stage.COMPLETED and answered_steps > rec.answered_steps:
            self.put(AppointmentRecord(
                key=rec.key, character_id=rec.character_id, event_id=rec.event_id,
                slot_text=rec.slot_text,
                stage=Stage.IN_ENCOUNTER if rec.stage != Stage.SCHEDULED else rec.stage,
                answered_steps=answered_steps,
            ))

    def record_completion(self, key: str) -> bool:
        """记一次完成。同一个 key 只有第一次返回 True，绝不重复计数。"""
        self._check_writable()
        rec = self._get_or_create(key)
        if rec.stage == Stage.COMPLETED:
            return False
        self.put(AppointmentRecord(
            key=rec.key, character_id=rec.character_id, event_id=rec.event_id,
            slot_text=rec.slot_text, stage=Stage.COMPLETED,
            answered_steps=rec.answered_steps,
        ))
        return True
