"""同伴任务默认档案测试：数据完整、来源合法、关键中文不漂移。"""
from __future__ import annotations

from knock_knock_mac.quest.profile_loader import load_bundled_profiles
from knock_knock_mac.quest.profiles import QuestSource


def test_bundled_profiles_load_expected_events() -> None:
    profiles = load_bundled_profiles()
    assert set(profiles) == {'lucia_special_recipe', 'nangong_tycoon', 'nangong_feather_sun', 'remiel_until_sea_blue'}


def test_lucia_profile_exact_contract_text() -> None:
    profile = load_bundled_profiles()['lucia_special_recipe']
    assert profile.character_id == 'lucia'
    assert profile.contact_name_texts == ('卢西娅',)
    assert profile.full_name_texts == ('卢西娅·艾洛温',)
    assert profile.card_title == '特供食谱'
    assert profile.meet_tracker_anchors == ('和卢西娅在澄辉坪雕塑处见面',)
    assert profile.arrival_intertitles == ('和卢西娅在澄辉坪随便观门口见面了',)
    answers = [answer.text for step in profile.steps for answer in step.answers]
    assert answers == [
        '我们大城市是这样的',
        '是什么?',
        '还有「夜魔使者」专属饮品食谱！',
        '咖啡的奇特口味会非常新颖',
    ]
    assert '信赖值' in profile.steps[-1].notes


def test_nangong_profile_exact_contract_text() -> None:
    profile = load_bundled_profiles()['nangong_tycoon']
    assert profile.character_id == 'nangong_yu'
    assert profile.contact_name_texts == ('南宫羽',)
    assert profile.card_title == '大富翁南宫羽'
    assert profile.meet_tracker_anchors == ('和南宫羽在光映广场见面',)
    opening = profile.steps[:2]
    assert [step.answers[0].text for step in opening] == ['今天有什么计划？', '那就出发吧']
    assert [step.answers[0].origin for step in opening] == ['text-only, no fixture'] * 2
    answers = [answer.text for step in profile.steps[2:] for answer in step.answers]
    assert answers == ['合伙人?', '南宫想用这个换取协助?', '南宫经常做这种事？']


def test_all_bundled_answers_have_valid_source_and_preferred() -> None:
    for profile in load_bundled_profiles().values():
        assert profile.steps
        for step in profile.steps:
            assert step.answers
            for answer in step.answers:
                assert answer.source in set(QuestSource)
                assert answer.preferred is True
                assert answer.source is QuestSource.OBSERVED


def test_exit_patterns_have_exactly_one_name_placeholder() -> None:
    for profile in load_bundled_profiles().values():
        assert profile.exit_confirm_patterns
        assert all(pattern.count('<name>') == 1 for pattern in profile.exit_confirm_patterns)
