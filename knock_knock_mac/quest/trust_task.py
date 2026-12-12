"""Trust 日程任务运行器：日程 → 前往 → 跳过剧情 → 领取信赖奖励。"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Callable

from ..trust.textnorm import contains, normalize
from .errors import ReasonCode
from .focus import CLICK_STABLE_FRAMES, can_click_interact, label_has_arrows
from .guard import ClickExpectation, gated_click
from .invite import KNOCK_ENTRY, card_from_observation, rows_from_observation
from .navigator import NavConfig, NavStatus, Navigator
from .observer import build_observation
from .ports import QuestPorts
from .profiles import QuestProfile
from .progress import TRUST_STAGE_ORDER, LockConflict, LockState, ProgressUnreadable, QuestProgressStore
from .runner import INTERACT_CLICK, QuestConfig, _Look, _fully_black
from .runlog import RunResult
from .screens import (
    QuestScreen,
    classify,
    notice_body_text,
    notice_confirm_visible,
    reward_rows,
    schedule_tab_active,
    schedule_trust_entries,
    skip_task_name,
)
from . import trust_ui

ACK_READS = 6
WORLD_STABLE_FRAMES = 2
MAX_REWARD_CLAIMS = 3
MAX_SKIP_HOLDS = 4
MAX_NOTICE_POPUPS = 2
STAGE_ORDER = TRUST_STAGE_ORDER


class _Stop(Exception):
    """内部停止异常，只携带最终 ReasonCode。"""

    def __init__(self, code: ReasonCode) -> None:
        super().__init__(code.value)
        self.code = code


class TrustTaskRunner:
    """一个 Trust 日程任务的运行器；实例不跨 run 复用。"""

    def __init__(
        self,
        ports: QuestPorts,
        store: QuestProgressStore,
        *,
        run_id: str,
        config: QuestConfig | None = None,
        navigate: Callable[[QuestProfile, NavConfig], Any] | None = None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        self.cfg = config or QuestConfig()
        missing: list[str] = []
        if not self.cfg.dry_run:
            missing = [
                name for name in ('screenshot', 'ocr', 'click', 'sleep', 'is_stopped')
                if getattr(ports, name) is None
            ]
            if navigate is None and ports.joystick is None:
                missing.append('joystick')
        if missing:
            raise ValueError(f'缺少端口: {", ".join(missing)}')
        self.ports = ports
        self.store = store
        self.run_id = run_id
        self.navigate = navigate
        self.on_event = on_event
        self.clicks: list[tuple[str, int, int]] = []
        self.warnings: list[ReasonCode] = []
        self._virtual = 0.0
        self._rank_up_seen = False
        self._after_skip = False
        self._iports = QuestPorts(
            screenshot=ports.screenshot,
            ocr=ports.ocr,
            click=ports.click,
            hold=ports.hold,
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

    def _stopped(self) -> bool:
        assert self.ports.is_stopped is not None
        return bool(self.ports.is_stopped())

    def _look(self) -> _Look:
        assert self.ports.screenshot is not None and self.ports.ocr is not None
        frame = self.ports.screenshot()
        obs = build_observation(frame, self.ports.ocr(frame, None))
        screen, overlays = classify(obs)
        if self._after_skip and overlays.trust_toast():
            self._rank_up_seen = True
        return _Look(frame, obs, screen, overlays)

    def _emit(self, kind: str, **data: Any) -> None:
        if self.on_event is not None:
            self.on_event(kind, {'run_id': self.run_id, **data})

    def _warn(self, code: ReasonCode) -> None:
        if code not in self.warnings:
            self.warnings.append(code)

    def _click(self, label: str, expect: ClickExpectation, x: int, y: int) -> None:
        self._emit('intent', label=label, x=x, y=y)
        code = gated_click(self.ports, expect, x, y)
        if code is not None:
            raise _Stop(code)
        self.clicks.append((label, x, y))

    def _hold(self, label: str, expect: ClickExpectation, x: int, y: int, seconds: float) -> None:
        """按住输入；与点击同一门禁，失败即停。"""
        self._emit('intent', label=label, x=x, y=y, hold_s=seconds)
        code = gated_click(self.ports, expect, x, y, hold_s=seconds)
        if code is not None:
            raise _Stop(code)
        self.clicks.append((label, x, y))

    def _wait_for(
        self,
        accept: Callable[[_Look], bool],
        before: Callable[[_Look], bool],
        reads: int = ACK_READS,
    ) -> _Look:
        last: _Look | None = None
        for _ in range(reads):
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            self._sleep(self.cfg.poll_s)
            last = self._look()
            if accept(last):
                return last
            if last.screen is QuestScreen.CHOICE:
                raise _Stop(ReasonCode.UNKNOWN_CHOICE)
        assert last is not None
        raise _Stop(ReasonCode.UNACKNOWLEDGED_CLICK if before(last) else ReasonCode.UNEXPECTED_SCREEN)

    def _wait_world(self, before: QuestScreen) -> _Look:
        """等 LOADING/全黑转场结束，WORLD_PLAIN 连续两帧才稳定。"""
        start = self._now()
        stable = 0
        progressed = False
        unchanged = 0
        while True:
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            if self._now() - start >= self.cfg.loading_timeout_s:
                raise _Stop(ReasonCode.TIMEOUT_LOADING)
            self._sleep(self.cfg.poll_s)
            look = self._look()
            if look.screen is QuestScreen.LOADING or (look.screen is QuestScreen.UNKNOWN and _fully_black(look.frame)):
                self._warn(ReasonCode.WAIT_LOADING)
                progressed = True
                stable = 0
            elif look.screen is QuestScreen.WORLD_PLAIN:
                stable += 1
                if stable >= WORLD_STABLE_FRAMES:
                    return look
            elif not progressed and look.screen is before:
                unchanged += 1
                stable = 0
                if unchanged > ACK_READS:
                    raise _Stop(ReasonCode.UNACKNOWLEDGED_CLICK)
            elif look.screen is QuestScreen.CHOICE:
                raise _Stop(ReasonCode.UNKNOWN_CHOICE)
            else:
                raise _Stop(ReasonCode.UNEXPECTED_SCREEN)

    # ---------------------------------------------------------------- 进度

    def _checkpoint(self, profile: QuestProfile, event_id: str, stage: str, main_done: bool = False) -> None:
        try:
            self.store.checkpoint(profile.character_id, event_id, stage, main_done, self._rank_up_seen)
        except ProgressUnreadable:
            raise _Stop(ReasonCode.PROGRESS_UNREADABLE) from None
        except LockConflict:
            raise _Stop(ReasonCode.POSSIBLE_PRIOR_INVITE) from None
        self._emit(
            'checkpoint',
            character_id=profile.character_id,
            event_id=event_id,
            state='trust_task',
            completed=[stage],
            main_done=main_done,
            trust_seen=self._rank_up_seen,
            trust_stage=stage,
        )

    def _result(self, profile: QuestProfile, event_id: str, code: ReasonCode) -> RunResult:
        self._emit('result', character_id=profile.character_id, event_id=event_id, status=code)
        return RunResult(self.run_id, profile.character_id, event_id, code, tuple(self.warnings))

    # ---------------------------------------------------------------- 日程

    def _open_schedule(self) -> _Look:
        look = self._look()
        if look.screen is QuestScreen.SCHEDULE_LIST:
            return self._ensure_schedule_tab(look)
        if look.screen is not QuestScreen.WORLD_PLAIN:
            raise _Stop(ReasonCode.UNEXPECTED_SCREEN)

        reached = False
        self._click('open_schedule_globe', ClickExpectation(QuestScreen.WORLD_PLAIN, None, ()), *trust_ui.GLOBE_BUTTON)
        try:
            look = self._wait_for(
                lambda item: item.screen is QuestScreen.SCHEDULE_LIST,
                lambda item: item.screen is QuestScreen.WORLD_PLAIN,
            )
            reached = True
        except _Stop as first:
            if first.code not in (ReasonCode.UNACKNOWLEDGED_CLICK, ReasonCode.UNEXPECTED_SCREEN):
                raise
        if not reached:
            try:
                self._click('open_pause_menu', ClickExpectation(QuestScreen.WORLD_PLAIN, None, ()), *trust_ui.MENU_BUTTON)
                self._wait_for(
                    lambda item: item.screen is QuestScreen.PAUSE_MENU,
                    lambda item: item.screen is QuestScreen.WORLD_PLAIN,
                )
                self._click('open_pause_interknot', ClickExpectation(QuestScreen.PAUSE_MENU, None, ()), *trust_ui.PAUSE_INTERKNOT_ICON)
                look = self._wait_for(
                    lambda item: item.screen is QuestScreen.SCHEDULE_LIST,
                    lambda item: item.screen is QuestScreen.PAUSE_MENU,
                )
                reached = True
            except _Stop as second:
                if second.code in (ReasonCode.UNACKNOWLEDGED_CLICK, ReasonCode.UNEXPECTED_SCREEN):
                    raise _Stop(ReasonCode.SCHEDULE_NOT_REACHED) from None
                raise
        if not reached:
            raise _Stop(ReasonCode.SCHEDULE_NOT_REACHED)
        return self._ensure_schedule_tab(look)

    def _ensure_schedule_tab(self, look: _Look) -> _Look:
        if schedule_tab_active(look.frame):
            return look
        self._click('select_schedule_tab', ClickExpectation(QuestScreen.SCHEDULE_LIST, '日程', ()), *trust_ui.SCHEDULE_TAB)
        look = self._wait_for(
            lambda item: item.screen is QuestScreen.SCHEDULE_LIST and schedule_tab_active(item.frame),
            lambda item: item.screen is QuestScreen.SCHEDULE_LIST,
        )
        if not schedule_tab_active(look.frame):
            raise _Stop(ReasonCode.SCHEDULE_NOT_REACHED)
        return look

    def _schedule_to_world(self, profile: QuestProfile, event_id: str) -> _Look:
        look = self._open_schedule()
        entries = [
            item for item in schedule_trust_entries(look.obs.items)
            if any(contains(item.text, title) for title in profile.trust_task.title_texts)
        ]
        # Missing or ambiguous entries must not create or modify progress.
        if not entries:
            raise _Stop(ReasonCode.TRUST_TASK_NONE)
        if len(entries) > 1:
            raise _Stop(ReasonCode.TRUST_TASK_AMBIGUOUS)
        entry = entries[0]
        self._ensure_progress(profile, event_id)
        self._checkpoint(profile, event_id, 'schedule_opened')

        def detail_confirmed(current: _Look) -> bool:
            return any(
                item.x < 760 and 380 <= item.y <= 720 and any(contains(item.text, name) for name in profile.trust_task.objective_name_texts)
                for item in current.obs.items
            )

        if not detail_confirmed(look):
            self._click('select_trust_schedule_entry', ClickExpectation(QuestScreen.SCHEDULE_LIST, entry.text, ()), entry.x, entry.y)
            look = self._wait_for(
                detail_confirmed,
                lambda item: item.screen is QuestScreen.SCHEDULE_LIST,
            )
        self._click('schedule_goto', ClickExpectation(QuestScreen.SCHEDULE_LIST, '停止追踪', ()), *trust_ui.SCHEDULE_GOTO_ARROW)
        look = self._wait_for(
            lambda item: item.screen is QuestScreen.MAP_GOTO,
            lambda item: item.screen is QuestScreen.SCHEDULE_LIST,
        )
        self._click('map_goto', ClickExpectation(QuestScreen.MAP_GOTO, '前往', ()), *trust_ui.MAP_GOTO_BUTTON)
        look = self._wait_world(QuestScreen.MAP_GOTO)
        self._checkpoint(profile, event_id, 'goto_done')
        return look

    # ---------------------------------------------------------------- 到达与剧情

    def _navigate(self, profile: QuestProfile) -> None:
        base = self.cfg.nav or NavConfig()
        nav_cfg = replace(
            base,
            max_pulses=self.cfg.nav_max_pulses,
            max_seconds=self.cfg.nav_max_seconds,
            allowed_world_screens=(QuestScreen.WORLD_PLAIN,),
            escape_enabled=True,
        )
        fn = self.navigate
        if fn is None:
            fn = lambda current, cfg: Navigator(self._iports, cfg).navigate(current)  # noqa: E731
        result = fn(profile, nav_cfg)
        self._virtual += result.elapsed
        for signal in result.signals:
            self._warn(signal)
        if result.status is not NavStatus.FOCUSED:
            raise _Stop(result.reason if result.reason is not None else ReasonCode.TIMEOUT_NAV)

    def _arrive(self, profile: QuestProfile, event_id: str) -> _Look:
        self._navigate(profile)
        states: list[Any] = []
        can_click = False
        for _ in range(CLICK_STABLE_FRAMES):
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            self._sleep(self.cfg.poll_s)
            look = self._look()
            if look.screen is QuestScreen.CHOICE:
                raise _Stop(ReasonCode.UNKNOWN_CHOICE)
            states.append(label_has_arrows(look.frame, look.obs.items, profile.contact_name_texts))
            can_click = can_click_interact(look.frame, states)
        if not can_click:
            raise _Stop(ReasonCode.FOCUS_EXHAUSTED)
        self._click('interact', ClickExpectation(QuestScreen.WORLD_PLAIN, None, ()), *INTERACT_CLICK)
        for _ in range(self.cfg.interact_ack_reads):
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            self._sleep(self.cfg.poll_s)
            look = self._look()
            if look.screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE, QuestScreen.INTERTITLE):
                self._checkpoint(profile, event_id, 'arrived')
                return look
        raise _Stop(ReasonCode.INTERACT_NO_EFFECT)

    def _wait_skip_outcome(self, before_texts: frozenset) -> tuple[_Look, bool]:
        """按住跳过后分支读取；返回 (look, 按住是否生效)。

        生效判据：转场黑帧/LOADING 出现过，或回到对话/幕间时文本已变化。
        """
        saw_transition = False
        for _ in range(ACK_READS * 2):
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            self._sleep(self.cfg.poll_s)
            look = self._look()
            if look.screen is QuestScreen.CHOICE:
                raise _Stop(ReasonCode.UNKNOWN_CHOICE)
            if look.screen is QuestScreen.LOADING or (look.screen is QuestScreen.UNKNOWN and _fully_black(look.frame)):
                saw_transition = True
                continue
            if look.screen is QuestScreen.STORY_SKIP_CONFIRM:
                return look, True
            if look.screen in (QuestScreen.DIALOGUE, QuestScreen.INTERTITLE):
                now_texts = frozenset(item.text for item in look.obs.items)
                return look, saw_transition or now_texts != before_texts
            if look.screen is QuestScreen.WORLD_PLAIN:
                return look, True
            raise _Stop(ReasonCode.UNEXPECTED_SCREEN)
        raise _Stop(ReasonCode.UNACKNOWLEDGED_CLICK)

    def _skip_story(self, profile: QuestProfile, event_id: str, look: _Look) -> _Look:
        """按住右上角 pill 跳过剧情；每段一次按住，最多 MAX_SKIP_HOLDS 次。"""
        if look.screen is QuestScreen.CHOICE:
            raise _Stop(ReasonCode.UNKNOWN_CHOICE)
        if self.ports.hold is None:
            raise _Stop(ReasonCode.INPUT_FAILED)
        world: _Look | None = None
        holds = 0
        while look.screen is not QuestScreen.STORY_SKIP_CONFIRM:
            if look.screen is QuestScreen.CHOICE:
                raise _Stop(ReasonCode.UNKNOWN_CHOICE)
            if look.screen is QuestScreen.WORLD_PLAIN:
                world = look
                break
            if look.screen not in (QuestScreen.DIALOGUE, QuestScreen.INTERTITLE):
                raise _Stop(ReasonCode.UNEXPECTED_SCREEN)
            if holds >= MAX_SKIP_HOLDS:
                raise _Stop(ReasonCode.UNACKNOWLEDGED_CLICK)
            before_texts = frozenset(item.text for item in look.obs.items)
            self._hold('hold_skip_story', ClickExpectation(look.screen, None, ()), *trust_ui.STORY_SKIP_HOLD, self.cfg.skip_hold_s)
            holds += 1
            look, effective = self._wait_skip_outcome(before_texts)
            if not effective:
                raise _Stop(ReasonCode.UNACKNOWLEDGED_CLICK)
        if world is None:
            if look.screen is not QuestScreen.STORY_SKIP_CONFIRM:
                raise _Stop(ReasonCode.UNEXPECTED_SCREEN)
            task_name = skip_task_name(look.obs.items)
            if task_name is None or not any(contains(task_name, title) or contains(title, task_name) for title in profile.trust_task.title_texts):
                raise _Stop(ReasonCode.SKIP_NOT_CONFIRMED)
            self._click('confirm_skip_story', ClickExpectation(QuestScreen.STORY_SKIP_CONFIRM, '确认', ()), *trust_ui.SKIP_CONFIRM_BUTTON)
            self._after_skip = True
            world = self._wait_world(QuestScreen.STORY_SKIP_CONFIRM)
        else:
            self._after_skip = True
        world = self._handle_notice_window(world)
        self._checkpoint(profile, event_id, 'skipped', main_done=True)
        return world

    def _close_notice(self, look: _Look) -> _Look:
        """点掉一个通知弹窗；按钮画面证据不足或点完仍在都停手。"""
        if not notice_confirm_visible(look.frame):
            raise _Stop(ReasonCode.UNEXPECTED_SCREEN)
        body = notice_body_text(look.obs.items)
        self._emit('state', state='trust_task', notice_body=body)
        self._click('close_notice', ClickExpectation(QuestScreen.NOTICE_POPUP, None, ()), *trust_ui.NOTICE_CONFIRM)
        for _ in range(ACK_READS):
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            self._sleep(self.cfg.poll_s)
            look = self._look()
            if look.screen is not QuestScreen.NOTICE_POPUP:
                return look
        raise _Stop(ReasonCode.UNACKNOWLEDGED_CLICK)

    def _handle_notice(self, look: _Look) -> _Look:
        """处理最多 MAX_NOTICE_POPUPS 个连续通知弹窗。"""
        closed = 0
        while look.screen is QuestScreen.NOTICE_POPUP:
            if closed >= MAX_NOTICE_POPUPS:
                raise _Stop(ReasonCode.UNEXPECTED_SCREEN)
            look = self._close_notice(look)
            closed += 1
        return look

    def _handle_notice_window(self, world: _Look) -> _Look:
        """世界稳定后短窗内等通知弹窗（视频里世界帧先于弹窗出现）。"""
        if world.screen is QuestScreen.NOTICE_POPUP:
            return self._handle_notice(world)
        deadline = self._now() + self.cfg.notice_wait_s
        look = world
        while self._now() < deadline:
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            self._sleep(self.cfg.poll_s)
            look = self._look()
            if look.screen is QuestScreen.CHOICE:
                raise _Stop(ReasonCode.UNKNOWN_CHOICE)
            if look.screen is QuestScreen.NOTICE_POPUP:
                return self._handle_notice(look)
        return look

    # ---------------------------------------------------------------- 奖励

    def _card_has_target_name(self, look: _Look, profile: QuestProfile) -> bool:
        card = card_from_observation(look.obs)
        texts = tuple(item.text for item in look.obs.items if item.x >= 700)
        if card.header_name is not None:
            texts = (*texts, card.header_name)
        return any(
            contains(text, name)
            for text in texts
            for name in (*profile.contact_name_texts, *profile.full_name_texts)
        )

    def _open_reward_card(self, profile: QuestProfile, look: _Look) -> _Look:
        if look.screen is QuestScreen.CARD and self._card_has_target_name(look, profile):
            return look
        if look.screen is QuestScreen.WORLD_PLAIN:
            self._click('open_knock_knock', ClickExpectation(QuestScreen.WORLD_PLAIN, None, ()), *KNOCK_ENTRY)
            look = self._wait_for(
                lambda item: item.screen in (QuestScreen.CONTACT_LIST, QuestScreen.CARD),
                lambda item: item.screen is QuestScreen.WORLD_PLAIN,
            )
        if look.screen is QuestScreen.CARD and self._card_has_target_name(look, profile):
            return look
        if look.screen not in (QuestScreen.CONTACT_LIST, QuestScreen.CARD):
            raise _Stop(ReasonCode.UNEXPECTED_SCREEN)
        rows = rows_from_observation(look.obs)
        names = {normalize(name) for name in (*profile.contact_name_texts, *profile.full_name_texts)}
        matches = [row for row in rows if normalize(row.name) in names]
        if len(matches) != 1:
            raise _Stop(ReasonCode.CARD_MISMATCH)
        row = matches[0]
        self._click('select_contact', ClickExpectation(look.screen, row.name, ()), row.x, row.y)
        look = self._wait_for(
            lambda item: item.screen is QuestScreen.CARD and self._card_has_target_name(item, profile),
            lambda item: item.screen in (QuestScreen.CONTACT_LIST, QuestScreen.CARD),
        )
        if not self._card_has_target_name(look, profile):
            raise _Stop(ReasonCode.CARD_MISMATCH)
        return look

    def _wait_rewards(self, before: QuestScreen) -> _Look:
        return self._wait_for(
            lambda item: item.screen is QuestScreen.TRUST_REWARDS,
            lambda item: item.screen is before,
        )

    def _claim_rewards(self, profile: QuestProfile, event_id: str, look: _Look) -> tuple[_Look, int, list[dict[str, object]]]:
        if look.screen is QuestScreen.NOTICE_POPUP:
            look = self._handle_notice(look)
        if look.screen is QuestScreen.REWARD_POPUP:
            self._click('confirm_reward_popup', ClickExpectation(QuestScreen.REWARD_POPUP, '确认', ()), *trust_ui.REWARD_POPUP_CONFIRM)
            look = self._wait_rewards(QuestScreen.REWARD_POPUP)
        elif look.screen is not QuestScreen.TRUST_REWARDS:
            look = self._open_reward_card(profile, look)
            self._click('open_trust_rewards', ClickExpectation(QuestScreen.CARD, None, ()), *trust_ui.KK_TRUST_ICON)
            look = self._wait_rewards(QuestScreen.CARD)
        claims = 0
        rows = reward_rows(look.obs.items, look.frame)
        warned_labels = False
        while claims < MAX_REWARD_CLAIMS:
            rows = reward_rows(look.obs.items, look.frame)
            claimable = [row for row in rows if row['state'] == 'claimable']
            if not claimable:
                break
            eligible = []
            for row in claimable:
                labels = profile.trust_task.reward_labels
                if labels and not any(contains(str(row['label']), label) for label in labels):
                    if not warned_labels:
                        self._warn(ReasonCode.REWARD_LABEL_MISMATCH)
                        warned_labels = True
                    continue
                eligible.append(row)
            if not eligible:
                break
            row = eligible[0]
            x = trust_ui.REWARD_CLAIM_X
            y = int(row['y']) + trust_ui.REWARD_CLAIM_Y_OFFSET
            self._click('claim_trust_reward', ClickExpectation(QuestScreen.TRUST_REWARDS, None, ()), x, y)
            popup = self._wait_for(
                lambda item: item.screen is QuestScreen.REWARD_POPUP,
                lambda item: item.screen is QuestScreen.TRUST_REWARDS,
            )
            self._click('confirm_reward_popup', ClickExpectation(QuestScreen.REWARD_POPUP, '确认', ()), *trust_ui.REWARD_POPUP_CONFIRM)
            look = self._wait_rewards(QuestScreen.REWARD_POPUP)
            new_rows = reward_rows(look.obs.items, look.frame)
            old_label = normalize(str(row['label']))
            same = next((item for item in new_rows if normalize(str(item['label'])) == old_label), None)
            if same is not None and same['state'] == 'claimable':
                raise _Stop(ReasonCode.UNACKNOWLEDGED_CLICK)
            claims += 1
        rows = reward_rows(look.obs.items, look.frame)
        return look, claims, rows

    def _close_rewards(self, look: _Look) -> _Look:
        self._click('close_trust_rewards', ClickExpectation(QuestScreen.TRUST_REWARDS, None, ()), *trust_ui.TRUST_REWARDS_CLOSE)
        look = self._wait_for(
            lambda item: item.screen is QuestScreen.CARD,
            lambda item: item.screen is QuestScreen.TRUST_REWARDS,
        )
        close = next(
            (item for item in look.obs.items if item.text.strip() in ('X', '×', '✕') and item.x >= 1400 and item.y <= 250),
            None,
        )
        if close is None:
            raise _Stop(ReasonCode.UNEXPECTED_SCREEN)
        self._click('close_knock_knock', ClickExpectation(QuestScreen.CARD, None, ()), close.x, close.y)
        return self._wait_for(
            lambda item: item.screen is QuestScreen.WORLD_PLAIN,
            lambda item: item.screen is QuestScreen.CARD,
        )

    # ---------------------------------------------------------------- 主流程

    def _prepare_progress(self, profile: QuestProfile, event_id: str) -> str:
        try:
            record = self.store.get(profile.character_id, event_id)
            if record is not None and record.state in (LockState.COMPLETED, LockState.PENDING_VERIFY, LockState.CLOSED_DONE):
                raise _Stop(ReasonCode.ALREADY_COMPLETED)
            if record is not None and record.state is LockState.IN_PROGRESS:
                self._rank_up_seen = record.trust_seen
                return record.stage or ''
            if record is not None:
                raise _Stop(ReasonCode.POSSIBLE_PRIOR_INVITE)
        except ProgressUnreadable:
            raise _Stop(ReasonCode.PROGRESS_UNREADABLE) from None
        # Do not create progress until the task is confirmed in the schedule.
        self._emit('state', character_id=profile.character_id, event_id=event_id, state='trust_task', trust_stage='start')
        return ''

    def _ensure_progress(self, profile: QuestProfile, event_id: str) -> None:
        """Create progress after confirming the task; leave existing records intact."""
        try:
            if self.store.get(profile.character_id, event_id) is None:
                title = profile.trust_task.title_texts[0]
                self.store.mark_pending(profile.character_id, event_id, title)
                self.store.mark_in_progress(profile.character_id, event_id)
        except ProgressUnreadable:
            raise _Stop(ReasonCode.PROGRESS_UNREADABLE) from None
        except LockConflict:
            raise _Stop(ReasonCode.POSSIBLE_PRIOR_INVITE) from None

    def run(self, profile: QuestProfile) -> RunResult:
        """跑一个 Trust 日程任务；dry-run 不截图门禁以外、绝不发输入。"""
        task = profile.trust_task
        if task is None:
            return RunResult(self.run_id, profile.character_id, profile.event_id, ReasonCode.PROFILE_INVALID)
        event_id = task.event_id
        if self.cfg.dry_run:
            return RunResult(self.run_id, profile.character_id, event_id, ReasonCode.DRY_RUN)
        try:
            if self._stopped():
                raise _Stop(ReasonCode.USER_STOP)
            stage = self._prepare_progress(profile, event_id)
            first = self._look()
            if first.screen in (QuestScreen.CARD, QuestScreen.TRUST_REWARDS, QuestScreen.REWARD_POPUP, QuestScreen.NOTICE_POPUP):
                start_rewards = True
            elif stage in ('skipped', 'rewards_claimed', 'closed') and first.screen is QuestScreen.WORLD_PLAIN:
                start_rewards = True
            else:
                start_rewards = False

            if first.screen is QuestScreen.TRUST_REWARDS:
                world = first
                look, claims, rows = self._claim_rewards(profile, event_id, world)
            elif start_rewards:
                world = first
                look, claims, rows = self._claim_rewards(profile, event_id, world)
            else:
                world = self._schedule_to_world(profile, event_id)
                story = self._arrive(profile, event_id)
                world = self._skip_story(profile, event_id, story)
                look, claims, rows = self._claim_rewards(profile, event_id, world)

            self._checkpoint(profile, event_id, 'rewards_claimed', main_done=True)
            if look.screen is QuestScreen.TRUST_REWARDS:
                closed = self._close_rewards(look)
            else:
                closed = look
            self._checkpoint(profile, event_id, 'closed', main_done=True)

            no_claimable = bool(rows) and not any(row['state'] == 'claimable' for row in rows) and any(
                row['state'] in ('claimed', 'not_done') for row in rows
            )
            completed = self._rank_up_seen and (claims > 0 or no_claimable)
            try:
                if completed:
                    self.store.mark_completed(profile.character_id, event_id)
                    code = ReasonCode.COMPLETED
                else:
                    self.store.mark_pending_verify(profile.character_id, event_id)
                    code = ReasonCode.PENDING_VERIFY
            except ProgressUnreadable:
                raise _Stop(ReasonCode.PROGRESS_UNREADABLE) from None
            except LockConflict:
                raise _Stop(ReasonCode.POSSIBLE_PRIOR_INVITE) from None
            return self._result(profile, event_id, code)
        except _Stop as stop:
            return self._result(profile, event_id, stop.code)
