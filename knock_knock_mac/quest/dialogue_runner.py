"""同伴任务对话循环：观察 → 分类 → 决策 → 点击 → 确认，一次点击一次有界确认。

只经 QuestPorts 驱动；所有点击走 guard.gated_click，被拒绝或没有确认就停手，绝不重点。
Trust toast 只是证据：看到就记 trust_seen 并回调一次，不影响对话推进。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from ..trust.textnorm import equals, normalize
from .dialogue import DialogueProgress, QuestAction, decide_dialogue
from .errors import ReasonCode
from .guard import ClickExpectation, gated_click
from .invite import SPEAKER_ZONE, intertitle_matches
from .observer import QuestObservation, _fully_black, build_observation
from .ports import QuestPorts
from .profiles import QuestProfile, QuestStepKind
from .progress import LockConflict, ProgressUnreadable
from .screens import QuestScreen, ScreenOverlays, choice_options, classify


@dataclass(frozen=True)
class DialogueConfig:
    """对话循环参数；全部用虚拟时钟（sleep 累计），不真实等待。"""

    max_clicks: int = 80
    max_steps: int = 320
    max_ack_reads: int = 16
    ack_interval_s: float = 0.5
    poll_s: float = 0.5
    unknown_tolerance: int = 3
    world_stable_frames: int = 2
    loading_timeout_s: float = 90.0
    toast_timeout_s: float = 10.0


class DialogueStatus(str, Enum):
    """对话循环结束方式。"""

    ENDED = 'ended'
    STOPPED = 'stopped'


@dataclass(frozen=True)
class DialogueResult:
    """一次对话循环的结果。ENDED 带结束时的世界画面；STOPPED 带停手原因码。"""

    status: DialogueStatus
    reason: ReasonCode | None
    screen: QuestScreen | None
    steps: int
    clicks: tuple[tuple[str, int, int], ...]
    completed_steps: frozenset[str]
    trust_seen: bool
    signals: tuple[ReasonCode, ...]


def required_step_ids(profile: QuestProfile) -> frozenset[str]:
    """档案里所有非 ADVANCE 步骤；它们是主线完成的必要条件。"""
    return frozenset(step.step_id for step in profile.steps if step.kind is not QuestStepKind.ADVANCE)


def main_done(profile: QuestProfile, completed: frozenset[str]) -> bool:
    """主线是否完成：所有必需步骤都已有结果。"""
    return required_step_ids(profile) <= completed


@dataclass(frozen=True)
class _Look:
    frame: Any
    obs: QuestObservation
    screen: QuestScreen
    overlays: ScreenOverlays


def _signature(obs: QuestObservation, screen: QuestScreen) -> frozenset[str]:
    """确认点击用的画面签名：底部对白/选项区的规范化文字 + 画面类型。"""
    texts = [
        normalize(item.text) for item in obs.items
        if item.y >= 700 or (500 <= item.y <= 700 and item.x >= 1400)
    ]
    return frozenset(texts) | {f'#{screen.value}'}


def _speaker_in_zone(obs: QuestObservation) -> list[str]:
    x1, y1, x2, y2 = SPEAKER_ZONE
    return [item.text for item in obs.items if x1 <= item.x <= x2 and y1 <= item.y <= y2]


class _Loop:
    def __init__(
        self,
        ports: QuestPorts,
        profile: QuestProfile,
        progress: DialogueProgress,
        owner_known: bool,
        config: DialogueConfig,
        on_step: Callable[[str], None] | None,
        on_trust: Callable[[], None] | None,
        now: Callable[[], float] | None,
    ) -> None:
        missing = [
            name for name in ('screenshot', 'ocr', 'click', 'sleep', 'is_stopped')
            if getattr(ports, name) is None
        ]
        if missing:
            raise ValueError(f'缺少端口: {", ".join(missing)}')
        self.ports = ports
        self.profile = profile
        self.cfg = config
        self.owner_known = owner_known
        self.completed: frozenset[str] = frozenset(progress.completed_steps)
        self.main_done = progress.main_done or main_done(profile, self.completed)
        self.trust_seen = progress.trust_seen
        self.on_step = on_step
        self.on_trust = on_trust
        self.now = now
        self.steps = 0
        self.clicks: list[tuple[str, int, int]] = []
        self.signals: list[ReasonCode] = []
        self._virtual = 0.0
        self._stop_reason: ReasonCode | None = None
        self._stop_screen: QuestScreen | None = None

    # ---------------------------------------------------------------- 基础

    def look(self) -> _Look:
        frame = self.ports.screenshot()
        obs = build_observation(frame, self.ports.ocr(frame, None))
        screen, overlays = classify(obs)
        return _Look(frame, obs, screen, overlays)

    def sleep(self, seconds: float) -> None:
        self.ports.sleep(seconds)
        self._virtual += seconds

    def clock(self) -> float:
        if self.now is not None:
            return self.now()
        if self.ports.now is not None:
            return self.ports.now()
        return self._virtual

    def stopped(self) -> bool:
        return bool(self.ports.is_stopped())

    def signal(self, code: ReasonCode) -> None:
        if code not in self.signals:
            self.signals.append(code)

    def note_toast(self, look: _Look) -> None:
        """任何一帧看到 Trust toast 就记下并回调一次。"""
        if look.overlays.trust_toast() and not self.trust_seen:
            self.trust_seen = True
            if self.on_trust is not None:
                self.on_trust()
        elif look.overlays.trust_toast():
            self.trust_seen = True

    def click(self, label: str, expect: ClickExpectation, x: int, y: int) -> ReasonCode | None:
        code = gated_click(self.ports, expect, x, y)
        if code is None:
            self.clicks.append((label, x, y))
        return code

    # ---------------------------------------------------------------- 确认

    def await_ack(self, before: frozenset[str], option_text: str | None) -> tuple[ReasonCode | None, _Look | None]:
        """点击后的有界确认：签名变化或画面变化算确认；选项点击还要求目标选项消失/不再是选项画面。"""
        last: _Look | None = None
        for _ in range(self.cfg.max_ack_reads):
            if self.stopped():
                return ReasonCode.USER_STOP, last
            self.sleep(self.cfg.ack_interval_s)
            last = self.look()
            self.note_toast(last)
            if _signature(last.obs, last.screen) == before:
                continue
            if option_text is not None and last.screen is QuestScreen.CHOICE:
                remaining = choice_options(last.obs)
                if any(equals(item.text, option_text) for item in remaining):
                    continue
            return None, last
        return ReasonCode.UNACKNOWLEDGED_CLICK, last

    # ---------------------------------------------------------------- 停手

    def stop(self, reason: ReasonCode, screen: QuestScreen | None = None) -> DialogueResult:
        return DialogueResult(
            status=DialogueStatus.STOPPED,
            reason=reason,
            screen=screen,
            steps=self.steps,
            clicks=tuple(self.clicks),
            completed_steps=self.completed,
            trust_seen=self.trust_seen,
            signals=tuple(self.signals),
        )

    def ended(self, screen: QuestScreen) -> DialogueResult:
        return DialogueResult(
            status=DialogueStatus.ENDED,
            reason=None,
            screen=screen,
            steps=self.steps,
            clicks=tuple(self.clicks),
            completed_steps=self.completed,
            trust_seen=self.trust_seen,
            signals=tuple(self.signals),
        )

    # ---------------------------------------------------------------- 等待

    def wait_loading(self) -> ReasonCode | None:
        """加载画面有界等待；超时停手。"""
        self.signal(ReasonCode.WAIT_LOADING)
        start = self.clock()
        while True:
            if self.stopped():
                return ReasonCode.USER_STOP
            if self.clock() - start >= self.cfg.loading_timeout_s:
                return ReasonCode.TIMEOUT_LOADING
            self.sleep(self.cfg.poll_s)
            look = self.look()
            self.note_toast(look)
            if look.screen is not QuestScreen.LOADING:
                return None

    def wait_black(self) -> ReasonCode | None:
        """Wait through black transition frames until a non-black frame or timeout."""
        self.signal(ReasonCode.WAIT_LOADING)
        start = self.clock()
        while True:
            if self.stopped():
                return ReasonCode.USER_STOP
            if self.clock() - start >= self.cfg.loading_timeout_s:
                return ReasonCode.TIMEOUT_LOADING
            self.sleep(self.cfg.poll_s)
            look = self.look()
            self.note_toast(look)
            if not _fully_black(look.frame):
                return None

    def wait_toast_gone(self) -> None:
        """UNKNOWN 帧上有 toast：有界等它消失再分类；超时不挂死，继续用最后一帧。"""
        self.signal(ReasonCode.WAIT_TOAST)
        start = self.clock()
        while self.clock() - start < self.cfg.toast_timeout_s:
            if self.stopped():
                return
            self.sleep(self.cfg.poll_s)
            look = self.look()
            if not look.overlays.trust_toast():
                return

    # ---------------------------------------------------------------- 身份确认

    def check_owner(self, look: _Look) -> ReasonCode | None:
        """owner 未知时，第一帧对白/选项/幕间必须能归属当前档案；否则绝不点击。"""
        if self.owner_known:
            return None
        if look.screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE):
            speakers = _speaker_in_zone(look.obs)
            if any(equals(s, name) for s in speakers for name in self.profile.contact_name_texts):
                self.owner_known = True
                return None
            if look.screen is QuestScreen.CHOICE:
                decision = decide_dialogue(
                    self.profile, look.obs,
                    DialogueProgress(self.completed, self.main_done, self.trust_seen),
                )
                if decision.action is QuestAction.CLICK_OPTION:
                    self.owner_known = True
                    return None
            return ReasonCode.DIALOGUE_OWNER_UNKNOWN
        if look.screen is QuestScreen.INTERTITLE:
            if intertitle_matches(look.obs, self.profile):
                self.owner_known = True
                return None
            return ReasonCode.DIALOGUE_OWNER_UNKNOWN
        return None

    # ---------------------------------------------------------------- 主循环

    def run(self) -> DialogueResult:
        unknown_streak = 0
        toast_waited = False
        world_streak = 0
        last_world: QuestScreen | None = None
        seen_dialogue = False
        while True:
            if self.stopped():
                return self.stop(ReasonCode.USER_STOP)
            self.steps += 1
            if self.steps > self.cfg.max_steps:
                return self.stop(ReasonCode.MAX_STEPS)
            look = self.look()
            self.note_toast(look)
            screen = look.screen

            if screen is QuestScreen.LOADING:
                code = self.wait_loading()
                if code is not None:
                    return self.stop(code, screen)
                world_streak = 0
                continue

            if screen in (QuestScreen.WORLD_COMPANION, QuestScreen.WORLD_FREE, QuestScreen.WORLD_PLAIN):
                if screen is last_world:
                    world_streak += 1
                else:
                    world_streak = 1
                    last_world = screen
                if world_streak >= self.cfg.world_stable_frames:
                    return self.ended(screen)
                self.sleep(self.cfg.poll_s)
                continue
            world_streak = 0
            last_world = None

            if screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE, QuestScreen.INTERTITLE):
                seen_dialogue = True
                unknown_streak = 0
                toast_waited = False
                code = self.check_owner(look)
                if code is not None:
                    return self.stop(code, screen)
                decision = decide_dialogue(
                    self.profile, look.obs,
                    DialogueProgress(self.completed, self.main_done, self.trust_seen),
                )
                if decision.action is QuestAction.STOP:
                    return self.stop(ReasonCode(decision.reason), screen)
                if decision.action in (QuestAction.WAIT, QuestAction.COMPLETE):
                    self.sleep(self.cfg.poll_s)
                    continue
                if len(self.clicks) >= self.cfg.max_clicks:
                    return self.stop(ReasonCode.MAX_STEPS, screen)
                if decision.action is QuestAction.ADVANCE:
                    if look.obs.continue_arrow is None:
                        self.sleep(self.cfg.poll_s)
                        continue
                    x, y = look.obs.continue_arrow
                    before = _signature(look.obs, screen)
                    code = self.click('advance', ClickExpectation(screen, None, ()), x, y)
                    if code is not None:
                        return self.stop(code, screen)
                    code, _ = self.await_ack(before, None)
                    if code is not None:
                        return self.stop(code, screen)
                    continue
                if decision.action is QuestAction.CLICK_OPTION:
                    options = choice_options(look.obs)
                    hits = [item for item in options if equals(item.text, decision.text or '')]
                    if len(hits) != 1:
                        return self.stop(ReasonCode.UNKNOWN_CHOICE, screen)
                    target = hits[0]
                    before = _signature(look.obs, screen)
                    code = self.click(
                        'choose_option',
                        ClickExpectation(QuestScreen.CHOICE, decision.text, ()),
                        target.x, target.y,
                    )
                    if code is not None:
                        return self.stop(code, screen)
                    code, _ = self.await_ack(before, decision.text)
                    if code is not None:
                        return self.stop(code, screen)
                    if decision.step_id is not None:
                        self.completed = self.completed | {decision.step_id}
                        self.main_done = self.main_done or main_done(self.profile, self.completed)
                        if self.on_step is not None:
                            try:
                                self.on_step(decision.step_id)
                            except ProgressUnreadable:
                                return self.stop(ReasonCode.PROGRESS_UNREADABLE, screen)
                            except LockConflict:
                                return self.stop(ReasonCode.POSSIBLE_PRIOR_INVITE, screen)
                    continue
                self.sleep(self.cfg.poll_s)
                continue

            if screen is QuestScreen.UNKNOWN:
                if look.overlays.trust_toast() and not toast_waited:
                    toast_waited = True
                    self.wait_toast_gone()
                    continue
                if seen_dialogue and _fully_black(look.frame):
                    # Black frames after dialogue are transitions, bounded by the loading timeout.
                    black_code = self.wait_black()
                    if black_code is not None:
                        return self.stop(black_code, screen)
                    continue
                unknown_streak += 1
                if unknown_streak > self.cfg.unknown_tolerance:
                    return self.stop(ReasonCode.UNEXPECTED_SCREEN, screen)
                self.sleep(self.cfg.poll_s)
                continue

            # 通讯录/卡片/邀请确认/退出面板/退出确认：绝不属于对话循环
            return self.stop(ReasonCode.UNEXPECTED_SCREEN, screen)


def run_dialogue(
    ports: QuestPorts,
    profile: QuestProfile,
    progress: DialogueProgress,
    *,
    owner_known: bool,
    config: DialogueConfig | None = None,
    on_step: Callable[[str], None] | None = None,
    on_trust: Callable[[], None] | None = None,
    now: Callable[[], float] | None = None,
) -> DialogueResult:
    """跑一段对话直到世界画面稳定或停手。一次点击一次确认；任何不确定都停手，不重点。"""
    return _Loop(ports, profile, progress, owner_known, config or DialogueConfig(), on_step, on_trust, now).run()
