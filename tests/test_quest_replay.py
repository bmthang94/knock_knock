"""同伴任务运行器离线 replay。

合成部分（TỔNG HỢP，务必知悉）：
- 推进帧 = 黑图 + 贴箭头模板，OCR 取自 dialogue_log_*.jsonl（见 quest_harness docstring）。
- 卢西娅对话链压缩成一次会话（省略雕塑→咖啡店行走段），四个选项帧是实拍 L06–L09 + 实拍 OCR。
- 南宫羽开场两个步骤（opening_plan/opening_depart）只有文字观察，选项帧是黑图+贴图标模板合成。
- 退出面板/确认框 OCR：卢西娅借南宫羽实拍改姓名；退出后世界 OCR 借 lucia/start.json。
- navigate 用假注入（FOCUSED），导航本身由 test_quest_navigator 覆盖。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from quest_harness import (  # noqa: E402
    ScriptedGame,
    cache_build_observation,  # noqa: F401
    fake_navigate,
    frame,
    jsonl_ocr,
    lucia_full_game,
    ocr,
    rect_around,
    speaker_item,
    bottom_text,
    synth_advance_frame,
    synth_choice_frame,
    text_ocr,
    wire_dialogue_chain,
    wire_exit,
    wire_lucia_invite,
    lucia_invite_scenes,
    lucia_exit_scenes,
)
import knock_knock_mac.quest.runner as runner_module  # noqa: E402
from knock_knock_mac.quest.errors import ReasonCode  # noqa: E402
from knock_knock_mac.quest.focus import FocusState  # noqa: E402
from knock_knock_mac.quest.profile_loader import load_bundled_profiles  # noqa: E402
from knock_knock_mac.quest.progress import LockState, QuestProgressStore  # noqa: E402
from knock_knock_mac.quest.runner import QuestRunner  # noqa: E402

PROFILES = load_bundled_profiles()
LUCIA = PROFILES['lucia_special_recipe']
NANGONG = PROFILES['nangong_tycoon']



def patch_focus_real_npc_missing(monkeypatch) -> None:
    """南宫羽 fixture 的 OCR 名牌坐标与 N03 帧实际位置不符（fp2_confirm 来自另一张实拍），
    取景检测在 replay 里打补丁成恒 ARROWS；真实检测由卢西娅 replay（L05 帧）和
    test_quest_focus 单测覆盖。origin: tổng hợp。"""
    monkeypatch.setattr(runner_module, 'label_has_arrows', lambda f, items, names: FocusState.ARROWS)
    monkeypatch.setattr(runner_module, 'can_click_interact', lambda f, states: True)



def make_store(tmp_path: Path) -> QuestProgressStore:
    return QuestProgressStore(tmp_path / 'quest_progress.json')


def statuses(summary) -> list[ReasonCode]:
    return [r.status for r in summary.results]


def test_replay_lucia_full_quest(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='run-1', navigate=fake_navigate())
    summary = runner.run()
    first = summary.results[0]
    assert first.character_id == 'lucia'
    assert first.status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)
    assert store.state('lucia', 'lucia_special_recipe') in (LockState.COMPLETED, LockState.PENDING_VERIFY)
    if first.status is ReasonCode.COMPLETED:
        assert store.get('lucia', 'lucia_special_recipe').trust_seen is True
    # 全流程关键点击都在：开门、开始、确认、幕间、交互、退出三步
    xs = game.clicks
    assert any(abs(x - 1417) <= 25 and abs(y - 901) <= 25 for x, y in xs)  # open knock knock
    assert any(abs(x - 1577) <= 40 and abs(y - 803) <= 40 for x, y in xs)  # interact
    assert any(abs(x - 362) <= 40 and abs(y - 71) <= 40 for x, y in xs)  # exit hud
    assert any(abs(x - 1149) <= 40 and abs(y - 648) <= 40 for x, y in xs)  # exit confirm
    assert game.scene == 'after_world'
    assert game.joystick_calls == []  # navigate 是注入的假实现，runner 自己不摇杆


def nangong_confirm_ocr() -> dict:
    data = copy.deepcopy(ocr('lucia/start_confirm.json'))
    for entry in data['ocr_texts']:
        if '卢西娅' in entry['text']:
            entry['text'] = '是否向南宫羽发出邀约同行？'
    return data


def nangong_full_game() -> ScriptedGame:
    """南宫羽全流程 replay：开场两步是 text-only 合成选项帧，后三步用实拍 N06/N07/N08。"""
    scenes = {
        'world2': (frame('N15_world_after_exit.png'), ocr('lucia/start.json')),
        'contacts2': (frame('N01_contacts_card_nangong_todo.png'), ocr('nangong/contacts_card_kk0.json')),
        'confirm2': (frame('L03_invite_confirm_box_lucia.png'), nangong_confirm_ocr()),
        'loading2': (frame('N14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json')),
        'world_c2': (frame('N03_world_label_with_arrows.png'), ocr('nangong/fp2_confirm.json')),
        'world_after2': (frame('N10_world_after_dialogue_tracker_unchanged.png'), ocr('nangong/manual_reset.json')),
        'free_world2': (frame('N11_world_free_companion.png'), ocr('nangong/exit_before.json')),
        'exit_panel2': (frame('N12_accompany_log_panel.png'), ocr('nangong/exit_after_exit_click.json')),
        'exit_confirm2': (frame('N13_exit_confirm_box_nangong.png'), ocr('nangong/exit_after_exit_button.json')),
        'exit_loading2': (frame('N14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json')),
        'after_world2': (frame('N15_world_after_exit.png'), ocr('lucia/start.json')),
    }
    # 合成开场选项帧（text-only；行带 y=650，x 中心 1530）
    plan_ocr = text_ocr([
        speaker_item('南宫羽'), bottom_text('南宫羽的台词占位'),
        ('今天有什么计划？', 1450, 634, 160, 32),
    ])
    depart_ocr = text_ocr([
        speaker_item('南宫羽'), bottom_text('南宫羽的台词占位'),
        ('那就出发吧', 1450, 634, 130, 32),
    ])
    order = ['ng_plan', 'ng_depart', 'ng_partner', 'ng_adv1', 'ng_exchange', 'ng_adv2', 'ng_often']
    scenes['ng_plan'] = (synth_choice_frame('plan'), plan_ocr)
    scenes['ng_depart'] = (synth_choice_frame('depart'), depart_ocr)
    scenes['ng_partner'] = (frame('N06_choice_two_options_partner_or_role.png'), ocr('nangong/dlg03.json'))
    scenes['ng_adv1'] = (synth_advance_frame('n10'), jsonl_ocr('nangong', 10))
    scenes['ng_exchange'] = (frame('N07_choice_two_options_exchange_or_strategy.png'), ocr('nangong/dlg17.json'))
    scenes['ng_adv2'] = (synth_advance_frame('n20'), jsonl_ocr('nangong', 20))
    scenes['ng_often'] = (frame('N08_choice_two_options_often_or_mind.png'), ocr('nangong/dlg29.json'))
    game = ScriptedGame(scenes, 'world2')
    game.add_transition('world2', rect_around(1417, 901, 25), 'contacts2')
    game.add_transition('contacts2', rect_around(1154, 766, 40), 'confirm2')
    game.add_transition('confirm2', rect_around(1149, 648, 40), 'loading2')
    game.add_timed('loading2', 3.0, 'world_c2')
    wire_dialogue_chain(game, order, 'world_c2', 'world_after2')
    game.add_timed('world_after2', 2.0, 'free_world2')
    wire_exit(game, 'free_world2', 'exit_panel2', 'exit_confirm2', 'exit_loading2', 'after_world2')
    return game


def test_replay_nangong_full_quest(tmp_path: Path, monkeypatch) -> None:
    patch_focus_real_npc_missing(monkeypatch)
    game = nangong_full_game()
    store = make_store(tmp_path)
    # 预先把卢西娅 lock 做成 completed+run_seq，模拟通讯录第一行卢西娅[待办]被跳过
    runner = QuestRunner(game.ports(), {'nangong_yu': NANGONG}, store, run_id='run-1', navigate=fake_navigate())
    summary = runner.run()
    first = summary.results[0]
    assert first.character_id == 'nangong_yu'
    assert first.status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)
    assert game.scene == 'after_world2'


def test_replay_two_quests_back_to_back(tmp_path: Path, monkeypatch) -> None:
    patch_focus_real_npc_missing(monkeypatch)
    """两个任务连做：卢西娅做完接南宫羽，begin_real_run 全程一次，结尾 no_pending_card。"""
    lucia = lucia_full_game()
    scenes = dict(lucia.scenes)
    ng = nangong_full_game()
    scenes.update(ng.scenes)
    game = ScriptedGame(scenes, 'world')
    game.transitions = lucia.transitions
    game.timed = lucia.timed
    # 卢西娅退出后的世界开门 → 南宫羽通讯录
    game.add_transition('after_world', rect_around(1417, 901, 25), 'contacts2')
    game.add_transition('contacts2', rect_around(1154, 766, 40), 'confirm2')
    game.add_transition('confirm2', rect_around(1149, 648, 40), 'loading2')
    game.add_timed('loading2', 3.0, 'world_c2')
    order = ['ng_plan', 'ng_depart', 'ng_partner', 'ng_adv1', 'ng_exchange', 'ng_adv2', 'ng_often']
    wire_dialogue_chain(game, order, 'world_c2', 'world_after2')
    game.add_timed('world_after2', 2.0, 'free_world2')
    wire_exit(game, 'free_world2', 'exit_panel2', 'exit_confirm2', 'exit_loading2', 'after_world2')
    game.add_transition('after_world2', rect_around(1417, 901, 25), 'contacts2')
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='run-1', navigate=fake_navigate())
    summary = runner.run()
    assert store.run_seq == 1  # begin_real_run 整轮一次
    done = [r for r in summary.results if r.status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)]
    assert len(done) == 2
    assert {r.character_id for r in done} == {'lucia', 'nangong_yu'}
    assert summary.results[-1].status is ReasonCode.NO_PENDING_CARD


def test_replay_no_pending_card(tmp_path: Path) -> None:
    """通讯录没有 [待办]：直接 no_pending_card，除开门外没有任何点击。"""
    scenes = lucia_invite_scenes()
    data = copy.deepcopy(ocr('lucia/contacts.json'))
    for entry in data['ocr_texts']:
        if entry['text'].startswith('[待办]'):
            entry['text'] = '[已办]' + entry['text'][len('[待办]'):]
    scenes['contacts'] = (frame('L02_contacts_card_lucia_todo.png'), data)
    game = ScriptedGame(scenes, 'world')
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    store = make_store(tmp_path)
    runner = QuestRunner(game.ports(), PROFILES, store, run_id='run-1', navigate=fake_navigate())
    summary = runner.run()
    assert summary.results[-1].status is ReasonCode.NO_PENDING_CARD
    assert len(game.clicks) == 1  # 只有开 Knock Knock
    assert store.run_seq == 1


def test_replay_max_quests_per_run_one(tmp_path: Path, monkeypatch) -> None:
    patch_focus_real_npc_missing(monkeypatch)
    """max_quests_per_run=1：做完卢西娅就停 max_quests_reached，不做第二张。"""
    lucia = lucia_full_game()
    scenes = dict(lucia.scenes)
    ng = nangong_full_game()
    scenes.update(ng.scenes)
    game = ScriptedGame(scenes, 'world')
    game.transitions = lucia.transitions
    game.timed = lucia.timed
    game.add_transition('after_world', rect_around(1417, 901, 25), 'contacts2')
    game.add_transition('contacts2', rect_around(1154, 766, 40), 'confirm2')
    store = make_store(tmp_path)
    from knock_knock_mac.quest.runner import QuestConfig
    runner = QuestRunner(
        game.ports(), PROFILES, store, run_id='run-1',
        config=QuestConfig(max_quests_per_run=1), navigate=fake_navigate(),
    )
    summary = runner.run()
    assert summary.results[-1].status is ReasonCode.MAX_QUESTS_REACHED
    done = [r for r in summary.results if r.status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)]
    assert len(done) == 1
    # 没有点南宫羽的开始按钮
    assert game.scene != 'confirm2' or store.state('nangong_yu', 'nangong_tycoon') is None
