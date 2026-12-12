"""同伴任务画面分类和对话纯决策测试。"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from knock_knock_mac.quest.dialogue import DialogueProgress, QuestAction, decide_dialogue
from knock_knock_mac.quest.errors import ReasonCode
from knock_knock_mac.quest.observer import QuestObservation, build_observation
from knock_knock_mac.quest.profile_loader import load_bundled_profiles, profile_from_data
from knock_knock_mac.quest.profiles import (
    QuestAnswer,
    QuestContactName,
    QuestProfile,
    QuestSource,
    QuestStep,
    QuestStepKind,
)
from knock_knock_mac.quest.screens import QuestScreen, choice_options, classify
from knock_knock_mac.trust.decisions import OcrItem

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'


def item(text: str, x: int, y: int) -> OcrItem:
    return OcrItem(text=text, x=x, y=y)


def obs(
    items: tuple[OcrItem, ...] = (),
    rows: tuple[int, ...] = (),
    arrow: tuple[int, int] | None = None,
    tracker: str | None = None,
    toast: str | None = None,
    hud: bool = False,
) -> QuestObservation:
    return QuestObservation(items, rows, arrow, tracker, toast, hud)


def load_ocr(relative: str) -> dict:
    return json.loads((FIXTURES / relative).read_text(encoding='utf-8'))


def choice_observation(texts: tuple[str, ...]) -> QuestObservation:
    rows = (564, 662)[:len(texts)]
    return obs(tuple(item(text, 1580, row) for text, row in zip(texts, rows)), rows=rows)


def test_contacts_fixture_classifies_card_not_conflict() -> None:
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    observation = build_observation(frame, load_ocr('ocr/lucia/contacts.json'))
    screen, overlays = classify(observation)
    assert screen == QuestScreen.CARD
    assert overlays.trust_toast() is False


def test_l09_frame_extracts_two_choice_rows() -> None:
    frame = cv2.imread(str(FIXTURES / 'frames/L09_choice_two_options_coffee_or_sugar.png'))
    synthetic = {'ocr_texts': [
        {'text': '咖啡的奇特口味会非常新颖', 'x': 1431, 'y': 546, 'width': 298, 'height': 34},
        {'text': '糖水的搭配组合会更多样', 'x': 1431, 'y': 645, 'width': 274, 'height': 31},
        {'text': 'COFF CAFE', 'x': 1367, 'y': 373, 'width': 166, 'height': 47},
    ]}
    observation = build_observation(frame, synthetic)
    assert observation.option_icon_rows == (564, 662)
    assert [option.text for option in choice_options(observation)] == [
        '咖啡的奇特口味会非常新颖', '糖水的搭配组合会更多样',
    ]
    assert classify(observation)[0] == QuestScreen.CHOICE


def test_n07_frame_extracts_two_choice_rows() -> None:
    frame = cv2.imread(str(FIXTURES / 'frames/N07_choice_two_options_exchange_or_strategy.png'))
    synthetic = {'ocr_texts': [
        {'text': '南宫想用这个换取协助?', 'x': 1430, 'y': 546, 'width': 264, 'height': 34},
        {'text': '这也是「商业策略」的一部分?', 'x': 1428, 'y': 642, 'width': 328, 'height': 36},
    ]}
    observation = build_observation(frame, synthetic)
    assert observation.option_icon_rows == (564, 662)
    assert classify(observation)[0] == QuestScreen.CHOICE


def test_dlg16_negative_has_no_choice_without_icon_rows() -> None:
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    observation = build_observation(frame, load_ocr('ocr/lucia/dlg16.json'))
    assert observation.option_icon_rows == ()
    assert classify(observation)[0] != QuestScreen.CHOICE


def test_choice_ignores_sign_text_outside_rows() -> None:
    observation = choice_observation(('答案甲', '答案乙'))
    observation = QuestObservation(
        items=observation.items + (item('汀曼特调', 1438, 448),),
        option_icon_rows=observation.option_icon_rows,
        continue_arrow=None,
        tracker_text=None,
        toast_text=None,
        hud_accompany=False,
    )
    assert classify(observation)[0] == QuestScreen.CHOICE
    assert [option.text for option in choice_options(observation)] == ['答案甲', '答案乙']


def test_classify_toast_is_overlay_not_screen() -> None:
    observation = obs((item('普通世界', 200, 200),), tracker='和某人见面', toast='信赖度大幅提升', hud=True)
    screen, overlays = classify(observation)
    assert screen == QuestScreen.WORLD_COMPANION
    assert overlays.trust_toast('greatly_increased') is True
    assert not hasattr(QuestScreen, 'TRUST_TOAST')


def test_classify_real_contradiction_unknown() -> None:
    observation = obs((
        item('knock knock', 350, 138),
        item('对话继续', 900, 880),
    ), arrow=(1539, 979))
    assert classify(observation)[0] == QuestScreen.UNKNOWN


def test_world_free_and_companion_split() -> None:
    base = (item('邀约同行', 100, 100),)
    assert classify(obs(base, tracker='自由同行', hud=True))[0] == QuestScreen.WORLD_FREE
    assert classify(obs(base, tracker='和某人见面', hud=True))[0] == QuestScreen.WORLD_COMPANION


def test_decide_clicks_preferred_observed_profile_answer() -> None:
    profile = load_bundled_profiles()['lucia_special_recipe']
    observation = choice_observation(('咖啡的奇特口味会非常新颖', '糖水的搭配组合会更多样'))
    decision = decide_dialogue(profile, observation, DialogueProgress())
    assert decision.action == QuestAction.CLICK_OPTION
    assert decision.text == '咖啡的奇特口味会非常新颖'
    assert decision.step_id == 'coffee_choice'


def test_decide_unknown_choice_and_unknown_single_stop() -> None:
    profile = load_bundled_profiles()['lucia_special_recipe']
    multi = decide_dialogue(profile, choice_observation(('陌生甲', '陌生乙')), DialogueProgress())
    single = decide_dialogue(profile, choice_observation(('陌生甲',)), DialogueProgress())
    assert multi.action == QuestAction.STOP and multi.reason == ReasonCode.UNKNOWN_CHOICE.value
    assert single.action == QuestAction.STOP and single.reason == ReasonCode.UNKNOWN_SINGLE_OPTION.value


def synthetic_profile(answer: QuestAnswer | None, anchors: tuple[str, ...] = ('问题',)) -> QuestProfile:
    step = QuestStep('q1', QuestStepKind.CHOICE, anchors, () if answer is None else (answer,))
    name = QuestContactName('假人', QuestSource.OBSERVED, 'synthetic')
    return QuestProfile(
        'fake', 'fake_event', (name,), (name,), '假卡', ('和假人见面',), (), (step,),
        ('是否结束与<name>的同行邀约？',),
    )


def test_unverified_unknown_answer_stops() -> None:
    answer = QuestAnswer('未证实答案', True, QuestSource.UNKNOWN, 'none')
    decision = decide_dialogue(synthetic_profile(answer), choice_observation(('未证实答案',)), DialogueProgress())
    assert decision.action == QuestAction.STOP
    assert decision.reason == ReasonCode.UNVERIFIED_STEP.value


def test_empty_answers_stop_unverified() -> None:
    decision = decide_dialogue(
        synthetic_profile(None, anchors=('问题',)),
        obs((item('问题', 900, 880), item('答案甲', 1580, 564)), rows=(564,)),
        DialogueProgress(),
    )
    assert decision.action == QuestAction.STOP
    assert decision.reason == ReasonCode.UNVERIFIED_STEP.value


def test_completed_step_repeats_wait_instead_of_click() -> None:
    answer = QuestAnswer('答案', True, QuestSource.OBSERVED, 'synthetic')
    progress = DialogueProgress(completed_steps=frozenset({'q1'}))
    decision = decide_dialogue(synthetic_profile(answer, ('答案',)), choice_observation(('答案',)), progress)
    assert decision.action == QuestAction.WAIT


def test_arrow_advances_and_main_done_completes_without_toast_condition() -> None:
    profile = load_bundled_profiles()['lucia_special_recipe']
    assert decide_dialogue(profile, obs(arrow=(1539, 979)), DialogueProgress()).action == QuestAction.ADVANCE
    no_toast = decide_dialogue(profile, obs(), DialogueProgress(main_done=True, trust_seen=False))
    assert no_toast.action == QuestAction.COMPLETE


def test_fake_third_profile_runs_from_json_data_only() -> None:
    data = {
        'schema_version': 1,
        'character_id': 'fake_npc',
        'event_id': 'fake_event',
        'contact_names': [{'text': '假人', 'source': 'observed', 'origin': 'synthetic'}],
        'full_names': [{'text': '假人全名', 'source': 'observed', 'origin': 'synthetic'}],
        'card_title': '假卡',
        'meet_tracker_anchors': ['和假人见面'],
        'arrival_intertitles': [],
        'steps': [{
            'step_id': 'only_choice', 'kind': 'choice', 'prompt_anchors': ['假答案'],
            'answers': [{'text': '假答案', 'preferred': True, 'source': 'observed', 'origin': 'synthetic'}],
        }],
        'exit_confirm_patterns': ['是否结束与<name>的同行邀约？'],
    }
    profile = profile_from_data(data)
    bundled = load_bundled_profiles()
    assert profile.event_id not in bundled
    decision = decide_dialogue(profile, choice_observation(('假答案',)), DialogueProgress())
    assert decision.action == QuestAction.CLICK_OPTION
    assert decision.text == '假答案'


def test_hud_exit_text_alone_does_not_classify_as_exit_panel() -> None:
    """自由同行 HUD 左上角的“退出同行”只是入口小字；没有 ACCOMPANY LOG 结构证据不算面板。"""
    hud_only = obs((
        item('退出同行', 395, 31),
        item('邀约同行', 235, 59),
    ), tracker='自由同行', hud=True)
    assert classify(hud_only)[0] == QuestScreen.WORLD_FREE

    settled_panel = obs((
        item('退出同行', 918, 708),
        item('邀约同行', 614, 257),
        item('ACCOMPANYLOG', 625, 311),
        item('代理人是否跟随', 796, 559),
    ))
    assert classify(settled_panel)[0] == QuestScreen.EXIT_PANEL
