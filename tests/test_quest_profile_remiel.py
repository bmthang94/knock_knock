"""蕾米埃尔「直到海水变蓝」档案的离线合同测试。"""
from __future__ import annotations

from pathlib import Path

import cv2
import pytest

from knock_knock_mac.quest.dialogue import DialogueProgress, QuestAction, decide_dialogue
from knock_knock_mac.quest.guard import ClickExpectation, deny_click
from knock_knock_mac.quest.invite import ConfirmAction, ContactRow, RowState, decide_confirm, intertitle_matches, match_profile, tracker_owner
from knock_knock_mac.quest.observer import QuestObservation, build_observation
from knock_knock_mac.quest.profile_loader import load_bundled_profiles
from knock_knock_mac.quest.runner import decide_exit_confirm
from knock_knock_mac.quest.screens import QuestScreen, choice_options, classify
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


FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'


def remiel_choice_frame_observation(entries: list[tuple[str, int, int]]) -> QuestObservation:
    frame = cv2.imread(str(FIXTURES / 'frames/R01_choice_remiel_first_masked.png'))
    return build_observation(frame, {'ocr_texts': [
        {'text': text, 'x': x, 'y': y} for text, x, y in entries
    ]})


def assert_first_choice_decision(observation: QuestObservation) -> None:
    assert observation.option_icon_rows == (564, 662)
    assert classify(observation)[0] is QuestScreen.CHOICE
    assert [option.text for option in choice_options(observation)] == [
        '啊?我明明特意提前赶到的',
        '抱歉，可能时间显示有问题',
    ]
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == '啊?我明明特意提前赶到的'
    assert decision.step_id == 'opening_early_choice'


def test_live_first_choice_frame_split_ocr_fragments_are_merged() -> None:
    observation = remiel_choice_frame_observation([
        ('跳过', 1737, 74),
        ('啊?', 1456, 561),
        ('我明明特意提前赶到的', 1600, 562),
        ('抱歉，', 1461, 660),
        ('可能时间显示有问题', 1619, 660),
        ('蕾米埃尔', 959, 748),
        ('竟然把同伴晾在港口吹海风，不合格！', 952, 888),
    ])
    assert_first_choice_decision(observation)


def test_live_first_choice_frame_unsplit_ocr_is_accepted() -> None:
    observation = remiel_choice_frame_observation([
        ('跳过', 1737, 74),
        ('啊?我明明特意提前赶到的', 1570, 562),
        ('抱歉，可能时间显示有问题…', 1570, 662),
        ('蕾米埃尔', 959, 748),
        ('竟然把同伴晾在港口吹海风，不合格！', 952, 888),
    ])
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.step_id == 'opening_early_choice'


def test_live_first_choice_frame_unknown_merged_options_still_stop() -> None:
    observation = remiel_choice_frame_observation([
        ('未知甲', 1456, 561),
        ('未知乙', 1600, 562),
        ('无关甲', 1461, 660),
        ('无关乙', 1619, 660),
    ])
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.STOP


FULL_CHOICE_OCR_VARIANTS = [
    [
        ('炸弹可乐', 953, 93), ('跳过', 1737, 74), ('āāā', 1480, 450),
        ('啊？', 1456, 561), ('我明明特意提前赶到的', 1601, 562),
        ('抱歉，', 1466, 660), ('可能时间显示有问题..', 1619, 660),
        ('蕾米埃尔', 959, 748), ('竟然把同伴晾在港口吹海风，不合格！', 952, 888), ('》>', 1542, 976),
    ],
    [
        ('炸弹可乐', 953, 93), ('跳过', 1737, 74),
        ('啊？我明明特意提前赶到的', 1577, 562),
        ('抱歉，', 1466, 660), ('可能时间显示有问题', 1619, 660),
        ('蕾米埃尔', 959, 748), ('竟然把同伴晾在港口吹海风，不合格！', 952, 888), ('》>', 1542, 976),
    ],
    [
        ('炸弹可乐', 953, 93), ('跳过', 1737, 74), ('āāāa', 1480, 450),
        ('啊？', 1456, 561), ('我明明特意提前赶到的', 1601, 562),
        ('抱歉，', 1466, 660), ('可能时间显示有问题', 1619, 660),
        ('蕾米埃尔', 959, 748), ('竟然把同伴晾在港口吹海风，不合格！', 952, 888), ('》>', 1542, 976),
    ],
]


@pytest.mark.parametrize('entries', FULL_CHOICE_OCR_VARIANTS)
def test_full_frame_ocr_variants_pass_exact_option_click_guard(entries: list[tuple[str, int, int]]) -> None:
    observation = remiel_choice_frame_observation(entries)
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    expect = ClickExpectation(QuestScreen.CHOICE, decision.text, ())
    assert deny_click(observation, expect) is None


def test_post_option_npc_line_is_dialogue_and_advance_is_allowed() -> None:
    observation = QuestObservation(
        (
            item('蕾米埃尔', 959, 748),
            item('竟然把同伴晾在港口吹海风，不合格！', 952, 888),
        ),
        (), (1542, 976), None, None, False,
    )
    assert classify(observation)[0] is QuestScreen.DIALOGUE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.ADVANCE
    assert deny_click(observation, ClickExpectation(QuestScreen.DIALOGUE, None, ())) is None


def win_choice_frame_observation(entries: list[tuple[str, int, int]]) -> QuestObservation:
    frame = cv2.imread(str(FIXTURES / 'frames/R02_choice_remiel_win_masked.png'))
    return build_observation(frame, {'ocr_texts': [
        {'text': text, 'x': x, 'y': y} for text, x, y in entries
    ]})


def assert_win_choice_decision(observation: QuestObservation, expected_text: str) -> None:
    assert observation.option_icon_rows == (564, 662)
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == expected_text
    assert decision.step_id == 'opening_win_choice'
    assert deny_click(observation, ClickExpectation(QuestScreen.CHOICE, decision.text, ())) is None


def test_live_win_choice_empty_ellipsis_row_traditional_ocr() -> None:
    observation = win_choice_frame_observation([
        ('炸弹可乐', 953, 93), ('跳过', 1737, 75),
        ('你贏了', 1467, 661),
        ('蕾米埃尔', 958, 747), ('没有薯条我还可以吃鱼呀～', 961, 889), ('》>', 1542, 976),
    ])
    assert [option.text for option in choice_options(observation)] == ['你贏了']
    assert_win_choice_decision(observation, '你贏了')


def test_live_win_choice_empty_ellipsis_row_simplified_log_ocr_with_junk() -> None:
    observation = win_choice_frame_observation([
        ('炸弹可乐', 953, 93), ('跳过', 1737, 75), ('āāā苑', 900, 450), ('āāāā', 1200, 500),
        ('你赢了', 1467, 661),
        ('蕾米埃尔', 958, 747), ('没有薯条我还可以吃鱼呀~', 961, 889), ('》>', 1542, 976),
    ])
    assert_win_choice_decision(observation, '你赢了')


def manual_choice_observation(entries: list[tuple[str, int, int]], rows: tuple[int, ...] = (564, 662)) -> QuestObservation:
    return QuestObservation(tuple(item(text, x, y) for text, x, y in entries), rows, None, None, None, False)


def test_two_empty_icon_rows_are_not_choice() -> None:
    observation = manual_choice_observation([], (564, 662))
    assert classify(observation)[0] is not QuestScreen.CHOICE


def test_single_unpreferred_readable_option_with_empty_row_stops() -> None:
    observation = manual_choice_observation([
        ('别的选项', 1500, 662),
    ])
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.STOP


REMAINING_ANSWERS = (
    '因为怕水',
    '抱歉，我不该带你来的',
    '你真的很喜欢大海呢',
    '澄澈大海',
)


@pytest.mark.parametrize('answer', REMAINING_ANSWERS)
@pytest.mark.parametrize('variant_suffix', ('?', '？', '…'))
def test_remaining_answer_trailing_punctuation_variant_is_accepted(answer: str, variant_suffix: str) -> None:
    observation = manual_choice_observation([(answer + variant_suffix, 1500, 662)])
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == answer + variant_suffix


@pytest.mark.parametrize('answer', REMAINING_ANSWERS)
def test_remaining_answer_split_fragments_are_merged(answer: str) -> None:
    cut = max(1, len(answer) // 2)
    observation = manual_choice_observation([
        (answer[:cut], 1465, 661),
        (answer[cut:], 1600, 662),
    ])
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == answer


@pytest.mark.parametrize('answer', REMAINING_ANSWERS)
def test_remaining_answer_with_other_empty_row_is_accepted(answer: str) -> None:
    observation = manual_choice_observation([(answer, 1500, 662)], (564, 662))
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == answer


@pytest.mark.parametrize('answer', REMAINING_ANSWERS)
def test_remaining_answer_with_other_long_truncated_row_is_accepted(answer: str) -> None:
    observation = manual_choice_observation([
        ('另一个完全无关而且很长的选项文字…', 1580, 564),
        (answer, 1500, 662),
    ])
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == answer


def test_valid_choice_without_any_preferred_answer_stops() -> None:
    observation = manual_choice_observation([
        ('无关选项甲', 1500, 564),
        ('无关选项乙', 1500, 662),
    ])
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.STOP


def three_choice_frame_observation(entries: list[tuple[str, int, int]]) -> QuestObservation:
    frame = cv2.imread(str(FIXTURES / 'frames/R06_choice_remiel_three_options_masked.png'))
    return build_observation(frame, {'ocr_texts': [
        {'text': text, 'x': x, 'y': y} for text, x, y in entries
    ]})


THREE_CHOICE_BASE = [
    ('跳过', 1737, 75),
    ('蓝天白云', 1428, 447), ('澄澈大海', 1426, 542), ('都很喜欢', 1428, 643),
    ('蕾米埃尔', 958, 747), ('你呢？共犯小姐更喜欢哪-', 900, 888), ('一个？', 1250, 888), ('》', 1542, 976),
]


def assert_three_choice_decision(observation: QuestObservation) -> None:
    assert observation.option_icon_rows == (466, 564, 662)
    assert classify(observation)[0] is QuestScreen.CHOICE
    assert [option.text for option in choice_options(observation)] == ['蓝天白云', '澄澈大海', '都很喜欢']
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.CLICK_OPTION
    assert decision.text == '澄澈大海'
    assert decision.step_id == 'clear_sea_choice'
    assert deny_click(observation, ClickExpectation(QuestScreen.CHOICE, decision.text, ())) is None


def test_live_three_option_clear_sea_choice() -> None:
    assert_three_choice_decision(three_choice_frame_observation(THREE_CHOICE_BASE))


@pytest.mark.parametrize('strays', [
    [('云浪', 900, 430), ('CLOUDSAIL', 950, 470)],
    [('云浪', 1428, 300), ('CLOUDSAIL', 1200, 542)],
])
def test_three_option_clear_sea_choice_ignores_scene_text(strays: list[tuple[str, int, int]]) -> None:
    assert_three_choice_decision(three_choice_frame_observation(THREE_CHOICE_BASE + strays))


def test_three_option_layout_allows_one_empty_row() -> None:
    observation = manual_choice_observation([
        ('蓝天白云', 1428, 447), ('都很喜欢', 1428, 643),
    ], (466, 564, 662))
    assert classify(observation)[0] is QuestScreen.CHOICE
    decision = decide_dialogue(REMIEL, observation, DialogueProgress())
    assert decision.action is QuestAction.STOP


def test_isolated_top_option_row_is_not_choice() -> None:
    observation = manual_choice_observation([('蓝天白云', 1428, 447)], (466,))
    assert classify(observation)[0] is not QuestScreen.CHOICE


def test_top_and_middle_without_bottom_is_not_choice() -> None:
    observation = manual_choice_observation([
        ('蓝天白云', 1428, 447), ('澄澈大海', 1426, 542),
    ], (466, 564))
    assert classify(observation)[0] is not QuestScreen.CHOICE


def test_three_options_without_preferred_answer_stops() -> None:
    observation = manual_choice_observation([
        ('蓝天白云', 1428, 447), (' unrelated ', 1426, 542), ('都很喜欢', 1428, 643),
    ], (466, 564, 662))
    assert classify(observation)[0] is QuestScreen.CHOICE
    assert decide_dialogue(REMIEL, observation, DialogueProgress()).action is QuestAction.STOP


@pytest.mark.parametrize('name', ('蕾米埃尔·丹', '蕾米埃尔丹', '蕾米埃尔.丹'))
def test_exit_confirm_accepts_remiel_middle_dot_ocr_variants(name: str) -> None:
    assert decide_exit_confirm([f'是否结束与{name}的同行邀约？'], REMIEL).action is ConfirmAction.CONFIRM
