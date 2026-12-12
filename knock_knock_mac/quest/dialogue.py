"""同伴任务对话纯决策：只认档案锚点和 preferred 答案，绝不按位置猜。"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ..trust.decisions import OcrItem
from ..trust.textnorm import contains
from .errors import ReasonCode
from .observer import QuestObservation
from .profiles import QuestAnswer, QuestProfile, QuestSource, QuestStep
from .screens import choice_options


class QuestAction(str, Enum):
    """对话循环动作。"""

    CLICK_OPTION = 'click_option'
    ADVANCE = 'advance'
    WAIT = 'wait'
    STOP = 'stop'
    COMPLETE = 'complete'


@dataclass(frozen=True)
class Decision:
    """一个纯决策。CLICK_OPTION 只带文字，坐标由执行层重新核对。"""

    action: QuestAction
    reason: str
    text: str | None = None
    step_id: str | None = None


@dataclass(frozen=True)
class DialogueProgress:
    """调用方提供的纯进度快照；不读文件、不做 IO。"""

    completed_steps: frozenset[str] = frozenset()
    main_done: bool = False
    trust_seen: bool = False


def _stop(reason: ReasonCode) -> Decision:
    return Decision(QuestAction.STOP, reason.value)


def _anchor_hit(step: QuestStep, items: tuple[OcrItem, ...]) -> bool:
    return any(
        contains(item.text, anchor)
        for anchor in step.prompt_anchors
        for item in items
    )


def _answer_matches(answer: QuestAnswer, options: tuple[OcrItem, ...]) -> list[OcrItem]:
    return [item for item in options if contains(item.text, answer.text)]


def _matching_steps(profile: QuestProfile, observation: QuestObservation, options: tuple[OcrItem, ...]) -> list[QuestStep]:
    result: list[QuestStep] = []
    for step in profile.steps:
        if _anchor_hit(step, observation.items):
            result.append(step)
            continue
        if any(_answer_matches(answer, options) for answer in step.answers):
            result.append(step)
    return result


def _decide_choice(
    step: QuestStep,
    options: tuple[OcrItem, ...],
    progress: DialogueProgress | None,
) -> Decision:
    if progress is not None and step.step_id in progress.completed_steps:
        return Decision(QuestAction.WAIT, 'repeat_after_answer', step_id=step.step_id)
    if not step.answers:
        return _stop(ReasonCode.UNVERIFIED_STEP)

    preferred = [answer for answer in step.answers if answer.preferred]
    if not preferred:
        return _stop(ReasonCode.UNVERIFIED_STEP)
    hits: list[tuple[QuestAnswer, OcrItem]] = []
    for answer in preferred:
        hits.extend((answer, item) for item in _answer_matches(answer, options))
    if len(hits) > 1:
        return _stop(ReasonCode.UNKNOWN_CHOICE)
    if not hits:
        if len(options) == 1:
            return _stop(ReasonCode.UNKNOWN_SINGLE_OPTION)
        return _stop(ReasonCode.UNKNOWN_CHOICE)
    answer, item = hits[0]
    if answer.source is not QuestSource.OBSERVED:
        return _stop(ReasonCode.UNVERIFIED_STEP)
    return Decision(QuestAction.CLICK_OPTION, 'evidenced_preferred_answer', text=item.text, step_id=step.step_id)


def decide_dialogue(
    profile: QuestProfile,
    observation: QuestObservation,
    progress: DialogueProgress | None,
) -> Decision:
    """根据当前观察决定下一步。Trust toast 只由调用方记录，不影响完成判断。"""
    options = choice_options(observation)
    if options:
        matched = _matching_steps(profile, observation, options)
        if not matched:
            if len(options) == 1:
                return _stop(ReasonCode.UNKNOWN_SINGLE_OPTION)
            return _stop(ReasonCode.UNKNOWN_CHOICE)
        if len(matched) > 1:
            return _stop(ReasonCode.UNKNOWN_CHOICE)
        return _decide_choice(matched[0], options, progress)

    if observation.continue_arrow is not None:
        return Decision(QuestAction.ADVANCE, 'continue_arrow')
    if progress is not None and progress.main_done:
        return Decision(QuestAction.COMPLETE, 'main_done')
    return Decision(QuestAction.WAIT, 'no_dialogue_evidence')
