"""学习策略：纯函数，无 IO、无随机。从路线历史里选下一条剧情回复。

铁律：
- 只考虑 is_story_reply=True 的选项；下拉框/X/确认/邀约/地图控件绝不是剧情回复；
- DM 回复绝不按信赖排名（reward 恒 not_applicable）；DM 复用只认「同上下文 +
  trace 绑定到目标事件」的观察；
- 有未了结意图 => 停；证据冲突 => 停；绝不回退到「第一个选项」。
"""
from __future__ import annotations

from dataclasses import dataclass

from .textnorm import normalize


@dataclass(frozen=True)
class StoryOption:
    label: str
    point: object      # 点击中心（类型由调用方定，纯函数不碰）
    is_story_reply: bool


@dataclass(frozen=True)
class LearnChoice:
    label: str | None
    point: object | None
    reason: str


def choose_reply(history, ctx, options: list[StoryOption],
                 goal_event_id: str | None = None,
                 learn_enabled: bool = True) -> LearnChoice:
    """选下一条回复。history 是 RouteHistory（或其查询接口等价物）。

    停止原因（label None）：no_story_options / ambiguous_options /
    unacknowledged_intent / all_tried / conflicting_evidence /
    history_unreadable / learn_disabled。
    """
    if not learn_enabled:
        return LearnChoice(None, None, 'learn_disabled')
    if getattr(history, 'load_error', None) is not None:
        return LearnChoice(None, None, 'history_unreadable')

    story = [o for o in options if o.is_story_reply]
    if not story or len(story) != len(options):
        # 有非剧情控件混进来 => 整个画面不可信，停
        return LearnChoice(None, None, 'no_story_options')
    normed = [normalize(o.label) for o in story]
    if len(set(normed)) != len(normed):
        return LearnChoice(None, None, 'ambiguous_options')

    character_id = getattr(ctx, 'character_id', None)
    if history.unacknowledged_intents(character_id):
        return LearnChoice(None, None, 'unacknowledged_intent')

    observations = history.observations_for(ctx)
    policy_obs = [o for o in observations if o.get('provenance') == 'learn_policy']

    # 证据冲突：同上下文同选项不同 next => 停
    seen_next: dict[str, set] = {}
    for obs in policy_obs:
        key = normalize(obs.get('chosen', ''))
        nxt = obs.get('next_prompt', '') + '|' + ','.join(sorted(
            normalize(x) for x in obs.get('next_options', [])))
        seen_next.setdefault(key, set()).add(nxt)
    if any(len(v) > 1 for v in seen_next.values()):
        return LearnChoice(None, None, 'conflicting_evidence')

    kind = getattr(ctx, 'kind', 'dm')

    # ─── 复用证据 ────────────────────────────────────────────
    if kind == 'dm' and goal_event_id:
        reuse: list[str] = []
        for obs in policy_obs:
            bindings = history.bindings_for(obs.get('trace_id', ''))
            if any(b.get('event_id') == goal_event_id for b in bindings):
                reuse.append(normalize(obs.get('chosen', '')))
        reuse = sorted(set(reuse))
        if len(reuse) == 1:
            for opt in story:
                if normalize(opt.label) == reuse[0]:
                    return LearnChoice(opt.label, opt.point, 'reuse_route')
        if len(reuse) > 1:
            return LearnChoice(None, None, 'conflicting_evidence')

    if kind == 'encounter':
        beneficial: list[str] = []
        for obs in policy_obs:
            reward = obs.get('reward', {})
            if reward.get('kind') == 'increase':
                beneficial.append(normalize(obs.get('chosen', '')))
        beneficial = sorted(set(beneficial))
        if len(beneficial) == 1:
            for opt in story:
                if normalize(opt.label) == beneficial[0]:
                    return LearnChoice(opt.label, opt.point, 'reuse_beneficial')
        if len(beneficial) > 1:
            return LearnChoice(None, None, 'conflicting_evidence')

    # ─── 未试过优先（归一化文字序）；confirmed-zero 排在未试之后 ───
    def tried_label(nl: str) -> bool:
        return any(normalize(o.get('chosen', '')) == nl for o in policy_obs)

    def confirmed_zero(nl: str) -> bool:
        return any(
            normalize(o.get('chosen', '')) == nl
            and o.get('reward', {}).get('kind') == 'no_change_confirmed'
            for o in policy_obs
        )

    untried = [o for o in sorted(story, key=lambda x: normalize(x.label))
               if not tried_label(normalize(o.label))]
    if untried:
        chosen = untried[0]
        return LearnChoice(chosen.label, chosen.point, 'untried')

    if all(confirmed_zero(normalize(o.label)) for o in story):
        return LearnChoice(None, None, 'all_tried')
    # 试过但结果 unknown 的也不重试（与 untried 明确区分） => 全部不可选
    return LearnChoice(None, None, 'all_tried')
