"""赴约对话循环：observe → decide → act → 确认（ack），全部推进都靠新画面验证。

纯 python，不依赖 OD：观察、点击、等待、停止信号全部由调用方注入。

安全底线：
- 每次点击只点一次；点完必须有 ack_confirmations 次连续一致、且不同于点击前、
  且被点文字已消失的新画面，才算确认 —— 否则 'unacknowledged_click' 停手，绝不重点。
- OCR 噪声（单一异常帧、文字闪一下）不能推进持久进度。
- act 之前再核一次停止信号；确认读取期间也核。
- max_steps 是总画面上界：主循环每轮计 1、确认阶段每读一帧也计 1（初始读取不计），
  超过即 'timeout'。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .decisions import (
    EncounterAction,
    EncounterDecision,
    EncounterObservation,
    ScreenKind,
    decide_encounter,
)
from .profiles import EventProfile
from .progress import ProgressStore, ProgressUnreadable, Stage
from .textnorm import contains


@dataclass(frozen=True)
class RunResult:
    status: str  # 'completed' | 'stopped' | 'already_completed' | 'timeout'
    reason: str
    steps_taken: int
    clicks: tuple[EncounterDecision, ...] = field(default_factory=tuple)


def _signature(obs: EncounterObservation) -> tuple:
    """画面签名：选项文字 + 对话可见性 + 对话行 + 结束区文字。变了才算画面变了。"""
    return (
        tuple(sorted(item.text for item in obs.options)),
        obs.dialogue_visible,
        tuple(sorted(obs.prompt_texts)),
        tuple(sorted(obs.terminal_texts)),
    )


class EncounterRunner:
    """单次约会的对话循环。

    - observe: 取当前画面观察；
    - act: 执行一个 CLICK_OPTION / ADVANCE 决策（点击由调用方落到实机或 mock）；
    - wait: 两次读取之间的等待（实机是 sleep，测试是空操作）；
    - is_stopped: 用户暂停/停止信号，一旦为真立即停手、零后续输入。
    """

    def __init__(
        self,
        observe: Callable[[], EncounterObservation],
        act: Callable[[EncounterDecision], bool | None],
        store: ProgressStore,
        profile: EventProfile,
        key: str,
        max_steps: int = 60,
        max_ack_reads: int = 4,
        ack_confirmations: int = 2,
        is_stopped: Callable[[], bool] = lambda: False,
        wait: Callable[[], None] = lambda: None,
        act_allowed: Callable[[EncounterDecision], 'str | None'] = lambda d: None,
        on_ack: Callable[[EncounterObservation, int], None] | None = None,
    ) -> None:
        self.observe = observe
        self.act = act
        self.store = store
        self.profile = profile
        self.key = key
        self.max_steps = max_steps
        self.max_ack_reads = max_ack_reads
        self.ack_confirmations = ack_confirmations
        self.is_stopped = is_stopped
        self.wait = wait
        # act 前的能力闸：返回原因即停手（缺推进点等实机证据时用），零输入
        self.act_allowed = act_allowed
        self.on_ack = on_ack

    def _answered(self) -> int:
        rec = self.store.get(self.key)
        return rec.answered_steps if rec is not None else 0

    def _complete(self, steps: int, clicks: list[EncounterDecision], reason: str) -> RunResult:
        """走正常完成路径；进度写失败降级为 progress_unreadable。"""
        try:
            first = self.store.record_completion(self.key)
        except ProgressUnreadable:
            return RunResult('stopped', 'progress_unreadable', steps, tuple(clicks))
        status = 'completed' if first else 'already_completed'
        return RunResult(status, reason, steps, tuple(clicks))

    def _acknowledge(
        self,
        dec: EncounterDecision,
        pre_sig: tuple,
        steps: int,
        clicks: list[EncounterDecision],
    ) -> tuple[RunResult | None, EncounterObservation | None, int]:
        """点击后的确认读取。返回 (结束结果, 确认后的画面, 消耗步数)。

        结束结果为 None 表示确认成功，调用方用返回的画面继续主循环。
        """
        # 确认期间的画面是"点击之后"的画面：用乐观进度（被点步骤的下一步）评估，
        # 否则持久进度还停在被点步骤，会和下一步自己的证据撞出 step_ambiguous 死锁
        if dec.action == EncounterAction.CLICK_OPTION and dec.step_index is not None:
            ack_answered = dec.step_index + 1
        else:
            ack_answered = self._answered()
        stable_sig: tuple | None = None
        stable_count = 0
        last_obs: EncounterObservation | None = None
        for _ in range(self.max_ack_reads):
            if steps >= self.max_steps:
                return RunResult('timeout', 'max_steps', steps, tuple(clicks)), None, steps
            if self.is_stopped():
                return RunResult('stopped', 'user_stop', steps, tuple(clicks)), None, steps
            self.wait()
            fresh = self.observe()
            steps += 1
            last_obs = fresh
            # 确认期间也用新画面过一遍决策：结束帧不能丢、STOP 原因要透传
            fdec = decide_encounter(self.profile, fresh, ack_answered)
            if fdec.action == EncounterAction.COMPLETE:
                return self._complete(steps, clicks, fdec.reason), None, steps
            if fdec.action == EncounterAction.STOP:
                return RunResult('stopped', fdec.reason, steps, tuple(clicks)), None, steps
            if fresh.screen_kind == ScreenKind.TRANSITION:
                stable_sig = None
                stable_count = 0
                continue
            sig = _signature(fresh)
            target_gone = (
                dec.action != EncounterAction.CLICK_OPTION
                or dec.target is None
                or not any(contains(item.text, dec.target.text) for item in fresh.options)
            )
            if sig != pre_sig and target_gone:
                if sig == stable_sig:
                    stable_count += 1
                else:
                    stable_sig = sig
                    stable_count = 1
                if stable_count >= self.ack_confirmations:
                    return None, last_obs, steps
            else:
                # 没变化或目标还在：连续性中断，噪声不计入确认
                stable_sig = None
                stable_count = 0
        return RunResult('stopped', 'unacknowledged_click', steps, tuple(clicks)), None, steps

    def run(self, initial_observation: EncounterObservation | None = None) -> RunResult:
        if self.store.load_error:
            return RunResult('stopped', 'progress_unreadable', 0)
        rec = self.store.get(self.key)
        if rec is not None and rec.stage == Stage.COMPLETED:
            return RunResult('already_completed', 'already_completed', 0)

        clicks: list[EncounterDecision] = []
        steps = 0
        obs = self.observe() if initial_observation is None else initial_observation
        while steps < self.max_steps:
            if self.is_stopped():
                return RunResult('stopped', 'user_stop', steps, tuple(clicks))
            dec = decide_encounter(self.profile, obs, self._answered())

            if dec.action == EncounterAction.COMPLETE:
                return self._complete(steps, clicks, dec.reason)
            if dec.action == EncounterAction.STOP:
                return RunResult('stopped', dec.reason, steps, tuple(clicks))
            if dec.action == EncounterAction.WAIT:
                self.wait()
                obs = self.observe()
                steps += 1
                continue

            # CLICK_OPTION / ADVANCE：act 前再核一次停止信号
            if self.is_stopped():
                return RunResult('stopped', 'user_stop', steps, tuple(clicks))
            blocked = self.act_allowed(dec)
            if blocked is not None:
                return RunResult('stopped', blocked, steps, tuple(clicks))
            pre_sig = _signature(obs)
            try:
                delivered = self.act(dec)
            except ProgressUnreadable:
                return RunResult('stopped', 'progress_unreadable', steps, tuple(clicks))
            if delivered is False:
                return RunResult('stopped', 'encounter_input_failed', steps, tuple(clicks))
            clicks.append(dec)
            steps += 1
            result, acked_obs, steps = self._acknowledge(dec, pre_sig, steps, clicks)
            if result is not None:
                return result
            # 确认成功才记进度；用确认后的画面继续，不多读、不重点
            assert acked_obs is not None
            try:
                if self.on_ack is not None:
                    answered = self._answered() if dec.step_index is None else dec.step_index + 1
                    self.on_ack(acked_obs, answered)
                elif dec.action == EncounterAction.CLICK_OPTION and dec.step_index is not None:
                    self.store.record_step(self.key, dec.step_index + 1)
            except ProgressUnreadable:
                return RunResult('stopped', 'progress_unreadable', steps, tuple(clicks))
            obs = acked_obs
        return RunResult('timeout', 'max_steps', steps, tuple(clicks))
