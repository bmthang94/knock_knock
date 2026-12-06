"""Trust 日程任务运行器：脚本化画面、点击顺序、失败关闭和 resume。"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from quest_harness import ScriptedGame, black_frame, fake_navigate, frame, rect_around, synth_advance_frame  # noqa: E402

import knock_knock_mac.quest.trust_task as trust_task_module  # noqa: E402
from knock_knock_mac.quest.errors import ReasonCode  # noqa: E402
from knock_knock_mac.quest.focus import FocusState  # noqa: E402
from knock_knock_mac.quest.profile_loader import load_bundled_profiles, load_profile, parse_profile_bytes  # noqa: E402
from knock_knock_mac.quest.profile_schema import ProfileValidationError, validate_profile_data  # noqa: E402
from knock_knock_mac.quest.progress import LockState, QuestProgressStore  # noqa: E402
from knock_knock_mac.quest.runner import QuestConfig  # noqa: E402
from knock_knock_mac.quest.trust_task import TrustTaskRunner  # noqa: E402

PROFILES = load_bundled_profiles()
REMIEL = PROFILES['remiel_until_sea_blue']
OCR_DIR = Path(__file__).parent / 'fixtures' / 'quest' / 'ocr' / 'trust_ui'


def trust_ocr(name: str) -> dict:
    return json.loads((OCR_DIR / name).read_text(encoding='utf-8'))


def make_store(tmp_path: Path) -> QuestProgressStore:
    return QuestProgressStore(tmp_path / 'quest_progress.json')


def card_ocr() -> dict:
    data = copy.deepcopy(trust_ocr('contacts_B186.json'))
    data['ocr_texts'] += [
        {'text': '蕾米埃尔', 'x': 760, 'y': 250, 'width': 100, 'height': 35},
        {'text': '赴约对象', 'x': 1100, 'y': 620, 'width': 100, 'height': 30},
        {'text': '开始邀约同行', 'x': 1100, 'y': 730, 'width': 160, 'height': 35},
    ]
    return data


def scenes() -> dict[str, tuple[object, dict]]:
    empty = {'ocr_texts': []}
    return {
        'world': (black_frame(), trust_ocr('banner_A656.json')),
        'schedule': (frame('T07_schedule_tabs_absolute.png'), trust_ocr('schedule_A576.json')),
        'map': (black_frame(), trust_ocr('map_A591.json')),
        'loading': (black_frame(), empty),
        'dialogue': (synth_advance_frame('trust_story'), trust_ocr('story_A636.json')),
        'skip': (black_frame(), trust_ocr('skip_modal_A646.json')),
        'contacts': (black_frame(), trust_ocr('contacts_B150.json')),
        'card': (black_frame(), trust_ocr('contacts_B186.json')),
        'rewards': (frame('T08_reward_claim_pills_A686_absolute.png'), trust_ocr('rewards_A686.json')),
        'popup': (black_frame(), trust_ocr('popup_A689.json')),
        'rewards_after': (frame('T10_reward_states_B160_absolute.png'), trust_ocr('rewards_B160.json')),
    }


def happy_game() -> ScriptedGame:
    game = ScriptedGame(scenes(), 'world')
    game.add_transition('world', rect_around(1718, 709, 12), 'schedule')
    game.add_transition('schedule', rect_around(227, 916, 18), 'map')
    game.add_transition('map', rect_around(1739, 857, 18), 'loading')
    game.add_timed('loading', 1.0, 'world')
    game.add_transition('world', rect_around(1577, 803, 20), 'dialogue')
    game.add_transition('dialogue', rect_around(1727, 123, 15), 'skip')
    game.add_transition('skip', rect_around(1150, 676, 18), 'loading')
    game.add_transition('world', rect_around(1417, 901, 18), 'contacts')
    game.add_transition('contacts', rect_around(448, 363, 30), 'card')
    game.add_transition('card', rect_around(1475, 496, 18), 'rewards')
    game.add_transition('rewards', rect_around(1270, 450, 18), 'popup')
    game.add_transition('popup', rect_around(978, 776, 18), 'rewards_after')
    game.add_transition('rewards_after', rect_around(1474, 176, 18), 'card')
    game.add_transition('card', rect_around(1581, 157, 30), 'world')
    return game


def make_runner(game: ScriptedGame, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: QuestConfig | None = None) -> TrustTaskRunner:
    monkeypatch.setattr(trust_task_module, 'label_has_arrows', lambda *args: FocusState.ARROWS)
    monkeypatch.setattr(trust_task_module, 'can_click_interact', lambda *args: True)
    return TrustTaskRunner(
        game.ports(), make_store(tmp_path), run_id='trust-test',
        config=config or QuestConfig(poll_s=0.1, loading_timeout_s=3.0), navigate=fake_navigate(),
    )


def test_happy_path_click_sequence_and_completed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    runner = make_runner(game, tmp_path, monkeypatch)
    result = runner.run(REMIEL)
    assert result.status is ReasonCode.COMPLETED
    assert game.clicks == [
        (1718, 709), (227, 916), (1739, 857), (1577, 803), (1727, 123), (1150, 676),
        (1417, 901), (448, 363), (1475, 496), (1270, 450), (978, 776), (1474, 176),
        (1581, 157),
    ]
    assert game.clicks.count((1577, 803)) == 1
    assert game.clicks.count((1727, 123)) == 1


def test_no_trust_entry_stops_without_further_click(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    data = copy.deepcopy(trust_ocr('schedule_A576.json'))
    data['ocr_texts'] = [x for x in data['ocr_texts'] if not x['text'].startswith('[信赖]')]
    game.scenes['schedule'] = (game.scenes['schedule'][0], data)
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.TRUST_TASK_NONE
    assert game.clicks == [(1718, 709)]


def test_two_matching_entries_are_ambiguous_without_click(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    data = copy.deepcopy(trust_ocr('schedule_A576.json'))
    duplicate = copy.deepcopy(next(x for x in data['ocr_texts'] if x['text'].startswith('[信赖]')))
    duplicate['y'] += 100
    data['ocr_texts'].append(duplicate)
    game.scenes['schedule'] = (game.scenes['schedule'][0], data)
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.TRUST_TASK_AMBIGUOUS
    assert game.clicks == [(1718, 709)]


def test_pause_fallback_click_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    game.transitions['world'] = [x for x in game.transitions['world'] if x[1] != 'schedule']
    game.add_transition('world', rect_around(130, 71, 15), 'pause')
    pause = copy.deepcopy(trust_ocr('pause_menu_B17.json'))
    game.scenes['pause'] = (black_frame(), pause)
    game.add_transition('pause', rect_around(1014, 949, 20), 'schedule')
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.COMPLETED
    assert game.clicks[:3] == [(1718, 709), (130, 71), (1014, 949)]


def test_schedule_not_reached_when_both_routes_fail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = ScriptedGame(scenes(), 'world')
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.SCHEDULE_NOT_REACHED
    assert game.clicks == [(1718, 709), (130, 71)]


def test_inactive_schedule_tab_clicked_exactly_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    inactive = frame('T07_schedule_tabs_absolute.png').copy()
    inactive[10:108, 1535:1815] = 0
    game.scenes['schedule'] = (inactive, game.scenes['schedule'][1])

    def activate(x: int, y: int) -> None:
        if abs(x - 1686) <= 5 and abs(y - 64) <= 5:
            game.scenes['schedule'] = (frame('T07_schedule_tabs_absolute.png'), game.scenes['schedule'][1])

    game.on_click = activate
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.COMPLETED
    assert game.clicks.count((1686, 64)) == 1


def test_missing_skip_modal_is_unacknowledged_and_menu_clicked_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    game.transitions['dialogue'] = []
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.UNACKNOWLEDGED_CLICK
    assert game.clicks.count((1727, 123)) == 1
    assert (1150, 676) not in game.clicks


def test_mismatching_skip_name_never_clicks_confirm_or_cancel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    data = copy.deepcopy(trust_ocr('skip_modal_A646.json'))
    for item in data['ocr_texts']:
        if '是否跳过' in item['text']:
            item['text'] = '是否跳过「别的任务」的剧情？'
    game.scenes['skip'] = (game.scenes['skip'][0], data)
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.SKIP_NOT_CONFIRMED
    assert (1150, 676) not in game.clicks
    assert (810, 676) not in game.clicks


def test_black_after_skip_tolerated_and_timeout_bounded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    game.scenes['loading'] = (black_frame(), {'ocr_texts': []})
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.COMPLETED
    assert ReasonCode.WAIT_LOADING in result.warnings

    stuck = happy_game()
    stuck.timed.pop('loading')
    result = make_runner(stuck, tmp_path / 'stuck', monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.TIMEOUT_LOADING


def test_dry_run_sends_no_input(tmp_path: Path) -> None:
    game = happy_game()
    runner = TrustTaskRunner(
        game.ports(), make_store(tmp_path), run_id='dry', config=QuestConfig(dry_run=True), navigate=fake_navigate(),
    )
    assert runner.run(REMIEL).status is ReasonCode.DRY_RUN
    assert game.clicks == []


def seed_in_progress(store: QuestProgressStore, stage: str) -> None:
    task = REMIEL.trust_task
    assert task is not None
    store.mark_pending(REMIEL.character_id, task.event_id, task.title_texts[0])
    store.mark_in_progress(REMIEL.character_id, task.event_id)
    store.checkpoint(REMIEL.character_id, task.event_id, stage, True, True)


def test_resume_from_skipped_world_goes_directly_to_rewards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    # resume 从普通世界开始，只需要 Knock Knock/奖励段转移。
    game.scene = 'world'
    store = make_store(tmp_path)
    seed_in_progress(store, 'skipped')
    monkeypatch.setattr(trust_task_module, 'label_has_arrows', lambda *args: FocusState.ARROWS)
    monkeypatch.setattr(trust_task_module, 'can_click_interact', lambda *args: True)
    runner = TrustTaskRunner(
        game.ports(), store, run_id='resume', config=QuestConfig(poll_s=0.1), navigate=fake_navigate(),
    )
    result = runner.run(REMIEL)
    assert result.status is ReasonCode.COMPLETED
    assert (1718, 709) not in game.clicks
    assert game.clicks[0] == (1417, 901)


def test_completed_record_sends_no_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    store = make_store(tmp_path)
    seed_in_progress(store, 'closed')
    task = REMIEL.trust_task
    assert task is not None
    store.mark_completed(REMIEL.character_id, task.event_id)
    runner = make_runner(game, tmp_path, monkeypatch)
    runner.store = store
    result = runner.run(REMIEL)
    assert result.status is ReasonCode.ALREADY_COMPLETED
    assert game.clicks == []


def test_profile_schema_trust_task_shape() -> None:
    assert REMIEL.trust_task is not None
    assert REMIEL.trust_task.event_id == 'trust_remiel_legend_daily'
    assert load_profile(Path('knock_knock_mac/quest/profiles/remiel_trust_past_of_past.json')).trust_task is not None
    raw = json.loads((Path('knock_knock_mac/quest/profiles/remiel_until_sea_blue.json')).read_text(encoding='utf-8'))
    raw['trust_task']['bad_key'] = 'x'
    with pytest.raises(ProfileValidationError):
        validate_profile_data(raw)
