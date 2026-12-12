"""同伴任务：读通讯录卡片并邀约同行，直到世界里出现邀约同行 HUD。

只依赖 QuestPorts 和一个 in_knock_knock(frame) 回调；不碰 app.py、不传送、不读邀约计数。
所有点击只走 guard.gated_click，每次点击后做有界、新帧的转移确认；确认不了就停手，绝不重点。
这里只覆盖「邀约」段：通讯录 → 卡片 → 确认框 → 加载/黑底旁白 → 同行世界。导航与对话属于后续阶段。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Iterable, Mapping, Sequence

from ..trust.chat_list import DONE_MARKERS, TODO_MARKERS, parse_chat_rows
from ..trust.decisions import OcrItem, verify_invite_target
from ..trust.textnorm import contains, equals, normalize
from .errors import ReasonCode
from .guard import CONSUME_KEYWORDS, ClickExpectation, deny_click, gated_click
from .observer import QuestObservation, build_observation
from .ports import QuestPorts
from .profiles import QuestProfile
from .progress import LockConflict, LockState, ProgressUnreadable, QuestProgressStore
from .screens import QuestScreen, classify, on_contacts_tab, on_message_tab_rows

# 世界里「...」按钮：文档实测 (1417,901)，OD 旧文档写 (1425,892)，相差约 8px，取实拍一侧
KNOCK_ENTRY: tuple[int, int] = (1417, 901)
TITLE_AREA: tuple[int, int, int, int] = (300, 110, 700, 200)
LIST_AREA: tuple[int, int, int, int] = (300, 300, 640, 870)
ROW_PITCH = 122  # 实拍：相邻会话名字行间距
RIGHT_PANE_X = 700
HEADER_ZONE: tuple[int, int, int, int] = (700, 250, 1000, 305)
SPEAKER_ZONE: tuple[int, int, int, int] = (850, 715, 1070, 785)
MODAL_ZONE: tuple[int, int, int, int] = (450, 250, 1450, 800)
# 实机 1920x1080 面板里“退出同行”按钮中心约 (918,708)；左上角 HUD 小字不是面板按钮。
EXIT_BUTTON_ZONE: tuple[int, int, int, int] = (700, 620, 1250, 780)
CARD_TITLE_DY: tuple[int, int] = (25, 90)  # 卡片标题在「赴约对象」上方的距离范围
CARD_TITLE_DX = 200

LOAD_TIMEOUT_S = 90.0
POLL_S = 1.0
ACK_READS = 6
ACK_INTERVAL_S = 0.5
PRE_LOAD_READS = 10
WORLD_STABLE_FRAMES = 2
ARROW_TEXTS: frozenset[str] = frozenset({'》', '»', '》>'})

_INVITE_RE = re.compile(r'^是否向(?P<name>.+)发出邀约同行$')


class RowState(str, Enum):
    """通讯录行预览状态。"""

    PENDING = 'pending'
    DONE = 'done'
    OTHER = 'other'


@dataclass(frozen=True)
class ContactRow:
    """通讯录左侧一行：名字、预览、状态、去掉标记后的标题，以及名字中心点。"""

    name: str
    preview: str
    state: RowState
    title: str
    x: int
    y: int


@dataclass(frozen=True)
class CardInfo:
    """右侧卡片证据。partner_selected 只表示卡片上有「赴约对象」标签，不是头像识别。"""

    title: str | None
    has_start_button: bool
    partner_selected: bool
    header_name: str | None = None
    start_xy: tuple[int, int] | None = None
    right_texts: tuple[str, ...] = ()


class ConfirmAction(str, Enum):
    """确认框决策；v1 绝不点取消，CANCEL 仅保留给后续阶段。"""

    CONFIRM = 'confirm'
    CANCEL = 'cancel'
    STOP = 'stop'


@dataclass(frozen=True)
class ConfirmDecision:
    action: ConfirmAction
    reason: ReasonCode | None = None


class ResumeKind(str, Enum):
    PROCEED = 'proceed'
    SKIP_INVITE = 'skip_invite'
    STOP = 'stop'


@dataclass(frozen=True)
class ResumeDecision:
    """入口画面判断：继续邀约、跳过邀约（已在对的同行里）或停手。"""

    kind: ResumeKind
    profile: QuestProfile | None = None
    reason: ReasonCode | None = None
    lock: LockState | None = None
    free_walk: bool = False


@dataclass(frozen=True)
class RowOutcome:
    row: ContactRow
    profile: QuestProfile | None
    reason: ReasonCode | None


@dataclass(frozen=True)
class ContactScan:
    rows: tuple[ContactRow, ...]
    outcomes: tuple[RowOutcome, ...]
    truncated: bool
    closed: tuple[str, ...]
    warnings: tuple[ReasonCode, ...]
    stop: ReasonCode | None = None


@dataclass(frozen=True)
class Selection:
    """row 非空表示有卡可做；否则 reason 说明结果，stop 表示是否为停手码。"""

    row: ContactRow | None
    profile: QuestProfile | None
    reason: ReasonCode | None
    stop: bool = False


class InviteOutcome(str, Enum):
    INVITED = 'invited'
    RESUMED = 'resumed'
    NO_QUEST = 'no_quest'
    STOPPED = 'stopped'


@dataclass(frozen=True)
class InviteResult:
    outcome: InviteOutcome
    reason: ReasonCode | None
    profile: QuestProfile | None
    signals: tuple[ReasonCode, ...]
    clicks: tuple[tuple[str, int, int], ...]
    scan: ContactScan | None = None


@dataclass(frozen=True)
class _AliasView:
    """让 trust.decisions.verify_invite_target 能比较 QuestProfile 的名字。"""

    character_id: str
    contact_names: tuple[str, ...]


@dataclass(frozen=True)
class _Look:
    frame: Any
    obs: QuestObservation
    screen: QuestScreen


def _inside(item: OcrItem, area: tuple[int, int, int, int]) -> bool:
    return area[0] <= item.x <= area[2] and area[1] <= item.y <= area[3]


def _names(profile: QuestProfile) -> tuple[str, ...]:
    return profile.contact_name_texts + profile.full_name_texts


def _alias_view(profile: QuestProfile) -> _AliasView:
    return _AliasView(profile.character_id, _names(profile))


# ---------------------------------------------------------------- 通讯录


def _split_preview(preview: str) -> tuple[RowState, str]:
    text = preview.strip()
    for marker in TODO_MARKERS:
        if text.startswith(marker):
            return RowState.PENDING, text[len(marker):].strip()
    for marker in DONE_MARKERS:
        if text.startswith(marker):
            return RowState.DONE, text[len(marker):].strip()
    return RowState.OTHER, text


def rows_from_observation(observation: QuestObservation) -> list[ContactRow]:
    """从观察里读左侧列表可见行（自上而下）。不是会话列表时返回空。"""
    parsed = parse_chat_rows(observation.items, LIST_AREA, TITLE_AREA, remain_keyword='')
    if parsed is None:
        return []
    ordered = sorted((i for i in observation.items if _inside(i, LIST_AREA)), key=lambda i: i.y)
    rows: list[ContactRow] = []
    cursor = 0
    for name, preview in parsed:
        index = next((n for n in range(cursor, len(ordered)) if ordered[n].text.strip() == name), None)
        if index is None:
            return []
        cursor = index + 1
        state, title = _split_preview(preview)
        rows.append(ContactRow(name, preview, state, title, ordered[index].x, ordered[index].y))
    return rows


def read_contact_rows(frame: Any, ocr: Any) -> list[ContactRow]:
    """读通讯录可见行；只读，不点击。"""
    return rows_from_observation(build_observation(frame, ocr))


def is_pending(row: ContactRow) -> bool:
    """预览以 [待办] 开头才算待办；[已办]、[图片] 等都不算。"""
    return row.state is RowState.PENDING


def list_truncated(rows: Sequence[ContactRow]) -> bool:
    """最后一行以下放不下下一行时，无法证明列表已到底。"""
    return bool(rows) and rows[-1].y + ROW_PITCH > LIST_AREA[3]


def _row_title_matches(row_title: str, card_title: str) -> bool:
    """列表标题可能被截断；只在它是卡标题的足够长前缀时视为候选。卡片全标题仍由 verify_card 复核。"""
    row_key = normalize(row_title)
    card_key = normalize(card_title)
    if not row_key:
        return False
    return row_key == card_key or (len(row_key) >= 4 and card_key.startswith(row_key))


def match_profile(row: ContactRow, profiles: Iterable[QuestProfile]) -> QuestProfile | None:
    """名字整串相等且标题匹配；截断标题只做候选，歧义或卡片复核失败都会停手。"""
    if row.state is RowState.OTHER:
        return None
    hits = [
        p for p in profiles
        if any(equals(row.name, n) for n in _names(p)) and _row_title_matches(row.title, p.card_title)
    ]
    return hits[0] if len(hits) == 1 else None


def lock_gate(store: QuestProgressStore, profile: QuestProfile) -> ReasonCode | None:
    """按锁状态判断同一张 [待办] 卡能不能做。None 表示可以（无锁或已闭锁）。"""
    try:
        record = store.get(profile.character_id, profile.event_id)
        if record is None or record.state in (LockState.CLOSED_DONE, LockState.CLOSED_EXPIRED):
            return None
        if record.state in (LockState.INVITE_UNCONFIRMED, LockState.IN_PROGRESS) or record.set_seq is None:
            return ReasonCode.POSSIBLE_PRIOR_INVITE
        if store.run_seq - record.set_seq <= 1:
            return ReasonCode.AWAITING_DONE
        return ReasonCode.POSSIBLE_PRIOR_INVITE
    except ProgressUnreadable:
        return ReasonCode.PROGRESS_UNREADABLE


def scan_contacts(
    rows: Sequence[ContactRow],
    profiles: Iterable[QuestProfile],
    store: QuestProgressStore,
    close_done: bool = True,
) -> ContactScan:
    """逐行（自上而下）归类；看到同标题 [已办] 就关对应锁。只读，不点击。"""
    plist = list(profiles)
    truncated = list_truncated(rows)
    warnings: tuple[ReasonCode, ...] = (ReasonCode.LIST_TRUNCATED,) if truncated else ()
    outcomes: list[RowOutcome] = []
    closed: list[str] = []
    for row in rows:
        profile = match_profile(row, plist)
        if row.state is RowState.DONE and profile is not None:
            if close_done:
                try:
                    store.close_done(profile.card_title)
                    closed.append(profile.card_title)
                except LockConflict:
                    pass
                except ProgressUnreadable:
                    return ContactScan(tuple(rows), tuple(outcomes), truncated, tuple(closed),
                                       warnings, ReasonCode.PROGRESS_UNREADABLE)
            outcomes.append(RowOutcome(row, profile, ReasonCode.ALREADY_COMPLETED))
        elif row.state is RowState.PENDING and profile is None:
            outcomes.append(RowOutcome(row, None, ReasonCode.SKIPPED_NO_PROFILE))
        elif row.state is RowState.PENDING:
            outcomes.append(RowOutcome(row, profile, lock_gate(store, profile)))
    return ContactScan(tuple(rows), tuple(outcomes), truncated, tuple(closed), warnings)


_STOP_OUTCOMES = (ReasonCode.POSSIBLE_PRIOR_INVITE, ReasonCode.PROGRESS_UNREADABLE)


def choose_next(scan: ContactScan, done_count: int = 0, max_quests: int = 3) -> Selection:
    """自上而下第一张可做的卡；遇到旧锁冲突/坏文件先停手，其余跳过。"""
    if scan.stop is not None:
        return Selection(None, None, scan.stop, True)
    if done_count >= max_quests:
        return Selection(None, None, ReasonCode.MAX_QUESTS_REACHED)
    for outcome in scan.outcomes:
        if outcome.profile is None or outcome.row.state is not RowState.PENDING:
            continue
        if outcome.reason is None:
            return Selection(outcome.row, outcome.profile, None)
        if outcome.reason in _STOP_OUTCOMES:
            return Selection(None, None, outcome.reason, True)
    return Selection(None, None, ReasonCode.NO_PENDING_CARD)


def locate_card(scan: ContactScan, profile: QuestProfile) -> ContactRow | ReasonCode:
    """找某个进行中任务的卡。看不到且列表可能还有下文 = 需要滚动但滚动未验证。"""
    for row in scan.rows:
        if is_pending(row) and match_profile(row, [profile]) is profile:
            return row
    return ReasonCode.LIST_SCROLL_UNVERIFIED if scan.truncated else ReasonCode.NO_PENDING_CARD


# ---------------------------------------------------------------- 卡片与确认框


def card_from_observation(observation: QuestObservation) -> CardInfo:
    right = tuple(i for i in observation.items if i.x >= 1000)
    anchors = [i for i in right if contains(i.text, '赴约对象')]
    starts = [i for i in right if contains(i.text, '开始邀约同行')]
    title: str | None = None
    if len(anchors) == 1:
        a = anchors[0]
        near = [
            i for i in right
            if CARD_TITLE_DY[0] <= a.y - i.y <= CARD_TITLE_DY[1] and abs(i.x - a.x) <= CARD_TITLE_DX
        ]
        title = near[0].text.strip() if len(near) == 1 else None
    headers = [i for i in observation.items if _inside(i, HEADER_ZONE)]
    return CardInfo(
        title=title,
        has_start_button=len(starts) == 1,
        partner_selected=len(anchors) == 1,
        header_name=headers[0].text.strip() if len(headers) == 1 else None,
        start_xy=(starts[0].x, starts[0].y) if len(starts) == 1 else None,
        right_texts=tuple(i.text for i in observation.items if i.x >= RIGHT_PANE_X and i.y >= 250),
    )


def read_card(frame: Any, ocr: Any) -> CardInfo:
    """读右侧卡片；只读，不点击。"""
    return card_from_observation(build_observation(frame, ocr))


def _is_target_card(card: CardInfo, profile: QuestProfile) -> bool:
    return (
        card.title is not None and equals(card.title, profile.card_title)
        and card.header_name is not None and any(equals(card.header_name, n) for n in _names(profile))
    )


def verify_card(
    card: CardInfo,
    row: ContactRow,
    profile: QuestProfile,
    profiles: Iterable[QuestProfile],
) -> ReasonCode | None:
    """卡片必须是该任务：标题、有按钮、有赴约对象；行名与卡片名字互相印证且无他人名字。"""
    if card.title is None or not equals(card.title, profile.card_title):
        return ReasonCode.CARD_MISMATCH
    if not card.has_start_button or not card.partner_selected:
        return ReasonCode.CARD_MISMATCH
    check = verify_invite_target(
        _alias_view(profile),  # type: ignore[arg-type]
        OcrItem(row.name, row.x, row.y),
        card.right_texts,
        [_alias_view(p) for p in profiles],  # type: ignore[misc]
    )
    return None if check.ok else ReasonCode.CARD_MISMATCH


def decide_confirm(text: str | Sequence[str], full_names: Sequence[str]) -> ConfirmDecision:
    """确认框只在 `是否向<合法全名>发出邀约同行？` 且无消耗字样时放行；其余一律停手，不点任何按钮。"""
    lines = [text] if isinstance(text, str) else list(text)
    if any(contains(line, key) for line in lines for key in CONSUME_KEYWORDS):
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.CONSUME_TEXT)
    related = [normalize(line) for line in lines if '邀约同行' in normalize(line)]
    if not related:
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.UNEXPECTED_SCREEN)
    matches = [_INVITE_RE.match(line) for line in related]
    if len(matches) != 1 or matches[0] is None:
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.CONFIRM_NAME_MISMATCH)
    if matches[0].group('name') not in {normalize(n) for n in full_names}:
        return ConfirmDecision(ConfirmAction.STOP, ReasonCode.CONFIRM_NAME_MISMATCH)
    return ConfirmDecision(ConfirmAction.CONFIRM)


def _button(items: Iterable[OcrItem], text: str) -> tuple[int, int] | None:
    hits = [i for i in items if _inside(i, MODAL_ZONE) and equals(i.text, text)]
    return (hits[0].x, hits[0].y) if len(hits) == 1 else None


# ---------------------------------------------------------------- 入口与续跑判断


def _tracker_owner(
    observation: QuestObservation, profiles: Sequence[QuestProfile],
) -> tuple[QuestProfile | None, ReasonCode | None]:
    tracker = observation.tracker_text
    if tracker is None or contains(tracker, '自由同行'):
        return None, ReasonCode.COMPANION_UNKNOWN
    hits = [p for p in profiles if any(contains(tracker, a) for a in p.meet_tracker_anchors)]
    if len(hits) == 1:
        return hits[0], None
    if len(hits) > 1:
        return None, ReasonCode.COMPANION_UNKNOWN
    return None, ReasonCode.OTHER_COMPANION_ACTIVE


def _lock_of(store: QuestProgressStore, profile: QuestProfile) -> LockState | None:
    return store.state(profile.character_id, profile.event_id)


def decide_resume(
    observation: QuestObservation,
    profiles: Iterable[QuestProfile],
    store: QuestProgressStore,
) -> ResumeDecision:
    """入口画面：普通世界/通讯录继续邀约；已在对的同行里跳过邀约；身份不明一律停手。"""
    plist = list(profiles)
    screen, _ = classify(observation)
    stop = lambda code: ResumeDecision(ResumeKind.STOP, reason=code)  # noqa: E731
    if screen in (QuestScreen.WORLD_PLAIN, QuestScreen.CONTACT_LIST, QuestScreen.CARD):
        return ResumeDecision(ResumeKind.PROCEED)
    try:
        if screen is QuestScreen.WORLD_COMPANION:
            owner, code = _tracker_owner(observation, plist)
            if owner is None:
                return stop(code)
            return ResumeDecision(ResumeKind.SKIP_INVITE, owner, lock=_lock_of(store, owner))
        if screen is QuestScreen.WORLD_FREE:
            owners = []
            for p in plist:
                record = store.get(p.character_id, p.event_id)
                if record is not None and record.main_done and record.state in (
                    LockState.IN_PROGRESS, LockState.COMPLETED, LockState.PENDING_VERIFY,
                ):
                    owners.append(p)
            if len(owners) != 1:
                return stop(ReasonCode.COMPANION_UNKNOWN)
            return ResumeDecision(ResumeKind.SKIP_INVITE, owners[0], lock=_lock_of(store, owners[0]), free_walk=True)
        if screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE):
            speakers = [i.text for i in observation.items if _inside(i, SPEAKER_ZONE)]
            hits = [p for p in plist if any(equals(s, n) for s in speakers for n in _names(p))]
        elif screen is QuestScreen.INTERTITLE:
            hits = [p for p in plist if _intertitle_matches(observation, p)]
        else:
            return stop(ReasonCode.UNEXPECTED_SCREEN)
        if len(hits) != 1:
            return stop(ReasonCode.COMPANION_UNKNOWN)
        return ResumeDecision(ResumeKind.SKIP_INVITE, hits[0], lock=_lock_of(store, hits[0]))
    except ProgressUnreadable:
        return stop(ReasonCode.PROGRESS_UNREADABLE)


def _intertitle_matches(observation: QuestObservation, profile: QuestProfile) -> bool:
    return intertitle_matches(observation, profile)


def intertitle_matches(observation: QuestObservation, profile: QuestProfile) -> bool:
    """幕间文字是否命中档案的到达旁白锚点。"""
    return any(
        contains(i.text, anchor) for i in observation.items for anchor in profile.arrival_intertitles
    )


def tracker_owner(
    observation: QuestObservation, profiles: Sequence[QuestProfile],
) -> tuple[QuestProfile | None, ReasonCode | None]:
    """公开版追踪器归属判断；语义同内部实现。"""
    return _tracker_owner(observation, profiles)


# ---------------------------------------------------------------- 运行


class _Session:
    def __init__(
        self,
        ports: QuestPorts,
        profiles: Mapping[str, QuestProfile],
        store: QuestProgressStore,
        in_knock_knock: Callable[[Any], bool] | None,
        on_list_read: Callable[[], None] | None = None,
        auto_message_tab: bool = True,
    ) -> None:
        missing = [
            n for n in ('screenshot', 'ocr', 'click', 'sleep', 'is_stopped') if getattr(ports, n) is None
        ]
        if missing:
            raise ValueError(f'缺少端口: {missing}')
        self.ports = ports
        self.auto_message_tab = auto_message_tab
        self.plist = list(profiles.values())
        self.store = store
        self.in_kk = in_knock_knock
        self.on_list_read = on_list_read
        self.clicks: list[tuple[str, int, int]] = []
        self.signals: list[ReasonCode] = []
        self._virtual = 0.0

    def look(self) -> _Look:
        frame = self.ports.screenshot()
        observation = build_observation(frame, self.ports.ocr(frame, None))
        return _Look(frame, observation, classify(observation)[0])

    def sleep(self, seconds: float) -> None:
        self.ports.sleep(seconds)
        self._virtual += seconds

    def clock(self) -> float:
        return self.ports.now() if self.ports.now is not None else self._virtual

    def stopped(self) -> bool:
        return bool(self.ports.is_stopped())

    def signal(self, code: ReasonCode) -> None:
        if code not in self.signals:
            self.signals.append(code)

    def click(self, label: str, expect: ClickExpectation, x: int, y: int) -> ReasonCode | None:
        code = gated_click(self.ports, expect, x, y)
        if code is None:
            self.clicks.append((label, x, y))
        return code

    def await_screen(
        self, accept: Callable[[_Look], bool], before: Callable[[_Look], bool],
    ) -> tuple[_Look | None, ReasonCode | None]:
        """点击后的有界确认：每次睡一小段再读新帧。没变 = 未确认点击，变了但不对 = 意外画面。"""
        last: _Look | None = None
        for _ in range(ACK_READS):
            if self.stopped():
                return last, ReasonCode.USER_STOP
            self.sleep(ACK_INTERVAL_S)
            last = self.look()
            if accept(last):
                return last, None
        assert last is not None
        return last, ReasonCode.UNACKNOWLEDGED_CLICK if before(last) else ReasonCode.UNEXPECTED_SCREEN

    def _in_list(self, look: _Look) -> bool:
        return look.screen in (QuestScreen.CONTACT_LIST, QuestScreen.CARD) and (
            self.in_kk is None or bool(self.in_kk(look.frame))
        )

    def open_contacts(self, look: _Look) -> tuple[_Look, ReasonCode | None]:
        code = self.click('open_knock_knock', ClickExpectation(QuestScreen.WORLD_PLAIN, None, ()), *KNOCK_ENTRY)
        if code is not None:
            return look, code
        new, code = self.await_screen(self._in_list, lambda l: l.screen is QuestScreen.WORLD_PLAIN)
        return (new or look), code

    def select_card(self, look: _Look, row: ContactRow, profile: QuestProfile) -> tuple[_Look, ReasonCode | None]:
        card = card_from_observation(look.obs)
        if look.screen is QuestScreen.CARD and _is_target_card(card, profile):
            return look, None
        code = self.click('select_row', ClickExpectation(look.screen, row.name, ()), row.x, row.y)
        if code is not None:
            return look, code
        before = (card.title, card.header_name)
        last = look
        for _ in range(ACK_READS):
            if self.stopped():
                return last, ReasonCode.USER_STOP
            self.sleep(ACK_INTERVAL_S)
            last = self.look()
            now = card_from_observation(last.obs)
            if last.screen is QuestScreen.CARD and _is_target_card(now, profile):
                return last, None
        if last.screen not in (QuestScreen.CONTACT_LIST, QuestScreen.CARD):
            return last, ReasonCode.UNEXPECTED_SCREEN
        now = card_from_observation(last.obs)
        return last, ReasonCode.UNACKNOWLEDGED_CLICK if (now.title, now.header_name) == before else ReasonCode.CARD_MISMATCH

    def start_invite(self, look: _Look, row: ContactRow, profile: QuestProfile) -> ReasonCode | None:
        card = card_from_observation(look.obs)
        code = verify_card(card, row, profile, self.plist) or lock_gate(self.store, profile)
        if code is not None or card.start_xy is None:
            return code
        expect = ClickExpectation(QuestScreen.CARD, '开始邀约同行', ())
        code = deny_click(look.obs, expect)
        if code is not None:
            return code
        try:
            self.store.mark_pending(profile.character_id, profile.event_id, profile.card_title)
        except LockConflict:
            return ReasonCode.POSSIBLE_PRIOR_INVITE
        except ProgressUnreadable:
            return ReasonCode.PROGRESS_UNREADABLE
        code = self.click('start_invite', expect, *card.start_xy)
        if code is not None:
            return code
        box, code = self.await_screen(
            lambda l: l.screen is QuestScreen.INVITE_CONFIRM, lambda l: l.screen is QuestScreen.CARD,
        )
        if code is not None or box is None:
            return code
        decision = decide_confirm(
            [i.text for i in box.obs.items if _inside(i, MODAL_ZONE)], profile.full_name_texts,
        )
        if decision.action is not ConfirmAction.CONFIRM:
            return decision.reason
        button = _button(box.obs.items, '确认')
        if button is None:
            return ReasonCode.UNEXPECTED_SCREEN
        return self.click(
            'confirm_invite', ClickExpectation(QuestScreen.INVITE_CONFIRM, '确认', profile.full_name_texts), *button,
        )

    def await_world(self, profile: QuestProfile) -> ReasonCode | None:
        """确认后等加载（≤90 秒）；可能有一次黑底旁白；世界同行 HUD 连续两帧属于该任务才算到达。"""
        start = self.clock()
        stable = pre = plain = after_click = 0
        progressed = clicked = False
        while True:
            if self.stopped():
                return ReasonCode.USER_STOP
            if self.clock() - start >= LOAD_TIMEOUT_S:
                return ReasonCode.TIMEOUT_LOADING
            look = self.look()
            screen = look.screen
            if screen is QuestScreen.LOADING:
                self.signal(ReasonCode.WAIT_LOADING)
                progressed, stable = True, 0
            elif screen is QuestScreen.INTERTITLE:
                progressed, stable = True, 0
                if not _intertitle_matches(look.obs, profile):
                    return ReasonCode.INTERTITLE_MISMATCH
                if clicked:
                    after_click += 1
                    if after_click > ACK_READS:
                        return ReasonCode.UNACKNOWLEDGED_CLICK
                else:
                    arrow = next((i for i in look.obs.items if i.text.strip() in ARROW_TEXTS), None)
                    point = (arrow.x, arrow.y) if arrow is not None else look.obs.continue_arrow
                    if point is None:
                        return ReasonCode.UNEXPECTED_SCREEN
                    code = self.click('intertitle_continue', ClickExpectation(QuestScreen.INTERTITLE, None, ()), *point)
                    if code is not None:
                        return code
                    clicked = True
            elif screen is QuestScreen.WORLD_COMPANION:
                owner, code = _tracker_owner(look.obs, self.plist)
                if owner is None:
                    return code
                if owner.event_id != profile.event_id:
                    return ReasonCode.OTHER_COMPANION_ACTIVE
                stable += 1
                if stable >= WORLD_STABLE_FRAMES:
                    return None
            elif screen is QuestScreen.WORLD_PLAIN and progressed:
                stable = 0
                plain += 1
                if plain > PRE_LOAD_READS:
                    return ReasonCode.COMPANION_UNKNOWN
            elif screen in (QuestScreen.INVITE_CONFIRM, QuestScreen.CONTACT_LIST, QuestScreen.CARD, QuestScreen.WORLD_PLAIN, QuestScreen.UNKNOWN) and not progressed:
                pre += 1
                if pre > PRE_LOAD_READS:
                    return ReasonCode.UNACKNOWLEDGED_CLICK if screen is QuestScreen.INVITE_CONFIRM else ReasonCode.UNEXPECTED_SCREEN
            else:
                return ReasonCode.UNEXPECTED_SCREEN
            self.sleep(POLL_S)

    def result(
        self, outcome: InviteOutcome, reason: ReasonCode | None = None,
        profile: QuestProfile | None = None, scan: ContactScan | None = None,
    ) -> InviteResult:
        return InviteResult(outcome, reason, profile, tuple(self.signals), tuple(self.clicks), scan)

    def stop(self, reason: ReasonCode | None, profile: QuestProfile | None = None,
             scan: ContactScan | None = None) -> InviteResult:
        return self.result(InviteOutcome.STOPPED, reason, profile, scan)

    def run(self, done_count: int, max_quests: int) -> InviteResult:
        if self.stopped():
            return self.stop(ReasonCode.USER_STOP)
        look = self.look()
        resume = decide_resume(look.obs, self.plist, self.store)
        if resume.kind is ResumeKind.STOP:
            return self.stop(resume.reason)
        if resume.kind is ResumeKind.SKIP_INVITE:
            return self.result(InviteOutcome.RESUMED, None, resume.profile)
        if look.screen is QuestScreen.WORLD_PLAIN:
            look, code = self.open_contacts(look)
            if code is not None:
                return self.stop(code)
        elif not self._in_list(look):
            return self.stop(ReasonCode.UNEXPECTED_SCREEN)
        rows = rows_from_observation(look.obs)
        look, rows, tab_code = _ensure_message_rows(self, look, rows)
        if tab_code is not None:
            return self.stop(tab_code)
        if not rows:
            return self.stop(ReasonCode.UNEXPECTED_SCREEN)
        if self.on_list_read is not None:
            self.on_list_read()
        scan = scan_contacts(rows, self.plist, self.store)
        self.signals.extend(w for w in scan.warnings if w not in self.signals)
        selection = choose_next(scan, done_count, max_quests)
        if selection.row is None or selection.profile is None:
            if selection.stop:
                return self.stop(selection.reason, scan=scan)
            return self.result(InviteOutcome.NO_QUEST, selection.reason, scan=scan)
        profile = selection.profile
        look, code = self.select_card(look, selection.row, profile)
        code = code or self.start_invite(look, selection.row, profile) or self.await_world(profile)
        if code is not None:
            return self.stop(code, profile, scan)
        try:
            self.store.mark_in_progress(profile.character_id, profile.event_id)
        except LockConflict:
            return self.stop(ReasonCode.POSSIBLE_PRIOR_INVITE, profile, scan)
        except ProgressUnreadable:
            return self.stop(ReasonCode.PROGRESS_UNREADABLE, profile, scan)
        return self.result(InviteOutcome.INVITED, None, profile, scan)


def run_invite(
    ports: QuestPorts,
    profiles: Mapping[str, QuestProfile],
    store: QuestProgressStore,
    in_knock_knock: Callable[[Any], bool] | None = None,
    done_count: int = 0,
    max_quests: int = 3,
    on_list_read: Callable[[], None] | None = None,
    auto_message_tab: bool = True,
) -> InviteResult:
    """从任意普通世界（或已打开的通讯录）邀约下一张有档案的 [待办] 卡，直到同行世界稳定两帧。

    入口已在对的同行里则跳过邀约（RESUMED）。任何不确定都停手，不补点、不重点。
    `begin_real_run` 不在这里调用，由运行器在首次读通讯录后调用一次。
    """
    return _Session(ports, profiles, store, in_knock_knock, on_list_read, auto_message_tab).run(done_count, max_quests)


# Message tab center, mirrored from screen.py because that module requires OneDragon.
MESSAGE_TAB_XY = (464, 278)


def _ensure_message_rows(
    session: _Session, look: _Look, rows: list,
) -> tuple[_Look, list, ReasonCode | None]:
    """Switch from contacts to messages using at most two acknowledged clicks.

    Require two consecutive message-row observations. Stop on an unfamiliar
    view or if both clicks leave the contacts tab active.
    """
    if not session.auto_message_tab:
        return look, rows, None
    if not on_contacts_tab(look.obs.items) or on_message_tab_rows(tuple(row.state for row in rows)):
        return look, rows, None
    stable = 0
    clicks = 0
    while clicks < 2:
        code = session.click('switch_message_tab', ClickExpectation(look.screen, None, ()), *MESSAGE_TAB_XY)
        if code is not None:
            return look, rows, code
        clicks += 1
        stable = 0
        # Only message rows confirm success; stop on an unfamiliar view.
        for _ in range(6):
            look = session.look()
            rows = rows_from_observation(look.obs)
            if on_message_tab_rows(tuple(row.state for row in rows)):
                stable += 1
                if stable >= 2:
                    break
                continue
            stable = 0
            if on_contacts_tab(look.obs.items):
                break  # Still on contacts: one retry is allowed.
            return look, rows, ReasonCode.UNEXPECTED_SCREEN
        if stable >= 2:
            break
    if stable < 2:
        if on_contacts_tab(look.obs.items):
            return look, rows, ReasonCode.UNACKNOWLEDGED_CLICK
        if not rows:
            return look, rows, ReasonCode.NO_PENDING_CARD
    return look, rows, None


def read_contact_scan(
    ports: QuestPorts,
    profiles: Mapping[str, QuestProfile],
    store: QuestProgressStore,
    in_knock_knock: Callable[[Any], bool] | None = None,
    on_list_read: Callable[[], None] | None = None,
    auto_message_tab: bool = True,
) -> tuple[ContactScan | None, ReasonCode | None]:
    """只读扫描通讯录：必要时点 `...` 打开，但绝不点卡片/邀约，也不关闭 Knock Knock。"""
    session = _Session(ports, profiles, store, in_knock_knock, on_list_read, auto_message_tab)
    if session.stopped():
        return None, ReasonCode.USER_STOP
    look = session.look()
    if look.screen is QuestScreen.WORLD_PLAIN:
        look, code = session.open_contacts(look)
        if code is not None:
            return None, code
    elif not session._in_list(look):
        return None, ReasonCode.UNEXPECTED_SCREEN
    rows = rows_from_observation(look.obs)
    look, rows, code = _ensure_message_rows(session, look, rows)
    if code is not None:
        return None, code
    if not rows:
        return None, ReasonCode.UNEXPECTED_SCREEN
    if session.on_list_read is not None:
        session.on_list_read()
    scan = scan_contacts(rows, session.plist, session.store)
    return scan, scan.stop
