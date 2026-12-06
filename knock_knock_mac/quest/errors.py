"""同伴任务原因码：枚举和分组表只准在这里维护。"""
from __future__ import annotations

from enum import Enum


class ReasonCode(str, Enum):
    """运行、等待、停手、禁点和结果共用的机器原因码。"""

    PULSE_NOT_MOVED = 'pulse_not_moved'
    SHIFT_AMBIGUOUS = 'shift_ambiguous'
    PULSE_BLOCKED = 'pulse_blocked'
    FOCUS_PLAIN = 'focus_plain'
    WAIT_LOADING = 'wait_loading'
    WAIT_TOAST = 'wait_toast'
    WAIT_TRACKER = 'wait_tracker'
    WAIT_NPC_SCRIPTED = 'wait_npc_scripted'
    WAIT_HEADING = 'wait_heading'
    UNKNOWN_CHOICE = 'unknown_choice'
    UNKNOWN_SINGLE_OPTION = 'unknown_single_option'
    UNVERIFIED_STEP = 'unverified_step'
    UNEXPECTED_SCREEN = 'unexpected_screen'
    UNSAFE_SCREEN = 'unsafe_screen'
    CARD_MISMATCH = 'card_mismatch'
    INTERTITLE_MISMATCH = 'intertitle_mismatch'
    LEVEL_MISMATCH = 'level_mismatch'
    BLOCKED = 'blocked'
    NO_NET_PROGRESS = 'no_net_progress'
    LOST_TARGET = 'lost_target'
    FOCUS_EXHAUSTED = 'focus_exhausted'
    HEADING_UNREADABLE = 'heading_unreadable'
    INTERACT_NO_EFFECT = 'interact_no_effect'
    UNACKNOWLEDGED_CLICK = 'unacknowledged_click'
    OTHER_COMPANION_ACTIVE = 'other_companion_active'
    COMPANION_UNKNOWN = 'companion_unknown'
    DIALOGUE_OWNER_UNKNOWN = 'dialogue_owner_unknown'
    POSSIBLE_PRIOR_INVITE = 'possible_prior_invite'
    PROGRESS_UNREADABLE = 'progress_unreadable'
    RUNLOG_UNWRITABLE = 'runlog_unwritable'
    LIST_SCROLL_UNVERIFIED = 'list_scroll_unverified'
    INPUT_FAILED = 'input_failed'
    CONFIG_CONFLICT = 'config_conflict'
    USER_STOP = 'user_stop'
    DRY_RUN = 'dry_run'
    TIMEOUT_LOADING = 'timeout_loading'
    TIMEOUT_TRACKER = 'timeout_tracker'
    TIMEOUT_NAV = 'timeout_nav'
    TIMEOUT_RUN = 'timeout_run'
    MAX_STEPS = 'max_steps'
    CONSUME_TEXT = 'consume_text'
    CONFIRM_NAME_MISMATCH = 'confirm_name_mismatch'
    EXIT_NAME_MISMATCH = 'exit_name_mismatch'
    FORBIDDEN_SCREEN = 'forbidden_screen'
    COMPLETED = 'completed'
    PENDING_VERIFY = 'pending_verify'
    ALREADY_COMPLETED = 'already_completed'
    AWAITING_DONE = 'awaiting_done'
    CLOSED_EXPIRED = 'closed_expired'
    SKIPPED_NO_PROFILE = 'skipped_no_profile'
    TRUST_NOT_OBSERVED = 'trust_not_observed'
    NO_PENDING_CARD = 'no_pending_card'
    MAX_QUESTS_REACHED = 'max_quests_reached'
    PROFILE_INVALID = 'profile_invalid'
    IMPORTED_PROFILE = 'imported_profile'
    LIST_TRUNCATED = 'list_truncated'
    TRUST_TASK_NONE = 'trust_task_none'
    TRUST_TASK_AMBIGUOUS = 'trust_task_ambiguous'
    SCHEDULE_NOT_REACHED = 'schedule_not_reached'
    SKIP_NOT_CONFIRMED = 'skip_not_confirmed'
    REWARD_LABEL_MISMATCH = 'reward_label_mismatch'


class ReasonGroup(str, Enum):
    """plan.md 的错误分组；OUTCOME 是结果/警告，不是错误。"""

    RETRY_ONCE = 'A'
    INTERNAL_ESCALATION = 'A_PRIME'
    WAIT_THEN_MEASURE = 'B'
    STOP_FOR_HUMAN = 'C'
    CLICK_FORBIDDEN = 'D'
    OUTCOME = 'outcome'


REASON_GROUPS: dict[ReasonCode, ReasonGroup] = {
    ReasonCode.PULSE_NOT_MOVED: ReasonGroup.RETRY_ONCE,
    ReasonCode.SHIFT_AMBIGUOUS: ReasonGroup.RETRY_ONCE,
    ReasonCode.PULSE_BLOCKED: ReasonGroup.INTERNAL_ESCALATION,
    ReasonCode.FOCUS_PLAIN: ReasonGroup.INTERNAL_ESCALATION,
    ReasonCode.WAIT_LOADING: ReasonGroup.WAIT_THEN_MEASURE,
    ReasonCode.WAIT_TOAST: ReasonGroup.WAIT_THEN_MEASURE,
    ReasonCode.WAIT_TRACKER: ReasonGroup.WAIT_THEN_MEASURE,
    ReasonCode.WAIT_NPC_SCRIPTED: ReasonGroup.WAIT_THEN_MEASURE,
    ReasonCode.WAIT_HEADING: ReasonGroup.WAIT_THEN_MEASURE,
    ReasonCode.UNKNOWN_CHOICE: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.UNKNOWN_SINGLE_OPTION: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.UNVERIFIED_STEP: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.UNEXPECTED_SCREEN: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.UNSAFE_SCREEN: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.CARD_MISMATCH: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.INTERTITLE_MISMATCH: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.LEVEL_MISMATCH: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.BLOCKED: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.NO_NET_PROGRESS: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.LOST_TARGET: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.FOCUS_EXHAUSTED: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.HEADING_UNREADABLE: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.INTERACT_NO_EFFECT: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.UNACKNOWLEDGED_CLICK: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.OTHER_COMPANION_ACTIVE: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.COMPANION_UNKNOWN: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.DIALOGUE_OWNER_UNKNOWN: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.POSSIBLE_PRIOR_INVITE: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.PROGRESS_UNREADABLE: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.RUNLOG_UNWRITABLE: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.LIST_SCROLL_UNVERIFIED: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.INPUT_FAILED: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.CONFIG_CONFLICT: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.USER_STOP: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.DRY_RUN: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.TIMEOUT_LOADING: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.TIMEOUT_TRACKER: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.TIMEOUT_NAV: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.TIMEOUT_RUN: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.MAX_STEPS: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.CONSUME_TEXT: ReasonGroup.CLICK_FORBIDDEN,
    ReasonCode.CONFIRM_NAME_MISMATCH: ReasonGroup.CLICK_FORBIDDEN,
    ReasonCode.EXIT_NAME_MISMATCH: ReasonGroup.CLICK_FORBIDDEN,
    ReasonCode.FORBIDDEN_SCREEN: ReasonGroup.CLICK_FORBIDDEN,
    ReasonCode.COMPLETED: ReasonGroup.OUTCOME,
    ReasonCode.PENDING_VERIFY: ReasonGroup.OUTCOME,
    ReasonCode.ALREADY_COMPLETED: ReasonGroup.OUTCOME,
    ReasonCode.AWAITING_DONE: ReasonGroup.OUTCOME,
    ReasonCode.CLOSED_EXPIRED: ReasonGroup.OUTCOME,
    ReasonCode.SKIPPED_NO_PROFILE: ReasonGroup.OUTCOME,
    ReasonCode.TRUST_NOT_OBSERVED: ReasonGroup.OUTCOME,
    ReasonCode.NO_PENDING_CARD: ReasonGroup.OUTCOME,
    ReasonCode.MAX_QUESTS_REACHED: ReasonGroup.OUTCOME,
    ReasonCode.PROFILE_INVALID: ReasonGroup.OUTCOME,
    ReasonCode.IMPORTED_PROFILE: ReasonGroup.OUTCOME,
    ReasonCode.LIST_TRUNCATED: ReasonGroup.OUTCOME,
    ReasonCode.TRUST_TASK_NONE: ReasonGroup.OUTCOME,
    ReasonCode.TRUST_TASK_AMBIGUOUS: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.SCHEDULE_NOT_REACHED: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.SKIP_NOT_CONFIRMED: ReasonGroup.STOP_FOR_HUMAN,
    ReasonCode.REWARD_LABEL_MISMATCH: ReasonGroup.OUTCOME,
}

RESERVED_REASONS: frozenset[ReasonCode] = frozenset({
    ReasonCode.CLOSED_EXPIRED,
    ReasonCode.IMPORTED_PROFILE,
})
