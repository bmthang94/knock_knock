"""南宫羽「羽毛和太阳一起落下」档案的离线合同测试。"""
from __future__ import annotations

import pytest

from knock_knock_mac.quest.dialogue import DialogueProgress, QuestAction, decide_dialogue
from knock_knock_mac.quest.errors import ReasonCode
from knock_knock_mac.quest.invite import (
    CardInfo,
    ContactRow,
    RowState,
    decide_confirm,
    match_profile,
    tracker_owner,
    verify_card,
    ConfirmAction,
)
from knock_knock_mac.quest.observer import QuestObservation
from knock_knock_mac.quest.profile_loader import load_bundled_profiles
from knock_knock_mac.trust.decisions import OcrItem

PROFILES = load_bundled_profiles()
FEATHER = PROFILES['nangong_feather_sun']
TYCOON = PROFILES['nangong_tycoon']


def item(text: str, x: int, y: int) -> OcrItem:
    return OcrItem(text=text, x=x, y=y)


def choice_observation(prompt: str, options: tuple[str, ...]) -> QuestObservation:
    rows = (564, 662)[:len(options)]
    return QuestObservation(
        (item(prompt, 950, 889), *(item(text, 1500, row) for text, row in zip(options, rows))),
        rows,
        (1542, 976),
        None,
        None,
        False,
    )


def nangong_row(title: str) -> ContactRow:
    return ContactRow('南宫羽', f'[待办]{title}', RowState.PENDING, title, 417, 486)


def test_bundled_loader_accepts_both_nangong_events() -> None:
    assert FEATHER.character_id == TYCOON.character_id == 'nangong_yu'
    assert FEATHER.event_id != TYCOON.event_id
    assert FEATHER.card_title != TYCOON.card_title
    assert FEATHER.contact_name_texts == TYCOON.contact_name_texts == ('南宫羽',)


@pytest.mark.parametrize('title', [
    '羽毛和太阳一起落下',
    '羽毛和太阳一起…',
    '羽毛和太阳一起',
])
def test_title_matching_selects_feather_for_full_or_truncated_title(title: str) -> None:
    assert match_profile(nangong_row(title), PROFILES.values()) is FEATHER


def test_title_matching_selects_tycoon_not_feather() -> None:
    assert match_profile(nangong_row('大富翁南宫羽'), PROFILES.values()) is TYCOON


def test_title_matching_rejects_unrelated_nangong_title() -> None:
    assert match_profile(nangong_row('太阳和羽毛一起落下'), PROFILES.values()) is None
    assert match_profile(nangong_row('羽毛'), PROFILES.values()) is None


def test_card_verification_accepts_full_feather_title() -> None:
    card = CardInfo(
        title='羽毛和太阳一起落下',
        has_start_button=True,
        partner_selected=True,
        header_name='南宫羽',
        right_texts=('赴约对象', '南宫羽', '羽毛和太阳一起落下', '开始邀约同行'),
    )
    assert verify_card(card, nangong_row('羽毛和太阳一起…'), FEATHER, PROFILES.values()) is None


def test_invite_confirm_matcher_accepts_nangong_feather() -> None:
    decision = decide_confirm('是否向南宫羽发出邀约同行？', FEATHER.full_name_texts)
    assert decision.action is ConfirmAction.CONFIRM


@pytest.mark.parametrize('tracker', [
    '和南宫羽在『绮梦度假村』见面',
    '和南宫羽在『绮梦度假村」见面',
])
def test_tracker_anchor_matches_both_ocr_variants(tracker: str) -> None:
    observation = QuestObservation((), (), None, tracker, None, True)
    owner, reason = tracker_owner(observation, list(PROFILES.values()))
    assert owner is FEATHER
    assert reason is None


CHOICES = [
    ('opening_sunset_choice', '我们上去看日落吧，店长！', '当心楼梯哦', '别着凉啦'),
    ('stage_light_choice', '说到舞台的灯光', '这个时候就别想工作的事啦', '偶尔也放松放松神经吧'),
    ('slowness_choice', '好慢呀', '什么好慢？', '嗯?'),
    ('envy_choice', '有点羡慕呢', '大海也会有自己的烦恼', '太阳也有自己的感伤呢'),
    ('futility_choice', '这么一想，我们是不是在做一件很徒劳的事情呀？', '许多人为了那个「瞬间」而来', '值得被记住的瞬间也很美好'),
    ('performance_choice', '感觉像看了一场很长、很安静的演出。没有安可，谢幕也很干脆。', '喜欢这场演出吗？', '今天过得还算开心吗？'),
]


@pytest.mark.parametrize(('step_id', 'prompt', 'chosen', 'other'), CHOICES)
def test_verified_choice_is_clicked(step_id: str, prompt: str, chosen: str, other: str) -> None:
    options = (chosen, other) if step_id != 'slowness_choice' else (other, chosen)
    decision = decide_dialogue(FEATHER, choice_observation(prompt, options), DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == chosen
    assert decision.step_id == step_id


@pytest.mark.parametrize(('step_id', 'prompt', 'chosen', 'other'), CHOICES)
def test_unverified_alternative_is_not_accepted(step_id: str, prompt: str, chosen: str, other: str) -> None:
    decision = decide_dialogue(FEATHER, choice_observation(prompt, (other,)), DialogueProgress())
    assert decision.action is QuestAction.STOP
    assert decision.reason in {ReasonCode.UNKNOWN_CHOICE.value, ReasonCode.UNKNOWN_SINGLE_OPTION.value}


def test_slowness_choice_uses_second_option_not_short_first_option() -> None:
    decision = decide_dialogue(FEATHER, choice_observation('好慢呀', ('嗯?', '什么好慢？')), DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == '什么好慢？'
    assert decision.step_id == 'slowness_choice'
