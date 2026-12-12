"""同伴任务运行器核心：邀约 → 到达 → 接近 → 对话 → 自由同行 → 退出 的状态机。

只经 QuestPorts 驱动；所有点击走 guard.gated_click（邀约段由 invite 内部走），
停手之后绝不再发任何输入。runlog/intent 只发事件，不写文件（Phase 7 的事）。
"""
from __future__ import annotations

import inspect
from pathlib import Path
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any, Callable, Mapping, Sequence

from ..trust.decisions import OcrItem
from ..trust.textnorm import equals, normalize
from .dialogue import DialogueProgress
from .dialogue_runner import DialogueConfig, DialogueStatus, main_done, run_dialogue
from .errors import ReasonCode
from .focus import CLICK_STABLE_FRAMES, can_click_interact, label_has_arrows
from .guard import CONSUME_KEYWORDS, ClickExpectation, deny_click, gated_click
from .invite import (
    KNOCK_ENTRY,
    MODAL_ZONE,
    EXIT_BUTTON_ZONE,
    ConfirmAction,
    ConfirmDecision,
    InviteOutcome,
    ResumeKind,
    RowOutcome,
    decide_resume,
    read_contact_scan,
    run_invite,
    tracker_owner,
)
from ..trust.textnorm import contains
from .navigator import NavConfig, NavResult, NavStatus, Navigator
from .observer import QuestObservation, build_observation, _fully_black, _mostly_black
from .ports import QuestPorts
from .profiles import QuestProfile
from .progress import LockConflict, LockState, ProgressUnreadable, QuestProgressStore
from .runlog import RunResult, RunSummary
from .screens import QuestScreen, ScreenOverlays, classify

INTERACT_CLICK: tuple[int, int] = (1577, 803)
EXIT_HUD_XY: tuple[int, int] = (362, 71)
EXIT_TARGET_STABLE_PX = 6.0
EXIT_ACK_READS = 6
EXIT_ACK_INTERVAL_S = 0.5
# 确认框消失后，Accompany Log 面板可能还短暂留在屏幕上；只容忍这个已知过渡画面。
EXIT_PANEL_LINGER_READS = EXIT_ACK_READS * 2


class QuestState(str, Enum):
    """一个同伴任务状态机的状态。"""

    INVITE = 'invite'
    ARRIVAL = 'arrival'
    APPROACH_1 = 'approach_1'
    OPENING = 'opening'
    APPROACH_2 = 'approach_2'
    MAIN = 'main'
    FREE_WALK = 'free_walk'
    EXIT = 'exit'
    DONE = 'done'


def format_stage(state: QuestState, completed: frozenset[str]) -> str:
    """检查点 stage 字符串：状态 + 已完成步骤（排序，逗号分隔）。"""
    return f'{state.value}|{",".join(sorted(completed))}'


def parse_stage(stage: str | None) -> tuple[QuestState | None, frozenset[str]]:
    """解析 stage 字符串；解析不了返回 (None, 空集)。"""
    if not stage or not isinstance(stage, str):
        return None, frozenset()
    head, sep, tail = stage.partition('|')
    try:
        state = QuestState(head)
    except ValueError:
        return None, frozenset()
    if not sep:
        return state, frozenset()
    return state, frozenset(part for part in tail.split(',') if part)


def opening_step_ids(profile: QuestProfile) -> frozenset[str]:
    """opening_ 开头的步骤号，用来分开场白和主线。"""
    return frozenset(step.step_id for step in profile.steps if step.step_id.startswith('opening_'))


@dataclass(frozen=True)
class QuestConfig:
    """运行器参数；时间全部按虚拟时钟（sleep 累计 + 导航耗时）。"""

    max_quests_per_run: int = 3
    dry_run: bool = False
    perception_probe: bool = False
    nav: NavConfig | None = None
    nav_max_pulses: int = 80
    nav_max_seconds: float = 1500.0
    loading_timeout_s: float = 90.0
    tracker_timeout_s: float = 15.0
    toast_timeout_s: float = 10.0
    run_timeout_s: float = 2700.0
    max_dialogue_sessions: int = 3
    max_focus_attempts: int = 3
    dialogue: DialogueConfig | None = None
    interact_ack_reads: int = 12
    poll_s: float = 0.5
    skip_hold_s: float = 1.5
    notice_wait_s: float = 4.0
    auto_message_tab: bool = True


def decide_exit_confirm(text: str | Sequence[str], profile: QuestProfile) -> ConfirmDecision:
    """退出确认框纯决策：模板 `是否结束与<name>的同行邀约？` 且名字属于档案才放行。

    绝不返回 CANCEL；停手时不点任何按钮（包括取消），框原样留着。
    """
    lines = [text] if isinstance(text, str) else list(text)
    if any(contains(line, key) for line in lines for key in CONSUME_KEYWORDS):
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.CONSUME_TEXT)
    related = [normalize(line) for line in lines if '同行邀约' in normalize(line)]
    if not related:
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.UNEXPECTED_SCREEN)
    names: list[str] = []
    for line in related:
        for pattern in profile.exit_confirm_patterns:
            pat = normalize(pattern)
            if '<name>' not in pat:
                continue
            pre, post = pat.split('<name>', 1)
            if line.startswith(pre) and line.endswith(post) and len(line) > len(pre) + len(post) - 1:
                names.append(line[len(pre):len(line) - len(post) if post else len(line)])
    if len(names) != 1:
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.EXIT_NAME_MISMATCH)
    if names[0] not in {normalize(n) for n in profile.full_name_texts}:
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.EXIT_NAME_MISMATCH)
    return ConfirmDecision(ConfirmAction.CONFIRM)


@dataclass(frozen=True)
class ConfirmSummary:
    """confirm_contacts 的只读扫描结果。"""

    closed: tuple[str, ...]
    outcomes: tuple[RowOutcome, ...]
    warnings: tuple[ReasonCode, ...]
    stop: ReasonCode | None
    clicks: tuple[tuple[str, int, int], ...]


def confirm_contacts(
    ports: QuestPorts,
    store: QuestProgressStore,
    profiles: Mapping[str, QuestProfile],
    in_knock_knock: Callable[[Any], bool] | None = None,
    auto_message_tab: bool = True,
) -> ConfirmSummary:
    """打开通讯录做一遍只读扫描：关闭该关的锁，但不点卡片、不邀约、不调 begin_real_run。"""
    scan, code = read_contact_scan(ports, profiles, store, in_knock_knock, auto_message_tab=auto_message_tab)
    if scan is None:
        return ConfirmSummary((), (), (), code, ())
    return ConfirmSummary(scan.closed, scan.outcomes, scan.warnings, scan.stop, ())


@dataclass(frozen=True)
class _Look:
    frame: Any
    obs: QuestObservation
    screen: QuestScreen
    overlays: ScreenOverlays


class QuestRunner:
    """同伴任务运行器。一个实例跑一整轮（多个任务）。"""

    def __init__(
        self,
        ports: QuestPorts,
        profiles: Mapping[str, QuestProfile],
        store: QuestProgressStore,
        *,
        run_id: str,
        config: QuestConfig | None = None,
        in_knock_knock: Callable[[Any], bool] | None = None,
        navigate: Callable[[QuestProfile, NavConfig], NavResult] | None = None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        self.cfg = config or QuestConfig()
        missing: list[str] = []
        if not self.cfg.dry_run and not self.cfg.perception_probe:
            missing = [
                name for name in ('screenshot', 'ocr', 'click', 'sleep', 'is_stopped')
                if getattr(ports, name) is None
            ]
            if navigate is None and ports.joystick is None:
                missing.append('joystick')
        if missing:
            raise ValueError(f'缺少端口: {", ".join(missing)}')
        self.ports = ports
        self.profiles = profiles
        self.plist = list(profiles.values())
        self._entry_look: _Look | None = None
        self.store = store
        self.run_id = run_id
        self.in_kk = in_knock_knock
        self.navigate = navigate
        self.on_event = on_event
        self._virtual = 0.0
        self._run_start: float | None = None
        self._nav_pulses = 0
        self._nav_seconds = 0.0
        self._begun = False
        self._begin_error: ReasonCode | None = None
        self.clicks: list[tuple[str, int, int]] = []
        self.warnings: list[ReasonCode] = []
        # 内部端口：sleep 计入虚拟时钟，其余原样
        self._iports = QuestPorts(
            screenshot=ports.screenshot,
            ocr=ports.ocr,
            click=ports.click,
            joystick=ports.joystick,
            camera_drag=ports.camera_drag,
            sleep=self._sleep,
            is_stopped=ports.is_stopped,
            now=ports.now,
            input_context=ports.input_context,
        )

    # ---------------------------------------------------------------- 基础

    def _sleep(self, seconds: float) -> None:
        assert self.ports.sleep is not None
        self.ports.sleep(seconds)
        self._virtual += seconds

    def _now(self) -> float:
        if self.ports.now is not None:
            return self.ports.now()
        return self._virtual

    def _elapsed(self) -> float:
        if self._run_start is None:
            return 0.0
        return self._now() - self._run_start

    def _timed_out(self) -> bool:
        return self._elapsed() >= self.cfg.run_timeout_s

    def _look(self) -> _Look:
        assert self.ports.screenshot is not None and self.ports.ocr is not None
        frame = self.ports.screenshot()
        obs = build_observation(frame, self.ports.ocr(frame, None))
        screen, overlays = classify(obs)
        return _Look(frame, obs, screen, overlays)

    def _stopped(self) -> bool:
        assert self.ports.is_stopped is not None
        return bool(self.ports.is_stopped())

    def _emit(self, kind: str, **data: Any) -> None:
        if self.on_event is not None:
            self.on_event(kind, {'run_id': self.run_id, **data})

    def _warn(self, code: ReasonCode) -> None:
        if code not in self.warnings:
            self.warnings.append(code)

    def _click(self, label: str, expect: ClickExpectation, x: int, y: int) -> ReasonCode | None:
        """运行器唯一点击入口：先发 intent 事件，再走门禁点击。"""
        self._emit('intent', label=label, x=x, y=y)
        code = gated_click(self.ports, expect, x, y)
        if code is None:
            self.clicks.append((label, x, y))
        return code

    # ---------------------------------------------------------------- 进度

    def _begin_once(self) -> None:
        """整轮只调一次 begin_real_run（首次读完通讯录后）。"""
        if self._begun or self._begin_error is not None:
            return
        try:
            self.store.begin_real_run(self.run_id)
            self._begun = True
        except ProgressUnreadable:
            self._begin_error = ReasonCode.PROGRESS_UNREADABLE

    def _checkpoint(
        self,
        profile: QuestProfile,
        state: QuestState,
        completed: frozenset[str],
        done: bool,
        trust: bool,
    ) -> ReasonCode | None:
        """写检查点并发事件；失败翻译成停手码。"""
        try:
            self.store.checkpoint(
                profile.character_id, profile.event_id,
                format_stage(state, completed), done, trust,
            )
        except ProgressUnreadable:
            return ReasonCode.PROGRESS_UNREADABLE
        except LockConflict:
            return ReasonCode.POSSIBLE_PRIOR_INVITE
        self._emit(
            'checkpoint',
            character_id=profile.character_id, event_id=profile.event_id,
            state=state.value, completed=sorted(completed), main_done=done, trust_seen=trust,
        )
        return None

    # ---------------------------------------------------------------- 导航

    def _navigate(self, profile: QuestProfile) -> NavResult | ReasonCode:
        """预算制的导航调用；预算是整轮累计。返回 NavResult 或停手码。"""
        cap_pulses = self.cfg.nav_max_pulses - self._nav_pulses
        cap_seconds = self.cfg.nav_max_seconds - self._nav_seconds
        if cap_pulses <= 0 or cap_seconds <= 0.0:
            return ReasonCode.TIMEOUT_NAV
        base = self.cfg.nav or NavConfig()
        nav_cfg = replace(base, max_pulses=cap_pulses, max_seconds=cap_seconds)
        fn = self.navigate
        if fn is None:
            fn = lambda p, c: Navigator(self._iports, c).navigate(p)  # noqa: E731
        result = fn(profile, nav_cfg)
        self._nav_pulses += result.pulses
        self._nav_seconds += result.elapsed
        self._virtual += result.elapsed
        for signal in result.signals:
            self._warn(signal)
        if result.status is not NavStatus.FOCUSED:
            return result.reason if result.reason is not None else ReasonCode.TIMEOUT_NAV
        return result

    # ---------------------------------------------------------------- 世界画面核对

    def _check_world(self, look: _Look, profile: QuestProfile) -> ReasonCode | None:
        """同行世界帧必须属于当前档案；自由同行只在 FREE_WALK 正常。"""
        if look.screen is QuestScreen.WORLD_COMPANION:
            owner, code = tracker_owner(look.obs, self.plist)
            if owner is not None and owner.event_id == profile.event_id:
                return None
            if owner is not None:
                return ReasonCode.OTHER_COMPANION_ACTIVE
            return code if code is not None else ReasonCode.COMPANION_UNKNOWN
        return None

    def _note_toast(self, look: _Look, trust: bool) -> bool:
        if look.overlays.trust_toast():
            return True
        return trust

    # ---------------------------------------------------------------- 入口

    def _in_progress(self, profile: QuestProfile) -> Any:
        try:
            return self.store.get(profile.character_id, profile.event_id)
        except ProgressUnreadable:
            return 'error'

    def _wait_loading(self) -> ReasonCode | None:
        self._warn(ReasonCode.WAIT_LOADING)
        start = self._now()
        while True:
            if self._stopped():
                return ReasonCode.USER_STOP
            if self._now() - start >= self.cfg.loading_timeout_s:
                return ReasonCode.TIMEOUT_LOADING
            self._sleep(self.cfg.poll_s)
            if self._look().screen is not QuestScreen.LOADING:
                return None

    def _entry(self) -> tuple[Any, ...]:
        """Record the entry screen, progress and routing decision."""
        action = self._entry_impl()
        try:
            look = self._entry_look
            records = {}
            for prof in self.plist:
                try:
                    rec = self.store.get(prof.character_id, prof.event_id)
                except Exception:
                    rec = None
                if rec is None:
                    records[prof.event_id] = None
                else:
                    try:
                        stage_state = parse_stage(rec.stage)[0]
                        stage_value = stage_state.value if stage_state is not None else None
                    except Exception:
                        stage_value = None
                    records[prof.event_id] = {
                        'state': rec.state.value,
                        'stage_state': stage_value,
                        'main_done': bool(rec.main_done),
                        'trust_seen': bool(rec.trust_seen),
                    }
            decision: dict[str, Any] = {'kind': action[0]}
            if len(action) > 1 and action[1] is not None:
                decision['detail'] = getattr(action[1], 'event_id', None) or getattr(action[1], 'value', str(action[1]))
            self._emit(
                'entry_decision',
                screen=look.screen.value if look is not None else None,
                trust_toast_kind=(look.overlays.trust_toast_kind if look is not None else None),
                plist=[prof.event_id for prof in self.plist],
                records=records,
                decision=decision,
            )
        except Exception:
            pass  # Diagnostics must not block routing.
        return action

    def _entry_impl(self) -> tuple[Any, ...]:
        """首轮进入：处理 decide_resume 不管的入口画面。返回动作元组。"""
        look = self._look()
        if look.screen is QuestScreen.LOADING:
            code = self._wait_loading()
            if code is not None:
                return ('stop', code, None)
            look = self._look()
        screen = look.screen
        self._entry_look = look
        try:
            if screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE, QuestScreen.INTERTITLE):
                candidates = []
                for p in self.plist:
                    record = self.store.get(p.character_id, p.event_id)
                    if record is not None and record.state is LockState.IN_PROGRESS:
                        state, _ = parse_stage(record.stage)
                        if state in (QuestState.OPENING, QuestState.MAIN):
                            candidates.append(p)
                if len(candidates) == 1:
                    return ('play', candidates[0], True, 'dialogue')
                resume = decide_resume(look.obs, self.plist, self.store)
                if resume.kind is ResumeKind.SKIP_INVITE and resume.profile is not None:
                    return ('play', resume.profile, False, 'dialogue')
                return ('stop', ReasonCode.DIALOGUE_OWNER_UNKNOWN, None)
            if screen in (QuestScreen.EXIT_PANEL, QuestScreen.EXIT_CONFIRM):
                candidates = [
                    p for p in self.plist
                    if (r := self.store.get(p.character_id, p.event_id)) is not None
                    and r.state is LockState.IN_PROGRESS and r.main_done
                ]
                if len(candidates) != 1:
                    return ('stop', ReasonCode.COMPANION_UNKNOWN, None)
                profile = candidates[0]
                if screen is QuestScreen.EXIT_CONFIRM:
                    lines = [i.text for i in look.obs.items if self._inside(i, MODAL_ZONE)]
                    decision = decide_exit_confirm(lines, profile)
                    if decision.action is ConfirmAction.STOP:
                        return ('stop', decision.reason, profile)
                return ('play', profile, True, 'exit')
            if screen is QuestScreen.WORLD_PLAIN:
                candidates = [
                    p for p in self.plist
                    if (r := self.store.get(p.character_id, p.event_id)) is not None
                    and r.state is LockState.IN_PROGRESS and r.main_done
                    and parse_stage(r.stage)[0] is QuestState.EXIT
                ]
                if len(candidates) == 1:
                    return ('finalize', candidates[0])
            if screen is QuestScreen.WORLD_FREE:
                # Resume the exit flow only when exactly one completed-main
                # record is still in progress at the main or free-walk stage.
                candidates = [
                    p for p in self.plist
                    if (r := self.store.get(p.character_id, p.event_id)) is not None
                    and r.state is LockState.IN_PROGRESS and r.main_done
                    and parse_stage(r.stage)[0] in (QuestState.MAIN, QuestState.FREE_WALK)
                ]
                if len(candidates) == 1:
                    return ('play', candidates[0], True, 'free_walk')
        except ProgressUnreadable:
            return ('stop', ReasonCode.PROGRESS_UNREADABLE, None)
        return ('invite',)

    @staticmethod
    def _inside(item: OcrItem, area: tuple[int, int, int, int]) -> bool:
        return area[0] <= item.x <= area[2] and area[1] <= item.y <= area[3]

    # ---------------------------------------------------------------- 接近与互动

    def _approach(self, profile: QuestProfile) -> ReasonCode | None:
        """导航到 NPC、确认取景、点一次交互、有界等对话出现。绝不重点交互。"""
        attempts = 0
        while True:
            if self._timed_out():
                return ReasonCode.TIMEOUT_RUN
            nav = self._navigate(profile)
            if isinstance(nav, ReasonCode):
                return nav
            states: list[Any] = []
            can_click = False
            tracker_error: ReasonCode | None = None
            for _ in range(CLICK_STABLE_FRAMES):
                if self._stopped():
                    return ReasonCode.USER_STOP
                self._sleep(self.cfg.poll_s)
                look = self._look()
                tracker_error = self._check_world(look, profile) or tracker_error
                states.append(label_has_arrows(look.frame, look.obs.items, profile.contact_name_texts))
                can_click = can_click_interact(look.frame, states)
            if tracker_error is not None:
                return tracker_error
            if can_click:
                code = self._click('interact', ClickExpectation(QuestScreen.WORLD_COMPANION, None, ()), *INTERACT_CLICK)
                if code is not None:
                    return code
                for _ in range(self.cfg.interact_ack_reads):
                    if self._stopped():
                        return ReasonCode.USER_STOP
                    self._sleep(self.cfg.poll_s)
                    look = self._look()
                    if look.screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE, QuestScreen.INTERTITLE):
                        return None
                return ReasonCode.INTERACT_NO_EFFECT
            attempts += 1
            if attempts >= self.cfg.max_focus_attempts:
                return ReasonCode.FOCUS_EXHAUSTED

    # ---------------------------------------------------------------- 对话后

    def _wait_free_world(self, profile: QuestProfile, trust: bool) -> tuple[ReasonCode | None, bool]:
        """等自由同行稳定两帧；toast 随时记录。用于对话结束后 tracker 未换的场景。"""
        self._warn(ReasonCode.WAIT_TRACKER)
        start = self._now()
        stable = 0
        while True:
            if self._stopped():
                return ReasonCode.USER_STOP, trust
            if self._now() - start >= self.cfg.tracker_timeout_s:
                return ReasonCode.TIMEOUT_TRACKER, trust
            self._sleep(self.cfg.poll_s)
            look = self._look()
            trust = self._note_toast(look, trust)
            if look.screen is QuestScreen.WORLD_FREE:
                stable += 1
                if stable >= 2:
                    return None, trust
            elif look.screen is QuestScreen.WORLD_COMPANION:
                stable = 0
                code = self._check_world(look, profile)
                if code is not None:
                    return code, trust
            else:
                return ReasonCode.UNEXPECTED_SCREEN, trust

    # ---------------------------------------------------------------- 退出

    def _await_screen(self, want: QuestScreen, before: QuestScreen) -> tuple[_Look | None, ReasonCode | None]:
        """退出段点击后的有界确认：没变成未确认点击，变成别的算意外画面。"""
        last: _Look | None = None
        for _ in range(EXIT_ACK_READS):
            if self._stopped():
                return last, ReasonCode.USER_STOP
            self._sleep(EXIT_ACK_INTERVAL_S)
            last = self._look()
            if last.screen is want:
                return last, None
        assert last is not None
        return last, ReasonCode.UNACKNOWLEDGED_CLICK if last.screen is before else ReasonCode.UNEXPECTED_SCREEN

    def _exit_click(self, label: str, expect: ClickExpectation, x: int, y: int,
                    want: QuestScreen) -> tuple[_Look | None, ReasonCode | None]:
        code = self._click(label, expect, x, y)
        if code is not None:
            return None, code
        return self._await_screen(want, expect.screen)

    def _stable_exit_target(
        self,
        look: _Look,
        screen: QuestScreen,
        text: str,
        zone: tuple[int, int, int, int],
    ) -> tuple[OcrItem | None, _Look, ReasonCode | None]:
        """找指定画面里位置稳定两次的目标；动画中的 HUD 小字/面板外文字绝不作为目标。"""
        previous: tuple[float, float] | None = None
        current = look
        for _ in range(EXIT_ACK_READS):
            if current.screen is not screen:
                return None, current, ReasonCode.UNEXPECTED_SCREEN
            targets = [
                item for item in current.obs.items
                if equals(item.text, text) and self._inside(item, zone)
            ]
            if len(targets) == 1:
                target = targets[0]
                point = (float(target.x), float(target.y))
                moved_sq = (point[0] - previous[0]) ** 2 + (point[1] - previous[1]) ** 2 if previous is not None else 1.0
                if previous is not None and moved_sq <= EXIT_TARGET_STABLE_PX ** 2:
                    return target, current, None
                previous = point
            else:
                previous = None
            if self._stopped():
                return None, current, ReasonCode.USER_STOP
            self._sleep(EXIT_ACK_INTERVAL_S)
            current = self._look()
        return None, current, ReasonCode.UNEXPECTED_SCREEN

    def _exit_sequence(self, profile: QuestProfile, start_screen: QuestScreen, trust: bool) -> tuple[ReasonCode | None, bool]:
        """三下点击退出同行：HUD → 退出同行 → 确认。每步 OCR 确认，绝不重点、绝不点取消。"""
        look: _Look | None = None
        if start_screen is QuestScreen.WORLD_FREE:
            look, code = self._exit_click(
                'exit_hud', ClickExpectation(QuestScreen.WORLD_FREE, None, ()),
                EXIT_HUD_XY[0], EXIT_HUD_XY[1], QuestScreen.EXIT_PANEL,
            )
            if code is not None:
                return code, trust
            start_screen = QuestScreen.EXIT_PANEL
        if start_screen is QuestScreen.EXIT_PANEL:
            if look is None:
                look = self._look()
            target, look, code = self._stable_exit_target(look, QuestScreen.EXIT_PANEL, '退出同行', EXIT_BUTTON_ZONE)
            if code is not None:
                return code, trust
            assert target is not None
            look, code = self._exit_click(
                'exit_button', ClickExpectation(QuestScreen.EXIT_PANEL, '退出同行', ()),
                target.x, target.y, QuestScreen.EXIT_CONFIRM,
            )
            if code is not None:
                return code, trust
            start_screen = QuestScreen.EXIT_CONFIRM
        # 退出确认框
        if look is None or look.screen is not QuestScreen.EXIT_CONFIRM:
            look = self._look()
        lines = [i.text for i in look.obs.items if self._inside(i, MODAL_ZONE)]
        decision = decide_exit_confirm(lines, profile)
        if decision.action is ConfirmAction.STOP:
            return decision.reason, trust
        button, look, code = self._stable_exit_target(look, QuestScreen.EXIT_CONFIRM, '确认', MODAL_ZONE)
        if code is not None:
            return code, trust
        assert button is not None
        code = self._click(
            'exit_confirm',
            ClickExpectation(QuestScreen.EXIT_CONFIRM, '确认', profile.full_name_texts),
            button.x, button.y,
        )
        if code is not None:
            return code, trust
        # 等确认框消失（有界），再等 loading 结束、普通世界稳定两帧
        gone: _Look | None = None
        for _ in range(EXIT_ACK_READS):
            if self._stopped():
                return ReasonCode.USER_STOP, trust
            self._sleep(EXIT_ACK_INTERVAL_S)
            gone = self._look()
            trust = self._note_toast(gone, trust)
            if gone.screen is not QuestScreen.EXIT_CONFIRM:
                break
        if gone is None or gone.screen is QuestScreen.EXIT_CONFIRM:
            return ReasonCode.UNACKNOWLEDGED_CLICK, trust
        start = self._now()
        stable = 0
        lingering_panel = 0
        while True:
            if self._stopped():
                return ReasonCode.USER_STOP, trust
            if self._now() - start >= self.cfg.loading_timeout_s:
                return ReasonCode.TIMEOUT_LOADING, trust
            # Ignore apparent controls on near-black loading frames; this wait
            # sends no input and remains bounded by loading_timeout_s.
            if gone.screen is QuestScreen.LOADING or _fully_black(gone.frame) or _mostly_black(gone.frame):
                self._warn(ReasonCode.WAIT_LOADING)
                stable = 0
            elif gone.screen is QuestScreen.WORLD_PLAIN:
                stable += 1
                if stable >= 2:
                    return None, trust
            elif gone.screen is QuestScreen.EXIT_PANEL and lingering_panel < EXIT_PANEL_LINGER_READS:
                lingering_panel += 1
                stable = 0
            elif gone.screen in (QuestScreen.WORLD_FREE, QuestScreen.WORLD_COMPANION):
                stable = 0
            else:
                return ReasonCode.UNEXPECTED_SCREEN, trust
            self._sleep(self.cfg.poll_s)
            gone = self._look()
            trust = self._note_toast(gone, trust)

    def _finalize(self, profile: QuestProfile) -> RunResult:
        """退出稳定后写一次完成/待核实；已写过就跳过（幂等）。"""
        warnings: list[ReasonCode] = []
        try:
            record = self.store.get(profile.character_id, profile.event_id)
        except ProgressUnreadable:
            return self._result(profile, ReasonCode.PROGRESS_UNREADABLE)
        if record is None:
            return self._result(profile, ReasonCode.COMPANION_UNKNOWN)
        status: ReasonCode
        if record.state in (LockState.COMPLETED, LockState.PENDING_VERIFY):
            status = ReasonCode.COMPLETED if record.state is LockState.COMPLETED else ReasonCode.PENDING_VERIFY
        else:
            try:
                if record.trust_seen:
                    self.store.mark_completed(profile.character_id, profile.event_id)
                    status = ReasonCode.COMPLETED
                else:
                    self.store.mark_pending_verify(profile.character_id, profile.event_id)
                    status = ReasonCode.PENDING_VERIFY
                    warnings.append(ReasonCode.TRUST_NOT_OBSERVED)
            except LockConflict:
                return self._result(profile, ReasonCode.POSSIBLE_PRIOR_INVITE)
            except ProgressUnreadable:
                return self._result(profile, ReasonCode.PROGRESS_UNREADABLE)
        try:
            record2 = self.store.get(profile.character_id, profile.event_id)
            completed = parse_stage(record2.stage)[1] if record2 is not None else frozenset()
            self._checkpoint(profile, QuestState.DONE, completed, True, record.trust_seen)
        except ProgressUnreadable:
            return self._result(profile, ReasonCode.PROGRESS_UNREADABLE)
        for warning in warnings:
            self._warn(warning)
        merged_warnings = tuple(dict.fromkeys((*self.warnings, *warnings)))
        result = RunResult(self.run_id, profile.character_id, profile.event_id, status, merged_warnings)
        self._emit('result', character_id=profile.character_id, event_id=profile.event_id, status=status.value)
        return result

    def _result(self, profile: QuestProfile, status: ReasonCode, extra: tuple[ReasonCode, ...] = ()) -> RunResult:
        warnings = tuple(dict.fromkeys((*self.warnings, *extra)))
        frame = inspect.currentframe()
        site = 'unknown'
        try:
            caller = frame.f_back if frame is not None else None
            if caller is not None:
                site = f'{Path(caller.f_code.co_filename).name}:{caller.f_lineno}'
        finally:
            del frame
        self._emit('stop', character_id=profile.character_id, event_id=profile.event_id, status=status.value, stop_site=site)
        return RunResult(self.run_id, profile.character_id, profile.event_id, status, warnings)

    # ---------------------------------------------------------------- 单个任务

    def _play(self, profile: QuestProfile, owner_known: bool, phase: str) -> RunResult:
        """跑一个任务从当前状态到退出完成或停手。停手后绝不再发输入。"""
        self.warnings = []
        try:
            record = self.store.get(profile.character_id, profile.event_id)
        except ProgressUnreadable:
            return self._result(profile, ReasonCode.PROGRESS_UNREADABLE)
        stage_state, completed = parse_stage(record.stage) if record is not None else (None, frozenset())
        done = bool(record.main_done) if record is not None else False
        trust = bool(record.trust_seen) if record is not None else False
        if record is not None and record.state is LockState.INVITE_UNCONFIRMED:
            try:
                self.store.mark_in_progress(profile.character_id, profile.event_id)
            except ProgressUnreadable:
                return self._result(profile, ReasonCode.PROGRESS_UNREADABLE)
            except LockConflict:
                return self._result(profile, ReasonCode.POSSIBLE_PRIOR_INVITE)

        if phase == 'arrival':
            state: QuestState | None = QuestState.ARRIVAL
        elif phase == 'dialogue':
            state = QuestState.OPENING if not opening_step_ids(profile) <= completed else QuestState.MAIN
        elif phase == 'exit':
            state = QuestState.EXIT
        elif phase == 'free_walk':
            if not done:
                return self._result(profile, ReasonCode.COMPANION_UNKNOWN)
            state = QuestState.FREE_WALK
        else:  # 'world'：RESUMED 在同行世界，按检查点推断
            if stage_state in (QuestState.FREE_WALK, QuestState.EXIT):
                return self._result(profile, ReasonCode.COMPANION_UNKNOWN)
            state = QuestState.APPROACH_1 if not opening_step_ids(profile) <= completed else QuestState.APPROACH_2

        sessions = 0
        while state is not None and state is not QuestState.DONE:
            if self._timed_out():
                return self._result(profile, ReasonCode.TIMEOUT_RUN)
            if self._stopped():
                return self._result(profile, ReasonCode.USER_STOP)
            code = self._checkpoint(profile, state, completed, done, trust)
            if code is not None:
                return self._result(profile, code)
            self._emit('state', character_id=profile.character_id, event_id=profile.event_id, state=state.value)

            if state is QuestState.ARRIVAL:
                state = QuestState.APPROACH_1 if not opening_step_ids(profile) <= completed else QuestState.APPROACH_2
                continue

            if state in (QuestState.APPROACH_1, QuestState.APPROACH_2):
                code = self._approach(profile)
                if code is not None:
                    return self._result(profile, code)
                state = QuestState.OPENING if state is QuestState.APPROACH_1 else QuestState.MAIN
                owner_known = False  # 对话开头还要自证身份
                continue

            if state in (QuestState.OPENING, QuestState.MAIN):
                sessions += 1
                if sessions > self.cfg.max_dialogue_sessions:
                    return self._result(profile, ReasonCode.UNEXPECTED_SCREEN)

                def on_step(step_id: str, _state: QuestState = state) -> None:
                    nonlocal completed, done
                    completed = completed | {step_id}
                    done = done or main_done(profile, completed)
                    code2 = self._checkpoint(profile, _state, completed, done, trust)
                    if code2 is ReasonCode.PROGRESS_UNREADABLE:
                        raise ProgressUnreadable('checkpoint')
                    if code2 is not None:
                        raise LockConflict('checkpoint')

                def on_trust() -> None:
                    nonlocal trust
                    trust = True

                dialogue = run_dialogue(
                    self._iports, profile,
                    DialogueProgress(completed, done, trust),
                    owner_known=owner_known,
                    config=self.cfg.dialogue,
                    on_step=on_step,
                    on_trust=on_trust,
                    now=self._now,
                )
                completed = dialogue.completed_steps
                done = done or main_done(profile, completed)
                trust = trust or dialogue.trust_seen
                for signal in dialogue.signals:
                    self._warn(signal)
                owner_known = True  # 同任务下一段对话身份已确认过
                if dialogue.status is DialogueStatus.STOPPED:
                    assert dialogue.reason is not None
                    return self._result(profile, dialogue.reason)
                screen = dialogue.screen
                if done and screen is QuestScreen.WORLD_FREE:
                    state = QuestState.FREE_WALK
                    continue
                if done and screen is QuestScreen.WORLD_COMPANION:
                    code, trust = self._wait_free_world(profile, trust)
                    if code is not None:
                        return self._result(profile, code)
                    state = QuestState.FREE_WALK
                    continue
                if not done and screen is QuestScreen.WORLD_COMPANION:
                    state = QuestState.APPROACH_1 if not opening_step_ids(profile) <= completed else QuestState.APPROACH_2
                    continue
                return self._result(profile, ReasonCode.UNEXPECTED_SCREEN)

            if state is QuestState.FREE_WALK:
                try:
                    current = self.store.get(profile.character_id, profile.event_id)
                except ProgressUnreadable:
                    return self._result(profile, ReasonCode.PROGRESS_UNREADABLE)
                if current is None or not current.main_done:
                    return self._result(profile, ReasonCode.COMPANION_UNKNOWN)
                done = True
                # 自由同行稳定两帧才允许退出；toast 随时记
                stable = 0
                start = self._now()
                while stable < 2:
                    if self._stopped():
                        return self._result(profile, ReasonCode.USER_STOP)
                    if self._now() - start >= self.cfg.tracker_timeout_s:
                        return self._result(profile, ReasonCode.TIMEOUT_TRACKER)
                    self._sleep(self.cfg.poll_s)
                    look = self._look()
                    trust = self._note_toast(look, trust)
                    if look.screen is QuestScreen.WORLD_FREE:
                        stable += 1
                    elif look.screen is QuestScreen.WORLD_COMPANION:
                        return self._result(profile, ReasonCode.COMPANION_UNKNOWN)
                    else:
                        return self._result(profile, ReasonCode.UNEXPECTED_SCREEN)
                state = QuestState.EXIT
                continue

            if state is QuestState.EXIT:
                look = self._look()
                trust = self._note_toast(look, trust)
                start_screen = look.screen
                if start_screen not in (QuestScreen.WORLD_FREE, QuestScreen.EXIT_PANEL, QuestScreen.EXIT_CONFIRM):
                    return self._result(profile, ReasonCode.UNEXPECTED_SCREEN)
                code, trust = self._exit_sequence(profile, start_screen, trust)
                if code is not None:
                    return self._result(profile, code)
                code = self._checkpoint(profile, QuestState.EXIT, completed, done, trust)
                if code is not None:
                    return self._result(profile, code)
                return self._finalize(profile)

        return self._result(profile, ReasonCode.UNEXPECTED_SCREEN)

    # ---------------------------------------------------------------- 主循环

    def run(self) -> RunSummary:
        """跑一整轮；dry_run/probe 不发任何输入、不调 begin_real_run。"""
        if self.cfg.dry_run and self.cfg.perception_probe:
            result = RunResult(self.run_id, '', '', ReasonCode.CONFIG_CONFLICT)
            return RunSummary(self.run_id, (result,), dry_run=True, perception_probe=True)
        if self.cfg.dry_run:
            # 只读一帧：分类并算一遍门禁，报告“如果要点第一下会被怎样拦”。
            screen = QuestScreen.UNKNOWN
            gate: ReasonCode | None = None
            if self.ports.screenshot is not None and self.ports.ocr is not None:
                frame = self.ports.screenshot()
                obs = build_observation(frame, self.ports.ocr(frame, None))
                screen, _ = classify(obs)
                full_names = tuple(dict.fromkeys(
                    name.text
                    for profile in self.profiles.values()
                    for name in profile.full_names
                ))
                gate = deny_click(obs, ClickExpectation(screen, None, full_names))
            self._emit(
                'intent',
                dry_run=True,
                label='dry_run_first_input',
                screen=screen.value,
                gate=gate.value if gate is not None else None,
            )
            result = RunResult(self.run_id, '', '', ReasonCode.DRY_RUN)
            return RunSummary(self.run_id, (result,), dry_run=True)
        if self.cfg.perception_probe:
            from .probe import run_probe

            def emit_probe(kind: str, data: dict[str, Any]) -> None:
                self._emit(kind, **data)

            code = run_probe(self.ports, on_event=emit_probe)
            result = RunResult(self.run_id, '', '', code)
            return RunSummary(self.run_id, (result,), perception_probe=True)

        self._run_start = self._now()
        results: list[RunResult] = []
        seen_outcomes: set[tuple[str, str, ReasonCode]] = set()
        done = 0
        first = True

        while True:
            if self._timed_out():
                results.append(RunResult(self.run_id, '', '', ReasonCode.TIMEOUT_RUN))
                break
            pending_play: tuple[QuestProfile, bool, str] | None = None
            if first:
                first = False
                action = self._entry()
                kind = action[0]
                if kind == 'stop':
                    code: ReasonCode = action[1]
                    profile = action[2] if len(action) > 2 else None
                    results.append(RunResult(
                        self.run_id,
                        profile.character_id if profile else '',
                        profile.event_id if profile else '',
                        code,
                    ))
                    break
                if kind == 'finalize':
                    result = self._finalize(action[1])
                    results.append(result)
                    if result.status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY):
                        done += 1
                        continue
                    break
                if kind == 'play':
                    pending_play = (action[1], action[2], action[3])
                # 'invite' 走正常邀约
            if pending_play is None:
                invite = run_invite(
                    self._iports, self.profiles, self.store, self.in_kk,
                    done_count=done, max_quests=self.cfg.max_quests_per_run,
                    on_list_read=self._begin_once,
                    auto_message_tab=self.cfg.auto_message_tab,
                )
                if self._begin_error is not None:
                    results.append(RunResult(self.run_id, '', '', self._begin_error))
                    break
                if invite.outcome is InviteOutcome.STOPPED:
                    profile = invite.profile
                    results.append(RunResult(
                        self.run_id,
                        profile.character_id if profile else '',
                        profile.event_id if profile else '',
                        invite.reason if invite.reason is not None else ReasonCode.UNEXPECTED_SCREEN,
                        invite.signals,
                    ))
                    break
                if invite.outcome is InviteOutcome.NO_QUEST:
                    if invite.scan is not None:
                        for outcome in invite.scan.outcomes:
                            if outcome.reason not in (
                                ReasonCode.ALREADY_COMPLETED,
                                ReasonCode.SKIPPED_NO_PROFILE,
                                ReasonCode.AWAITING_DONE,
                            ):
                                continue
                            cid = outcome.profile.character_id if outcome.profile else ''
                            eid = outcome.profile.event_id if outcome.profile else ''
                            key = (cid, eid, outcome.reason)
                            if key in seen_outcomes:
                                continue
                            seen_outcomes.add(key)
                            results.append(RunResult(self.run_id, cid, eid, outcome.reason))
                    results.append(RunResult(
                        self.run_id, '', '',
                        invite.reason if invite.reason is not None else ReasonCode.NO_PENDING_CARD,
                    ))
                    break
                profile = invite.profile
                assert profile is not None
                if invite.outcome is InviteOutcome.INVITED:
                    pending_play = (profile, False, 'arrival')
                else:  # RESUMED
                    try:
                        record = self.store.get(profile.character_id, profile.event_id)
                    except ProgressUnreadable:
                        results.append(self._result(profile, ReasonCode.PROGRESS_UNREADABLE))
                        break
                    if record is None or record.state in (LockState.CLOSED_DONE, LockState.CLOSED_EXPIRED):
                        results.append(self._result(profile, ReasonCode.COMPANION_UNKNOWN))
                        break
                    if record.state is LockState.INVITE_UNCONFIRMED:
                        results.append(self._result(profile, ReasonCode.POSSIBLE_PRIOR_INVITE))
                        break
                    if record.state in (LockState.COMPLETED, LockState.PENDING_VERIFY):
                        results.append(self._result(profile, ReasonCode.COMPANION_UNKNOWN))
                        break
                    look = self._look()
                    if look.screen is QuestScreen.WORLD_FREE:
                        if not record.main_done:
                            results.append(self._result(profile, ReasonCode.COMPANION_UNKNOWN))
                            break
                        pending_play = (profile, True, 'free_walk')
                    else:
                        _, completed_now = parse_stage(record.stage)
                        stage_state, _ = parse_stage(record.stage)
                        if stage_state in (QuestState.FREE_WALK, QuestState.EXIT) and look.screen is QuestScreen.WORLD_COMPANION:
                            results.append(self._result(profile, ReasonCode.COMPANION_UNKNOWN))
                            break
                        pending_play = (profile, False, 'world')
            assert pending_play is not None
            profile, owner_known, phase = pending_play
            result = self._play(profile, owner_known, phase)
            results.append(result)
            if result.status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY):
                done += 1
                continue
            break
        return RunSummary(self.run_id, tuple(results))
