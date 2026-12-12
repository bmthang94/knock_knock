"""同行节点链的纯逻辑：设置读取、冲突判定、RunSummary 路由、接缝（转同行）边表。

app.py 只放薄节点；节点名、状态名、边表和路由规则全在这里，测试不需要 OD。
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .errors import REASON_GROUPS, ReasonCode, ReasonGroup
from .runlog import RunSummary

NODE_RUN = '同行-运行'
NODE_TRUST_RUN = '信赖任务-运行'
NODE_CONFIRM = '同行-确认'
NODE_STOP = '同行-停止'
NODE_END = '结束'
NODE_TRANSPORT = '传送到录像店'

STATUS_COMPANION_MODE = '同行模式'
STATUS_TRUST_TASK = '信赖任务'
STATUS_TO_COMPANION = '转同行'
STATUS_RUN_DONE = '同行完成'
STATUS_CONFIRM_DONE = '同行已确认'
STATUS_STOP = '同行停止'

DEFAULT_MAX_QUESTS = 3

# (from, status, to)：quest-only 链在真实图里的边（转同行接缝边不在此表，见 SEAM_STATUS）
QUEST_ONLY_EDGES: tuple[tuple[str, str, str], ...] = (
    (NODE_TRANSPORT, STATUS_COMPANION_MODE, NODE_RUN),
    (NODE_TRANSPORT, STATUS_STOP, NODE_STOP),
    (NODE_RUN, STATUS_RUN_DONE, NODE_CONFIRM),
    (NODE_RUN, STATUS_STOP, NODE_STOP),
    (NODE_CONFIRM, STATUS_CONFIRM_DONE, NODE_END),
    (NODE_CONFIRM, STATUS_STOP, NODE_STOP),
)

# 接缝：legacy 节点以 `转同行` 状态离开时进入 `同行-运行`；真实边由 phase-11 才接
SEAM_STATUS = STATUS_TO_COMPANION

# Trust 日程任务入口是独立模式；不经过 legacy/同行确认链。
TRUST_TASK_EDGES: tuple[tuple[str, str, str], ...] = (
    (NODE_TRANSPORT, STATUS_TRUST_TASK, NODE_TRUST_RUN),
    (NODE_TRUST_RUN, STATUS_RUN_DONE, NODE_END),
    (NODE_TRUST_RUN, STATUS_STOP, NODE_STOP),
)

_STOP_GROUPS = frozenset({
    ReasonGroup.RETRY_ONCE,
    ReasonGroup.INTERNAL_ESCALATION,
    ReasonGroup.WAIT_THEN_MEASURE,
    ReasonGroup.STOP_FOR_HUMAN,
    ReasonGroup.CLICK_FORBIDDEN,
})

GUIDANCE_DEFAULT = '游戏保持原样；请自行查看画面并处理后再重跑'
GUIDANCE: dict[ReasonCode, str] = {
    ReasonCode.CONFIG_CONFLICT: '同行模式不能与 Ben/学习/时钟模式（或 dry-run 与 probe）同时开启；请关掉其一',
    ReasonCode.DRY_RUN: 'dry-run/probe 只检查不操作；关掉 quest_dry_run/quest_perception_probe 才会真跑',
    ReasonCode.USER_STOP: '已暂停或停止；游戏保持原样',
    ReasonCode.POSSIBLE_PRIOR_INVITE: '可能已有未结束的同行邀约；确认上一轮已结束后，再手动删除 quest_progress.json 里对应条目',
    ReasonCode.PROGRESS_UNREADABLE: 'quest_progress.json 读不了；检查或移走该文件后重跑',
    ReasonCode.RUNLOG_UNWRITABLE: 'quest_runs/ 不可写；检查目录权限和磁盘空间',
    ReasonCode.PROFILE_INVALID: '没有可用的同行档案；检查 quest_character_ids',
    ReasonCode.UNKNOWN_CHOICE: '遇到档案里没有的选项；请手动选择后再跑',
    ReasonCode.UNEXPECTED_SCREEN: '画面不在预期内；请回到大世界后再跑',
    ReasonCode.CONSUME_TEXT: '画面出现消耗/付费字样，已拒绝点击；请手动处理',
    ReasonCode.FORBIDDEN_SCREEN: '画面被禁点；请手动回到大世界',
    ReasonCode.TRUST_TASK_NONE: '日程里没有对应的 [信赖] 任务；这不是错误，可能今天还没加入日程或已经完成',
    ReasonCode.TRUST_TASK_AMBIGUOUS: '日程里有多个同名 [信赖] 任务；请手动只保留/追踪一个后再跑',
    ReasonCode.SCHEDULE_NOT_REACHED: '打不开日程画面；请回到大世界后再跑',
    ReasonCode.SKIP_NOT_CONFIRMED: '跳过剧情确认框里的任务名不匹配；为避免跳错剧情已停手',
    ReasonCode.REWARD_LABEL_MISMATCH: '信赖奖励档位与档案不一致；未领取该奖励，请人工核对',
}


def guidance(code: ReasonCode) -> str:
    return GUIDANCE.get(code, GUIDANCE_DEFAULT)


# ---------------------------------------------------------------- 设置


@dataclass(frozen=True)
class QuestSettings:
    """配置文件里的 quest_* 开关（缺失一律按默认关/保守值）。"""

    enabled: bool = False
    character_ids: tuple[str, ...] = ()
    max_quests_per_run: int = DEFAULT_MAX_QUESTS
    allow_imported: bool = False
    dry_run: bool = False
    perception_probe: bool = False
    nav_route_dots: bool = False
    nav_blocked_memory: bool = False
    nav_camera_face: bool = False
    nav_camera_bearing: bool = False
    trust_task_enabled: bool = False
    auto_message_tab: bool = True


def parse_character_ids(value: Any) -> tuple[str, ...]:
    """YAML 里的列表或逗号分隔字符串；其余类型视为空。"""
    if isinstance(value, str):
        value = value.split(',')
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(str(item).strip() for item in value if str(item).strip())


def parse_max_quests(value: Any) -> int:
    try:
        count = int(value)
    except (TypeError, ValueError):
        return DEFAULT_MAX_QUESTS
    return max(1, min(DEFAULT_MAX_QUESTS, count))


def read_settings(config: Any) -> QuestSettings:
    """从任意 config 对象读取；config 为空或缺属性都得到默认（全关）。"""
    def get(name: str, default: Any) -> Any:
        try:
            return getattr(config, name, default)
        except Exception:
            return default

    return QuestSettings(
        enabled=bool(get('quest_runner_enabled', False)),
        character_ids=parse_character_ids(get('quest_character_ids', ())),
        max_quests_per_run=parse_max_quests(get('max_quests_per_run', DEFAULT_MAX_QUESTS)),
        allow_imported=bool(get('quest_allow_imported', False)),
        dry_run=bool(get('quest_dry_run', False)),
        perception_probe=bool(get('quest_perception_probe', False)),
        nav_route_dots=bool(get('nav_route_dots', False)),
        nav_blocked_memory=bool(get('nav_blocked_memory', False)),
        nav_camera_face=bool(get('nav_camera_face', False)),
        nav_camera_bearing=bool(get('nav_camera_bearing', False)),
        trust_task_enabled=bool(get('trust_task_enabled', False)),
        auto_message_tab=bool(get('quest_auto_message_tab', True)),
    )


def settings_conflict(settings: QuestSettings, *, ben: bool, learn: bool, clock: bool) -> bool:
    """任一 quest 模式与 Ben/学习/时钟同开、两种 quest 模式互开，或 dry-run 与 probe 同开 ⇒ 冲突。"""
    if not (settings.enabled or settings.trust_task_enabled):
        return False
    return (
        (settings.enabled and settings.trust_task_enabled)
        or ben or learn or clock
        or (settings.dry_run and settings.perception_probe)
    )


# ---------------------------------------------------------------- 路由


def is_stop_code(code: ReasonCode) -> bool:
    """C/D（以及不该出现在结果里的 A/B）都是停手码；只有结果/警告码不是。"""
    return REASON_GROUPS.get(code, ReasonGroup.STOP_FOR_HUMAN) in _STOP_GROUPS


def stop_code_of(summary: RunSummary) -> ReasonCode | None:
    """汇总里第一个停手码；结果为空也按停手处理（不该发生）。"""
    if not summary.results:
        return ReasonCode.UNEXPECTED_SCREEN
    for result in summary.results:
        if is_stop_code(result.status):
            return result.status
    return None


def run_status(summary: RunSummary) -> tuple[str, ReasonCode | None]:
    """`同行-运行` 返回的节点状态：正常结束 ⇒ 同行完成，否则 同行停止 + 停手码。"""
    code = stop_code_of(summary)
    if code is None:
        return STATUS_RUN_DONE, None
    return STATUS_STOP, code


def next_node(node: str, status: str | None, *, seam: bool = False) -> str | None:
    """纯路由：quest-only 边表 +（seam=True 时）`转同行` 接缝。节点没有匹配边 ⇒ None。

    seam 只对 legacy 节点生效：非 quest 节点以 `转同行` 离开 ⇒ `同行-运行`。
    """
    for src, st, dst in (*QUEST_ONLY_EDGES, *TRUST_TASK_EDGES):
        if src == node and st == status:
            return dst
    if seam and status == SEAM_STATUS and node not in (NODE_RUN, NODE_CONFIRM, NODE_STOP):
        return NODE_RUN
    return None


def entry_violations(edges: Iterable[tuple[str, str | None, str]]) -> list[str]:
    """接缝接上后 quest-only 临时入口必须同时移除；返回违规描述（空 = 合规）。

    edges: (from, status, to) 三元组，来自真实图或测试假图。
    """
    edge_list = list(edges)
    seam_wired = any(
        status == SEAM_STATUS and dst == NODE_RUN and src not in (NODE_RUN, NODE_CONFIRM, NODE_STOP)
        for src, status, dst in edge_list
    )
    entry_present = any(
        src == NODE_TRANSPORT and dst == NODE_RUN for src, _status, dst in edge_list
    )
    if seam_wired and entry_present:
        return [f'{NODE_TRANSPORT}→{NODE_RUN} 临时入口在接缝接上后必须删除']
    return []
