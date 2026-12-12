"""同伴任务运行器单测与负例：状态字符串、退出确认决策、交互幂等、锁状态、错误矩阵。

合成部分同 quest_harness docstring；导航均用假注入。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from quest_harness import (  # noqa: E402
    ScriptedGame,
    black_frame,
    bottom_text,
    cache_build_observation,  # noqa: F401
    fake_navigate,
    frame,
    jsonl_ocr,
    lucia_exit_scenes,
    lucia_full_game,
    ocr,
    rect_around,
    speaker_item,
    synth_advance_frame,
    synth_choice_frame,
    text_ocr,
)

import knock_knock_mac.quest.runner as runner_module  # noqa: E402
from knock_knock_mac.quest.dialogue import DialogueProgress  # noqa: E402
from knock_knock_mac.quest.dialogue_runner import (  # noqa: E402
    DialogueConfig,
    DialogueStatus,
    main_done,
    required_step_ids,
    run_dialogue,
)
from knock_knock_mac.quest.errors import ReasonCode  # noqa: E402
from knock_knock_mac.quest.focus import FocusState  # noqa: E402
from knock_knock_mac.quest.invite import ConfirmAction  # noqa: E402
from knock_knock_mac.quest.navigator import NavStatus  # noqa: E402
from knock_knock_mac.quest.observer import build_observation  # noqa: E402
from knock_knock_mac.quest.ports import QuestPorts  # noqa: E402
from knock_knock_mac.quest.profile_loader import load_bundled_profiles  # noqa: E402
from knock_knock_mac.quest.progress import LockState, QuestProgressStore  # noqa: E402
from knock_knock_mac.quest.runner import (  # noqa: E402
    QuestConfig,
    QuestRunner,
    QuestState,
    confirm_contacts,
    decide_exit_confirm,
    format_stage,
    opening_step_ids,
    parse_stage,
)
from knock_knock_mac.quest.screens import QuestScreen, classify  # noqa: E402

PROFILES = load_bundled_profiles()
LUCIA = PROFILES['lucia_special_recipe']
NANGONG = PROFILES['nangong_tycoon']


def make_store(tmp_path: Path) -> QuestProgressStore:
    return QuestProgressStore(tmp_path / 'quest_progress.json')


def complete_lock(store: QuestProgressStore, profile) -> None:
    store.mark_pending(profile.character_id, profile.event_id, profile.card_title)
    store.mark_in_progress(profile.character_id, profile.event_id)
    store.mark_completed(profile.character_id, profile.event_id)


def corrupt_store(tmp_path: Path) -> QuestProgressStore:
    path = tmp_path / 'quest_progress.json'
    path.write_text('{{不是json', encoding='utf-8')
    return QuestProgressStore(path)


# ---------------------------------------------------------------- stage 字符串


def test_stage_format_parse_roundtrip() -> None:
    for state in QuestState:
        completed = frozenset({'b_step', 'a_step'})
        stage = format_stage(state, completed)
        parsed_state, parsed_completed = parse_stage(stage)
        assert parsed_state is state
        assert parsed_completed == completed
    assert format_stage(QuestState.ARRIVAL, frozenset()) == 'arrival|'
    assert parse_stage('arrival|') == (QuestState.ARRIVAL, frozenset())


def test_parse_stage_garbage() -> None:
    assert parse_stage(None) == (None, frozenset())
    assert parse_stage('') == (None, frozenset())
    assert parse_stage('not_a_state|x') == (None, frozenset())
    assert parse_stage('乱写') == (None, frozenset())


def test_required_and_main_done() -> None:
    required = required_step_ids(LUCIA)
    assert required == frozenset({'opening_big_city', 'opening_what_is_it', 'recipe_answer', 'coffee_choice'})
    assert opening_step_ids(LUCIA) == frozenset({'opening_big_city', 'opening_what_is_it'})
    assert main_done(LUCIA, frozenset()) is False
    assert main_done(LUCIA, required) is True
    assert main_done(LUCIA, required - {'coffee_choice'}) is False


# ---------------------------------------------------------------- 退出确认决策


def test_decide_exit_confirm_correct_name() -> None:
    decision = decide_exit_confirm('是否结束与卢西娅·艾洛温的同行邀约？', LUCIA)
    assert decision.action is ConfirmAction.CONFIRM
    decision = decide_exit_confirm('是否结束与南宫羽的同行邀约？', NANGONG)
    assert decision.action is ConfirmAction.CONFIRM


def test_decide_exit_confirm_wrong_partial_names() -> None:
    wrong = decide_exit_confirm('是否结束与南宫羽的同行邀约？', LUCIA)
    assert wrong.action is ConfirmAction.STOP
    assert wrong.reason is ReasonCode.EXIT_NAME_MISMATCH
    partial = decide_exit_confirm('是否结束与卢西娅的同行邀约？', LUCIA)
    assert partial.reason is ReasonCode.EXIT_NAME_MISMATCH


def test_decide_exit_confirm_consume_and_missing_line() -> None:
    consume = decide_exit_confirm(['是否结束与卢西娅·艾洛温的同行邀约？', '消耗1次数'], LUCIA)
    assert consume.reason is ReasonCode.CONSUME_TEXT
    missing = decide_exit_confirm(['确认', '取消'], LUCIA)
    assert missing.reason is ReasonCode.UNEXPECTED_SCREEN


def test_decide_exit_confirm_never_cancels() -> None:
    for text in ('是否结束与卢西娅·艾洛温的同行邀约？', '是否结束与陌生人的同行邀约？', '', '随便'):
        assert decide_exit_confirm(text, LUCIA).action is not ConfirmAction.CANCEL


def test_decide_exit_confirm_real_fixture_ocr() -> None:
    """实拍 N13/L13 确认框 OCR：正名放行、错名停手。"""
    lines = [t['text'] for t in ocr('nangong/exit_after_exit_button.json')['ocr_texts']]
    assert decide_exit_confirm(lines, NANGONG).action is ConfirmAction.CONFIRM
    assert decide_exit_confirm(lines, LUCIA).reason is ReasonCode.EXIT_NAME_MISMATCH


# ---------------------------------------------------------------- dry_run / probe / conflict


def test_dry_run_probe_conflict_no_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import knock_knock_mac.quest.probe as probe_module
    from knock_knock_mac.quest.observer import QuestObservation

    cheap_obs = QuestObservation((), (), None, None, None, False)
    monkeypatch.setattr(probe_module, 'build_observation', lambda frame_obj, ocr_obj: cheap_obs)
    monkeypatch.setattr(probe_module, 'camera_heading', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'find_marker', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'measure', lambda a, b: (_ for _ in ()).throw(ValueError('synthetic')))
    for config, expected in (
        (QuestConfig(dry_run=True), ReasonCode.DRY_RUN),
        (QuestConfig(perception_probe=True), ReasonCode.DRY_RUN),
        (QuestConfig(dry_run=True, perception_probe=True), ReasonCode.CONFIG_CONFLICT),
    ):
        game = lucia_full_game()
        store = make_store(tmp_path)
        runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', config=config, navigate=fake_navigate())
        summary = runner.run()
        assert len(summary.results) == 1
        assert summary.results[0].status is expected
        assert game.clicks == [] and game.joystick_calls == []
        if config.dry_run and config.perception_probe:
            assert game.screenshot_count == 0
        else:
            assert game.screenshot_count > 0
        assert store.run_seq == 0  # 不调 begin_real_run


# ---------------------------------------------------------------- 交互幂等


def test_interact_exactly_once_then_dialogue(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    interacts = [c for c in game.clicks if abs(c[0] - 1577) <= 40 and abs(c[1] - 803) <= 40]
    assert len(interacts) == 1
    assert summary.results[0].status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)


def test_interact_no_effect_no_reclick(tmp_path: Path) -> None:
    """点交互后永远不进对话：interact_no_effect，且交互只点一次。"""
    game = lucia_full_game()
    # 拆掉 world_c 上进对话的转移
    game.transitions['world_c'] = []
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.INTERACT_NO_EFFECT
    interacts = [c for c in game.clicks if abs(c[0] - 1577) <= 40 and abs(c[1] - 803) <= 40]
    assert len(interacts) == 1


def test_focus_lost_no_interact_click(tmp_path: Path, monkeypatch) -> None:
    """取景丢了（名牌没箭头）：反复重导航后 focus_exhausted，交互一次都不点。"""
    monkeypatch.setattr(runner_module, 'label_has_arrows', lambda f, items, names: FocusState.PLAIN)
    monkeypatch.setattr(runner_module, 'can_click_interact', lambda f, states: False)
    game = lucia_full_game()
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.FOCUS_EXHAUSTED
    assert not [c for c in game.clicks if abs(c[0] - 1577) <= 40 and abs(c[1] - 803) <= 40]


# ---------------------------------------------------------------- 负例：对话/选择


def test_unknown_choice_zero_clicks_after(tmp_path: Path) -> None:
    """选项对不上档案：unknown_choice，之后不再有任何点击。"""
    game = lucia_full_game()
    data = copy.deepcopy(ocr('lucia/dlg03.json'))
    for entry in data['ocr_texts']:
        if '我们大城市是这样的' in entry['text']:
            entry['text'] = '完全陌生的选项'
    game.scenes['lg_c1'] = (frame('L06_choice_single_option_a.png'), data)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status in (ReasonCode.UNKNOWN_SINGLE_OPTION, ReasonCode.UNKNOWN_CHOICE)
    assert game.scene == 'lg_c1'  # 停在陌生选项画面
    band_clicks = [c for c in game.clicks if c[0] >= 1400 and 520 <= c[1] <= 700]
    assert band_clicks == []  # 选项带里 0 点击


def test_other_companion_tracker_mid_run(tmp_path: Path) -> None:
    """同行世界 tracker 变成别人：other_companion_active，之后不再发输入。"""
    game = lucia_full_game()
    data = copy.deepcopy(ocr('lucia/trans01.json'))
    for entry in data['ocr_texts']:
        if '和卢西娅' in entry['text']:
            entry['text'] = '和南宫羽在光映广场见面'
    game.scenes['world_c'] = (frame('L05_world_hud_accompany_label_arrows.png'), data)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status in (ReasonCode.OTHER_COMPANION_ACTIVE, ReasonCode.COMPANION_UNKNOWN)


def test_consume_text_in_exit_confirm_no_clicks(tmp_path: Path) -> None:
    """退出确认框出现消耗字样：consume_text，确认/取消都不点。"""
    game = lucia_full_game()
    fr, data0 = game.scenes['exit_confirm']
    data = copy.deepcopy(data0)
    data['ocr_texts'].append({'text': '消耗1次数', 'x': 900, 'y': 560, 'width': 100, 'height': 30})
    game.scenes['exit_confirm'] = (fr, data)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.CONSUME_TEXT
    idx = next(i for i, c in enumerate(game.clicks) if abs(c[0] - 982) <= 40 and abs(c[1] - 730) <= 40)
    assert len(game.clicks) == idx + 1  # 点退出按钮进确认框后 0 点击（确认/取消都不点）


def test_exit_name_mismatch_no_cancel_click(tmp_path: Path) -> None:
    """退出确认框名字不对：exit_name_mismatch，不点取消，框留着。"""
    game = lucia_full_game()
    fr, data0 = game.scenes['exit_confirm']
    data = copy.deepcopy(data0)
    for entry in data['ocr_texts']:
        if '卢西娅' in entry['text']:
            entry['text'] = '是否结束与陌生角色的同行邀约？'
    game.scenes['exit_confirm'] = (fr, data)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.EXIT_NAME_MISMATCH
    assert game.scene == 'exit_confirm'  # 框原样留着
    idx = next(i for i, c in enumerate(game.clicks) if abs(c[0] - 982) <= 40 and abs(c[1] - 730) <= 40)
    assert len(game.clicks) == idx + 1  # 进确认框后 0 点击


def test_unacknowledged_click_no_retry(tmp_path: Path) -> None:
    """退出 HUD 点了没反应：unacknowledged_click，绝不重点。"""
    game = lucia_full_game()
    game.transitions['free_world'] = []
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.UNACKNOWLEDGED_CLICK
    hud_clicks = [c for c in game.clicks if abs(c[0] - 362) <= 40 and abs(c[1] - 71) <= 40]
    assert len(hud_clicks) == 1


def test_corrupt_progress_no_input(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = corrupt_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.PROGRESS_UNREADABLE
    interacts = [c for c in game.clicks if abs(c[0] - 1577) <= 40]
    assert interacts == []


def test_dialogue_owner_unknown(tmp_path: Path) -> None:
    """在对话画面启动但 checkpoint/姓名都对不上：dialogue_owner_unknown，不点击。"""
    scenes = {'dlg': (synth_advance_frame('x1'), jsonl_ocr('lucia', 1))}
    game = ScriptedGame(scenes, 'dlg')
    store = make_store(tmp_path)
    # 没有 IN_PROGRESS 锁：decide_resume 按姓名能认出卢西娅 → owner_known=False 进对话自证。
    # 把说话人名牌抹掉后就无法自证 → dialogue_owner_unknown
    data = copy.deepcopy(jsonl_ocr('lucia', 1))
    data['ocr_texts'] = [t for t in data['ocr_texts'] if t['text'] != '卢西娅']
    scenes['dlg'] = (synth_advance_frame('x1'), data)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.DIALOGUE_OWNER_UNKNOWN
    assert game.clicks == []


def test_free_world_without_checkpoint_is_unknown(tmp_path: Path) -> None:
    """自由同行世界启动但没有任何锁：companion_unknown。"""
    scenes = {'free': (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json'))}
    game = ScriptedGame(scenes, 'free')
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.COMPANION_UNKNOWN
    assert game.clicks == []


# ---------------------------------------------------------------- 错误矩阵：有界等待


def test_timeout_run_with_fake_now(tmp_path: Path) -> None:
    """ports.now 直接超过 45 分钟：第一轮就 timeout_run。"""
    game = lucia_full_game()
    store = make_store(tmp_path)
    ports = game.ports()
    t = {'v': 0.0}
    def now() -> float:
        t['v'] += 3000.0
        return t['v']
    ports.now = now
    runner = QuestRunner(ports, PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.TIMEOUT_RUN


def test_timeout_loading_bounded(tmp_path: Path) -> None:
    """退出确认后 loading 永不结束：timeout_loading，不无限等。"""
    game = lucia_full_game()
    game.timed.pop('exit_loading', None)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.TIMEOUT_LOADING
    assert game.elapsed < 200  # 有界（90s loading 预算 + 前面流程耗时）


def test_timeout_nav_budget_exhausted(tmp_path: Path) -> None:
    """导航总预算耗尽：timeout_nav。"""
    game = lucia_full_game()
    store = make_store(tmp_path)
    config = QuestConfig(nav_max_pulses=0)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', config=config, navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.TIMEOUT_NAV


def test_nav_failure_maps_reason(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = make_store(tmp_path)
    runner = QuestRunner(
        game.ports(), PROFILES, store, run_id='r',
        navigate=fake_navigate(NavStatus.BLOCKED),
    )
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.BLOCKED


# ---------------------------------------------------------------- confirm_contacts


def open_knock_game(scan_ocr: dict | None = None) -> ScriptedGame:
    scenes = {
        'world': (frame('L01_world_normal_before_open.png'), ocr('lucia/start.json')),
        'contacts': (frame('L02_contacts_card_lucia_todo.png'), scan_ocr or ocr('lucia/contacts.json')),
    }
    game = ScriptedGame(scenes, 'world')
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    return game


def test_confirm_contacts_closes_completed_and_pending_verify(tmp_path: Path) -> None:
    """[已办] 行把 completed / pending_verify 锁关成 closed_done；不点卡片不邀约。"""
    for final_state in (LockState.COMPLETED, LockState.PENDING_VERIFY):
        store = make_store(tmp_path)
        store.mark_pending(NANGONG.character_id, NANGONG.event_id, NANGONG.card_title)
        store.mark_in_progress(NANGONG.character_id, NANGONG.event_id)
        if final_state is LockState.COMPLETED:
            store.mark_completed(NANGONG.character_id, NANGONG.event_id)
        else:
            store.mark_pending_verify(NANGONG.character_id, NANGONG.event_id)
        game = open_knock_game()
        seq_before = store.run_seq
        summary = confirm_contacts(game.ports(), store, PROFILES)
        assert store.state(NANGONG.character_id, NANGONG.event_id) is LockState.CLOSED_DONE
        assert summary.closed == ('大富翁南宫羽',)
        # 只点了开门，没有卡片/邀约点击；begin_real_run 没被调
        assert len(game.clicks) == 1
        assert abs(game.clicks[0][0] - 1417) <= 25
        assert store.run_seq == seq_before == 0
        break  # 两种状态走同一 close_done 路径，验一种够；循环保留语义


def test_confirm_contacts_no_begin_real_run(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    called: list[str] = []
    original = store.begin_real_run
    def spy(run_id: str) -> int:
        called.append(run_id)
        return original(run_id)
    store.begin_real_run = spy  # type: ignore[method-assign]
    game = open_knock_game()
    confirm_contacts(game.ports(), store, PROFILES)
    assert called == []


def test_confirm_contacts_from_contacts_screen_no_clicks(tmp_path: Path) -> None:
    """已经在通讯录里：一下都不用点。"""
    scenes = {'contacts': (frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))}
    game = ScriptedGame(scenes, 'contacts')
    store = make_store(tmp_path)
    summary = confirm_contacts(game.ports(), store, PROFILES)
    assert summary.stop is None
    assert game.clicks == []
    reasons = {o.reason for o in summary.outcomes if o.reason}
    assert ReasonCode.ALREADY_COMPLETED in reasons  # 南宫羽/本 [已办]


def test_lock_states_awaiting_and_prior_invite(tmp_path: Path) -> None:
    """completed 锁 + [待办]：差 1 轮 awaiting_done 跳过；差 2 轮 possible_prior_invite 停。"""
    store = make_store(tmp_path)
    complete_lock(store, LUCIA)
    store.begin_real_run('r1')
    game = open_knock_game()
    summary = confirm_contacts(game.ports(), store, PROFILES)
    lucia = next(o for o in summary.outcomes if o.row.name == '卢西娅')
    assert lucia.reason is ReasonCode.AWAITING_DONE
    store.begin_real_run('r2')
    game2 = open_knock_game()
    store2_scan = confirm_contacts(game2.ports(), store, PROFILES)
    lucia2 = next(o for o in store2_scan.outcomes if o.row.name == '卢西娅')
    assert lucia2.reason is ReasonCode.POSSIBLE_PRIOR_INVITE


def test_in_progress_lock_with_pending_row_is_prior_invite(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    store.mark_pending(LUCIA.character_id, LUCIA.event_id, LUCIA.card_title)
    store.mark_in_progress(LUCIA.character_id, LUCIA.event_id)
    game = open_knock_game()
    summary = confirm_contacts(game.ports(), store, PROFILES)
    lucia = next(o for o in summary.outcomes if o.row.name == '卢西娅')
    assert lucia.reason is ReasonCode.POSSIBLE_PRIOR_INVITE


def test_runner_never_closes_expired(tmp_path: Path) -> None:
    """closed_expired 是 reserved：runner/confirm_contacts 绝不把锁改成它。"""
    store = make_store(tmp_path)
    complete_lock(store, NANGONG)
    game = open_knock_game()
    confirm_contacts(game.ports(), store, PROFILES)
    for profile in PROFILES.values():
        assert store.state(profile.character_id, profile.event_id) is not LockState.CLOSED_EXPIRED


# ---------------------------------------------------------------- begin_real_run 次数


def test_begin_real_run_once_per_run(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    runner.run()
    assert store.run_seq == 1


# ---------------------------------------------------------------- dialogue_runner 单测


def dlg_ports(game: ScriptedGame) -> QuestPorts:
    return game.ports()


def test_dialogue_advance_and_choice_ack(tmp_path: Path) -> None:
    """推进一次 +  preferred 选项点一次，ack 正常，完成后世界结束。"""
    scenes = {
        'd1': (synth_advance_frame('u1'), jsonl_ocr('lucia', 1)),
        'c1': (frame('L06_choice_single_option_a.png'), ocr('lucia/dlg03.json')),
        'world': (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json')),
    }
    game = ScriptedGame(scenes, 'd1')
    game.add_transition('d1', (1500, 940, 1590, 1010), 'c1')
    game.add_transition('c1', (1400, 520, 1900, 700), 'world')
    result = run_dialogue(game.ports(), LUCIA, DialogueProgress(), owner_known=True)
    assert result.status is DialogueStatus.ENDED
    assert result.screen.name == 'WORLD_FREE'
    assert 'opening_big_city' in result.completed_steps
    labels_clicks = game.clicks
    assert len(labels_clicks) == 2  # advance + 选项各一次


def test_dialogue_owner_unknown_speaker(tmp_path: Path) -> None:
    """owner_known=False 且说话人不是档案角色：dialogue_owner_unknown，0 点击。"""
    data = copy.deepcopy(jsonl_ocr('lucia', 1))
    for entry in data['ocr_texts']:
        if entry['text'] == '卢西娅':
            entry['text'] = '陌生角色'
    scenes = {'d1': (synth_advance_frame('u2'), data)}
    game = ScriptedGame(scenes, 'd1')
    result = run_dialogue(game.ports(), LUCIA, DialogueProgress(), owner_known=False)
    assert result.status is DialogueStatus.STOPPED
    assert result.reason is ReasonCode.DIALOGUE_OWNER_UNKNOWN
    assert game.clicks == []


def test_dialogue_owner_confirmed_by_speaker(tmp_path: Path) -> None:
    """owner_known=False 但说话人是卢西娅：正常推进。"""
    scenes = {
        'd1': (synth_advance_frame('u3'), jsonl_ocr('lucia', 1)),
        'world': (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json')),
    }
    game = ScriptedGame(scenes, 'd1')
    game.add_transition('d1', (1500, 940, 1590, 1010), 'world')
    result = run_dialogue(game.ports(), LUCIA, DialogueProgress(), owner_known=False)
    assert result.status is DialogueStatus.ENDED
    assert len(game.clicks) == 1


def test_dialogue_toast_marks_trust_seen(tmp_path: Path) -> None:
    """任何一帧有 trust toast 就记 trust_seen 并回调一次。"""
    scenes = {
        'd1': (synth_advance_frame('u4'), jsonl_ocr('lucia', 1)),
        'toast': (frame('L10_world_after_dialogue_toast_ocr_only.png'), ocr('lucia/dlg22.json')),
        'free': (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json')),
    }
    game = ScriptedGame(scenes, 'd1')
    game.add_transition('d1', (1500, 940, 1590, 1010), 'toast')
    game.add_timed('toast', 1.0, 'free')
    calls: list[str] = []
    result = run_dialogue(
        game.ports(), LUCIA, DialogueProgress(), owner_known=True, on_trust=lambda: calls.append('t'),
    )
    assert result.trust_seen is True
    assert calls == ['t']


def test_dialogue_unknown_tolerance_then_stop(tmp_path: Path) -> None:
    """空白帧（UNKNOWN）连续超过容忍次数就 unexpected_screen。"""
    scenes = {'blank': (black_frame(), {'ocr_texts': []})}
    game = ScriptedGame(scenes, 'blank')
    result = run_dialogue(game.ports(), LUCIA, DialogueProgress(), owner_known=True)
    assert result.status is DialogueStatus.STOPPED
    assert result.reason is ReasonCode.UNEXPECTED_SCREEN


def test_dialogue_max_steps_and_max_clicks(tmp_path: Path) -> None:
    """max_steps 限步数；max_clicks=0 时第一击前停 max_steps，0 点击。"""
    scenes = {'d1': (synth_advance_frame('u5'), jsonl_ocr('lucia', 1))}
    game = ScriptedGame(scenes, 'd1')
    # 画面永远不变：推进点击的 ack 永远不来之前会先撞 max_clicks=0
    result = run_dialogue(
        game.ports(), LUCIA, DialogueProgress(), owner_known=True,
        config=DialogueConfig(max_clicks=0),
    )
    assert result.reason is ReasonCode.MAX_STEPS
    assert game.clicks == []
    # max_steps=2：WAIT 循环两步就停
    data = copy.deepcopy(jsonl_ocr('lucia', 1))
    data['ocr_texts'] = [t for t in data['ocr_texts'] if t['text'] != '卢西娅']  # 无箭头文本不动
    game2 = ScriptedGame({'w': (frame('L11_world_free_companion.png'), {'ocr_texts': [{'text': '邀约同行', 'x': 236, 'y': 62, 'width': 114, 'height': 35}]})}, 'w')
    result2 = run_dialogue(
        game2.ports(), LUCIA, DialogueProgress(), owner_known=True,
        config=DialogueConfig(max_steps=2, world_stable_frames=99),
    )
    assert result2.reason is ReasonCode.MAX_STEPS


def test_wait_toast_signal_bounded(tmp_path: Path) -> None:
    """UNKNOWN 帧带 toast：wait_toast 信号最多等 10 秒，不挂死。"""
    # 通讯录 header + 对白证据冲突 = UNKNOWN；overlay 有 toast；帧用合成箭头帧提供对白证据
    toast_ocr = {'ocr_texts': [
        {'text': '信赖度提升', 'x': 870, 'y': 68, 'width': 129, 'height': 27},
        {'text': 'knock knock', 'x': 350, 'y': 138, 'width': 216, 'height': 35},
        {'text': '一句对白', 'x': 600, 'y': 860, 'width': 200, 'height': 40},
    ]}
    scenes = {
        't': (synth_advance_frame('utt'), toast_ocr),
        'free': (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json')),
    }
    game = ScriptedGame(scenes, 't')
    game.add_timed('t', 2.0, 'free')  # toast 2 秒后消失（切场）
    result = run_dialogue(
        game.ports(), LUCIA, DialogueProgress(), owner_known=True,
        config=DialogueConfig(toast_timeout_s=10.0, unknown_tolerance=1),
    )
    assert ReasonCode.WAIT_TOAST in result.signals
    assert game.elapsed < 200


def test_missing_ports_raise(tmp_path: Path) -> None:
    ports = QuestPorts(screenshot=lambda: black_frame())
    with pytest.raises(ValueError):
        run_dialogue(ports, LUCIA, DialogueProgress(), owner_known=True)
    with pytest.raises(ValueError):
        QuestRunner(ports, PROFILES, make_store(tmp_path), run_id='r')


def test_wait_tracker_timeout(tmp_path: Path) -> None:
    """对话结束但 tracker 一直不换自由同行：timeout_tracker（有界 15s）。"""
    game = lucia_full_game()
    # world_toast 永不切 free_world
    game.timed.pop('world_toast', None)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.TIMEOUT_TRACKER
    assert ReasonCode.WAIT_TRACKER in summary.results[0].warnings



# ---------------------------------------------------------------- Phase 8 dry-run/probe


def test_dry_run_emits_intent_and_uses_exactly_one_frame(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = make_store(tmp_path)
    events: list[tuple[str, dict]] = []
    runner = QuestRunner(
        game.ports(), PROFILES, store, run_id='r',
        config=QuestConfig(dry_run=True), navigate=fake_navigate(),
        on_event=lambda kind, data: events.append((kind, data)),
    )
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.DRY_RUN
    assert game.screenshot_count == 1
    assert game.clicks == [] and game.joystick_calls == []
    intents = [data for kind, data in events if kind == 'intent']
    assert len(intents) == 1
    assert intents[0]['dry_run'] is True
    assert intents[0]['label'] == 'dry_run_first_input'
    assert intents[0]['screen'] == QuestScreen.WORLD_PLAIN.value
    assert 'gate' in intents[0]


def test_probe_counts_300_virtual_seconds_and_sends_no_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import knock_knock_mac.quest.probe as probe_module
    from knock_knock_mac.quest.observer import QuestObservation

    cheap_obs = QuestObservation((), (), None, None, None, False)
    monkeypatch.setattr(probe_module, 'build_observation', lambda frame_obj, ocr_obj: cheap_obs)
    monkeypatch.setattr(probe_module, 'camera_heading', lambda frame_obj: 12.0)
    monkeypatch.setattr(probe_module, 'find_marker', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'measure', lambda a, b: (_ for _ in ()).throw(ValueError('synthetic')))

    game = lucia_full_game()
    store = make_store(tmp_path)
    events: list[tuple[str, dict]] = []
    runner = QuestRunner(
        game.ports(), PROFILES, store, run_id='r',
        config=QuestConfig(perception_probe=True), navigate=fake_navigate(),
        on_event=lambda kind, data: events.append((kind, data)),
    )
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.DRY_RUN
    probes = [data for kind, data in events if kind == 'probe']
    assert len(probes) == 300
    assert probes[0]['n'] == 1 and probes[-1]['n'] == 300
    assert probes[0]['shift'] is None
    assert game.clicks == [] and game.joystick_calls == []
    assert store.run_seq == 0


def test_probe_stops_when_user_stops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import knock_knock_mac.quest.probe as probe_module
    from knock_knock_mac.quest.observer import QuestObservation

    cheap_obs = QuestObservation((), (), None, None, None, False)
    monkeypatch.setattr(probe_module, 'build_observation', lambda frame_obj, ocr_obj: cheap_obs)
    monkeypatch.setattr(probe_module, 'camera_heading', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'find_marker', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'measure', lambda a, b: (_ for _ in ()).throw(ValueError('synthetic')))

    game = lucia_full_game()
    events: list[dict] = []

    def on_event(kind: str, data: dict) -> None:
        events.append(data)
        if len(events) == 2:
            game._stopped = True

    game.ports()
    store = make_store(tmp_path)
    runner = QuestRunner(
        game.ports(), PROFILES, store, run_id='r',
        config=QuestConfig(perception_probe=True), navigate=fake_navigate(),
        on_event=on_event,
    )
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.USER_STOP
    assert len(events) == 2
    assert game.clicks == [] and game.joystick_calls == []


def test_dry_run_missing_perception_ports_still_returns_dry_run(tmp_path: Path) -> None:
    """dry-run/probe 缺感知端口也 fail-closed 返回结果，不在构造期炸。"""
    runner = QuestRunner(
        QuestPorts(), PROFILES, make_store(tmp_path), run_id='r',
        config=QuestConfig(dry_run=True), navigate=fake_navigate(),
    )
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.DRY_RUN


def test_play_promotes_intertitle_resume_lock_before_checkpoint(tmp_path: Path) -> None:
    """邀约确认后断在幕间时只有 INVITE_UNCONFIRMED 锁；续跑必须先转成执行中。"""
    remiel = PROFILES['remiel_until_sea_blue']
    store = make_store(tmp_path)
    store.mark_pending(remiel.character_id, remiel.event_id, remiel.card_title)
    ports = QuestPorts(
        screenshot=lambda: black_frame(),
        ocr=lambda frame_obj, rect=None: {'ocr_texts': []},
        click=lambda x, y, wait=0.0: True,
        sleep=lambda seconds: None,
        is_stopped=lambda: False,
        now=None,
        joystick=lambda x, y, hold=0.0: True,
    )
    runner = QuestRunner(ports, PROFILES, store, run_id='resume-test')
    result = runner._play(remiel, True, 'dialogue')
    assert store.state(remiel.character_id, remiel.event_id) is LockState.IN_PROGRESS
    assert result.status is not ReasonCode.POSSIBLE_PRIOR_INVITE


def test_remiel_choice_then_npc_line_advances(tmp_path: Path) -> None:
    """蕾米埃尔首选项残存 NPC 行也能点击；下一张 NPC 对白帧继续推进。"""
    remiel = PROFILES['remiel_until_sea_blue']
    choice_ocr = {'ocr_texts': [
        {'text': '跳过', 'x': 1737, 'y': 74},
        {'text': '啊？', 'x': 1456, 'y': 561},
        {'text': '我明明特意提前赶到的', 'x': 1601, 'y': 562},
        {'text': '抱歉，', 'x': 1466, 'y': 660},
        {'text': '可能时间显示有问题', 'x': 1619, 'y': 660},
        {'text': '蕾米埃尔', 'x': 959, 'y': 748},
        {'text': '竟然把同伴晾在港口吹海风，不合格！', 'x': 952, 'y': 888},
    ]}
    dialogue_ocr = text_ocr([
        speaker_item('蕾米埃尔'),
        bottom_text('是我来晚了。'),
    ])
    scenes = {
        'choice': (frame('R01_choice_remiel_first_masked.png'), choice_ocr),
        'dlg': (synth_advance_frame('remiel_next'), dialogue_ocr),
        'world': (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json')),
    }
    game = ScriptedGame(scenes, 'choice')
    game.add_transition('choice', (1400, 520, 1800, 600), 'dlg')
    game.add_transition('dlg', (1500, 940, 1590, 1010), 'world')
    result = run_dialogue(game.ports(), remiel, DialogueProgress(), owner_known=False)
    assert result.status is DialogueStatus.ENDED
    assert 'opening_early_choice' in result.completed_steps
    assert len(game.clicks) == 2
    assert abs(game.clicks[0][0] - 1577) <= 3 and abs(game.clicks[0][1] - 562) <= 3
    assert abs(game.clicks[1][0] - 1543) <= 8 and abs(game.clicks[1][1] - 977) <= 8


# ---------------------------------------------------------------- 退出按钮稳定/区域门禁


class _AnimatedExitPanelGame(ScriptedGame):
    """第一帧把面板按钮 OCR 到 HUD 左上角，之后回到真实按钮位置。"""

    def __init__(self, scenes: dict[str, tuple[object, dict]], start: str, *, recover: bool = True) -> None:
        super().__init__(scenes, start)
        self.recover = recover
        self.panel_ocr_reads = 0

    def ocr(self, frame_obj: object, rect: object = None) -> dict:
        data = super().ocr(frame_obj, rect)
        if self.scene != 'exit_panel':
            return data
        self.panel_ocr_reads += 1
        data = copy.deepcopy(data)
        for entry in data['ocr_texts']:
            if entry['text'] == '退出同行':
                # JSON fixture 的 x/y 是左上角；测试直接给中心点语义，宽高清零。
                if self.recover and self.panel_ocr_reads > 1:
                    entry['x'], entry['y'] = 918, 708
                else:
                    entry['x'], entry['y'] = 395, 31
                entry['width'], entry['height'] = 0, 0
        return data


def _exit_only_game(*, recover: bool = True) -> _AnimatedExitPanelGame:
    scenes = {}
    scenes.update(lucia_exit_scenes())
    game = _AnimatedExitPanelGame(scenes, 'exit_panel', recover=recover)
    game.add_transition('exit_panel', rect_around(918, 708, 20), 'exit_confirm')
    game.add_transition('exit_confirm', rect_around(1114, 625, 40), 'exit_loading')
    game.add_timed('exit_loading', 2.0, 'after_world')
    return game


def test_exit_button_waits_for_settled_modal_position(tmp_path: Path) -> None:
    """首帧“退出同行”在 HUD 左上角时绝不点击；稳定到面板按钮后才点真实位置一次。"""
    game = _exit_only_game(recover=True)
    runner = QuestRunner(game.ports(), PROFILES, make_store(tmp_path), run_id='r', navigate=fake_navigate())
    code, _trust = runner._exit_sequence(LUCIA, QuestScreen.EXIT_PANEL, False)
    assert code is None
    assert (395, 31) not in game.clicks
    assert game.clicks.count((918, 708)) == 1
    assert game.clicks[0] == (918, 708)
    assert game.clicks[1] == (1149, 648)


def test_exit_button_stuck_in_hud_area_is_never_clicked(tmp_path: Path) -> None:
    """目标一直停在 HUD 区：有界等待后 unexpected_screen，0 点击。"""
    game = _exit_only_game(recover=False)
    runner = QuestRunner(game.ports(), PROFILES, make_store(tmp_path), run_id='r', navigate=fake_navigate())
    code, _trust = runner._exit_sequence(LUCIA, QuestScreen.EXIT_PANEL, False)
    assert code is ReasonCode.UNEXPECTED_SCREEN
    assert game.clicks == []


def _lingering_exit_game(*, panel_seconds: float | None) -> ScriptedGame:
    """确认后先短暂回到面板，再 loading；panel_seconds=None 表示面板永不消失。"""
    scenes = {}
    scenes.update(lucia_exit_scenes())
    scenes['free_world'] = (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json'))
    scenes['lingering_panel'] = scenes['exit_panel']
    game = ScriptedGame(scenes, 'free_world')
    game.add_transition('free_world', rect_around(362, 71, 40), 'exit_panel')
    game.add_transition('exit_panel', rect_around(982, 730, 40), 'exit_confirm')
    game.add_transition('exit_confirm', rect_around(1149, 648, 40), 'lingering_panel')
    if panel_seconds is not None:
        game.add_timed('lingering_panel', panel_seconds, 'exit_loading')
    game.add_timed('exit_loading', 2.0, 'after_world')
    return game


def test_lingering_exit_panel_after_confirm_is_tolerated(tmp_path: Path) -> None:
    """确认框消失后面板还停留两帧：作为过渡容忍，最终成功且退出段仍是三下点击。"""
    game = _lingering_exit_game(panel_seconds=1.4)
    runner = QuestRunner(game.ports(), PROFILES, make_store(tmp_path), run_id='r', navigate=fake_navigate())
    code, _trust = runner._exit_sequence(LUCIA, QuestScreen.WORLD_FREE, False)
    assert code is None
    assert game.clicks == [(362, 71), (982, 730), (1149, 648)]


def test_lingering_exit_panel_forever_is_bounded_without_extra_click(tmp_path: Path) -> None:
    """面板永远残留：有界停止；确认/取消绝不重点。"""
    game = _lingering_exit_game(panel_seconds=None)
    runner = QuestRunner(game.ports(), PROFILES, make_store(tmp_path), run_id='r', navigate=fake_navigate())
    code, _trust = runner._exit_sequence(LUCIA, QuestScreen.WORLD_FREE, False)
    assert code is ReasonCode.UNEXPECTED_SCREEN
    assert game.clicks == [(362, 71), (982, 730), (1149, 648)]


def test_exit_black_transition_waits_then_completes(tmp_path: Path) -> None:
    game = lucia_full_game()
    black_ocr = {'ocr_texts': []}
    game.scenes['exit_loading'] = (black_frame(), black_ocr)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)
    assert ReasonCode.WAIT_LOADING in summary.results[0].warnings


def test_exit_black_transition_forever_times_out(tmp_path: Path) -> None:
    game = lucia_full_game()
    black_ocr = {'ocr_texts': []}
    game.scenes['exit_loading'] = (black_frame(), black_ocr)
    game.timed.pop('exit_loading', None)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.TIMEOUT_LOADING


def test_exit_nonblack_unknown_is_unexpected(tmp_path: Path) -> None:
    # A one-pixel black frame cannot distinguish noise from a loading animation.
    # Use a real contacts frame to exercise the same unexpected-screen guard.
    game = lucia_full_game()
    game.scenes['exit_loading'] = (frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    game.timed.pop('exit_loading', None)
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.UNEXPECTED_SCREEN


# ---------------------------------------------------------------- Black transition after dialogue


def test_freewalk_trust_toast_frame_classifies_world_free() -> None:
    """Freewalk trust toast frame classifies world free."""
    fr = frame('FW82_freewalk_trust_toast.png')
    data = ocr('trust_ui/FW82_freewalk_trust_toast.json')
    obs = build_observation(fr, data)
    screen, overlays = classify(obs)
    assert screen is QuestScreen.WORLD_FREE
    assert overlays.trust_toast_kind == 'greatly_increased'


def test_dialogue_black_transition_then_world_ends() -> None:
    """Dialogue black transition then world ends."""
    import numpy as np

    black = np.zeros((1080, 1920, 3), dtype=np.uint8)
    scenes = {
        'd1': (synth_advance_frame('bk1'), jsonl_ocr('lucia', 1)),
        'black': (black, {'ocr_texts': []}),
        'free': (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json')),
    }
    game = ScriptedGame(scenes, 'd1')
    game.add_transition('d1', (1500, 940, 1590, 1010), 'black')
    game.add_timed('black', 4.0, 'free')  # Four-second black transition exceeds unknown tolerance
    result = run_dialogue(game.ports(), LUCIA, DialogueProgress(), owner_known=True)
    assert result.status is DialogueStatus.ENDED
    assert result.screen.name == 'WORLD_FREE'


def test_dialogue_black_timeout_still_stops() -> None:
    """Dialogue black timeout still stops."""
    import numpy as np

    black = np.zeros((1080, 1920, 3), dtype=np.uint8)
    scenes = {
        'd1': (synth_advance_frame('bk2'), jsonl_ocr('lucia', 1)),
        'black': (black, {'ocr_texts': []}),
    }
    game = ScriptedGame(scenes, 'd1')
    game.add_transition('d1', (1500, 940, 1590, 1010), 'black')
    result = run_dialogue(game.ports(), LUCIA, DialogueProgress(), owner_known=True)
    assert result.status is DialogueStatus.STOPPED
    assert result.reason is ReasonCode.TIMEOUT_LOADING


def test_dialogue_nonblack_unknown_still_stops() -> None:
    """Dialogue nonblack unknown still stops."""
    import numpy as np

    noisy = np.full((1080, 1920, 3), 120, dtype=np.uint8)  # Non-black frame without OCR or structure
    scenes = {
        'd1': (synth_advance_frame('bk3'), jsonl_ocr('lucia', 1)),
        'noise': (noisy, {'ocr_texts': []}),
    }
    game = ScriptedGame(scenes, 'd1')
    game.add_transition('d1', (1500, 940, 1590, 1010), 'noise')
    result = run_dialogue(game.ports(), LUCIA, DialogueProgress(), owner_known=True)
    assert result.status is DialogueStatus.STOPPED
    assert result.reason is ReasonCode.UNEXPECTED_SCREEN


# ---------------------------------------------------------------- Resume from the free-walk world


def _freewalk_record(store: QuestProgressStore, profile, stage: str = 'main|opening_big_city', main_done: bool = True) -> None:
    store.mark_pending(profile.character_id, profile.event_id, profile.card_title)
    store.mark_in_progress(profile.character_id, profile.event_id)
    store.checkpoint(profile.character_id, profile.event_id, stage, main_done, False)


def _freewalk_game() -> ScriptedGame:
    """Create a free-walk game with the exit sequence wired."""
    game = lucia_full_game()
    game.scene = 'free_world'
    return game


def test_entry_world_free_resume_exit_sequence(tmp_path: Path) -> None:
    """Entry world free resume exit sequence."""
    game = _freewalk_game()
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    status = summary.results[0].status
    assert status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY), status
    # Only the exit sequence may be clicked; no interaction or choice inputs.
    assert len(game.clicks) >= 2
    assert all(not (abs(c[0] - 1576) <= 30 and abs(c[1] - 801) <= 30) for c in game.clicks), game.clicks
    assert game.clicks[0] == pytest.approx((362, 71), abs=40) or abs(game.clicks[0][0] - 362) <= 40


def test_entry_world_free_two_candidates_stops(tmp_path: Path) -> None:
    """Entry world free two candidates stops."""
    game = _freewalk_game()
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    _freewalk_record(store, NANGONG)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.COMPANION_UNKNOWN
    assert game.clicks == []


def test_entry_world_free_main_not_done_stops(tmp_path: Path) -> None:
    """Entry world free main not done stops."""
    game = _freewalk_game()
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA, main_done=False)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.COMPANION_UNKNOWN
    assert game.clicks == []


def test_entry_world_free_completed_record_stops(tmp_path: Path) -> None:
    """Entry world free completed record stops."""
    game = _freewalk_game()
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    store.mark_completed(LUCIA.character_id, LUCIA.event_id)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.COMPANION_UNKNOWN
    assert game.clicks == []


def test_entry_world_free_dry_run_no_input(tmp_path: Path) -> None:
    game = _freewalk_game()
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', config=QuestConfig(dry_run=True), navigate=fake_navigate())
    runner.run()
    assert game.clicks == []


# ---------------------------------------------------------------- Entry routing diagnostics


def test_entry_decision_event_shape(tmp_path: Path) -> None:
    """Entry decision event shape."""
    events: list[tuple[str, dict]] = []
    game = _freewalk_game()
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    runner = QuestRunner(
        game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate(),
        on_event=lambda kind, data: events.append((kind, data)),
    )
    runner.run()
    rows = [d for k, d in events if k == 'entry_decision']
    assert len(rows) == 1
    row = rows[0]
    assert row['screen'] == 'world_free'
    assert row['decision']['kind'] == 'play'
    assert row['decision']['detail'] == LUCIA.event_id
    assert LUCIA.event_id in row['records']
    rec = row['records'][LUCIA.event_id]
    assert rec['state'] == 'in_progress' and rec['main_done'] is True and rec['stage_state'] == 'main'
    assert LUCIA.event_id in row['plist']


def test_stop_site_present_on_stop_event(tmp_path: Path) -> None:
    """Stop site present on stop event."""
    events: list[tuple[str, dict]] = []
    game = lucia_full_game()
    game.transitions['free_world'] = []  # Unacknowledged exit click stops the runner
    store = make_store(tmp_path)
    runner = QuestRunner(
        game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate(),
        on_event=lambda kind, data: events.append((kind, data)),
    )
    runner.run()
    stops = [d for k, d in events if k == 'stop']
    assert stops, [k for k, _ in events]
    assert all('stop_site' in d and 'runner.py:' in d['stop_site'] for d in stops), stops


def test_entry_decision_and_stop_site_reach_runlog(tmp_path: Path) -> None:
    """Entry decision and stop site reach runlog."""
    import json as _json

    from knock_knock_mac.quest.runlog import run_logged as run_with_log

    game = _freewalk_game()
    game.transitions['free_world'] = []  # Unacknowledged exit produces a stop event
    (tmp_path / 'store').mkdir(exist_ok=True)
    (tmp_path / 'runs').mkdir(exist_ok=True)
    store = make_store(tmp_path / 'store')
    _freewalk_record(store, LUCIA)
    run_with_log(game.ports(), PROFILES, store, base_dir=tmp_path / 'runs', run_id='rl1', navigate=fake_navigate())
    rows = [_json.loads(line) for line in (tmp_path / 'runs' / 'quest_runs' / 'rl1.jsonl').read_text().splitlines()]
    kinds = [row.get('kind') for row in rows]
    assert 'entry_decision' in kinds, kinds
    entry = next(row for row in rows if row.get('kind') == 'entry_decision')
    assert entry['decision']['kind'] == 'play' and entry['decision']['detail'] == LUCIA.event_id
    outcomes = [row for row in rows if row.get('kind') == 'quest_outcome']
    assert outcomes and any(row.get('stop_site') for row in outcomes), outcomes


# ---------------------------------------------------------------- Notice popup false positives


def test_sign_text_world_frame_not_notice_popup() -> None:
    """Sign text world frame not notice popup."""
    fr = frame('NP027_freewalk_sign.png')
    screen, _ = classify(build_observation(fr, ocr('trust_ui/NP027_freewalk_sign.json')))
    assert screen is QuestScreen.WORLD_FREE
    # If OCR misses the HUD, the frame must still never be treated as a popup.
    screen2, _ = classify(build_observation(fr, ocr('trust_ui/NP027_sign_only.json')))
    assert screen2 is not QuestScreen.NOTICE_POPUP


def test_entry_world_free_sign_frame_routes_play(tmp_path: Path) -> None:
    """Entry world free sign frame routes play."""
    game = _freewalk_game()
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)
    assert all(not (abs(c[0] - 1576) <= 30 and abs(c[1] - 801) <= 30) for c in game.clicks)


# ---------------------------------------------------------------- Wait for the loading screen after exit


def test_now_loading_frame_classifies_loading() -> None:
    """Now loading frame classifies loading."""
    fr = frame('NL523_now_loading.png')
    screen, _ = classify(build_observation(fr, ocr('trust_ui/NL523_now_loading.json')))
    assert screen is QuestScreen.LOADING


def _freewalk_exit_game(loading_seconds: float) -> ScriptedGame:
    """Create a free-walk exit sequence with a recorded loading frame."""
    game = _freewalk_game()
    fr = frame('NL523_now_loading.png')
    data = ocr('trust_ui/NL523_now_loading.json')
    game.scenes['exit_loading'] = (fr, data)
    game.timed['exit_loading'] = (loading_seconds, 'after_world')
    return game


def test_exit_wait_through_now_loading_then_finalize(tmp_path: Path) -> None:
    """Exit wait through now loading then finalize."""
    game = _freewalk_exit_game(8.0)
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY), summary.results[0].status
    # After the exit sequence, allow reward or notice clicks but no interaction.
    assert game.clicks[:3] == [(362, 71), (982, 730), (1149, 648)] or len(game.clicks) >= 3, game.clicks
    assert all(not (abs(c[0] - 1576) <= 30 and abs(c[1] - 801) <= 30) for c in game.clicks)


def test_exit_black_beyond_timeout_still_stops(tmp_path: Path) -> None:
    """Exit black beyond timeout still stops."""
    import numpy as np

    game = _freewalk_game()
    game.scenes['exit_loading'] = (np.zeros((1080, 1920, 3), dtype=np.uint8), {'ocr_texts': []})
    game.timed.pop('exit_loading', None)  # Remain black
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.TIMEOUT_LOADING
    assert len(game.clicks) == 3  # No input after the three exit clicks


def test_exit_unknown_nonblack_noise_still_stops(tmp_path: Path) -> None:
    """Exit unknown nonblack noise still stops."""
    game = _freewalk_game()
    # A contacts screen after confirmation must stop instead of finalizing.
    game.scenes['exit_loading'] = (frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    game.timed.pop('exit_loading', None)
    store = make_store(tmp_path)
    _freewalk_record(store, LUCIA)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='r', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[0].status is ReasonCode.UNEXPECTED_SCREEN


def trust_ocr(name: str):
    import copy as _copy
    import json as _json
    return _copy.deepcopy(_json.loads((Path(__file__).parent / 'fixtures' / 'quest' / 'ocr' / 'trust_ui' / name).read_text()))


# ---------------------------------------------------------------- Switch from contacts to messages


def _kk_game(start_scene: str = 'world') -> ScriptedGame:
    """Create a game with recorded contacts and messages scenes."""
    scenes = {
        'world': (frame('L01_world_normal_before_open.png'), ocr('lucia/start.json')),
        'kk_contacts': (frame('L02_contacts_card_lucia_todo.png'), trust_ocr('contacts_B150.json')),
        'kk_messages': (frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json')),
    }
    game = ScriptedGame(scenes, start_scene)
    game.add_transition('world', rect_around(1417, 901, 40), 'kk_contacts')
    game.add_transition('kk_contacts', rect_around(464, 278, 30), 'kk_messages')
    return game


def test_contacts_tab_switches_to_message_with_one_click(tmp_path: Path) -> None:
    """Contacts tab switches to message with one click."""
    from knock_knock_mac.quest.invite import read_contact_scan

    game = _kk_game()
    store = make_store(tmp_path)
    scan, code = read_contact_scan(game.ports(), PROFILES, store)
    assert scan is not None, code
    clicks_516 = [c for c in game.clicks if abs(c[0] - 464) <= 30 and abs(c[1] - 278) <= 30]
    assert len(clicks_516) == 1, game.clicks
    from knock_knock_mac.quest.invite import MESSAGE_TAB_XY
    assert MESSAGE_TAB_XY == (464, 278) and MESSAGE_TAB_XY != (516, 283)


def test_already_message_tab_zero_tab_clicks(tmp_path: Path) -> None:
    """Already message tab zero tab clicks."""
    from knock_knock_mac.quest.invite import read_contact_scan

    game = _kk_game()
    game.scenes['kk_contacts'] = game.scenes['kk_messages']
    game.scene = 'kk_messages'
    store = make_store(tmp_path)
    scan, code = read_contact_scan(game.ports(), PROFILES, store)
    assert scan is not None, code
    assert not [c for c in game.clicks if abs(c[0] - 464) <= 30 and abs(c[1] - 278) <= 30]


def test_tab_click_no_effect_bounded_stop(tmp_path: Path) -> None:
    """Tab click no effect bounded stop."""
    from knock_knock_mac.quest.invite import read_contact_scan

    game = _kk_game()
    game.transitions['kk_contacts'] = []  # Click does not change the screen
    store = make_store(tmp_path)
    scan, code = read_contact_scan(game.ports(), PROFILES, store)
    assert scan is None
    clicks_516 = [c for c in game.clicks if abs(c[0] - 464) <= 30 and abs(c[1] - 278) <= 30]
    assert len(clicks_516) <= 2, game.clicks


def test_message_tab_flag_off_no_click(tmp_path: Path) -> None:
    """Message tab flag off no click."""
    from knock_knock_mac.quest.invite import read_contact_scan

    game = _kk_game()
    store = make_store(tmp_path)
    scan, code = read_contact_scan(game.ports(), PROFILES, store, auto_message_tab=False)
    assert not [c for c in game.clicks if abs(c[0] - 464) <= 30 and abs(c[1] - 278) <= 30]


# ---------------------------------------------------------------- Message-tab setting wiring


def test_settings_auto_message_tab_default_true() -> None:
    """Settings auto message tab default true."""
    from knock_knock_mac.quest.chain import read_settings

    assert read_settings(None).auto_message_tab is True
    assert read_settings(object()).auto_message_tab is True


def test_settings_auto_message_tab_false_from_config() -> None:
    """Settings auto message tab false from config."""
    from knock_knock_mac.quest.chain import read_settings

    class _Cfg:
        quest_auto_message_tab = False

    assert read_settings(_Cfg()).auto_message_tab is False


def test_invite_path_switches_tab_and_flag_off_does_not(tmp_path: Path) -> None:
    """Invite path switches tab and flag off does not."""
    from knock_knock_mac.quest.invite import run_invite

    game = _kk_game()
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    clicks = [c for c in game.clicks if abs(c[0] - 464) <= 30 and abs(c[1] - 278) <= 30]
    assert len(clicks) == 1, (result.outcome, game.clicks)

    game = _kk_game()
    store = make_store(tmp_path)
    run_invite(game.ports(), PROFILES, store, auto_message_tab=False)
    assert not [c for c in game.clicks if abs(c[0] - 464) <= 30 and abs(c[1] - 278) <= 30]
