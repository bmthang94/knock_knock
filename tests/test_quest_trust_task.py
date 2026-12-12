"""Trust 日程任务运行器：脚本化画面、点击顺序、失败关闭和 resume。"""
from __future__ import annotations

import copy
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))

from quest_harness import (  # noqa: E402, F401
    ScriptedGame,
    black_frame,
    cache_build_observation,
    fake_navigate,
    frame,
    rect_around,
    synth_advance_frame,
    synth_choice_frame,
)

import knock_knock_mac.quest.trust_task as trust_task_module  # noqa: E402
from knock_knock_mac.quest.errors import ReasonCode  # noqa: E402
from knock_knock_mac.quest.focus import FocusState  # noqa: E402
from knock_knock_mac.quest.profile_loader import (  # noqa: E402
    load_bundled_profiles,
    load_profile,
)
from knock_knock_mac.quest.profile_schema import (  # noqa: E402
    ProfileValidationError,
    validate_profile_data,
)
from knock_knock_mac.quest.progress import LockState, QuestProgressStore  # noqa: E402
from knock_knock_mac.quest.runner import QuestConfig  # noqa: E402
from knock_knock_mac.quest.trust_task import TrustTaskRunner, _Stop  # noqa: E402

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
        'notice': (notice_frame_image(), trust_ocr('notice_popup_video55.json')),
    }


def notice_frame_image() -> object:
    """通知弹窗帧：黑底 + 按钮区白色文字像素（notice_confirm_visible 的画面证据）。"""
    img = np.zeros((1080, 1920, 3), dtype=np.uint8)
    img[630:700, 940:1010] = (240, 240, 240)
    return img


def happy_game() -> ScriptedGame:
    game = ScriptedGame(scenes(), 'world')
    game.add_transition('world', rect_around(1718, 709, 12), 'schedule')
    game.add_transition('schedule', rect_around(227, 916, 18), 'map')
    game.add_transition('map', rect_around(1739, 857, 18), 'loading')
    game.add_timed('loading', 1.0, 'world')
    game.add_transition('world', rect_around(1577, 803, 20), 'dialogue')
    game.add_transition('dialogue', rect_around(1746, 77, 15), 'skip')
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
        (1718, 709), (227, 916), (1739, 857), (1577, 803), (1746, 77), (1150, 676),
        (1417, 901), (448, 363), (1475, 496), (1270, 450), (978, 776), (1474, 176),
        (1581, 157),
    ]
    assert game.clicks.count((1577, 803)) == 1
    assert game.clicks.count((1746, 77)) == 1
    assert game.holds == [(1746, 77, 1.5)]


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
    assert game.holds == [(1746, 77, 1.5)]
    assert game.clicks.count((1746, 77)) == 1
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


def seed_in_progress(store: QuestProgressStore, stage: str, trust_seen: bool = True) -> None:
    task = REMIEL.trust_task
    assert task is not None
    store.mark_pending(REMIEL.character_id, task.event_id, task.title_texts[0])
    store.mark_in_progress(REMIEL.character_id, task.event_id)
    store.checkpoint(REMIEL.character_id, task.event_id, stage, True, trust_seen)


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

# ---------------------------------------------------------------- 奖励安全路径


def reward_ocr(rows: list[dict[str, object]], claimed_labels: set[str] | None = None) -> dict:
    """合成信赖奖励面板 OCR；x/y 直接是中心点。"""
    claimed_labels = claimed_labels or set()
    items: list[dict[str, object]] = [{'text': '信赖奖励', 'x': 494, 'y': 196}]
    for row in rows:
        label = str(row['label'])
        y = int(row['y'])
        items.append({'text': label, 'x': 700, 'y': y})
        state = 'claimed' if label in claimed_labels else str(row.get('state', 'unknown'))
        if state in ('not_done', 'claimed'):
            items.append({'text': '未完成' if state == 'not_done' else '已领取', 'x': 1262, 'y': y + 100})
    return {'ocr_texts': items}


def reward_frame(claimable_ys: list[int]) -> object:
    """黑底奖励面板；只给指定行画暗底上的亮黄领取块。"""
    img = np.zeros((1080, 1920, 3), dtype=np.uint8)
    for y in claimable_ys:
        img[y + 70:y + 100, 1210:1250] = (0, 220, 255)
    return img


def reward_rows_spec(count: int = 4, state: str = 'unknown', label_prefix: str = '友好') -> list[dict[str, object]]:
    return [
        {'label': f'提升信赖至『{label_prefix}{index}』可领取', 'y': 350 + index * 150, 'state': state, 'claimable': True}
        for index in range(count)
    ]


def install_reward_script(game: ScriptedGame, rows: list[dict[str, object]], *, mark_claimed: bool = True) -> dict[str, object]:
    """把 rewards/popup 两场变成按领取顺序更新的动态奖励面板。"""
    game.transitions['rewards'] = []
    game.transitions['popup'] = []
    game.add_transition('rewards', rect_around(1474, 176, 18), 'card')
    state: dict[str, object] = {'confirmed': 0, 'claimed_labels': set(), 'claim_clicks': []}

    def current_rows() -> tuple[object, dict]:
        claimed = state['claimed_labels']
        assert isinstance(claimed, set)
        claimable = [
            int(row['y']) for row in rows
            if bool(row.get('claimable')) and str(row['label']) not in claimed
        ]
        return reward_frame(claimable), reward_ocr(rows, claimed)

    def refresh() -> None:
        game.scenes['rewards'] = current_rows()

    def on_click(x: int, y: int) -> None:
        if game.scene == 'rewards' and x == 1270:
            clicks = state['claim_clicks']
            assert isinstance(clicks, list)
            clicks.append((x, y))
            game.scene = 'popup'
            game.scene_elapsed = 0.0
        elif game.scene == 'popup' and (x, y) == (978, 776):
            if mark_claimed:
                claimable_rows = [row for row in rows if bool(row.get('claimable'))]
                index = int(state['confirmed'])
                if index < len(claimable_rows):
                    claimed = state['claimed_labels']
                    assert isinstance(claimed, set)
                    claimed.add(str(claimable_rows[index]['label']))
            state['confirmed'] = int(state['confirmed']) + 1
            refresh()
            game.scene = 'rewards'
            game.scene_elapsed = 0.0

    refresh()
    game.on_click = on_click
    return state


def reward_only_game(rows: list[dict[str, object]], *, mark_claimed: bool = True) -> tuple[ScriptedGame, dict[str, object]]:
    game = ScriptedGame({'rewards': (black_frame(), {'ocr_texts': []}), 'popup': (black_frame(), trust_ocr('popup_A689.json'))}, 'rewards')
    state = install_reward_script(game, rows, mark_claimed=mark_claimed)
    return game, state


def direct_reward_runner(game: ScriptedGame, tmp_path: Path) -> TrustTaskRunner:
    return TrustTaskRunner(
        game.ports(), make_store(tmp_path), run_id='reward-direct',
        config=QuestConfig(poll_s=0.05, loading_timeout_s=2.0), navigate=fake_navigate(),
    )


def test_reward_claiming_stops_after_three_of_four_claimable_rows(tmp_path: Path) -> None:
    game, state = reward_only_game(reward_rows_spec(4))
    runner = direct_reward_runner(game, tmp_path)
    look, claims, rows = runner._claim_rewards(REMIEL, 'event', runner._look())
    assert claims == 3
    assert state['claim_clicks'] == [(1270, 448), (1270, 598), (1270, 748)]
    assert (1270, 898) not in game.clicks
    assert game.clicks.count((978, 776)) == 3


def test_reward_row_still_claimable_after_confirm_stops_without_more_claims(tmp_path: Path) -> None:
    game, state = reward_only_game(reward_rows_spec(2), mark_claimed=False)
    runner = direct_reward_runner(game, tmp_path)
    with pytest.raises(_Stop) as caught:
        runner._claim_rewards(REMIEL, 'event', runner._look())
    assert caught.value.code is ReasonCode.UNACKNOWLEDGED_CLICK
    assert state['claim_clicks'] == [(1270, 448)]
    assert game.clicks.count((978, 776)) == 1


def test_reward_label_mismatch_is_not_clicked_and_warns(tmp_path: Path) -> None:
    rows = [{'label': '提升信赖至『信赖』可领取', 'y': 350, 'state': 'unknown', 'claimable': True}]
    game, state = reward_only_game(rows)
    task = replace(REMIEL.trust_task, reward_labels=('友好',))
    profile = replace(REMIEL, trust_task=task)
    runner = direct_reward_runner(game, tmp_path)
    _look, claims, _rows = runner._claim_rewards(profile, 'event', runner._look())
    assert claims == 0
    assert state['claim_clicks'] == []
    assert ReasonCode.REWARD_LABEL_MISMATCH in runner.warnings


def test_reward_states_not_done_claimed_unknown_are_never_clicked(tmp_path: Path) -> None:
    rows = [
        {'label': '提升信赖至『友好』可领取', 'y': 350, 'state': 'not_done', 'claimable': False},
        {'label': '提升信赖至『亲近』可领取', 'y': 500, 'state': 'claimed', 'claimable': False},
        {'label': '提升信赖至『信赖』可领取', 'y': 650, 'state': 'unknown', 'claimable': False},
        {'label': '提升信赖至『友好2』可领取', 'y': 800, 'state': 'unknown', 'claimable': True},
    ]
    game, state = reward_only_game(rows)
    runner = direct_reward_runner(game, tmp_path)
    _look, claims, _rows = runner._claim_rewards(REMIEL, 'event', runner._look())
    assert claims == 1
    assert state['claim_clicks'] == [(1270, 898)]
    assert game.clicks.count((978, 776)) == 1


def resume_reward_game(rows: list[dict[str, object]], *, mark_claimed: bool = True) -> ScriptedGame:
    game = happy_game()
    install_reward_script(game, rows, mark_claimed=mark_claimed)
    return game


def run_resumed_rewards(game: ScriptedGame, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, trust_seen: bool, profile=REMIEL):
    store = make_store(tmp_path)
    seed_in_progress(store, 'skipped', trust_seen)
    monkeypatch.setattr(trust_task_module, 'label_has_arrows', lambda *args: FocusState.ARROWS)
    monkeypatch.setattr(trust_task_module, 'can_click_interact', lambda *args: True)
    runner = TrustTaskRunner(game.ports(), store, run_id='resume-rewards', config=QuestConfig(poll_s=0.05), navigate=fake_navigate())
    return runner.run(profile)


def test_completion_rule_no_claims_but_only_claimed_or_not_done_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [
        {'label': '提升信赖至『信赖』可领取', 'y': 350, 'state': 'not_done', 'claimable': False},
        {'label': '提升信赖至『友好』可领取', 'y': 500, 'state': 'claimed', 'claimable': False},
    ]
    result = run_resumed_rewards(resume_reward_game(rows), tmp_path, monkeypatch, trust_seen=True)
    assert result.status is ReasonCode.COMPLETED


def test_completion_rule_rank_up_true_but_claimable_row_remains_is_pending(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [{'label': '提升信赖至『信赖』可领取', 'y': 350, 'state': 'unknown', 'claimable': True}]
    task = replace(REMIEL.trust_task, reward_labels=('友好',))
    profile = replace(REMIEL, trust_task=task)
    result = run_resumed_rewards(resume_reward_game(rows), tmp_path, monkeypatch, trust_seen=True, profile=profile)
    assert result.status is ReasonCode.PENDING_VERIFY
    assert ReasonCode.REWARD_LABEL_MISMATCH in result.warnings


def test_completion_rule_rank_up_false_with_confirmed_claim_is_pending(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [{'label': '提升信赖至『友好』可领取', 'y': 350, 'state': 'unknown', 'claimable': True}]
    result = run_resumed_rewards(resume_reward_game(rows), tmp_path, monkeypatch, trust_seen=False)
    assert result.status is ReasonCode.PENDING_VERIFY


# ---------------------------------------------------------------- CHOICE 与幂等点击


def choice_scene() -> tuple[object, dict]:
    return synth_choice_frame('trust_choice', (564, 662)), {'ocr_texts': [
        {'text': '啊?我明明特意提前赶到的', 'x': 1570, 'y': 562},
        {'text': '抱歉，可能时间显示有问题', 'x': 1570, 'y': 662},
        {'text': '蕾米埃尔', 'x': 959, 'y': 748},
        {'text': '竟然把同伴晾在港口吹海风，不合格！', 'x': 952, 'y': 888},
    ]}


def test_choice_during_arrive_stable_reads_stops_without_interact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = ScriptedGame({'choice': choice_scene()}, 'choice')
    runner = make_runner(game, tmp_path, monkeypatch)
    with pytest.raises(_Stop) as caught:
        runner._arrive(REMIEL, 'event')
    assert caught.value.code is ReasonCode.UNKNOWN_CHOICE
    assert game.clicks == []


def test_choice_right_after_interact_stops_before_story_menu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    game.scenes['choice'] = choice_scene()
    game.transitions['world'] = [
        (rect, 'choice' if target == 'dialogue' else target)
        for rect, target in game.transitions['world']
    ]
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.UNKNOWN_CHOICE
    assert game.clicks.count((1577, 803)) == 1
    assert (1727, 123) not in game.clicks


def test_choice_before_skip_menu_never_clicks_menu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = ScriptedGame({'choice': choice_scene()}, 'choice')
    runner = make_runner(game, tmp_path, monkeypatch)
    look = runner._look()
    with pytest.raises(_Stop) as caught:
        runner._skip_story(REMIEL, 'event', look)
    assert caught.value.code is ReasonCode.UNKNOWN_CHOICE
    assert game.clicks == []


def test_choice_after_story_menu_stops_before_skip_confirm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    game.scenes['choice'] = choice_scene()
    game.transitions['dialogue'] = [(rect, 'choice') for rect, _target in game.transitions['dialogue']]
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.UNKNOWN_CHOICE
    assert game.holds == [(1746, 77, 1.5)]
    assert (1150, 676) not in game.clicks


def test_interact_is_clicked_exactly_once_when_no_dialogue_appears(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    game.transitions['world'] = [
        (rect, target) for rect, target in game.transitions['world'] if target != 'dialogue'
    ]
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.INTERACT_NO_EFFECT
    assert game.clicks.count((1577, 803)) == 1


# ---------------------------------------------------------------- Knock Knock 关闭


def close_game(card_items: list[dict[str, object]]) -> ScriptedGame:
    card = copy.deepcopy(trust_ocr('contacts_B186.json'))
    card['ocr_texts'] = [item for item in card['ocr_texts'] if item['text'] != 'X'] + card_items
    game = ScriptedGame({
        'rewards': (frame('T08_reward_claim_pills_A686_absolute.png'), trust_ocr('rewards_A686.json')),
        'card': (black_frame(), card),
        'world': (black_frame(), trust_ocr('banner_A656.json')),
    }, 'rewards')
    game.add_transition('rewards', rect_around(1474, 176, 18), 'card')
    game.add_transition('card', rect_around(1581, 157, 35), 'world')
    return game


def test_card_header_x_is_clicked_exactly_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from knock_knock_mac.quest.screens import QuestScreen

    game = close_game([{'text': 'X', 'x': 1560, 'y': 133, 'width': 46, 'height': 47}])
    expectations = []
    real_gated_click = trust_task_module.gated_click

    def spy_gated_click(ports, expectation, x, y, wait=0.0):
        expectations.append((expectation.screen, x, y))
        return real_gated_click(ports, expectation, x, y, wait)

    monkeypatch.setattr(trust_task_module, 'gated_click', spy_gated_click)
    runner = direct_reward_runner(game, tmp_path)
    runner._close_rewards(runner._look())
    assert game.clicks == [(1474, 176), (1583, 156)]
    assert expectations[-1] == (QuestScreen.CARD, 1583, 156)
    assert len(game.clicks) == 2


@pytest.mark.parametrize('item', [
    {'text': 'X', 'x': 1300, 'y': 133, 'width': 46, 'height': 47},
    {'text': 'X', 'x': 1560, 'y': 300, 'width': 46, 'height': 47},
])
def test_fake_x_outside_card_header_zone_is_ignored(tmp_path: Path, item: dict[str, object]) -> None:
    game = close_game([item])
    runner = direct_reward_runner(game, tmp_path)
    with pytest.raises(_Stop) as caught:
        runner._close_rewards(runner._look())
    assert caught.value.code is ReasonCode.UNEXPECTED_SCREEN
    assert game.clicks == [(1474, 176)]


def test_missing_card_header_x_stops_without_close_click(tmp_path: Path) -> None:
    game = close_game([])
    runner = direct_reward_runner(game, tmp_path)
    with pytest.raises(_Stop) as caught:
        runner._close_rewards(runner._look())
    assert caught.value.code is ReasonCode.UNEXPECTED_SCREEN
    assert game.clicks == [(1474, 176)]


# ---------------------------------------------------------------- 真实剧情箭头画面


def test_real_story_arrow_crop_makes_a636_dialogue() -> None:
    from knock_knock_mac.quest.observer import build_observation
    from knock_knock_mac.quest.screens import QuestScreen, classify

    observation = build_observation(frame('T11_story_continue_arrow_absolute.png'), trust_ocr('story_A636.json'))
    assert observation.continue_arrow == (1536, 975)
    assert classify(observation)[0] is QuestScreen.DIALOGUE


def test_a636_ocr_without_story_arrow_pixels_is_not_dialogue() -> None:
    from knock_knock_mac.quest.observer import build_observation
    from knock_knock_mac.quest.screens import QuestScreen, classify

    observation = build_observation(black_frame(), trust_ocr('story_A636.json'))
    assert observation.continue_arrow is None
    assert classify(observation)[0] is not QuestScreen.DIALOGUE


# ---------------------------------------------------------------- 按住跳过 / 通知弹窗（12 follow-up B）


def dialogue_variant(name: str) -> dict:
    """剧情 OCR 变体：改一行文本，代表跳过一段后的新剧情。"""
    data = copy.deepcopy(trust_ocr('story_A636.json'))
    data['ocr_texts'].append({'text': f'变体{name}', 'x': 900, 'y': 600, 'width': 120, 'height': 30})
    return data


def segment_game() -> ScriptedGame:
    """视频流程：按住 → 黑帧 → 新一段剧情 → 再按住 → 跳过确认框。"""
    game = happy_game()
    game.scenes['dialogue2'] = (synth_advance_frame('trust_story'), dialogue_variant('二段'))
    game.transitions['dialogue'] = [(rect_around(1746, 77, 15), 'loadinga')]
    game.scenes['loadinga'] = (black_frame(), {'ocr_texts': []})
    game.timed['loadinga'] = (0.5, 'dialogue2')
    game.add_transition('dialogue2', rect_around(1746, 77, 15), 'skip')
    # 确认后走另一条 loading 通道回世界
    game.transitions['skip'] = [(rect_around(1150, 676, 18), 'loading2')]
    game.scenes['loading2'] = (black_frame(), {'ocr_texts': []})
    game.timed['loading2'] = (0.5, 'world')
    return game


def test_hold_segment_then_hold_then_modal_like_video(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = segment_game()
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.COMPLETED
    assert game.holds == [(1746, 77, 1.5), (1746, 77, 1.5)]
    assert game.clicks.count((1150, 676)) == 1


def test_fifth_hold_never_sent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """每段按住都「生效」（黑帧转场），但永远不出确认框：最多 4 次按住。"""
    game = happy_game()
    game.scenes['d2'] = (synth_advance_frame('trust_story'), dialogue_variant('2'))
    game.scenes['d3'] = (synth_advance_frame('trust_story'), dialogue_variant('3'))
    game.scenes['d4'] = (synth_advance_frame('trust_story'), dialogue_variant('4'))
    game.scenes['blackhole'] = (black_frame(), {'ocr_texts': []})
    game.transitions['dialogue'] = [(rect_around(1746, 77, 15), 'blackhole')]
    game.timed['blackhole'] = (0.4, 'd2')
    game.add_transition('d2', rect_around(1746, 77, 15), 'blackhole2')
    game.scenes['blackhole2'] = (black_frame(), {'ocr_texts': []})
    game.timed['blackhole2'] = (0.4, 'd3')
    game.add_transition('d3', rect_around(1746, 77, 15), 'blackhole3')
    game.scenes['blackhole3'] = (black_frame(), {'ocr_texts': []})
    game.timed['blackhole3'] = (0.4, 'd4')
    game.add_transition('d4', rect_around(1746, 77, 15), 'blackhole4')
    game.scenes['blackhole4'] = (black_frame(), {'ocr_texts': []})
    game.timed['blackhole4'] = (0.4, 'd4')
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.UNACKNOWLEDGED_CLICK
    assert len(game.holds) == 4


def test_missing_hold_port_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = happy_game()
    monkeypatch.setattr(trust_task_module, 'label_has_arrows', lambda *args: FocusState.ARROWS)
    monkeypatch.setattr(trust_task_module, 'can_click_interact', lambda *args: True)
    ports = game.ports()
    object.__setattr__(ports, 'hold', None)
    runner = TrustTaskRunner(
        ports, make_store(tmp_path), run_id='trust-test',
        config=QuestConfig(poll_s=0.1, loading_timeout_s=3.0), navigate=fake_navigate(),
    )
    result = runner.run(REMIEL)
    assert result.status is ReasonCode.INPUT_FAILED
    assert (1746, 77) not in game.clicks
    assert (1150, 676) not in game.clicks


def notice_after_world_game() -> ScriptedGame:
    """跳过确认后：世界 → 通知弹窗 → 点掉 → 继续领奖。"""
    game = happy_game()
    game.scenes['world2'] = (black_frame(), trust_ocr('banner_A656.json'))
    game.transitions['skip'] = [(rect_around(1150, 676, 18), 'loadingx')]
    game.scenes['loadingx'] = (black_frame(), {'ocr_texts': []})
    game.timed['loadingx'] = (0.5, 'world2')
    game.timed['world2'] = (0.4, 'notice')
    game.add_transition('notice', rect_around(982, 665, 30), 'world')
    return game


def test_notice_after_world_closed_once_then_rewards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = notice_after_world_game()
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.COMPLETED
    assert game.clicks.count((982, 665)) == 1


def test_notice_still_present_after_click_stops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    game = notice_after_world_game()
    game.transitions['notice'] = []
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.UNACKNOWLEDGED_CLICK
    assert game.clicks.count((982, 665)) == 1
    assert (1417, 901) not in game.clicks


def test_notice_at_rewards_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """resume 直接落在通知弹窗上：点掉后继续领奖流程。"""
    game = notice_after_world_game()
    game.scene = 'notice'
    store = make_store(tmp_path)
    store.mark_pending(REMIEL.character_id, REMIEL.trust_task.event_id, REMIEL.trust_task.title_texts[0])
    store.mark_in_progress(REMIEL.character_id, REMIEL.trust_task.event_id)
    store.checkpoint(REMIEL.character_id, REMIEL.trust_task.event_id, 'skipped', True, True)
    monkeypatch.setattr(trust_task_module, 'label_has_arrows', lambda *args: FocusState.ARROWS)
    monkeypatch.setattr(trust_task_module, 'can_click_interact', lambda *args: True)
    runner = TrustTaskRunner(
        game.ports(), store, run_id='trust-test',
        config=QuestConfig(poll_s=0.1, loading_timeout_s=3.0), navigate=fake_navigate(),
    )
    result = runner.run(REMIEL)
    assert game.clicks.count((982, 665)) == 1
    assert result.status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)
    assert (1718, 709) not in game.clicks


# ---------------------------------------------------------------- No writes for missing tasks and monotonic stages


def _none_game() -> ScriptedGame:
    game = happy_game()
    data = copy.deepcopy(trust_ocr('schedule_A576.json'))
    data['ocr_texts'] = [x for x in data['ocr_texts'] if not x['text'].startswith('[信赖]')]
    game.scenes['schedule'] = (game.scenes['schedule'][0], data)
    return game


def test_none_with_goto_done_record_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """None with goto done record writes nothing."""
    game = _none_game()
    store = make_store(tmp_path)
    store.mark_pending(REMIEL.character_id, REMIEL.trust_task.event_id, REMIEL.trust_task.title_texts[0])
    store.mark_in_progress(REMIEL.character_id, REMIEL.trust_task.event_id)
    store.checkpoint(REMIEL.character_id, REMIEL.trust_task.event_id, 'goto_done', False, False)
    before = store.get(REMIEL.character_id, REMIEL.trust_task.event_id)
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.TRUST_TASK_NONE
    after = store.get(REMIEL.character_id, REMIEL.trust_task.event_id)
    assert after.stage == 'goto_done' and after.state is LockState.IN_PROGRESS
    assert after == before


def test_none_without_record_creates_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """None without record creates nothing."""
    game = _none_game()
    store = make_store(tmp_path)
    result = make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert result.status is ReasonCode.TRUST_TASK_NONE
    assert store.get(REMIEL.character_id, REMIEL.trust_task.event_id) is None


def test_store_stage_monotonic(tmp_path: Path) -> None:
    """Store stage monotonic."""
    store = make_store(tmp_path)
    store.mark_pending(REMIEL.character_id, 'e1', 't')
    store.mark_in_progress(REMIEL.character_id, 'e1')
    store.checkpoint(REMIEL.character_id, 'e1', 'goto_done', True, False)
    store.checkpoint(REMIEL.character_id, 'e1', 'schedule_opened', False, False)  # Ignore the backward checkpoint
    rec = store.get(REMIEL.character_id, 'e1')
    assert rec.stage == 'goto_done' and rec.main_done is True
    store.checkpoint(REMIEL.character_id, 'e1', 'arrived', True, False)  # Accept the forward checkpoint
    assert store.get(REMIEL.character_id, 'e1').stage == 'arrived'
    store.checkpoint(REMIEL.character_id, 'e1', 'goto_done', False, True)  # Do not change flags on a backward checkpoint
    rec = store.get(REMIEL.character_id, 'e1')
    assert rec.stage == 'arrived' and rec.trust_seen is False


def test_none_never_reopens_closed_done(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """None never reopens closed done."""
    game = _none_game()
    store = make_store(tmp_path)
    store.mark_pending(REMIEL.character_id, REMIEL.trust_task.event_id, REMIEL.trust_task.title_texts[0])
    store.mark_in_progress(REMIEL.character_id, REMIEL.trust_task.event_id)
    store.mark_completed(REMIEL.character_id, REMIEL.trust_task.event_id)
    store.close_done(REMIEL.trust_task.title_texts[0])
    assert store.get(REMIEL.character_id, REMIEL.trust_task.event_id).state is LockState.CLOSED_DONE
    make_runner(game, tmp_path, monkeypatch).run(REMIEL)
    assert store.get(REMIEL.character_id, REMIEL.trust_task.event_id).state is LockState.CLOSED_DONE
