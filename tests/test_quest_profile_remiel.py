"""蕾米埃尔「直到海水变蓝」档案的离线合同测试。"""
from __future__ import annotations

import pytest

from knock_knock_mac.quest.dialogue import DialogueProgress, QuestAction, decide_dialogue
from knock_knock_mac.quest.invite import ConfirmAction, ContactRow, RowState, decide_confirm, intertitle_matches, match_profile, tracker_owner
from knock_knock_mac.quest.observer import QuestObservation
from knock_knock_mac.quest.profile_loader import load_bundled_profiles
from knock_knock_mac.quest.runner import decide_exit_confirm
from knock_knock_mac.trust.decisions import OcrItem

PROFILES = load_bundled_profiles()
REMIEL = PROFILES['remiel_until_sea_blue']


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


def remiel_row(title: str) -> ContactRow:
    return ContactRow('蕾米埃尔', f'[待办]{title}', RowState.PENDING, title, 417, 486)


def test_bundled_loader_contains_remiel() -> None:
    assert REMIEL.character_id == 'remiel'
    assert REMIEL.contact_name_texts == ('蕾米埃尔',)


def test_title_matching_selects_only_sea_blue() -> None:
    assert match_profile(remiel_row('直到海水变蓝'), PROFILES.values()) is REMIEL
    assert match_profile(remiel_row('别的标题'), PROFILES.values()) is None


ANSWERS = (
    '啊？我明明特意提前赶到的',
    '如果天上都是你这样的海鸥',
    '你赢了',
    '因为怕水',
    '抱歉，我不该带你来的',
    '你真的很喜欢大海呢',
    '澄澈大海',
)


@pytest.mark.parametrize('answer', ANSWERS)
def test_each_observed_answer_is_clicked(answer: str) -> None:
    decision = decide_dialogue(REMIEL, choice_observation(answer, (answer, '别的选项')), DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == answer


def test_exit_confirm_name_contract() -> None:
    assert decide_exit_confirm(['是否结束与蕾米埃尔·丹的同行邀约？'], REMIEL).action is ConfirmAction.CONFIRM
    assert decide_exit_confirm(['是否结束与南宫羽的同行邀约？'], REMIEL).action is ConfirmAction.STOP


def test_invite_confirm_accepts_remiel_full_name() -> None:
    assert decide_confirm('是否向蕾米埃尔·丹发出邀约同行？', REMIEL.full_name_texts).action is ConfirmAction.CONFIRM


def test_tracker_owner_matches_erpsih_port_anchor() -> None:
    observation = QuestObservation((), (), None, '和蕾米埃尔在『厄匹斯港』见面', None, True)
    owner, reason = tracker_owner(observation, list(PROFILES.values()))
    assert owner is REMIEL
    assert reason is None


def test_arrival_intertitle_matches_only_remiel_text() -> None:
    observation = QuestObservation((item('和蕾米埃尔在厄匹斯港见面了', 950, 520),), (), (957, 594), None, None, False)
    assert intertitle_matches(observation, REMIEL) is True
    wrong = QuestObservation((item('和南宫羽在绮梦度假村见面了', 950, 520),), (), (957, 594), None, None, False)
    assert intertitle_matches(wrong, REMIEL) is False
