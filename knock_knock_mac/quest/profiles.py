"""同伴任务档案的内存类型：只定义数据结构，不读取文件。"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

class QuestSource(str, Enum):
    """同伴任务规则的证据来源。"""

    OBSERVED = 'observed'
    GUIDE = 'guide'
    IMPORTED = 'imported'
    UNKNOWN = 'unknown'


class QuestStepKind(str, Enum):
    """对话步骤类型。CHOICE/SINGLE 必须给出答案，ADVANCE 只是推进。"""

    CHOICE = 'choice'
    SINGLE = 'single'
    ADVANCE = 'advance'


@dataclass(frozen=True)
class QuestContactName:
    """一个联系人或全名别名及其证据。"""

    text: str
    source: QuestSource
    origin: str


@dataclass(frozen=True)
class QuestAnswer:
    """一个允许点击的答案及其证据。"""

    text: str
    preferred: bool
    source: QuestSource
    origin: str


@dataclass(frozen=True)
class QuestStep:
    """对话一步：锚点命中后才允许核对该步答案。"""

    step_id: str
    kind: QuestStepKind
    prompt_anchors: tuple[str, ...]
    answers: tuple[QuestAnswer, ...]
    notes: str = ''


@dataclass(frozen=True)
class TrustTaskSpec:
    """一个 Trust 日程任务的静态数据。"""

    event_id: str
    title_texts: tuple[str, ...]
    objective_name_texts: tuple[str, ...]
    reward_labels: tuple[str, ...] = ()


@dataclass(frozen=True)
class QuestProfile:
    """一个同伴任务的全部静态数据。"""

    character_id: str
    event_id: str
    contact_names: tuple[QuestContactName, ...]
    full_names: tuple[QuestContactName, ...]
    card_title: str
    meet_tracker_anchors: tuple[str, ...]
    arrival_intertitles: tuple[str, ...]
    steps: tuple[QuestStep, ...]
    exit_confirm_patterns: tuple[str, ...]
    notes: str = ''
    trust_task: TrustTaskSpec | None = None

    @property
    def contact_name_texts(self) -> tuple[str, ...]:
        """联系人短名文字列表。"""
        return tuple(name.text for name in self.contact_names)

    @property
    def full_name_texts(self) -> tuple[str, ...]:
        """确认框使用的全名文字列表。"""
        return tuple(name.text for name in self.full_names)
