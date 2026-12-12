"""同伴任务锁和进度文件：严格读取、原子写入、坏文件绝不覆盖。"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
from typing import Any

from ..trust.textnorm import normalize

# Trust schedule stages must only advance in this order.
TRUST_STAGE_ORDER = ('schedule_opened', 'goto_done', 'arrived', 'skipped', 'rewards_claimed', 'closed')


class ProgressUnreadable(Exception):
    """进度文件不可读或不可写；调用方必须停手，不能覆盖证据。"""


class LockConflict(Exception):
    """锁状态不允许本次转换。"""


class LockState(str, Enum):
    """一个同伴任务锁的生命周期。"""

    INVITE_UNCONFIRMED = 'invite_unconfirmed'
    IN_PROGRESS = 'in_progress'
    COMPLETED = 'completed'
    PENDING_VERIFY = 'pending_verify'
    CLOSED_DONE = 'closed_done'
    CLOSED_EXPIRED = 'closed_expired'


@dataclass(frozen=True)
class QuestLockRecord:
    """一个角色事件的当前锁；set_seq 在进入完成/待核实时记录。"""

    key: str
    character_id: str
    event_id: str
    card_title: str
    state: LockState
    set_seq: int | None
    stage: str | None
    main_done: bool
    trust_seen: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            'key': self.key,
            'character_id': self.character_id,
            'event_id': self.event_id,
            'card_title': self.card_title,
            'state': self.state.value,
            'set_seq': self.set_seq,
            'stage': self.stage,
            'main_done': self.main_done,
            'trust_seen': self.trust_seen,
        }


def _key(character_id: str, event_id: str) -> str:
    return f'{character_id}|{event_id}'


def _parse_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f'{name} not bool')
    return value


def _parse_optional_int(value: Any, name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f'{name} invalid')
    return value


def _parse_record(key: str, data: Any) -> QuestLockRecord:
    if not isinstance(data, dict):
        raise ValueError('record not dict')
    required = {
        'key', 'character_id', 'event_id', 'card_title', 'state', 'set_seq',
        'stage', 'main_done', 'trust_seen',
    }
    if set(data) != required:
        raise ValueError('record keys mismatch')
    if data['key'] != key:
        raise ValueError('record key mismatch')
    character_id = data['character_id']
    event_id = data['event_id']
    card_title = data['card_title']
    if not isinstance(character_id, str) or not isinstance(event_id, str) or not isinstance(card_title, str):
        raise ValueError('identity not str')
    state = LockState(data['state'])
    set_seq = _parse_optional_int(data['set_seq'], 'set_seq')
    stage = data['stage']
    if stage is not None and not isinstance(stage, str):
        raise ValueError('stage not str')
    return QuestLockRecord(
        key=key,
        character_id=character_id,
        event_id=event_id,
        card_title=card_title,
        state=state,
        set_seq=set_seq,
        stage=stage,
        main_done=_parse_bool(data['main_done'], 'main_done'),
        trust_seen=_parse_bool(data['trust_seen'], 'trust_seen'),
    )


class QuestProgressStore:
    """quest_progress.json 的严格 store；所有修改都经同一个原子写函数。"""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.load_error = False
        self._run_seq = 0
        self._records: dict[str, QuestLockRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or set(data) != {'run_seq', 'records'}:
                raise ValueError('root keys mismatch')
            run_seq = data['run_seq']
            if isinstance(run_seq, bool) or not isinstance(run_seq, int) or run_seq < 0:
                raise ValueError('run_seq invalid')
            records_raw = data['records']
            if not isinstance(records_raw, dict):
                raise ValueError('records not dict')
            records: dict[str, QuestLockRecord] = {}
            for key, item in records_raw.items():
                if not isinstance(key, str):
                    raise ValueError('record key not str')
                records[key] = _parse_record(key, item)
            self._run_seq = run_seq
            self._records = records
        except (ValueError, TypeError, KeyError, json.JSONDecodeError, OSError, UnicodeDecodeError):
            self.load_error = True
            self._run_seq = 0
            self._records = {}

    @property
    def run_seq(self) -> int:
        """当前真实运行序号；坏文件时拒绝给出可能错误的值。"""
        if self.load_error:
            raise ProgressUnreadable(f'进度文件不可读: {self.path}')
        return self._run_seq

    def _check_writable(self) -> None:
        if self.load_error:
            raise ProgressUnreadable(f'进度文件不可读，拒绝写入: {self.path}')

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                'run_seq': self._run_seq,
                'records': {key: record.to_dict() for key, record in self._records.items()},
            },
            ensure_ascii=False,
            indent=2,
        )
        fd, tmp_name = tempfile.mkstemp(dir=str(self.path.parent), suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as file:
                file.write(payload)
                file.flush()
                os.fsync(file.fileno())
            os.replace(tmp_name, self.path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def _write_state(self, run_seq: int, records: dict[str, QuestLockRecord]) -> None:
        old_seq = self._run_seq
        old_records = self._records
        self._run_seq = run_seq
        self._records = records
        try:
            self._save()
        except OSError as exc:
            self._run_seq = old_seq
            self._records = old_records
            self.load_error = True
            raise ProgressUnreadable(f'进度文件不可写: {self.path}') from exc

    def _write_records(self, records: dict[str, QuestLockRecord]) -> None:
        self._write_state(self._run_seq, records)

    def begin_real_run(self, run_id: str) -> int:
        """真实运行读完首轮联系人后调用一次：run_seq 原子加一并返回新值。"""
        self._check_writable()
        if not isinstance(run_id, str) or not run_id:
            raise ValueError('run_id 必须是非空字符串')
        new_seq = self._run_seq + 1
        self._write_state(new_seq, dict(self._records))
        return new_seq

    def state(self, character_id: str, event_id: str) -> LockState | None:
        """读一个锁状态；坏文件按 Phase 2 契约直接抛 ProgressUnreadable。"""
        if self.load_error:
            raise ProgressUnreadable(f'进度文件不可读: {self.path}')
        record = self._records.get(_key(character_id, event_id))
        return None if record is None else record.state

    def get(self, character_id: str, event_id: str) -> QuestLockRecord | None:
        """读完整锁记录；坏文件同样失败关闭。"""
        if self.load_error:
            raise ProgressUnreadable(f'进度文件不可读: {self.path}')
        return self._records.get(_key(character_id, event_id))

    def _existing(self, character_id: str, event_id: str) -> QuestLockRecord | None:
        return self._records.get(_key(character_id, event_id))

    def mark_pending(self, character_id: str, event_id: str, card_title: str) -> None:
        """邀请结果未确认时开新锁；已有未闭锁一律冲突。"""
        self._check_writable()
        current = self._existing(character_id, event_id)
        if current is not None and current.state not in (LockState.CLOSED_DONE, LockState.CLOSED_EXPIRED):
            raise LockConflict(f'锁未关闭: {current.state.value}')
        record = QuestLockRecord(
            key=_key(character_id, event_id),
            character_id=character_id,
            event_id=event_id,
            card_title=card_title,
            state=LockState.INVITE_UNCONFIRMED,
            set_seq=None,
            stage=None,
            main_done=False,
            trust_seen=False,
        )
        self._write_records({**self._records, record.key: record})

    def _transition(
        self,
        character_id: str,
        event_id: str,
        allowed: tuple[LockState, ...],
        target: LockState,
    ) -> QuestLockRecord:
        self._check_writable()
        current = self._existing(character_id, event_id)
        if current is None or current.state not in allowed:
            actual = 'none' if current is None else current.state.value
            raise LockConflict(f'不能从 {actual} 到 {target.value}')
        set_seq = current.set_seq
        if target in (LockState.COMPLETED, LockState.PENDING_VERIFY) and set_seq is None:
            set_seq = self._run_seq
        updated = replace(current, state=target, set_seq=set_seq)
        self._write_records({**self._records, updated.key: updated})
        return updated

    def mark_in_progress(self, character_id: str, event_id: str) -> None:
        """邀请确认后进入执行中。"""
        self._transition(character_id, event_id, (LockState.INVITE_UNCONFIRMED,), LockState.IN_PROGRESS)

    def mark_completed(self, character_id: str, event_id: str) -> None:
        """主任务完成；记录当时 run_seq 到 set_seq。"""
        self._transition(character_id, event_id, (LockState.IN_PROGRESS,), LockState.COMPLETED)

    def mark_pending_verify(self, character_id: str, event_id: str) -> None:
        """主任务疑似完成但还待联系人列表核实。"""
        self._transition(character_id, event_id, (LockState.IN_PROGRESS,), LockState.PENDING_VERIFY)

    def close_done(self, card_title: str) -> None:
        """看到同标题 [已办] 后关闭唯一匹配的完成/待核实锁。"""
        self._check_writable()
        needle = normalize(card_title)
        hits = [
            record for record in self._records.values()
            if (
                record.state in (LockState.COMPLETED, LockState.PENDING_VERIFY)
                or (
                    # A done card also closes an in-progress record whose main
                    # quest finished before the exit transition completed.
                    record.state is LockState.IN_PROGRESS
                    and str(record.stage or '').split('|', 1)[0] == 'exit'
                    and record.main_done is True
                )
            )
            and normalize(record.card_title) == needle
        ]
        if len(hits) != 1:
            raise LockConflict(f'可关闭锁数量不是 1: {len(hits)}')
        updated = replace(hits[0], state=LockState.CLOSED_DONE)
        self._write_records({**self._records, updated.key: updated})

    def close_expired(self, character_id: str, event_id: str) -> None:
        """保留给有过期卡证据后的关闭路径；v1 不由运行器调用。"""
        self._check_writable()
        current = self._existing(character_id, event_id)
        if current is None or current.state in (LockState.CLOSED_DONE, LockState.CLOSED_EXPIRED):
            raise LockConflict('没有可关闭的未闭锁')
        updated = replace(current, state=LockState.CLOSED_EXPIRED)
        self._write_records({**self._records, updated.key: updated})

    def checkpoint(
        self,
        character_id: str,
        event_id: str,
        stage: str,
        main_done: bool,
        trust_seen: bool,
    ) -> None:
        """更新执行检查点；只允许在未关闭的执行/完成/待核实状态上写。"""
        self._check_writable()
        if not isinstance(stage, str) or not stage:
            raise ValueError('stage 必须是非空字符串')
        if not isinstance(main_done, bool) or not isinstance(trust_seen, bool):
            raise ValueError('main_done/trust_seen 必须是布尔值')
        current = self._existing(character_id, event_id)
        if current is None or current.state not in (
            LockState.IN_PROGRESS,
            LockState.COMPLETED,
            LockState.PENDING_VERIFY,
        ):
            raise LockConflict('当前状态不能写检查点')
        # Ignore attempts to move a known Trust stage backwards.
        current_head = str(current.stage or '').split('|', 1)[0]
        if (
            current_head in TRUST_STAGE_ORDER
            and stage in TRUST_STAGE_ORDER
            and TRUST_STAGE_ORDER.index(stage) < TRUST_STAGE_ORDER.index(current_head)
        ):
            return
        updated = replace(current, stage=stage, main_done=main_done, trust_seen=trust_seen)
        self._write_records({**self._records, updated.key: updated})


def quest_progress_path(trust_base_dir: Path) -> Path:
    """quest_progress.json 固定与 trust_progress 同目录。"""
    return Path(trust_base_dir) / 'quest_progress.json'
