"""Trust 日程任务新画面：只用实拍 OCR/局部图像 fixture 验证结构分类。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import cv2

from knock_knock_mac.quest.observer import QuestObservation, build_observation
from knock_knock_mac.quest.screens import (
    QuestScreen,
    classify,
    reward_row_claimable,
    reward_rows,
    schedule_tab_active,
    schedule_trust_entries,
    skip_task_name,
)
from knock_knock_mac.trust.decisions import OcrItem
from knock_knock_mac.quest.trust_ui import (
    GLOBE_BUTTON,
    MAP_GOTO_BUTTON,
    MENU_BUTTON,
    PAUSE_INTERKNOT_ICON,
    REWARD_CLAIM_X,
    REWARD_CLAIM_Y_OFFSET,
    REWARD_POPUP_CONFIRM,
    SCHEDULE_GOTO_ARROW,
    SKIP_CONFIRM_BUTTON,
    STORY_MENU_BUTTON,
    TRUST_REWARDS_CLOSE,
)

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
TRUST_OCR = FIXTURES / 'ocr' / 'trust_ui'

NEW_SCREENS = {
    QuestScreen.PAUSE_MENU,
    QuestScreen.SCHEDULE_LIST,
    QuestScreen.MAP_GOTO,
    QuestScreen.STORY_SKIP_CONFIRM,
    QuestScreen.TRUST_REWARDS,
    QuestScreen.REWARD_POPUP,
}
OLD_INTERACTIVE_SCREENS = {
    QuestScreen.CARD,
    QuestScreen.CONTACT_LIST,
    QuestScreen.DIALOGUE,
    QuestScreen.CHOICE,
    QuestScreen.EXIT_PANEL,
    QuestScreen.EXIT_CONFIRM,
    QuestScreen.INVITE_CONFIRM,
}


def trust_ocr(name: str) -> dict[str, Any]:
    return json.loads((TRUST_OCR / name).read_text(encoding='utf-8'))


def trust_observation(name: str) -> QuestObservation:
    return build_observation(None, trust_ocr(name))


def old_ocr(relative: str) -> dict[str, Any]:
    return json.loads((FIXTURES / 'ocr' / relative).read_text(encoding='utf-8'))


def image(name: str) -> Any:
    frame = cv2.imread(str(FIXTURES / 'frames' / name))
    assert frame is not None
    return frame


def test_pause_menu_fixture_classification() -> None:
    assert classify(trust_observation('pause_menu_B17.json'))[0] is QuestScreen.PAUSE_MENU


def test_schedule_fixture_classification_and_active_tab_colour() -> None:
    assert classify(trust_observation('schedule_A576.json'))[0] is QuestScreen.SCHEDULE_LIST
    assert classify(trust_observation('schedule_B22.json'))[0] is QuestScreen.SCHEDULE_LIST
    tabs = image('T07_schedule_tabs_absolute.png')
    assert schedule_tab_active(tabs) is True
    inactive = tabs.copy()
    inactive[10:108, 1535:1815] = 0
    assert schedule_tab_active(inactive) is False
    assert schedule_tab_active(None) is False


def test_map_skip_rewards_and_popup_fixture_classification() -> None:
    expected = {
        'map_A591.json': QuestScreen.MAP_GOTO,
        'skip_modal_A646.json': QuestScreen.STORY_SKIP_CONFIRM,
        'rewards_A686.json': QuestScreen.TRUST_REWARDS,
        'rewards_A691.json': QuestScreen.TRUST_REWARDS,
        'rewards_B160.json': QuestScreen.TRUST_REWARDS,
        'popup_A689.json': QuestScreen.REWARD_POPUP,
    }
    for fixture, screen in expected.items():
        assert classify(trust_observation(fixture))[0] is screen, fixture


def test_schedule_trust_entries_match_only_bracketed_trust_tasks() -> None:
    a_entries = schedule_trust_entries(trust_observation('schedule_A576.json').items)
    b_entries = schedule_trust_entries(trust_observation('schedule_B22.json').items)
    assert [item.text for item in a_entries] == ['[信赖]传奇的日常']
    assert [item.text for item in b_entries] == ['[信赖]过去的过去']
    assert schedule_trust_entries(trust_observation('banner_A656.json').items) == []
    assert schedule_trust_entries(trust_observation('rewards_A686.json').items) == []

    variants = (
        OcrItem('[信赖]传奇的日常', 1200, 466),
        OcrItem('【信赖】过去的过去', 1200, 466),
        OcrItem('『信赖』信赖涌现', 1200, 466),
        OcrItem('信赖]缺左括号', 1200, 466),
    )
    assert len(schedule_trust_entries(variants)) == 4


def test_skip_task_name_extracts_quoted_title() -> None:
    assert skip_task_name(trust_observation('skip_modal_A646.json').items) == '传奇的日常'
    assert skip_task_name((OcrItem('是否跳过『过去的过去』的剧情？', 950, 494),)) == '过去的过去'


def test_reward_rows_states_use_ocr_and_claim_pill_image_evidence() -> None:
    a686 = reward_rows(
        trust_observation('rewards_A686.json').items,
        image('T08_reward_claim_pills_A686_absolute.png'),
    )
    assert [row['state'] for row in a686] == ['claimable', 'not_done', 'unknown']
    assert reward_row_claimable(image('T08_reward_claim_pills_A686_absolute.png'), int(a686[0]['y'])) is True

    a691 = reward_rows(
        trust_observation('rewards_A691.json').items,
        image('T09_reward_states_A691_absolute.png'),
    )
    assert [row['state'] for row in a691] == ['not_done', 'not_done', 'unknown']

    b160 = reward_rows(
        trust_observation('rewards_B160.json').items,
        image('T10_reward_states_B160_absolute.png'),
    )
    assert [row['state'] for row in b160] == ['not_done', 'claimed', 'unknown']
    assert reward_row_claimable(image('T10_reward_states_B160_absolute.png'), int(b160[1]['y'])) is False


def test_reward_rows_without_frame_never_mark_candidate_claimable() -> None:
    rows = reward_rows(trust_observation('rewards_A686.json').items)
    assert rows[0]['state'] == 'unknown'


def test_rank_up_toast_overlay_and_existing_toast_kinds() -> None:
    screen, overlays = classify(trust_observation('banner_A656.json'))
    assert screen is QuestScreen.WORLD_PLAIN
    assert overlays.trust_toast_kind == 'rank_up'
    assert overlays.trust_toast('rank_up') is True

    base = trust_observation('banner_A656.json')
    increased = classify(QuestObservation(base.items, (), None, None, '信赖度提升', False))[1]
    greatly = classify(QuestObservation(base.items, (), None, None, '信赖度大幅提升', False))[1]
    assert increased.trust_toast_kind == 'increased'
    assert greatly.trust_toast_kind == 'greatly_increased'


def test_existing_screen_ocr_never_classifies_as_new_trust_screens() -> None:
    existing = (
        'lucia/contacts.json',
        'lucia/dlg01.json',
        'lucia/choice01.json',
        'nangong/contacts_card_kk0.json',
        'nangong/dlg01.json',
        'nangong/dlg04_choice_partner.json',
        'nangong/exit_before.json',
        'nangong/exit_after_exit_click.json',
        'nangong/exit_final.json',
    )
    for relative in existing:
        screen = classify(build_observation(None, old_ocr(relative)))[0]
        assert screen not in NEW_SCREENS, relative

    for fixture in ('story_A636.json', 'contacts_B150.json', 'contacts_B186.json', 'banner_A656.json'):
        screen = classify(trust_observation(fixture))[0]
        assert screen not in NEW_SCREENS, fixture


def test_new_trust_fixtures_do_not_classify_as_old_interactive_screens() -> None:
    fixtures = (
        'pause_menu_B17.json',
        'schedule_A576.json',
        'schedule_B22.json',
        'map_A591.json',
        'skip_modal_A646.json',
        'rewards_A686.json',
        'rewards_A691.json',
        'rewards_B160.json',
        'popup_A689.json',
    )
    for fixture in fixtures:
        screen = classify(trust_observation(fixture))[0]
        assert screen in NEW_SCREENS, fixture
        assert screen not in OLD_INTERACTIVE_SCREENS, fixture


def test_accepted_trust_ui_coordinates_and_no_unresolved_card_constant() -> None:
    assert MENU_BUTTON == (130, 71)
    assert GLOBE_BUTTON == (1718, 709)
    assert PAUSE_INTERKNOT_ICON == (1014, 949)
    assert SCHEDULE_GOTO_ARROW == (227, 916)
    assert MAP_GOTO_BUTTON == (1739, 857)
    assert STORY_MENU_BUTTON == (1727, 123)
    assert SKIP_CONFIRM_BUTTON == (1150, 676)
    assert REWARD_CLAIM_X == 1270
    assert REWARD_CLAIM_Y_OFFSET == 98
    assert REWARD_POPUP_CONFIRM == (978, 776)
    assert TRUST_REWARDS_CLOSE == (1474, 176)


# ---------------------------------------------------------------- NOTICE_POPUP / skip pill (video 2026-12-06)


def test_notice_popup_classified_from_video_ocr() -> None:
    from knock_knock_mac.quest.observer import build_observation

    observation = build_observation(None, trust_ocr('notice_popup_video55.json'))
    assert classify(observation)[0] is QuestScreen.NOTICE_POPUP


def test_notice_body_text_exposed() -> None:
    from knock_knock_mac.quest.screens import notice_body_text
    from knock_knock_mac.quest.observer import build_observation

    observation = build_observation(None, trust_ocr('notice_popup_video55.json'))
    body = notice_body_text(observation.items)
    assert body is not None and '宣传' in body


def test_skip_modal_and_reward_popup_are_not_notice() -> None:
    from knock_knock_mac.quest.observer import build_observation

    for fixture in ('skip_modal_A646.json', 'popup_A689.json'):
        observation = build_observation(None, trust_ocr(fixture))
        assert classify(observation)[0] is not QuestScreen.NOTICE_POPUP, fixture


def test_notice_is_not_other_interactive_screens() -> None:
    from knock_knock_mac.quest.observer import build_observation

    observation = build_observation(None, trust_ocr('notice_popup_video55.json'))
    screen = classify(observation)[0]
    assert screen not in (
        QuestScreen.CARD, QuestScreen.CONTACT_LIST, QuestScreen.DIALOGUE,
        QuestScreen.CHOICE, QuestScreen.REWARD_POPUP, QuestScreen.STORY_SKIP_CONFIRM,
    )


def test_existing_screens_are_not_notice() -> None:
    from knock_knock_mac.quest.observer import build_observation

    for fixture in ('contacts_B150.json', 'contacts_B186.json', 'schedule_A576.json', 'map_A591.json', 'rewards_A686.json', 'banner_A656.json'):
        observation = build_observation(None, trust_ocr(fixture))
        assert classify(observation)[0] is not QuestScreen.NOTICE_POPUP, fixture


def test_held_skip_visible_from_video_ocr() -> None:
    from knock_knock_mac.quest.observer import build_observation
    from knock_knock_mac.quest.screens import held_skip_visible, story_menu_visible

    held = build_observation(None, trust_ocr('skip_held_video43.json'))
    assert held_skip_visible(held.items) is True
    assert held_skip_visible(()) is False
    # A646 modal OCR 里右上角没有 跳过 pill
    modal = build_observation(None, trust_ocr('skip_modal_A646.json'))
    assert held_skip_visible(modal.items) is False
    # story_menu_visible：无 菜单 文本时为 False
    assert story_menu_visible(modal.items) is False


def test_notice_confirm_visible_frame_check() -> None:
    import numpy as np
    from knock_knock_mac.quest.screens import notice_confirm_visible

    img = np.zeros((1080, 1920, 3), dtype=np.uint8)
    assert notice_confirm_visible(img) is False
    img[630:700, 940:1010] = (240, 240, 240)
    assert notice_confirm_visible(img) is True
