"""同伴任务邀约段测试：通讯录读行、卡片核对、确认框门禁、入口续跑和全流程回放。

画面/OCR 配对全部来自 tests/fixtures/quest；其中 N14 帧 + nangong/exit_final OCR
实际是「退出确认后的加载」实拍，这里借作邀约后加载画面的替身（origin：退出加载实拍替身，
不是邀约后实拍）。南宫羽确认框没有实拍图/OCR，用 lucia/start_confirm.json 改文字合成
（origin: chỉ văn bản (text-only), không có ảnh thật）。
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import cv2
import pytest

import knock_knock_mac.quest.guard as guard_module
import knock_knock_mac.quest.invite as invite_module
import knock_knock_mac.quest.observer as observer_module
from knock_knock_mac.quest.errors import ReasonCode
from knock_knock_mac.quest.invite import (
    ConfirmAction,
    ContactRow,
    InviteOutcome,
    ResumeKind,
    RowState,
    choose_next,
    decide_confirm,
    decide_resume,
    list_truncated,
    locate_card,
    lock_gate,
    match_profile,
    read_card,
    read_contact_rows,
    rows_from_observation,
    run_invite,
    scan_contacts,
    verify_card,
)
from knock_knock_mac.quest.observer import build_observation
from knock_knock_mac.quest.ports import QuestPorts
from knock_knock_mac.quest.profile_loader import load_bundled_profiles
from knock_knock_mac.quest.progress import LockState, QuestProgressStore
from knock_knock_mac.quest.screens import on_message_tab_rows

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
PROFILES = load_bundled_profiles()
LUCIA = PROFILES['lucia_special_recipe']
NANGONG = PROFILES['nangong_tycoon']

_FRAME_CACHE: dict[str, Any] = {}
_OCR_CACHE: dict[str, dict] = {}


def frame(name: str) -> Any:
    """按名字加载帧并保持对象常驻，保证 id 稳定可供观察缓存命中。"""
    if name not in _FRAME_CACHE:
        _FRAME_CACHE[name] = cv2.imread(str(FIXTURES / 'frames' / name))
    return _FRAME_CACHE[name]


def ocr(relative: str) -> dict:
    """按路径加载 OCR JSON 并保持对象常驻；要改必须先 deepcopy。"""
    if relative not in _OCR_CACHE:
        _OCR_CACHE[relative] = json.loads((FIXTURES / 'ocr' / relative).read_text(encoding='utf-8'))
    return _OCR_CACHE[relative]


def black_frame() -> Any:
    if 'black' not in _FRAME_CACHE:
        import numpy as np
        _FRAME_CACHE['black'] = np.zeros((1080, 1920, 3), dtype=np.uint8)
    return _FRAME_CACHE['black']


@pytest.fixture(scope='session', autouse=True)
def _cache_build_observation() -> Any:
    """把 invite/guard 里的 build_observation 换成按 (id(frame), id(ocr)) 缓存的包装。

    场景帧/OCR 对象全程常驻所以 id 稳定；1920×1080 模板匹配每对只算一次。
    """
    real = observer_module.build_observation
    cache: dict[tuple[int, int], Any] = {}

    def cached(frame_obj: Any, ocr_obj: Any) -> Any:
        key = (id(frame_obj), id(ocr_obj))
        if key not in cache:
            cache[key] = real(frame_obj, ocr_obj)
        return cache[key]

    patcher = pytest.MonkeyPatch()
    patcher.setattr(invite_module, 'build_observation', cached)
    patcher.setattr(guard_module, 'build_observation', cached)
    yield
    patcher.undo()


def rect_around(x: int, y: int, radius: int) -> tuple[int, int, int, int]:
    return (x - radius, y - radius, x + radius, y + radius)


class ScriptedGame:
    """脚本化游戏：场景 = (帧, OCR)；点击落在转移矩形里就切场景，睡眠推进虚拟时间。"""

    def __init__(self, scenes: dict[str, tuple[Any, dict]], start: str, on_click: Any = None) -> None:
        self.scenes = scenes
        self.scene = start
        self.transitions: dict[str, list[tuple[tuple[int, int, int, int], str]]] = {}
        self.timed: dict[str, tuple[float, str]] = {}
        self.clicks: list[tuple[int, int]] = []
        self.elapsed = 0.0
        self.scene_elapsed = 0.0
        self._stopped = False
        self.on_click = on_click

    def add_transition(self, scene: str, rect: tuple[int, int, int, int], target: str) -> None:
        self.transitions.setdefault(scene, []).append((rect, target))

    def add_timed(self, scene: str, seconds: float, target: str) -> None:
        self.timed[scene] = (seconds, target)

    def _switch(self, target: str) -> None:
        self.scene = target
        self.scene_elapsed = 0.0

    def screenshot(self) -> Any:
        return self.scenes[self.scene][0]

    def ocr(self, frame_obj: Any, rect: Any = None) -> dict:
        return self.scenes[self.scene][1]

    def click(self, x: int, y: int, wait: float = 0.0) -> bool:
        self.clicks.append((x, y))
        if self.on_click is not None:
            self.on_click(x, y)
        if wait:
            self.sleep(wait)
        for rect, target in self.transitions.get(self.scene, []):
            if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                self._switch(target)
                break
        return True

    def sleep(self, seconds: float) -> None:
        self.elapsed += seconds
        self.scene_elapsed += seconds
        timed = self.timed.get(self.scene)
        if timed is not None and self.scene_elapsed >= timed[0]:
            self._switch(timed[1])

    def is_stopped(self) -> bool:
        return self._stopped

    def ports(self) -> QuestPorts:
        return QuestPorts(
            screenshot=self.screenshot,
            ocr=self.ocr,
            click=self.click,
            sleep=self.sleep,
            is_stopped=self.is_stopped,
            now=None,
            joystick=None,
        )


def make_store(tmp_path: Path) -> QuestProgressStore:
    return QuestProgressStore(tmp_path / 'quest_progress.json')


# N14 + exit_final 是「退出确认后的加载」实拍，借作邀约后加载画面的替身
def lucia_scenes() -> dict[str, tuple[Any, dict]]:
    return {
        'world': (frame('L01_world_normal_before_open.png'), ocr('lucia/start.json')),
        'contacts': (frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json')),
        'confirm': (frame('L03_invite_confirm_box_lucia.png'), ocr('lucia/start_confirm.json')),
        'loading': (frame('N14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json')),
        'intertitle': (frame('L04_intertitle_arrival.png'), ocr('lucia/world_arrival.json')),
        'world_c': (frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json')),
    }


def wire_lucia_happy(game: ScriptedGame) -> None:
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    game.add_transition('contacts', rect_around(1154, 766, 40), 'confirm')
    game.add_transition('confirm', rect_around(1149, 648, 40), 'loading')
    game.add_timed('loading', 3.0, 'intertitle')
    game.add_transition('intertitle', rect_around(957, 594, 40), 'world_c')


def nangong_confirm_ocr() -> dict:
    """南宫羽确认框。origin: chỉ văn bản (text-only), không có ảnh thật。"""
    data = copy.deepcopy(ocr('lucia/start_confirm.json'))
    for entry in data['ocr_texts']:
        if '卢西娅' in entry['text']:
            entry['text'] = '是否向南宫羽发出邀约同行？'
    return data


def nangong_scenes() -> dict[str, tuple[Any, dict]]:
    return {
        'world': (frame('L01_world_normal_before_open.png'), ocr('lucia/start.json')),
        'contacts': (frame('N01_contacts_card_nangong_todo.png'), ocr('nangong/contacts_card_kk0.json')),
        'confirm': (frame('L03_invite_confirm_box_lucia.png'), nangong_confirm_ocr()),
        'loading': (frame('N14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json')),
        'world_c': (frame('N02_world_after_invite_star_above_npc.png'), ocr('nangong/c2p1_post.json')),
    }


def wire_nangong_happy(game: ScriptedGame) -> None:
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    game.add_transition('contacts', rect_around(1154, 766, 40), 'confirm')
    game.add_transition('confirm', rect_around(1149, 648, 40), 'loading')
    game.add_timed('loading', 3.0, 'world_c')


def labels(result: Any) -> list[str]:
    return [label for label, _, _ in result.clicks]


# ---------------------------------------------------------------- 通讯录读行


def test_read_contact_rows_lucia_fixture() -> None:
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    assert [row.name for row in rows] == ['卢西娅', '南宫羽', '本', '丽娜']
    states = {row.name: row.state for row in rows}
    assert states['卢西娅'] is RowState.PENDING
    assert states['南宫羽'] is RowState.DONE
    assert states['本'] is RowState.DONE
    assert states['丽娜'] is RowState.OTHER
    lina = next(row for row in rows if row.name == '丽娜')
    assert lina.preview == '[图片]'
    assert invite_module.is_pending(lina) is False
    assert list_truncated(rows) is False


def test_read_contact_rows_nangong_fixture() -> None:
    rows = read_contact_rows(frame('N01_contacts_card_nangong_todo.png'), ocr('nangong/contacts_card_kk0.json'))
    assert [row.name for row in rows] == ['卢西娅', '南宫羽', '本', '丽娜']
    states = {row.name: row.state for row in rows}
    assert states['卢西娅'] is RowState.PENDING
    assert states['南宫羽'] is RowState.PENDING
    assert states['本'] is RowState.DONE
    assert states['丽娜'] is RowState.OTHER
    assert list_truncated(rows) is False
    lucia_row = rows[0]
    nangong_row = rows[1]
    assert lucia_row.y < nangong_row.y  # 卢西娅行在南宫羽行上方


def test_list_truncated_true_when_last_row_near_bottom() -> None:
    synthetic = {'ocr_texts': [
        {'text': 'knock knock', 'x': 350, 'y': 138, 'width': 216, 'height': 35},
        {'text': '卢西娅', 'x': 381, 'y': 764, 'width': 72, 'height': 33},
        {'text': '[待办]特供食谱', 'x': 381, 'y': 799, 'width': 144, 'height': 30},
    ]}
    rows = read_contact_rows(black_frame(), synthetic)
    assert len(rows) == 1
    assert 770 <= rows[0].y <= 790  # 最后一行 y≈780
    assert list_truncated(rows) is True


# ---------------------------------------------------------------- 档案匹配


def make_row(name: str, preview: str, state: RowState, title: str) -> ContactRow:
    return ContactRow(name, preview, state, title, 417, 400)


def test_match_profile_exact_only() -> None:
    exact = make_row('卢西娅', '[待办]特供食谱', RowState.PENDING, '特供食谱')
    assert match_profile(exact, PROFILES.values()) is LUCIA
    partial_title = make_row('卢西娅', '[待办]特供食', RowState.PENDING, '特供食')
    assert match_profile(partial_title, PROFILES.values()) is None
    partial_name = make_row('卢西', '[待办]特供食谱', RowState.PENDING, '特供食谱')
    assert match_profile(partial_name, PROFILES.values()) is None
    full_name = make_row('卢西娅·艾洛温', '[待办]特供食谱', RowState.PENDING, '特供食谱')
    assert match_profile(full_name, PROFILES.values()) is LUCIA


# ---------------------------------------------------------------- 扫描与锁门


def scan_fixture_rows(store: QuestProgressStore, nangong: bool = False) -> Any:
    if nangong:
        rows = read_contact_rows(frame('N01_contacts_card_nangong_todo.png'), ocr('nangong/contacts_card_kk0.json'))
    else:
        rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    return scan_contacts(rows, PROFILES.values(), store)


def complete_lock(store: QuestProgressStore, profile: Any) -> None:
    store.mark_pending(profile.character_id, profile.event_id, profile.card_title)
    store.mark_in_progress(profile.character_id, profile.event_id)
    store.mark_completed(profile.character_id, profile.event_id)


def test_scan_closes_completed_lock_on_done_row(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    complete_lock(store, NANGONG)
    scan = scan_fixture_rows(store)
    assert scan.closed == ('大富翁南宫羽',)
    assert store.state(NANGONG.character_id, NANGONG.event_id) is LockState.CLOSED_DONE
    done_outcome = next(o for o in scan.outcomes if o.row.name == '南宫羽')
    assert done_outcome.reason is ReasonCode.ALREADY_COMPLETED


def test_scan_done_row_without_lock_closes_nothing(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    scan = scan_fixture_rows(store)
    assert scan.closed == ()
    assert scan.stop is None
    done_outcome = next(o for o in scan.outcomes if o.row.name == '南宫羽')
    assert done_outcome.reason is ReasonCode.ALREADY_COMPLETED


def corrupt_store(tmp_path: Path) -> QuestProgressStore:
    path = tmp_path / 'quest_progress.json'
    path.write_text('{{不是json', encoding='utf-8')
    return QuestProgressStore(path)


def test_scan_corrupt_progress_stops(tmp_path: Path) -> None:
    store = corrupt_store(tmp_path)
    scan = scan_fixture_rows(store)
    assert scan.stop is ReasonCode.PROGRESS_UNREADABLE


def test_scan_pending_row_without_profile_is_skipped(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    scan = scan_contacts(rows, [NANGONG], store)
    lucia_outcome = next(o for o in scan.outcomes if o.row.name == '卢西娅')
    assert lucia_outcome.profile is None
    assert lucia_outcome.reason is ReasonCode.SKIPPED_NO_PROFILE


def test_lock_gate_states(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    assert lock_gate(store, LUCIA) is None  # 无锁
    store.mark_pending(LUCIA.character_id, LUCIA.event_id, LUCIA.card_title)
    assert lock_gate(store, LUCIA) is ReasonCode.POSSIBLE_PRIOR_INVITE
    store.mark_in_progress(LUCIA.character_id, LUCIA.event_id)
    assert lock_gate(store, LUCIA) is ReasonCode.POSSIBLE_PRIOR_INVITE


def test_lock_gate_completed_awaiting_then_prior(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    complete_lock(store, LUCIA)
    store.begin_real_run('run-1')
    assert store.run_seq - store.get(LUCIA.character_id, LUCIA.event_id).set_seq == 1
    assert lock_gate(store, LUCIA) is ReasonCode.AWAITING_DONE
    store.begin_real_run('run-2')
    assert store.run_seq - store.get(LUCIA.character_id, LUCIA.event_id).set_seq == 2
    assert lock_gate(store, LUCIA) is ReasonCode.POSSIBLE_PRIOR_INVITE


def test_lock_gate_closed_done_is_workable(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    complete_lock(store, LUCIA)
    store.close_done(LUCIA.card_title)
    assert lock_gate(store, LUCIA) is None


def test_lock_gate_corrupt_progress(tmp_path: Path) -> None:
    store = corrupt_store(tmp_path)
    assert lock_gate(store, LUCIA) is ReasonCode.PROGRESS_UNREADABLE


def scan_with_rows(rows: list[ContactRow], store: QuestProgressStore, profiles: Any = None) -> Any:
    return scan_contacts(rows, list(PROFILES.values()) if profiles is None else profiles, store)


def test_choose_next_prior_invite_stops(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    store.mark_pending(LUCIA.character_id, LUCIA.event_id, LUCIA.card_title)
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    scan = scan_with_rows(rows, store)
    selection = choose_next(scan)
    assert selection.row is None
    assert selection.reason is ReasonCode.POSSIBLE_PRIOR_INVITE
    assert selection.stop is True


def test_choose_next_completed_lock_awaiting_skips_row(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    complete_lock(store, LUCIA)
    store.begin_real_run('run-1')
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    scan = scan_with_rows(rows, store)
    lucia_outcome = next(o for o in scan.outcomes if o.row.name == '卢西娅')
    assert lucia_outcome.reason is ReasonCode.AWAITING_DONE
    selection = choose_next(scan)
    assert selection.row is None  # 等待核实的行被跳过，后面没有别的待办卡
    assert selection.reason is ReasonCode.NO_PENDING_CARD
    assert selection.stop is False


def test_choose_next_completed_lock_two_runs_is_prior_invite(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    complete_lock(store, LUCIA)
    store.begin_real_run('run-1')
    store.begin_real_run('run-2')
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    scan = scan_with_rows(rows, store)
    selection = choose_next(scan)
    assert selection.reason is ReasonCode.POSSIBLE_PRIOR_INVITE
    assert selection.stop is True


def test_choose_next_closed_done_is_workable(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    complete_lock(store, LUCIA)
    store.close_done(LUCIA.card_title)
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    scan = scan_with_rows(rows, store)
    selection = choose_next(scan)
    assert selection.row is not None and selection.row.name == '卢西娅'
    assert selection.profile is LUCIA
    assert selection.reason is None


def test_choose_next_corrupt_progress_stops(tmp_path: Path) -> None:
    store = corrupt_store(tmp_path)
    scan = scan_fixture_rows(store)
    selection = choose_next(scan)
    assert selection.reason is ReasonCode.PROGRESS_UNREADABLE
    assert selection.stop is True


def test_choose_next_max_quests_reached_not_stop(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    scan = scan_with_rows(rows, store)
    selection = choose_next(scan, done_count=3, max_quests=3)
    assert selection.row is None
    assert selection.reason is ReasonCode.MAX_QUESTS_REACHED
    assert selection.stop is False


def test_choose_next_no_pending_card(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    rows = [
        make_row('本', '[已办]猫与狗与邦布与', RowState.DONE, '猫与狗与邦布与'),
        make_row('丽娜', '[图片]', RowState.OTHER, '[图片]'),
    ]
    scan = scan_with_rows(rows, store)
    selection = choose_next(scan)
    assert selection.reason is ReasonCode.NO_PENDING_CARD
    assert selection.stop is False


def test_locate_card(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    scan = scan_with_rows(rows, store)
    found = locate_card(scan, LUCIA)
    assert isinstance(found, ContactRow)
    assert found.name == '卢西娅'
    assert locate_card(scan, NANGONG) is ReasonCode.NO_PENDING_CARD  # 缺席且列表到底
    # 人为构造截断的扫描：列表没到底时缺席 = 滚动未验证
    scan_t = invite_module.ContactScan(
        rows=scan.rows, outcomes=scan.outcomes, truncated=True,
        closed=scan.closed, warnings=scan.warnings,
    )
    assert locate_card(scan_t, NANGONG) is ReasonCode.LIST_SCROLL_UNVERIFIED


# ---------------------------------------------------------------- 卡片读取与核对


def test_read_card_lucia_fixture() -> None:
    card = read_card(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    assert card.title == '特供食谱'
    assert card.has_start_button is True
    assert card.partner_selected is True
    assert card.header_name == '卢西娅'
    assert card.start_xy is not None
    assert abs(card.start_xy[0] - 1154) <= 3
    assert abs(card.start_xy[1] - 766) <= 3


def test_read_card_nangong_fixture() -> None:
    card = read_card(frame('N01_contacts_card_nangong_todo.png'), ocr('nangong/contacts_card_kk0.json'))
    assert card.title == '大富翁南宫羽'
    assert card.has_start_button is True
    assert card.partner_selected is True
    assert card.header_name == '南宫羽'
    assert card.start_xy is not None
    assert abs(card.start_xy[0] - 1154) <= 3
    assert abs(card.start_xy[1] - 766) <= 3


def lucia_row() -> ContactRow:
    rows = read_contact_rows(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    return rows[0]


def test_verify_card_correct_passes() -> None:
    card = read_card(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    assert verify_card(card, lucia_row(), LUCIA, PROFILES.values()) is None


def test_verify_card_wrong_title_profile_swap() -> None:
    card = read_card(frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json'))
    assert verify_card(card, lucia_row(), NANGONG, PROFILES.values()) is ReasonCode.CARD_MISMATCH


def test_verify_card_without_start_button() -> None:
    data = copy.deepcopy(ocr('lucia/contacts.json'))
    data['ocr_texts'] = [t for t in data['ocr_texts'] if '开始邀约同行' not in t['text']]
    card = read_card(frame('L02_contacts_card_lucia_todo.png'), data)
    assert card.has_start_button is False
    assert verify_card(card, lucia_row(), LUCIA, PROFILES.values()) is ReasonCode.CARD_MISMATCH


def test_verify_card_header_is_other_profile() -> None:
    data = copy.deepcopy(ocr('lucia/contacts.json'))
    for entry in data['ocr_texts']:
        if entry['text'] == '卢西娅' and entry['x'] >= 700:
            entry['text'] = '南宫羽'
    card = read_card(frame('L02_contacts_card_lucia_todo.png'), data)
    assert card.header_name == '南宫羽'
    assert verify_card(card, lucia_row(), LUCIA, PROFILES.values()) is ReasonCode.CARD_MISMATCH


def test_verify_card_header_missing() -> None:
    data = copy.deepcopy(ocr('lucia/contacts.json'))
    data['ocr_texts'] = [
        t for t in data['ocr_texts'] if not (t['text'] == '卢西娅' and t['x'] >= 700)
    ]
    card = read_card(frame('L02_contacts_card_lucia_todo.png'), data)
    assert card.header_name is None
    assert verify_card(card, lucia_row(), LUCIA, PROFILES.values()) is ReasonCode.CARD_MISMATCH


# ---------------------------------------------------------------- 确认框决策


def test_decide_confirm_valid_names() -> None:
    decision = decide_confirm('是否向卢西娅·艾洛温发出邀约同行？', LUCIA.full_name_texts)
    assert decision.action is ConfirmAction.CONFIRM
    decision = decide_confirm('是否向南宫羽发出邀约同行？', NANGONG.full_name_texts)
    assert decision.action is ConfirmAction.CONFIRM


def test_decide_confirm_wrong_and_partial_names_stop() -> None:
    wrong = decide_confirm('是否向南宫羽发出邀约同行？', LUCIA.full_name_texts)
    assert wrong.action is ConfirmAction.STOP
    assert wrong.reason is ReasonCode.CONFIRM_NAME_MISMATCH
    partial = decide_confirm('是否向卢西娅发出邀约同行？', LUCIA.full_name_texts)
    assert partial.action is ConfirmAction.STOP
    assert partial.reason is ReasonCode.CONFIRM_NAME_MISMATCH


def test_decide_confirm_consume_text_stops() -> None:
    lines = ['是否向卢西娅·艾洛温发出邀约同行？', '消耗1次数']
    decision = decide_confirm(lines, LUCIA.full_name_texts)
    assert decision.action is ConfirmAction.STOP
    assert decision.reason is ReasonCode.CONSUME_TEXT


def test_decide_confirm_without_invite_line_is_unexpected() -> None:
    decision = decide_confirm(['确认', '取消'], LUCIA.full_name_texts)
    assert decision.action is ConfirmAction.STOP
    assert decision.reason is ReasonCode.UNEXPECTED_SCREEN


def test_decide_confirm_never_cancels() -> None:
    for text in ('是否向卢西娅·艾洛温发出邀约同行？', '是否向陌生人发出邀约同行？', '', '随便一句话'):
        decision = decide_confirm(text, LUCIA.full_name_texts)
        assert decision.action is not ConfirmAction.CANCEL


def test_replay_confirm_box_with_consume_line_stops_before_confirm(tmp_path: Path) -> None:
    consume_box = copy.deepcopy(ocr('lucia/start_confirm.json'))
    consume_box['ocr_texts'].append(
        {'text': '消耗1次数', 'x': 900, 'y': 560, 'width': 100, 'height': 30}
    )
    scenes = lucia_scenes()
    scenes['confirm'] = (frame('L03_invite_confirm_box_lucia.png'), consume_box)
    game = ScriptedGame(scenes, 'world')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.CONSUME_TEXT
    assert labels(result) == ['open_knock_knock', 'start_invite']
    assert 'confirm_invite' not in labels(result)


# ---------------------------------------------------------------- 入口续跑判断


def obs_of(frame_name: str, ocr_rel: str) -> Any:
    return build_observation(frame(frame_name), ocr(ocr_rel))


def test_decide_resume_world_plain_proceeds(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    decision = decide_resume(obs_of('L01_world_normal_before_open.png', 'lucia/start.json'), PROFILES.values(), store)
    assert decision.kind is ResumeKind.PROCEED


def test_decide_resume_companion_world_skips_invite(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    decision = decide_resume(obs_of('L05_world_hud_accompany_label_arrows.png', 'lucia/trans01.json'), PROFILES.values(), store)
    assert decision.kind is ResumeKind.SKIP_INVITE
    assert decision.profile is LUCIA
    decision = decide_resume(obs_of('N02_world_after_invite_star_above_npc.png', 'nangong/c2p1_post.json'), PROFILES.values(), store)
    assert decision.kind is ResumeKind.SKIP_INVITE
    assert decision.profile is NANGONG


def replaced_tracker(ocr_rel: str, old_contains: str, new_text: str) -> dict:
    data = copy.deepcopy(ocr(ocr_rel))
    for entry in data['ocr_texts']:
        if old_contains in entry['text']:
            entry['text'] = new_text
    return data


def test_decide_resume_other_companion_tracker_stops(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    data = replaced_tracker('lucia/trans01.json', '和卢西娅', '和本在光映广场见面')
    observation = build_observation(frame('L05_world_hud_accompany_label_arrows.png'), data)
    decision = decide_resume(observation, PROFILES.values(), store)
    assert decision.kind is ResumeKind.STOP
    assert decision.reason is ReasonCode.OTHER_COMPANION_ACTIVE


def test_decide_resume_tracker_removed_is_unknown(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    data = copy.deepcopy(ocr('lucia/trans01.json'))
    data['ocr_texts'] = [t for t in data['ocr_texts'] if '和卢西娅' not in t['text']]
    observation = build_observation(frame('L05_world_hud_accompany_label_arrows.png'), data)
    decision = decide_resume(observation, PROFILES.values(), store)
    assert decision.kind is ResumeKind.STOP
    assert decision.reason is ReasonCode.COMPANION_UNKNOWN


def test_decide_resume_free_world_without_lock_is_unknown(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    decision = decide_resume(obs_of('L11_world_free_companion.png', 'lucia/dlg23.json'), PROFILES.values(), store)
    assert decision.kind is ResumeKind.STOP
    assert decision.reason is ReasonCode.COMPANION_UNKNOWN


def test_decide_resume_free_world_with_matching_lock_skips(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    store.mark_pending(LUCIA.character_id, LUCIA.event_id, LUCIA.card_title)
    store.mark_in_progress(LUCIA.character_id, LUCIA.event_id)
    store.checkpoint(LUCIA.character_id, LUCIA.event_id, 'main', True, False)
    decision = decide_resume(obs_of('L11_world_free_companion.png', 'lucia/dlg23.json'), PROFILES.values(), store)
    assert decision.kind is ResumeKind.SKIP_INVITE
    assert decision.profile is LUCIA
    assert decision.free_walk is True
    assert decision.lock is LockState.IN_PROGRESS


def test_decide_resume_free_world_with_two_locks_is_unknown(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    for profile in (LUCIA, NANGONG):
        store.mark_pending(profile.character_id, profile.event_id, profile.card_title)
        store.mark_in_progress(profile.character_id, profile.event_id)
        store.checkpoint(profile.character_id, profile.event_id, 'main', True, False)
    decision = decide_resume(obs_of('L11_world_free_companion.png', 'lucia/dlg23.json'), PROFILES.values(), store)
    assert decision.kind is ResumeKind.STOP
    assert decision.reason is ReasonCode.COMPANION_UNKNOWN


def test_decide_resume_dialogue_speaker_skips_invite(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    # L06 + dlg03 是选项/对话画面，说话人区有「卢西娅」
    decision = decide_resume(obs_of('L06_choice_single_option_a.png', 'lucia/dlg03.json'), PROFILES.values(), store)
    assert decision.kind is ResumeKind.SKIP_INVITE
    assert decision.profile is LUCIA


def test_decide_resume_dialogue_unknown_speaker_stops(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    data = copy.deepcopy(ocr('lucia/dlg03.json'))
    for entry in data['ocr_texts']:
        if entry['text'] == '卢西娅':
            entry['text'] = '局促的业务员'
    observation = build_observation(frame('L06_choice_single_option_a.png'), data)
    decision = decide_resume(observation, PROFILES.values(), store)
    assert decision.kind is ResumeKind.STOP
    assert decision.reason is ReasonCode.COMPANION_UNKNOWN


def test_decide_resume_unknown_screen_is_unexpected(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    observation = build_observation(black_frame(), {'ocr_texts': []})
    decision = decide_resume(observation, PROFILES.values(), store)
    assert decision.kind is ResumeKind.STOP
    assert decision.reason is ReasonCode.UNEXPECTED_SCREEN


# ---------------------------------------------------------------- 全流程回放


def test_run_invite_lucia_end_to_end(tmp_path: Path) -> None:
    lock_at_start_click: list[LockState | None] = []
    store = make_store(tmp_path)

    def on_click(x: int, y: int) -> None:
        if abs(x - 1154) <= 40 and abs(y - 766) <= 40:
            lock_at_start_click.append(store.state(LUCIA.character_id, LUCIA.event_id))

    game = ScriptedGame(lucia_scenes(), 'world', on_click=on_click)
    wire_lucia_happy(game)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.INVITED
    assert result.profile is LUCIA
    assert result.reason is None
    assert labels(result) == ['open_knock_knock', 'start_invite', 'confirm_invite', 'intertitle_continue']
    assert ReasonCode.WAIT_LOADING in result.signals
    assert store.state(LUCIA.character_id, LUCIA.event_id) is LockState.IN_PROGRESS
    assert store.run_seq == 0  # invite 不调 begin_real_run
    assert lock_at_start_click == [LockState.INVITE_UNCONFIRMED]  # mark_pending 在点开始之前


def test_run_invite_lucia_with_in_knock_knock_true(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store, in_knock_knock=lambda frame_obj: True)
    assert result.outcome is InviteOutcome.INVITED
    assert labels(result) == ['open_knock_knock', 'start_invite', 'confirm_invite', 'intertitle_continue']


def test_run_invite_in_knock_knock_false_stops_unexpected(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store, in_knock_knock=lambda frame_obj: False)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.UNEXPECTED_SCREEN
    assert labels(result) == ['open_knock_knock']


def test_run_invite_nangong_from_contacts(tmp_path: Path) -> None:
    game = ScriptedGame(nangong_scenes(), 'contacts')
    wire_nangong_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), {'nangong_yu': NANGONG}, store)
    assert result.outcome is InviteOutcome.INVITED
    assert result.profile is NANGONG
    assert labels(result) == ['start_invite', 'confirm_invite']
    assert result.scan is not None
    skipped = [o for o in result.scan.outcomes if o.reason is ReasonCode.SKIPPED_NO_PROFILE]
    assert len(skipped) == 1 and skipped[0].row.name == '卢西娅'
    assert store.state(NANGONG.character_id, NANGONG.event_id) is LockState.IN_PROGRESS


def test_run_invite_nangong_from_world(tmp_path: Path) -> None:
    game = ScriptedGame(nangong_scenes(), 'world')
    wire_nangong_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), {'nangong_yu': NANGONG}, store)
    assert result.outcome is InviteOutcome.INVITED
    assert labels(result) == ['open_knock_knock', 'start_invite', 'confirm_invite']


def test_run_invite_nangong_with_row_selection(tmp_path: Path) -> None:
    # 通讯录右栏还是卢西娅的卡，要点南宫羽行切过去。行 OCR 基于卢西娅卡改的：
    # 南宫羽行换成 [待办]，右栏保持卢西娅卡片。
    contacts_lucia_card = copy.deepcopy(ocr('lucia/contacts.json'))
    for entry in contacts_lucia_card['ocr_texts']:
        if entry['text'] == '[已办]大富翁南宫羽':
            entry['text'] = '[待办]大富翁南宫羽'
    scenes = nangong_scenes()
    scenes['contacts_lucia'] = (frame('L02_contacts_card_lucia_todo.png'), contacts_lucia_card)
    game = ScriptedGame(scenes, 'contacts_lucia')
    game.add_transition('contacts_lucia', rect_around(417, 486, 30), 'contacts')  # 南宫羽行名字中心
    game.add_transition('contacts', rect_around(1154, 766, 40), 'confirm')
    game.add_transition('confirm', rect_around(1149, 648, 40), 'loading')
    game.add_timed('loading', 3.0, 'world_c')
    store = make_store(tmp_path)
    result = run_invite(game.ports(), {'nangong_yu': NANGONG}, store)
    assert result.outcome is InviteOutcome.INVITED
    assert labels(result) == ['select_row', 'start_invite', 'confirm_invite']
    select_click = result.clicks[0]
    assert abs(select_click[1] - 417) <= 30 and abs(select_click[2] - 486) <= 30


# ---------------------------------------------------------------- 负例回放


def test_negative_start_click_unacknowledged(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    # 故意不接开始按钮的转移：点了没反应
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.UNACKNOWLEDGED_CLICK
    assert labels(result) == ['open_knock_knock', 'start_invite']
    assert store.state(LUCIA.character_id, LUCIA.event_id) is LockState.INVITE_UNCONFIRMED


def test_negative_open_click_unacknowledged(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    # 故意不接敲门入口的转移
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.UNACKNOWLEDGED_CLICK
    assert labels(result) == ['open_knock_knock']


def test_negative_confirm_click_unacknowledged(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    game.add_transition('contacts', rect_around(1154, 766, 40), 'confirm')
    # 故意不接确认按钮的转移：确认框一直在
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.UNACKNOWLEDGED_CLICK
    assert labels(result) == ['open_knock_knock', 'start_invite', 'confirm_invite']


def test_negative_loading_never_ends_times_out(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    game.add_transition('contacts', rect_around(1154, 766, 40), 'confirm')
    game.add_transition('confirm', rect_around(1149, 648, 40), 'loading')
    # 故意不加定时转移：加载永不结束
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.TIMEOUT_LOADING
    assert 90 <= game.elapsed < 100


def test_negative_intertitle_text_mismatch(tmp_path: Path) -> None:
    wrong_intertitle = copy.deepcopy(ocr('lucia/world_arrival.json'))
    for entry in wrong_intertitle['ocr_texts']:
        if '见面了' in entry['text']:
            entry['text'] = '和卢西娅在六分街玩具店门口见面了'
    scenes = lucia_scenes()
    scenes['intertitle'] = (frame('L04_intertitle_arrival.png'), wrong_intertitle)
    game = ScriptedGame(scenes, 'world')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.INTERTITLE_MISMATCH
    assert 'intertitle_continue' not in labels(result)
    assert labels(result) == ['open_knock_knock', 'start_invite', 'confirm_invite']


def test_negative_intertitle_for_profile_without_one(tmp_path: Path) -> None:
    # 南宫羽档案没有到达旁白；邀约后却出现旁白 = 对不上，停手
    scenes = nangong_scenes()
    scenes['intertitle'] = (frame('L04_intertitle_arrival.png'), ocr('lucia/world_arrival.json'))
    game = ScriptedGame(scenes, 'contacts')
    game.add_transition('contacts', rect_around(1154, 766, 40), 'confirm')
    game.add_transition('confirm', rect_around(1149, 648, 40), 'loading')
    game.add_timed('loading', 3.0, 'intertitle')
    store = make_store(tmp_path)
    result = run_invite(game.ports(), {'nangong_yu': NANGONG}, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.INTERTITLE_MISMATCH
    assert 'intertitle_continue' not in labels(result)


def test_negative_world_shows_other_companion(tmp_path: Path) -> None:
    scenes = lucia_scenes()
    scenes['world_c'] = (frame('N02_world_after_invite_star_above_npc.png'), ocr('nangong/c2p1_post.json'))
    game = ScriptedGame(scenes, 'world')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.OTHER_COMPANION_ACTIVE


def test_negative_card_start_button_unreadable(tmp_path: Path) -> None:
    # 开始按钮被 OCR 重复检测（两条一样的文字）=> 按钮状态不可读，卡片核对失败关闭。
    # 直接删掉按钮文字会让画面降级成 CONTACT_LIST 并触发选行点击，所以用重复检测构造。
    doubled = copy.deepcopy(ocr('lucia/contacts.json'))
    start_entry = next(t for t in doubled['ocr_texts'] if '开始邀约同行' in t['text'])
    doubled['ocr_texts'].append(dict(start_entry))
    scenes = lucia_scenes()
    scenes['contacts'] = (frame('L02_contacts_card_lucia_todo.png'), doubled)
    game = ScriptedGame(scenes, 'world')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.CARD_MISMATCH
    assert labels(result) == ['open_knock_knock']


def test_negative_confirm_wrong_name(tmp_path: Path) -> None:
    # 卢西娅的流程里确认框却写着南宫羽（text-only 合成，无实拍）
    scenes = lucia_scenes()
    scenes['confirm'] = (frame('L03_invite_confirm_box_lucia.png'), nangong_confirm_ocr())
    game = ScriptedGame(scenes, 'world')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.CONFIRM_NAME_MISMATCH
    assert 'confirm_invite' not in labels(result)
    assert store.state(LUCIA.character_id, LUCIA.event_id) is LockState.INVITE_UNCONFIRMED


def test_negative_corrupt_progress_at_start(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    wire_lucia_happy(game)
    store = corrupt_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.PROGRESS_UNREADABLE
    assert labels(result) == ['open_knock_knock']  # 开门之后不再有点击


def test_negative_in_progress_lock_stops_before_start(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    store.mark_pending(LUCIA.character_id, LUCIA.event_id, LUCIA.card_title)
    store.mark_in_progress(LUCIA.character_id, LUCIA.event_id)
    game = ScriptedGame(lucia_scenes(), 'world')
    wire_lucia_happy(game)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.POSSIBLE_PRIOR_INVITE
    assert 'start_invite' not in labels(result)
    assert store.state(LUCIA.character_id, LUCIA.event_id) is LockState.IN_PROGRESS


def test_negative_completed_lock_awaiting_done_no_quest(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    complete_lock(store, LUCIA)
    store.begin_real_run('run-1')
    game = ScriptedGame(lucia_scenes(), 'contacts')
    wire_lucia_happy(game)
    result = run_invite(game.ports(), {'lucia': LUCIA}, store)
    assert result.outcome is InviteOutcome.NO_QUEST
    assert result.reason is ReasonCode.NO_PENDING_CARD
    assert result.scan is not None
    awaiting = [o for o in result.scan.outcomes if o.reason is ReasonCode.AWAITING_DONE]
    assert len(awaiting) == 1 and awaiting[0].row.name == '卢西娅'
    assert 'start_invite' not in labels(result)
    assert labels(result) == []


def test_negative_user_stop_from_start(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'world')
    wire_lucia_happy(game)
    game._stopped = True
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.USER_STOP
    assert labels(result) == []
    assert game.clicks == []


def test_negative_unknown_screen_at_entry(tmp_path: Path) -> None:
    scenes = {'blank': (black_frame(), {'ocr_texts': []})}
    game = ScriptedGame(scenes, 'blank')
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store)
    assert result.outcome is InviteOutcome.STOPPED
    assert result.reason is ReasonCode.UNEXPECTED_SCREEN
    assert labels(result) == []


def test_negative_max_quests_reached(tmp_path: Path) -> None:
    game = ScriptedGame(lucia_scenes(), 'contacts')
    wire_lucia_happy(game)
    store = make_store(tmp_path)
    result = run_invite(game.ports(), PROFILES, store, done_count=3, max_quests=3)
    assert result.outcome is InviteOutcome.NO_QUEST
    assert result.reason is ReasonCode.MAX_QUESTS_REACHED
    assert 'start_invite' not in labels(result)


def test_missing_click_port_raises(tmp_path: Path) -> None:
    ports = QuestPorts(
        screenshot=lambda: black_frame(),
        ocr=lambda frame_obj, rect=None: {'ocr_texts': []},
        sleep=lambda seconds: None,
        is_stopped=lambda: False,
    )
    with pytest.raises(ValueError):
        run_invite(ports, PROFILES, make_store(tmp_path))


# ---------------------------------------------------------------- 源码卫生


def test_invite_source_hygiene() -> None:
    source = (Path(__file__).parent.parent / 'knock_knock_mac' / 'quest' / 'invite.py').read_text(encoding='utf-8')
    for banned in ('剩余邀约', '录像店', 'Transport', 'transport'):
        assert banned not in source
    assert 'from ..app' not in source
    assert 'ports.click' not in source  # 所有点击必须走 guard.gated_click


def test_scan_warnings_include_list_truncated_for_bottom_row(tmp_path: Path) -> None:
    synthetic = {'ocr_texts': [
        {'text': 'knock knock', 'x': 350, 'y': 138, 'width': 216, 'height': 35},
        {'text': '卢西娅', 'x': 381, 'y': 764, 'width': 72, 'height': 33},
        {'text': '[待办]特供食谱', 'x': 381, 'y': 799, 'width': 144, 'height': 30},
    ]}
    rows = read_contact_rows(black_frame(), synthetic)
    store = make_store(tmp_path)
    scan = scan_contacts(rows, PROFILES.values(), store)
    assert scan.truncated is True
    assert ReasonCode.LIST_TRUNCATED in scan.warnings


# ---------------------------------------------------------------- 邀约确认后的过渡帧


REMIEL = PROFILES['remiel_until_sea_blue']


def blank_transition_ocr() -> dict:
    """确认后短暂的 UID/0 过渡帧。origin: text-only, live 2026-12-05 OCR。"""
    return {'ocr_texts': [
        {'text': '0', 'x': 100, 'y': 100},
        {'text': 'UID:1301249270', 'x': 1500, 'y': 1030},
    ]}


def remiel_arrival_ocr() -> dict:
    data = copy.deepcopy(ocr('lucia/world_arrival.json'))
    for entry in data['ocr_texts']:
        if '见面了' in entry['text']:
            entry['text'] = '和蕾米埃尔在厄匹斯港见面了'
    return data


def remiel_tracker_ocr() -> dict:
    data = copy.deepcopy(ocr('lucia/trans01.json'))
    for entry in data['ocr_texts']:
        if '和卢西娅在' in entry['text']:
            entry['text'] = '和蕾米埃尔在『厄匹斯港』见面'
    return data


def remiel_transition_scenes() -> dict[str, tuple[Any, dict]]:
    return {
        'blank': (frame('L01_world_normal_before_open.png'), blank_transition_ocr()),
        'loading': (frame('N14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json')),
        'intertitle': (frame('L04_intertitle_arrival.png'), remiel_arrival_ocr()),
        'world_remiel': (frame('L05_world_hud_accompany_label_arrows.png'), remiel_tracker_ocr()),
    }


def test_await_world_tolerates_blank_transition_before_loading(tmp_path: Path) -> None:
    game = ScriptedGame(remiel_transition_scenes(), 'blank')
    game.add_timed('blank', 0.5, 'loading')
    game.add_timed('loading', 0.5, 'intertitle')
    game.add_transition('intertitle', rect_around(957, 594, 40), 'world_remiel')
    session = invite_module._Session(game.ports(), PROFILES, make_store(tmp_path), None)
    assert session.await_world(REMIEL) is None
    assert [label for label, _, _ in session.clicks] == ['intertitle_continue']


def test_await_world_blank_without_progress_is_bounded_unexpected(tmp_path: Path) -> None:
    game = ScriptedGame(remiel_transition_scenes(), 'blank')
    session = invite_module._Session(game.ports(), PROFILES, make_store(tmp_path), None)
    assert session.await_world(REMIEL) is ReasonCode.UNEXPECTED_SCREEN
    assert session.clicks == []
    assert game.elapsed >= invite_module.PRE_LOAD_READS


def test_video_derived_message_tab_rows_parse() -> None:
    """Video derived message tab rows parse."""
    obs = build_observation(frame('V01_message_tab_nangong_done_video.png'), ocr('video/msgtab_f07.json'))
    rows = rows_from_observation(obs)
    assert rows, 'no rows parsed from the video-derived message-tab frame'
    assert on_message_tab_rows(tuple(row.state for row in rows)), [r.preview for r in rows]
    by_name = {row.name: row for row in rows}
    assert '南宫羽' in by_name, [r.name for r in rows]
    # Video compression causes OCR to read an extra 'S' at (326, 377).
    # The row therefore has an OTHER preview; do not assert it is DONE.
    # The completed-card text is present in OCR; a game capture may differ.
    assert by_name['南宫羽'].preview == 'S'
    assert any('羽毛和太阳一起' in i.text and '已办' in i.text for i in obs.items)
    assert '卢西娅' in by_name, [r.name for r in rows]
    assert by_name['卢西娅'].state is RowState.DONE
    assert '特供食谱' in by_name['卢西娅'].title


def test_scan_closes_only_feather_of_two_exit_records(tmp_path: Path) -> None:
    """Scan closes only feather of two exit records."""
    store = make_store(tmp_path)
    for profile in (PROFILES['nangong_tycoon'], PROFILES['nangong_feather_sun']):
        store.mark_pending(profile.character_id, profile.event_id, profile.card_title)
        store.mark_in_progress(profile.character_id, profile.event_id)
        store.checkpoint(profile.character_id, profile.event_id, 'exit|x_choice', main_done=True, trust_seen=False)
    row = ContactRow('南宫羽', '[已办]羽毛和太阳一起', RowState.DONE, '羽毛和太阳一起', 420, 360)
    scan = scan_contacts([row], PROFILES.values(), store)
    assert scan.closed == ('羽毛和太阳一起落下',), scan.closed
    assert store.state('nangong_yu', 'nangong_feather_sun') is LockState.CLOSED_DONE
    assert store.state('nangong_yu', 'nangong_tycoon') is LockState.IN_PROGRESS
