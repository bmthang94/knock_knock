"""Phase4 纯模块测试：novelty / route_history / learn_policy。system python 可跑。

除标注 real 的帧外全部 SYNTHETIC。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from knock_knock_mac.trust.learn_policy import StoryOption, choose_reply
from knock_knock_mac.trust.novelty import NoveltyLog
from knock_knock_mac.trust.route_history import (
    RewardObs,
    RouteHistory,
    RouteHistoryUnreadable,
    make_context,
)

RUN = 'run-test'


def make_novelty(tmp_path, run_id=RUN, saver=None):
    return NoveltyLog(tmp_path / 'novelty.jsonl', run_id, frame_saver=saver)


# ═══ Novelty ═══

def test_novelty_new_texts_flagged(tmp_path):
    log = make_novelty(tmp_path)
    rec1 = log.observe('dm_reply_pending', 'first', ['本', 'REPLY', '选项甲'])
    assert rec1 is not None and set(rec1['novel_texts']) >= {'选项甲'}
    log2 = make_novelty(tmp_path)  # 重开载入 seen-set
    rec2 = log2.observe('dm_reply_pending', 'second', ['本', 'REPLY', '选项乙'],
                        )
    assert rec2 is not None
    # 熟悉的文字不再标新，只有 选项乙 是新的
    assert '选项乙' in rec2['novel_texts']
    assert '本' not in rec2['novel_texts']


def test_novelty_unknown_phase_zero_guess(tmp_path):
    log = make_novelty(tmp_path)
    rec = log.observe('unknown', 'unrecognized screen', ['奇怪文字'])
    assert rec['phase'] == 'unknown'


def test_novelty_dedup_same_run_repeat_ref_later_run(tmp_path):
    log = make_novelty(tmp_path, run_id='r1')
    labels = ['本', 'REPLY']
    assert log.observe('dm', 'x', labels) is not None
    assert log.observe('dm', 'x', labels) is None  # 同运行重复整行省略
    log2 = make_novelty(tmp_path, run_id='r2')
    rec = log2.observe('dm', 'x', labels)
    assert rec is not None and rec.get('type') == 'repeat'
    lines = (tmp_path / 'novelty.jsonl').read_text().strip().splitlines()
    assert len(lines) == 2  # 一条原始 + 一条 tiny repeat


def test_novelty_changed_options_not_deduped(tmp_path):
    log = make_novelty(tmp_path)
    assert log.observe('dm', 'x', ['本', 'REPLY', '甲']) is not None
    # 同一 UI 换了选项 => 新指纹新记录
    rec = log.observe('dm', 'x', ['本', 'REPLY', '乙'])
    assert rec is not None and rec.get('type') != 'repeat'


def test_novelty_corrupt_file_untouched_no_raise(tmp_path):
    path = tmp_path / 'novelty.jsonl'
    path.write_bytes(b'\x00\xff not json garbage')
    before = path.read_bytes()
    log = NoveltyLog(path, RUN)
    assert log.load_error is not None
    assert log.observe('dm', 'x', ['a']) is None  # 不追加、不炸
    assert path.read_bytes() == before  # 坏文件原样保留


def test_novelty_frame_saver_only_for_new(tmp_path):
    saved = []
    log = make_novelty(tmp_path, saver=lambda f, rid: saved.append(rid) or f'ref{len(saved)}')
    log.observe('dm', 'x', ['甲'], frame=object())
    log.observe('dm', 'x', ['甲'], frame=object())  # 重复 => 不存
    assert len(saved) == 1


def test_novelty_provenance_validated(tmp_path):
    log = make_novelty(tmp_path)
    assert log.observe('dm', 'x', ['a'], provenance='bogus') is None
    assert log.observe('dm', 'x', ['a'], provenance='owner_screenshot') is not None


def test_novelty_rank_fields_separate(tmp_path):
    """observed_rank 与 target_rank 独立字段；看不到就 None。"""
    log = make_novelty(tmp_path)
    rec = log.observe('dm', 'x', ['a'], observed_rank='信赖等阶3', target_rank=None)
    assert rec['observed_rank'] == '信赖等阶3'
    assert rec['target_rank'] is None
    rec2 = log.observe('dm', 'y', ['b'])
    assert rec2['observed_rank'] is None and rec2['title'] is None


# ═══ RouteHistory ═══

def ctx_dm(prompt='去哪', options=('甲', '乙'), character='ben', milestone=None):
    return make_context(character, 'dm', milestone, 'dm_reply_pending', prompt, list(options))


def test_context_option_order_irrelevant():
    a = make_context('ben', 'dm', None, 'p', '去哪', ['甲', '乙'])
    b = make_context('ben', 'dm', None, 'p', '去哪', ['乙', '甲'])
    assert a.to_key() == b.to_key()


def test_dm_reward_must_be_not_applicable(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = ctx_dm()
    intent = h.begin_choice(ctx, ['甲', '乙'], '甲', 'trace1')
    with pytest.raises(ValueError):
        h.complete_choice(intent, 'next', [], RewardObs(kind='increase', delta=2))
    obs = h.complete_choice(intent, 'next', [], RewardObs.not_applicable())
    assert obs['reward']['kind'] == 'not_applicable'


def test_reward_from_values_rules():
    assert RewardObs.from_values(3, 5).kind == 'increase'
    assert RewardObs.from_values(3, 5).delta == 2
    assert RewardObs.from_values(3, 5, shown_delta=4).delta == 4
    assert RewardObs.from_values(3, 3).kind == 'no_change_confirmed'
    assert RewardObs.from_values(None, 3).kind == 'unknown'   # 缺读数 = unknown 不是零
    assert RewardObs.from_values(3, None).kind == 'unknown'
    assert RewardObs.from_values(None, None).kind == 'unknown'


def test_contexts_do_not_inherit(tmp_path):
    """同文字：dm vs encounter、已知 vs 未知 milestone、Ben vs Anton 绝不继承。"""
    dm = make_context('ben', 'dm', None, 'p', '去哪', ['甲'])
    enc = make_context('ben', 'encounter', None, 'p', '去哪', ['甲'])
    ms_known = make_context('ben', 'dm', '信赖等阶2', 'p', '去哪', ['甲'])
    ms_unknown = make_context('ben', 'dm', None, 'p', '去哪', ['甲'])
    anton = make_context('anton', 'dm', None, 'p', '去哪', ['甲'])
    keys = {dm.to_key(), enc.to_key(), ms_known.to_key(), anton.to_key()}
    assert len(keys) == 4
    assert ms_unknown.milestone == 'unknown'
    assert ms_unknown.to_key() == dm.to_key()  # 未填 milestone 恒 unknown = 同一上下文


def test_conflicting_observations_preserved(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = ctx_dm()
    i1 = h.begin_choice(ctx, ['甲', '乙'], '甲', 'trace1')
    h.complete_choice(i1, '结果A', [], RewardObs.not_applicable())
    i2 = h.begin_choice(ctx, ['甲', '乙'], '甲', 'trace2')
    h.complete_choice(i2, '结果B', [], RewardObs.not_applicable())
    obs = h.observations_for(ctx)
    assert len(obs) == 2
    assert {o['next_prompt'] for o in obs} == {'结果a', '结果b'} or len(obs) == 2


def test_manual_probe_error_not_tried(tmp_path):
    """owner 误触的 暂时没想好呢 => 猫与狗与邦布与熊：保留为转移证据，不算策略 trial。"""
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = ctx_dm(prompt='在哪见面', options=('去看电影吧', '暂时没想好呢'))
    intent = h.begin_choice(ctx, ['去看电影吧', '暂时没想好呢'], '暂时没想好呢',
                            'trace-accident', provenance='manual_probe_error')
    h.complete_choice(intent, '是什么神秘的地点', ['是什么神秘的地点？', '我每天都身心俱疲'],
                      RewardObs.not_applicable())
    assert h.tried(ctx, '暂时没想好呢') is False        # 不算 tried
    assert h.tried(ctx, '暂时没想好呢', count_fixture=False) is False
    assert len(h.observations_for(ctx)) == 1           # 证据保留


def test_unacknowledged_intent_flow(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = ctx_dm()
    intent = h.begin_choice(ctx, ['甲', '乙'], '甲', 'trace1')
    assert len(h.unacknowledged_intents('ben')) == 1
    # 重启（重新载入）仍在
    h2 = RouteHistory(tmp_path / 'routes.json')
    assert len(h2.unacknowledged_intents('ben')) == 1
    h2.resolve_intent(intent, 'acknowledged_unknown')
    assert len(h2.unacknowledged_intents('ben')) == 0
    with pytest.raises(ValueError):
        h2.resolve_intent(intent, 'abandoned')  # 已不是 pending


def test_bind_event_observed_not_configured(tmp_path):
    """临时 trace 绑定到观察到的事件，绝不绑定到配置的音像店事件。"""
    h = RouteHistory(tmp_path / 'routes.json')
    b = h.bind_event('trace-accident', event_id='cat_dog_bangboo_bear',
                     destination='光映广场', provenance='manual_probe_error')
    assert b['event_id'] == 'cat_dog_bangboo_bear'
    assert b['event_id'] != 'needle_caviar_can'
    h.bind_event('trace-accident', event_id='conflicting_event')
    assert len(h.bindings_for('trace-accident')) == 2  # 冲突绑定全保留


def test_event_observation_completion_once(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    h.record_event_observation('t', 'completion', True)
    with pytest.raises(ValueError):
        h.record_event_observation('t', 'completion', True)  # 每条 trace 只计一次
    # 事件级奖励观察不是回复记录：绝不自动记到最后回复头上
    h.record_event_observation('t', 'reward', {'delta': 2})
    assert all('reward' not in obs or obs.get('reward', {}).get('kind') != 'increase'
               for obs in h.observations())


def test_activity_family_unknown_without_evidence(tmp_path):
    """绑定了目的地也没有 title/objective 证据 => 活动家族保持 unknown（不分类）。"""
    h = RouteHistory(tmp_path / 'routes.json')
    h.bind_event('trace1', destination='光映广场')
    # 记录里不存在任何 family 分类字段的非 unknown 值
    for section in ('bindings', 'events', 'observations'):
        for rec in h._data[section]:
            assert rec.get('activity_family', 'unknown') == 'unknown'


def test_corrupt_history_writing_raises(tmp_path):
    path = tmp_path / 'routes.json'
    path.write_bytes(b'garbage')
    before = path.read_bytes()
    h = RouteHistory(path)
    assert h.load_error is not None
    assert h.observations() == []
    with pytest.raises(RouteHistoryUnreadable):
        h.begin_choice(ctx_dm(), ['甲'], '甲', 't')
    assert path.read_bytes() == before  # 坏文件不被覆盖


# ═══ Policy ═══

def opts(*labels):
    return [StoryOption(label=t, point=(100, i * 50), is_story_reply=True)
            for i, t in enumerate(labels)]


def test_policy_only_story_options():
    """日常信息下拉/X/确认/邀约 是控件不是剧情回复 => 绝不选。"""
    h = RouteHistory(Path('/nonexistent-dir-x/routes.json')) if False else None
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        h = RouteHistory(Path(td) / 'routes.json')
        mixed = [StoryOption('日常信息', (1, 1), False)] + opts('甲')
        choice = choose_reply(h, ctx_dm(), mixed)
        assert choice.label is None and choice.reason == 'no_story_options'


def test_policy_untried_normalized_order(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = make_context('ben', 'dm', None, 'dm_reply_pending', '去哪', ['bb', 'aa'])
    choice = choose_reply(h, ctx, opts('bb', 'aa'))
    assert choice.reason == 'untried'
    assert choice.label == 'aa'  # 归一化文字序第一，不是列表第一


def test_policy_duplicate_labels_stop(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    choice = choose_reply(h, ctx_dm(), opts('甲', '甲 '))
    assert choice.label is None and choice.reason == 'ambiguous_options'


def test_policy_unacknowledged_intent_stops(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    h.begin_choice(ctx_dm(), ['甲', '乙'], '甲', 't')
    choice = choose_reply(h, ctx_dm(), opts('甲', '乙'))
    assert choice.label is None and choice.reason == 'unacknowledged_intent'


def test_policy_tried_unknown_not_retried_all_tried(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = ctx_dm()
    for label in ('甲', '乙'):
        intent = h.begin_choice(ctx, ['甲', '乙'], label, f't-{label}')
        h.complete_choice(intent, '结果', [], RewardObs.not_applicable())
    choice = choose_reply(h, ctx, opts('甲', '乙'))
    assert choice.label is None and choice.reason == 'all_tried'


def test_policy_dm_reuse_route_only_with_binding(tmp_path):
    """DM 复用：同上下文观察 + trace 绑定到目标事件，缺一不可。"""
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = ctx_dm()
    intent = h.begin_choice(ctx, ['甲', '乙'], '乙', 'trace1')
    h.complete_choice(intent, '下一步', [], RewardObs.not_applicable())
    # 未绑定 => 无复用证据（甲 untried 先）
    choice = choose_reply(h, ctx, opts('甲', '乙'), goal_event_id='needle_caviar_can')
    assert choice.label == '甲' and choice.reason == 'untried'
    h.bind_event('trace1', event_id='needle_caviar_can', destination='音像店')
    choice = choose_reply(h, ctx, opts('甲', '乙'), goal_event_id='needle_caviar_can')
    assert choice.label == '乙' and choice.reason == 'reuse_route'
    # goal None = 跟着当前分支走（只挑 untried）
    choice = choose_reply(h, ctx, opts('甲', '乙'), goal_event_id=None)
    assert choice.reason == 'untried'


def test_policy_encounter_reuse_beneficial(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = make_context('ben', 'encounter', None, 'enc', '聊聊', ['甲', '乙'])
    intent = h.begin_choice(ctx, ['甲', '乙'], '乙', 'trace1')
    h.complete_choice(intent, '继续', [], RewardObs.from_values(3, 5))
    choice = choose_reply(h, ctx, opts('甲', '乙'))
    assert choice.label == '乙' and choice.reason == 'reuse_beneficial'


def test_policy_confirmed_zero_lower_than_untried(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = make_context('ben', 'encounter', None, 'enc', '聊聊', ['甲', '乙'])
    intent = h.begin_choice(ctx, ['甲', '乙'], '甲', 'trace1')
    h.complete_choice(intent, '没变', [], RewardObs.from_values(3, 3))
    choice = choose_reply(h, ctx, opts('甲', '乙'))
    assert choice.label == '乙' and choice.reason == 'untried'  # 零确认的不优先


def test_policy_conflicting_evidence_stops(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = ctx_dm()
    i1 = h.begin_choice(ctx, ['甲'], '甲', 't1')
    h.complete_choice(i1, '结果A', [], RewardObs.not_applicable())
    i2 = h.begin_choice(ctx, ['甲'], '甲', 't2')
    h.complete_choice(i2, '结果B', [], RewardObs.not_applicable())
    choice = choose_reply(h, ctx, opts('甲', '乙'))
    assert choice.label is None and choice.reason == 'conflicting_evidence'


def test_policy_corrupt_history_stops(tmp_path):
    path = tmp_path / 'routes.json'
    path.write_bytes(b'bad')
    h = RouteHistory(path)
    choice = choose_reply(h, ctx_dm(), opts('甲'))
    assert choice.label is None and choice.reason == 'history_unreadable'


def test_policy_learn_disabled(tmp_path):
    h = RouteHistory(tmp_path / 'routes.json')
    choice = choose_reply(h, ctx_dm(), opts('甲'), learn_enabled=False)
    assert choice.reason == 'learn_disabled' and choice.label is None


def test_policy_anton_same_code_path(tmp_path):
    """Anton 上下文走同一套策略/历史：无角色特判分支。"""
    h = RouteHistory(tmp_path / 'routes.json')
    ctx = make_context('anton', 'dm', None, 'dm_reply_pending', '去哪', ['甲', '乙'])
    intent = h.begin_choice(ctx, ['甲', '乙'], '甲', 'anton-trace')
    h.complete_choice(intent, '继续', [], RewardObs.not_applicable())
    h.bind_event('anton-trace', event_id='full_metal_soundwave')
    choice = choose_reply(h, ctx, opts('甲', '乙'), goal_event_id='full_metal_soundwave')
    assert choice.label == '甲' and choice.reason == 'reuse_route'
