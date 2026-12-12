"""同伴任务锁状态、原子写和 run_seq 测试。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from knock_knock_mac.quest.progress import (
    LockConflict,
    LockState,
    ProgressUnreadable,
    QuestProgressStore,
    quest_progress_path,
)


@pytest.fixture()
def path(tmp_path: Path) -> Path:
    return tmp_path / 'quest_progress.json'


def open_lock(store: QuestProgressStore) -> None:
    store.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    store.mark_in_progress('lucia', 'lucia_special_recipe')


def test_missing_file_is_empty_and_run_seq_zero(path: Path) -> None:
    store = QuestProgressStore(path)
    assert store.load_error is False
    assert store.run_seq == 0
    assert store.state('lucia', 'lucia_special_recipe') is None


def test_valid_state_machine_persists(path: Path) -> None:
    store = QuestProgressStore(path)
    store.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.INVITE_UNCONFIRMED
    store.mark_in_progress('lucia', 'lucia_special_recipe')
    store.checkpoint('lucia', 'lucia_special_recipe', 'main', main_done=True, trust_seen=False)
    store.mark_completed('lucia', 'lucia_special_recipe')
    reloaded = QuestProgressStore(path)
    record = reloaded.get('lucia', 'lucia_special_recipe')
    assert record is not None
    assert record.state == LockState.COMPLETED
    assert record.stage == 'main'
    assert record.main_done is True
    assert record.trust_seen is False
    assert record.set_seq == 0


def test_pending_verify_then_close_done(path: Path) -> None:
    store = QuestProgressStore(path)
    open_lock(store)
    store.mark_pending_verify('lucia', 'lucia_special_recipe')
    assert store.get('lucia', 'lucia_special_recipe').set_seq == 0
    store.close_done('特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.CLOSED_DONE


def test_invalid_transitions_raise_lock_conflict(path: Path) -> None:
    store = QuestProgressStore(path)
    with pytest.raises(LockConflict):
        store.mark_in_progress('lucia', 'lucia_special_recipe')
    store.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    with pytest.raises(LockConflict):
        store.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    with pytest.raises(LockConflict):
        store.mark_completed('lucia', 'lucia_special_recipe')


def test_mark_pending_allowed_again_after_closed(path: Path) -> None:
    store = QuestProgressStore(path)
    open_lock(store)
    store.mark_completed('lucia', 'lucia_special_recipe')
    store.close_done('特供食谱')
    store.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.INVITE_UNCONFIRMED


def test_close_expired_reserved_unit_path(path: Path) -> None:
    store = QuestProgressStore(path)
    open_lock(store)
    store.close_expired('lucia', 'lucia_special_recipe')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.CLOSED_EXPIRED


def test_corrupt_file_raises_on_state_and_never_overwrites(path: Path) -> None:
    bad = b'{"run_seq": 7, "records": []}'
    path.write_bytes(bad)
    store = QuestProgressStore(path)
    assert store.load_error is True
    with pytest.raises(ProgressUnreadable):
        store.state('lucia', 'lucia_special_recipe')
    with pytest.raises(ProgressUnreadable):
        store.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    with pytest.raises(ProgressUnreadable):
        store.begin_real_run('run-x')
    assert path.read_bytes() == bad


def test_begin_real_run_increments_exactly_once_and_persists(path: Path) -> None:
    store = QuestProgressStore(path)
    assert store.begin_real_run('run-1') == 1
    assert store.begin_real_run('run-2') == 2
    reloaded = QuestProgressStore(path)
    assert reloaded.run_seq == 2


def test_begin_real_run_rejects_empty_run_id_without_increment(path: Path) -> None:
    store = QuestProgressStore(path)
    with pytest.raises(ValueError):
        store.begin_real_run('')
    assert store.run_seq == 0


def test_set_seq_uses_current_run_seq(path: Path) -> None:
    store = QuestProgressStore(path)
    store.begin_real_run('run-1')
    store.begin_real_run('run-2')
    open_lock(store)
    store.mark_completed('lucia', 'lucia_special_recipe')
    record = store.get('lucia', 'lucia_special_recipe')
    assert record is not None and record.set_seq == 2


def test_awaiting_done_sequence_threshold_contract(path: Path) -> None:
    store = QuestProgressStore(path)
    store.begin_real_run('run-1')
    open_lock(store)
    store.mark_completed('lucia', 'lucia_special_recipe')
    record = store.get('lucia', 'lucia_special_recipe')
    assert record is not None and record.set_seq == 1
    # 契约：run_seq - set_seq 为 0/1 是 awaiting_done，为 2 起是 possible_prior_invite
    assert [(seq - record.set_seq) <= 1 for seq in (1, 2)] == [True, True]
    assert not ((3 - record.set_seq) <= 1)


def test_atomic_writer_leaves_no_tmp_files_and_valid_json(path: Path) -> None:
    store = QuestProgressStore(path)
    open_lock(store)
    payload = json.loads(path.read_text(encoding='utf-8'))
    assert set(payload) == {'run_seq', 'records'}
    assert not list(path.parent.glob('*.tmp'))


def test_quest_progress_path_next_to_trust(tmp_path: Path) -> None:
    assert quest_progress_path(tmp_path) == tmp_path / 'quest_progress.json'


# ---------------------------------------------------------------- Close completed cards for in-progress exit records


def open_exit_lock(store: QuestProgressStore, stage: str = 'exit|envy_choice', main_done: bool = True) -> None:
    """Create an in-progress exit record with the main quest completed."""
    store.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    store.mark_in_progress('lucia', 'lucia_special_recipe')
    store.checkpoint('lucia', 'lucia_special_recipe', stage, main_done=main_done, trust_seen=False)


def test_close_done_accepts_in_progress_exit_main_done(path: Path) -> None:
    store = QuestProgressStore(path)
    open_exit_lock(store)
    store.close_done('特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.CLOSED_DONE
    record = store.get('lucia', 'lucia_special_recipe')
    assert record.set_seq is None  # Other fields remain unchanged


def test_close_done_rejects_in_progress_non_exit_stage(path: Path) -> None:
    store = QuestProgressStore(path)
    open_exit_lock(store, stage='goto|envy_choice')
    with pytest.raises(LockConflict):
        store.close_done('特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.IN_PROGRESS


def test_close_done_rejects_in_progress_exit_without_main_done(path: Path) -> None:
    store = QuestProgressStore(path)
    open_exit_lock(store, main_done=False)
    with pytest.raises(LockConflict):
        store.close_done('特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.IN_PROGRESS


def test_close_done_rejects_two_matching_records(path: Path) -> None:
    store = QuestProgressStore(path)
    open_exit_lock(store)
    store.mark_pending('lucia', 'lucia_copy', '特供食谱')
    store.mark_in_progress('lucia', 'lucia_copy')
    store.checkpoint('lucia', 'lucia_copy', 'exit|x', main_done=True, trust_seen=False)
    with pytest.raises(LockConflict):
        store.close_done('特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.IN_PROGRESS
    assert store.state('lucia', 'lucia_copy') == LockState.IN_PROGRESS


def test_close_done_completed_and_pending_verify_unchanged(path: Path) -> None:
    store = QuestProgressStore(path)
    open_lock(store)
    store.mark_completed('lucia', 'lucia_special_recipe')
    store.close_done('特供食谱')
    assert store.state('lucia', 'lucia_special_recipe') == LockState.CLOSED_DONE

    store2 = QuestProgressStore(path.parent / 'p2' / 'quest_progress.json')
    store2.mark_pending('lucia', 'lucia_special_recipe', '特供食谱')
    store2.mark_in_progress('lucia', 'lucia_special_recipe')
    store2.mark_pending_verify('lucia', 'lucia_special_recipe')
    store2.close_done('特供食谱')
    assert store2.state('lucia', 'lucia_special_recipe') == LockState.CLOSED_DONE
