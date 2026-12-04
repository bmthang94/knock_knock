"""选择路线历史：严格 JSON 持久化，与 ProgressStore 完全分离。

安全底线同 progress.py：文件不可读 => 读降级（tried/查询返回空）、
写抛 RouteHistoryUnreadable，坏文件绝不覆盖，原子写。
追加式语义：冲突观察全部保留，绝不覆盖。

语义铁律（owner 定稿）：
- DM 回复是「路线选择」，没有直接信赖奖励：reward 恒为 not_applicable，
  DM 选项绝不按信赖排名；
- NPC 遭遇里奖励可观察，但无读数 = unknown，绝不是零；
- milestone 是上下文 key 的一部分，未知 milestone 恒 'unknown'，
  绝不继承已知 milestone 的结果。
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from .textnorm import normalize

VALID_KIND = ('dm', 'encounter')
VALID_REWARD = ('not_applicable', 'increase', 'no_change_confirmed', 'unknown')
VALID_PROVENANCE = ('learn_policy', 'manual_probe_error', 'fixture', 'owner_screenshot', 'plugin', 'manual_user')


class RouteHistoryUnreadable(Exception):
    """路线历史文件不可读：拒绝写入，防止覆盖证据。"""


@dataclass(frozen=True)
class ChoiceContext:
    """一次选择的上下文 key：同文字在不同 kind/milestone/角色下绝不互相继承。"""

    character_id: str
    kind: str            # 'dm' | 'encounter'
    milestone: str       # 未知恒 'unknown'
    phase: str
    prompt: str          # 归一化后的提示文本
    options_key: tuple   # tuple(sorted(归一化选项)) —— 顺序无关

    def to_key(self) -> str:
        raw = '|'.join([
            self.character_id, self.kind, self.milestone, self.phase,
            self.prompt, ','.join(self.options_key),
        ])
        return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:20]

    def to_dict(self) -> dict:
        return {
            'character_id': self.character_id,
            'kind': self.kind,
            'milestone': self.milestone,
            'phase': self.phase,
            'prompt': self.prompt,
            'options_key': list(self.options_key),
        }


def make_context(character_id: str, kind: str, milestone: str | None,
                 phase: str, prompt: str, options: list[str]) -> ChoiceContext:
    """从原始文字构造上下文：milestone None/空 => 'unknown'。"""
    if kind not in VALID_KIND:
        raise ValueError(f'kind invalid: {kind}')
    ms = milestone if isinstance(milestone, str) and milestone else 'unknown'
    key = tuple(sorted({normalize(o) for o in options if normalize(o)}))
    return ChoiceContext(
        character_id=character_id, kind=kind, milestone=ms, phase=phase,
        prompt=normalize(prompt), options_key=key,
    )


@dataclass(frozen=True)
class RewardObs:
    """奖励观察。DM 恒 not_applicable；toast 缺失/读不到 = unknown，绝不是零。"""

    kind: str
    delta: int | None

    @staticmethod
    def not_applicable() -> 'RewardObs':
        return RewardObs(kind='not_applicable', delta=None)

    @staticmethod
    def unknown() -> 'RewardObs':
        return RewardObs(kind='unknown', delta=None)

    @staticmethod
    def from_values(before, after, shown_delta=None) -> 'RewardObs':
        """encounter 用：after>before => increase；两数都是 int 且相等 => no_change_confirmed；
        其余（缺读数/不是 int）=> unknown。"""
        both_int = (
            isinstance(before, int) and not isinstance(before, bool)
            and isinstance(after, int) and not isinstance(after, bool)
        )
        if both_int and after > before:
            delta = shown_delta if isinstance(shown_delta, int) and not isinstance(shown_delta, bool) else after - before
            return RewardObs(kind='increase', delta=delta)
        if both_int and after == before:
            return RewardObs(kind='no_change_confirmed', delta=0)
        return RewardObs(kind='unknown', delta=None)

    def to_dict(self) -> dict:
        return {'kind': self.kind, 'delta': self.delta}


def _strict_str(value, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f'{name} not str')
    return value


def provisional_branch(trace_id: str, prompt: str) -> str:
    """未绑定前的临时 branch id：prov:<首个 prompt 短 hash>。"""
    return 'prov:' + hashlib.sha1(normalize(prompt).encode('utf-8')).hexdigest()[:8]


class RouteHistory:
    """严格 JSON 存贮。结构：{'intents': [...], 'observations': [...], 'bindings': [...], 'events': [...]}"""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.load_error: str | None = None
        self._data = {'intents': [], 'observations': [], 'bindings': [], 'events': []}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = self.path.read_bytes()
        except OSError as exc:
            self.load_error = f'read error: {exc}'
            return
        try:
            data = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self.load_error = f'corrupt: {exc}'
            return
        if not isinstance(data, dict):
            self.load_error = 'root not dict'
            return
        for section in ('intents', 'observations', 'bindings', 'events'):
            value = data.get(section)
            if not isinstance(value, list) or not all(isinstance(i, dict) for i in value):
                self.load_error = f'{section} invalid'
                return
        self._data = {k: list(data[k]) for k in ('intents', 'observations', 'bindings', 'events')}

    def _check_writable(self) -> None:
        if self.load_error is not None:
            raise RouteHistoryUnreadable(self.load_error)

    def _save(self) -> None:
        self._check_writable()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as fh:
                json.dump(self._data, fh, ensure_ascii=False, separators=(',', ':'))
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # ─── 意图 / 完成 ─────────────────────────────────────────

    def begin_choice(self, ctx: ChoiceContext, options: list[str], chosen: str,
                     trace_id: str, evidence_ref=None,
                     provenance: str = 'learn_policy') -> str:
        """在任何输入之前持久化一个 pending 意图，返回 intent_id。"""
        self._check_writable()
        if provenance not in VALID_PROVENANCE:
            raise ValueError(f'provenance invalid: {provenance}')
        intent_id = uuid.uuid4().hex[:12]
        self._data['intents'].append({
            'id': intent_id,
            'trace_id': _strict_str(trace_id, 'trace_id'),
            'ts': round(time.time(), 3),
            'context': ctx.to_dict(),
            'context_key': ctx.to_key(),
            'options': [str(o) for o in options],
            'chosen': _strict_str(chosen, 'chosen'),
            'status': 'pending',
            'evidence_ref': evidence_ref,
            'provenance': provenance,
        })
        self._save()
        return intent_id

    def complete_choice(self, intent_id: str, next_prompt: str, next_options: list[str],
                        reward: RewardObs, evidence_ref=None) -> dict:
        """fresh-frame 验证后完成意图 => 追加观察记录。DM 的 reward 必须 not_applicable。"""
        self._check_writable()
        intent = self._find_intent(intent_id)
        if intent is None:
            raise ValueError('intent not found')
        if intent.get('status') != 'pending':
            raise ValueError('intent not pending')
        kind = intent['context']['kind']
        if kind == 'dm' and reward.kind != 'not_applicable':
            raise ValueError('dm reward must be not_applicable')
        if reward.kind not in VALID_REWARD:
            raise ValueError('reward kind invalid')
        observation = {
            'id': uuid.uuid4().hex[:12],
            'intent_id': intent_id,
            'trace_id': intent['trace_id'],
            'ts': round(time.time(), 3),
            'context': dict(intent['context']),
            'context_key': intent['context_key'],
            'options': list(intent['options']),
            'chosen': intent['chosen'],
            'next_prompt': normalize(next_prompt),
            'next_options': [str(o) for o in next_options],
            'reward': reward.to_dict(),
            'evidence_ref': evidence_ref,
            'provenance': intent['provenance'],
            'branch': provisional_branch(intent['trace_id'], intent['context']['prompt']),
        }
        intent['status'] = 'completed'
        self._data['observations'].append(observation)
        self._save()
        return dict(observation)

    def _find_intent(self, intent_id: str):
        for intent in self._data['intents']:
            if intent.get('id') == intent_id:
                return intent
        return None

    def unacknowledged_intents(self, character_id: str | None = None) -> list[dict]:
        """从未完成的 pending 意图。绝不自动重发输入。"""
        if self.load_error is not None:
            return []
        out = []
        for intent in self._data['intents']:
            if intent.get('status') != 'pending':
                continue
            if character_id is not None and intent.get('context', {}).get('character_id') != character_id:
                continue
            out.append(dict(intent))
        return out

    def resolve_intent(self, intent_id: str, outcome: str, evidence_ref=None) -> None:
        """显式了结 pending 意图（acknowledged_unknown/abandoned），只能由调用方主动做。"""
        self._check_writable()
        if outcome not in ('acknowledged_unknown', 'abandoned'):
            raise ValueError('outcome invalid')
        intent = self._find_intent(intent_id)
        if intent is None:
            raise ValueError('intent not found')
        if intent.get('status') != 'pending':
            raise ValueError('intent not pending')
        intent['status'] = outcome
        intent['resolve_evidence_ref'] = evidence_ref
        self._save()

    # ─── 绑定 / 事件级观察 ────────────────────────────────────

    def bind_event(self, trace_id: str, event_id=None, destination=None,
                   appointment_key=None, evidence_ref=None,
                   provenance: str = 'learn_policy') -> dict:
        """把临时 trace 绑定到**观察到的**事件/目的地/约会。冲突绑定全部保留。"""
        self._check_writable()
        if provenance not in VALID_PROVENANCE:
            raise ValueError('provenance invalid')
        binding = {
            'id': uuid.uuid4().hex[:12],
            'trace_id': _strict_str(trace_id, 'trace_id'),
            'ts': round(time.time(), 3),
            'event_id': event_id,
            'destination': destination,
            'appointment_key': appointment_key,
            'evidence_ref': evidence_ref,
            'provenance': provenance,
        }
        self._data['bindings'].append(binding)
        self._save()
        return dict(binding)

    def bindings_for(self, trace_id: str) -> list[dict]:
        if self.load_error is not None:
            return []
        return [dict(b) for b in self._data['bindings'] if b.get('trace_id') == trace_id]

    def event_observations(self, kind: str, key=None) -> list[dict]:
        """按 kind（可选 key）查事件观察。load_error => 空。"""
        if self.load_error is not None:
            return []
        out = []
        for ev in self._data['events']:
            if ev.get('kind') != kind:
                continue
            if key is not None and ev.get('key') != key:
                continue
            out.append(dict(ev))
        return out

    def record_event_observation(self, trace_id: str, kind: str, value,
                                 evidence_ref=None, key=None) -> dict:
        """事件级观察（schedule_confirmed/meeting/completion/reward），与逐条回复记录分开。
        延迟奖励/完成绝不自动记到最后一条回复头上。"""
        self._check_writable()
        if kind not in ('schedule_confirmed', 'meeting', 'completion', 'reward',
                            'period_intent', 'period_clicked', 'period_selected',
                            'join_intent', 'join_clicked',
                            'view_schedule_intent', 'view_schedule_clicked',
                            'correction',
                            'hud_back_intent', 'hud_back_clicked', 'hud_clock', 'hud_clock_unreadable',
                            'quota_tab_intent', 'quota_tab_clicked', 'quota_observed',
                            'contact_inspected',
                            'invite_once_authorization', 'invite_once_preflight',
                            'pending_resolution', 'invite_once_intent',
                            'invite_once_dispatched', 'invite_once_observed',
                            'quota_tab_reconciled'):
            raise ValueError('event kind invalid')
        if kind == 'completion':
            for ev in self._data['events']:
                if ev.get('trace_id') == trace_id and ev.get('kind') == 'completion':
                    raise ValueError('completion already recorded for trace')
        record = {
            'id': uuid.uuid4().hex[:12],
            'trace_id': _strict_str(trace_id, 'trace_id'),
            'ts': round(time.time(), 3),
            'kind': kind,
            'value': value,
            'evidence_ref': evidence_ref,
            'key': key,
        }
        self._data['events'].append(record)
        self._save()
        return dict(record)

    # ─── 查询（读降级：load_error => 空） ─────────────────────

    def observations(self) -> list[dict]:
        if self.load_error is not None:
            return []
        return [dict(o) for o in self._data['observations']]

    def observations_for(self, ctx: ChoiceContext) -> list[dict]:
        key = ctx.to_key()
        return [o for o in self.observations() if o.get('context_key') == key]

    def tried(self, ctx: ChoiceContext, label: str,
              count_fixture: bool = False) -> bool:
        """label 是否已被策略试过。manual_probe_error 不算 trial（owner 误触证据保留但不算）。"""
        allowed = {'learn_policy'}
        if count_fixture:
            allowed.add('fixture')
        normed = normalize(label)
        for obs in self.observations_for(ctx):
            if obs.get('provenance') in allowed and normalize(obs.get('chosen', '')) == normed:
                return True
        return False
