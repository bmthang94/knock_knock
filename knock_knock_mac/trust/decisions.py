"""信赖邀约纯决策：输入观察，输出唯一动作或停手原因。不依赖 OD/cv2/numpy。

约定：每个 STOP 都带 machine-code 原因；每个点击决策都带 target（点哪里）。
安全底线：画面未知 / 步骤无证据 / 目标未核对 → 零输入；绝不按位置猜点。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Iterable, Sequence

from .profiles import PROFILES, EventProfile, Step
from .textnorm import contains, equals

if TYPE_CHECKING:
    from .progress import AppointmentRecord


class ScreenKind(str, Enum):
    """画面身份。身份是**注入的证据**，不是区域几何：没有证据 = UNKNOWN。"""

    UNKNOWN = 'unknown'
    ENCOUNTER_DIALOGUE = 'encounter_dialogue'
    TERMINAL = 'terminal'
    TRANSITION = 'transition'
    WORLD = 'world'
    OTHER = 'other'


@dataclass(frozen=True)
class ScreenEvidence:
    """调用方对某一帧画面的身份判断。source 记录证据出处（如 synthetic-test）。"""

    kind: ScreenKind
    source: str


# 画面识别器：输入当前帧，返回该帧的身份证据或 None（认不出）。
# 注意：目前**没有**为 PlayCover 标定过的真实识别器 —— 实机运行时证据缺失，
# 一切按 UNKNOWN 失败关闭（零输入）。（见 docs/gameplay/knock-knock.md 缺失证据表）
ScreenRecognizer = Callable[[Any], 'ScreenEvidence | None']


@dataclass(frozen=True)
class OcrItem:
    """一条 OCR 文字及其中心点（全图坐标）；尺寸可选，纯文本构造时没有。"""

    text: str
    x: int
    y: int
    w: int | None = None
    h: int | None = None


@dataclass(frozen=True)
class ScheduleEntry:
    """日程里读到的一条约会。character 是联系人全名文字。"""

    character: str
    title: str
    time_text: str
    date_text: str = ''  # 日程上的日期文字（身份 key 用）；空 = 未读到
    destination: tuple[str, str] | None = None  # (区域, 会面地点)，须来自同一日程详情


@dataclass(frozen=True)
class ScheduleObservation:
    """日程页观察。empty_confirmed 只有观察到明确空态锚点才为 True。"""

    readable: bool
    entries: tuple[ScheduleEntry, ...]
    empty_confirmed: bool


class ScheduleState(str, Enum):
    ABSENT = 'absent'          # 确认没有该约会
    MATCHING = 'matching'      # 已有该约会
    DIFFERENT = 'different'    # 有别的约会
    UNREADABLE = 'unreadable'  # 读不出来（绝不当成缺席）


def _name_equals(text: str, profile: EventProfile) -> bool:
    return any(equals(text, name) for name in profile.contact_names)


def _entry_matches(profile: EventProfile, entry: ScheduleEntry) -> bool:
    """联系人整串相等 + 标题包含事件标题，两者都满足才算该约会。"""
    return _name_equals(entry.character, profile) and contains(entry.title, profile.title)


def classify_schedule(profile: EventProfile, obs: ScheduleObservation) -> ScheduleState:
    """把日程页观察归到四种状态之一。"""
    if not obs.readable:
        return ScheduleState.UNREADABLE
    matches = [e for e in obs.entries if _entry_matches(profile, e)]
    if matches:
        # 两个以上匹配条目且时间不一致 = 身份有歧义，读不出处理
        if len(matches) >= 2 and len({e.time_text for e in matches}) > 1:
            return ScheduleState.UNREADABLE
        return ScheduleState.MATCHING
    if not obs.entries:
        return ScheduleState.ABSENT if obs.empty_confirmed else ScheduleState.UNREADABLE
    return ScheduleState.DIFFERENT


class StartAction(str, Enum):
    RESUME = 'resume'    # 已有约会，直接去赴约
    INVITE = 'invite'    # 确认缺席且有次数，发一次邀约
    STOP = 'stop'        # 停手，零输入


@dataclass(frozen=True)
class StartDecision:
    action: StartAction
    reason: str


def decide_start(
    profile: EventProfile,
    state: ScheduleState,
    remaining_quota: int,
    progress: AppointmentRecord | None,
    invite_possibly_sent: bool,
) -> StartDecision:
    """开局决策：续跑 / 发邀约 / 停手。

    remaining_quota -1 表示次数读不出来。progress 为当前身份的 AppointmentRecord 或 None。
    """
    from .progress import Stage  # 延迟导入避免循环

    if state == ScheduleState.MATCHING:
        if progress is not None and progress.stage == Stage.COMPLETED:
            return StartDecision(StartAction.STOP, 'already_completed')
        return StartDecision(StartAction.RESUME, 'existing_appointment')
    if state == ScheduleState.ABSENT:
        if invite_possibly_sent or (
            progress is not None and progress.stage == Stage.INVITE_UNCONFIRMED
        ):
            return StartDecision(StartAction.STOP, 'possible_prior_invite')
        if remaining_quota < 0:
            return StartDecision(StartAction.STOP, 'quota_unknown')
        if remaining_quota == 0:
            return StartDecision(StartAction.STOP, 'no_quota')
        return StartDecision(StartAction.INVITE, 'confirmed_absent')
    if state == ScheduleState.DIFFERENT:
        return StartDecision(StartAction.STOP, 'schedule_different')
    return StartDecision(StartAction.STOP, 'schedule_unreadable')


def match_contact_rows(profile: EventProfile, names: Sequence[OcrItem]) -> OcrItem | None:
    """联系人列表里整名相等的唯一一行；0 行或多行都返回 None（不猜）。"""
    hits = [item for item in names if _name_equals(item.text, profile)]
    return hits[0] if len(hits) == 1 else None


def choose_unique(items: Sequence[OcrItem], anchor: str) -> OcrItem | None:
    """文字包含锚点的唯一一项；用于邀约回复和时段选择。不唯一返回 None。"""
    hits = [item for item in items if contains(item.text, anchor)]
    return hits[0] if len(hits) == 1 else None


@dataclass(frozen=True)
class InviteTargetCheck:
    """邀约目标双重核对结果。"""

    ok: bool
    reason: str


def verify_invite_target(
    profile: EventProfile,
    row: OcrItem | None,
    card_texts: Sequence[str],
    profiles: Iterable[EventProfile] | None = None,
) -> InviteTargetCheck:
    """核对邀约目标：列表行 + 右侧卡片互相印证，缺一不发。

    - row 必须非空且其**实际文字**整串等于本角色某个别名（光"行存在"不算数）；
    - 卡片文字里必须**恰好一条**整串等于本角色某个别名；
    - 卡片任何文字整串等于**其他角色**（按 character_id 区分；同一角色的多个
      事件共享别名、互不构成冲突）的别名 = 选错人，绝不发。
    """
    if row is None or not _name_equals(row.text, profile):
        return InviteTargetCheck(False, 'row_mismatch')
    if not card_texts:
        return InviteTargetCheck(False, 'card_unreadable')
    all_profiles = PROFILES.values() if profiles is None else profiles
    others = [
        other for other in all_profiles if other.character_id != profile.character_id
    ]
    for text in card_texts:
        for other in others:
            if _name_equals(text, other):
                return InviteTargetCheck(False, 'card_conflict')
    own_hits = [text for text in card_texts if _name_equals(text, profile)]
    if len(own_hits) != 1:
        return InviteTargetCheck(False, 'card_mismatch')
    return InviteTargetCheck(True, 'target_verified')


def decide_invite(
    profile: EventProfile,
    start: StartDecision,
    row: OcrItem | None,
    card_texts: Sequence[str],
    profiles: Iterable[EventProfile] | None = None,
) -> StartDecision:
    """INVITE 决策的最后一道闸：目标核对不过就降级成 STOP，绝不升级别的决策。"""
    if start.action != StartAction.INVITE:
        return start
    check = verify_invite_target(profile, row, card_texts, profiles=profiles)
    if not check.ok:
        return StartDecision(StartAction.STOP, f'target_unverified:{check.reason}')
    return start


@dataclass(frozen=True)
class EncounterObservation:
    """对话画面观察。screen_kind 是注入证据给出的画面身份；未知身份 = 失败关闭。"""

    dialogue_visible: bool
    options: tuple[OcrItem, ...]        # 回复区可见选项
    terminal_texts: tuple[str, ...]     # 结束区内读到的文字（仅结束区）
    trust_increase_seen: bool           # 中途信赖提升（绝不是完成证据）
    prompt_texts: tuple[str, ...]       # 对话区内读到的对话行文字（仅对话区）
    screen_kind: ScreenKind
    advance_available: bool = True

    @property
    def screen_known(self) -> bool:
        """画面身份已知（对话或结束）——派生属性，不是独立输入。"""
        return self.screen_kind in (ScreenKind.ENCOUNTER_DIALOGUE, ScreenKind.TERMINAL)


class EncounterAction(str, Enum):
    CLICK_OPTION = 'click_option'
    ADVANCE = 'advance'
    COMPLETE = 'complete'
    WAIT = 'wait'
    STOP = 'stop'


@dataclass(frozen=True)
class EncounterDecision:
    action: EncounterAction
    reason: str
    target: OcrItem | None
    step_index: int | None


def _prompt_visible(step: Step, obs: EncounterObservation) -> bool:
    """步骤的任一 prompt 锚点出现在对话行里。"""
    return any(
        contains(text, anchor)
        for anchor in step.prompt_anchors
        for text in obs.prompt_texts
    )


def _options_matching(step: Step, options: tuple[OcrItem, ...]) -> list[OcrItem]:
    """文字包含该步任一答案的选项（去重保持顺序）。"""
    hits: list[OcrItem] = []
    for item in options:
        if any(contains(item.text, answer) for answer in step.answers):
            hits.append(item)
    return hits


def decide_encounter(
    profile: EventProfile,
    obs: EncounterObservation,
    answered_steps: int,
) -> EncounterDecision:
    """对话 encounter 决策。没有积极证据绝不出手；绝不按位置选选项。

    ADVANCE 决策不带坐标：推进点由 runner 的执行配置给出。
    trust_increase_seen 永远不产生 COMPLETE。
    """
    def stop(reason: str) -> EncounterDecision:
        return EncounterDecision(EncounterAction.STOP, reason, None, None)

    if obs.screen_kind == ScreenKind.TRANSITION:
        return EncounterDecision(EncounterAction.WAIT, 'transition', None, None)

    # (a) 画面身份未知：最先判，零输入
    if not obs.screen_known:
        return stop('screen_unknown')

    # (b) 结束证据：档案里没有锚点时永不判完成
    if profile.terminal_anchors:
        for text in obs.terminal_texts:
            if any(contains(text, anchor) for anchor in profile.terminal_anchors):
                return EncounterDecision(EncounterAction.COMPLETE, 'terminal_evidence', None, None)

    # (c) 结束画面没读到锚点：只能等，绝不点选项也不推进
    if obs.screen_kind == ScreenKind.TERMINAL:
        return EncounterDecision(EncounterAction.WAIT, 'terminal_screen_no_anchor', None, None)

    # (d) 有回复选项：逐步骤核对积极证据
    if obs.options:
        evidenced: list[int] = []
        for idx in range(answered_steps, len(profile.steps)):
            step = profile.steps[idx]
            if _prompt_visible(step, obs):
                evidenced.append(idx)
                continue
            # 进度步本身（经确认循环防抖核实过）+ 它是必选 = 证据；
            # 点不点仍由下面的唯一匹配决定（0 个 = answer_missing，≥2 个 = answer_ambiguous）。
            # 更靠后的步骤只有 prompt 锚点才算证据，答案关键词不算
            if idx == answered_steps and step.required:
                evidenced.append(idx)
        if len(evidenced) >= 2:
            return stop('step_ambiguous')
        if len(evidenced) == 1:
            idx = evidenced[0]
            step = profile.steps[idx]
            if not step.answers:
                return stop('neutral_step_unevidenced')
            hits = _options_matching(step, obs.options)
            if len(hits) == 0:
                return stop('answer_missing')
            if len(hits) >= 2:
                return stop('answer_ambiguous')
            return EncounterDecision(EncounterAction.CLICK_OPTION, 'evidenced_answer', hits[0], idx)
        # 无证据步骤：已答过的步骤痕迹还在 → 等画面刷新；否则停手
        for idx in range(0, min(answered_steps, len(profile.steps))):
            step = profile.steps[idx]
            if _prompt_visible(step, obs):
                return EncounterDecision(EncounterAction.WAIT, 'repeat_after_answer', None, None)
            if step.answers and len(_options_matching(step, obs.options)) == 1:
                return EncounterDecision(EncounterAction.WAIT, 'repeat_after_answer', None, None)
        return stop('step_not_evidenced')

    # (d) 对话框在、无选项 → 推进
    if obs.dialogue_visible:
        if not obs.advance_available:
            return EncounterDecision(EncounterAction.WAIT, 'advance_not_visible', None, None)
        return EncounterDecision(EncounterAction.ADVANCE, 'dialogue_continue', None, None)

    # (e) 什么都没有 → 等
    return EncounterDecision(EncounterAction.WAIT, 'no_dialogue', None, None)
