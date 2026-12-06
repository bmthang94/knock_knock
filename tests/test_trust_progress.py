"""进度文件严格性测试：坏文件 = 状态不可读，绝不覆盖、绝不重发。纯 python。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from knock_knock_mac.trust.profiles import BEN, BEN_LUMINA_SQUARE
from knock_knock_mac.trust.progress import (
    ProgressStore,
    ProgressUnreadable,
    Stage,
    appointment_key,
)


@pytest.fixture()
def store_path(tmp_path: Path) -> Path:
    return tmp_path / 'progress.json'


def _key() -> str:
    key = appointment_key(BEN, '11月27日', '上午')
    assert key is not None
    return key


def _valid_payload() -> dict:
    return {
        'records': {
            'ben|needle_caviar_can|d|s': {
                'key': 'ben|needle_caviar_can|d|s',
                'character_id': 'ben',
                'event_id': 'needle_caviar_can',
                'slot_text': 's',
                'stage': 'completed',
                'answered_steps': 4,
            },
        },
    }


class TestValidRoundtrip:
    def test_missing_file_clean(self, store_path: Path) -> None:
        store = ProgressStore(store_path)
        assert store.load_error is False
        assert store.invite_possibly_sent(BEN) is False

    def test_roundtrip(self, store_path: Path) -> None:
        store = ProgressStore(store_path)
        key = _key()
        store.record_step(key, 2)
        store2 = ProgressStore(store_path)
        rec = store2.get(key)
        assert rec is not None and rec.answered_steps == 2
        assert store2.load_error is False

    def test_valid_file_loads(self, store_path: Path) -> None:
        store_path.write_text(json.dumps(_valid_payload()), encoding='utf-8')
        store = ProgressStore(store_path)
        assert store.load_error is False
        assert store.completed_count('ben', 'needle_caviar_can') == 1

    def test_record_completion_counts_once(self, store_path: Path) -> None:
        store = ProgressStore(store_path)
        key = _key()
        assert store.record_completion(key) is True
        assert store.record_completion(key) is False
        assert store.completed_count('ben', 'needle_caviar_can') == 1

    def test_distinct_appointment_counts_again(self, store_path: Path) -> None:
        store = ProgressStore(store_path)
        key1 = _key()
        key2 = appointment_key(BEN, '11月28日', '夜晚')
        assert key2 is not None
        store.record_completion(key1)
        store.record_completion(key2)
        assert store.completed_count('ben', 'needle_caviar_can') == 2

    def test_witnessed_lumina_starts_have_distinct_completion_keys(self, store_path: Path) -> None:
        route = BEN_LUMINA_SQUARE
        store = ProgressStore(store_path)
        first = store.begin_encounter(route, 'opening', None)
        store.checkpoint_encounter(first, 'middle', answered=2)
        store = ProgressStore(store_path)
        assert store.resume_encounter(route, 'middle') == first
        assert store.get(first).answered_steps == 2
        assert store.record_completion(first)

        store = ProgressStore(store_path)
        assert not store.record_completion(first)
        second = store.begin_encounter(route, 'opening', None)
        assert second != first
        assert store.record_completion(second)
        assert ProgressStore(store_path).completed_count(route.character_id, route.event_id) == 2

    def test_invite_pending_persists_across_restart(self, store_path: Path) -> None:
        ProgressStore(store_path).mark_invite_unconfirmed(BEN)
        assert ProgressStore(store_path).invite_possibly_sent(BEN) is True

    def test_clear_pending(self, store_path: Path) -> None:
        store = ProgressStore(store_path)
        store.mark_invite_unconfirmed(BEN)
        store.clear_pending(BEN)
        assert store.invite_possibly_sent(BEN) is False


# ─── 坏文件形状：全部 load_error ────────────────────────────

BAD_SHAPES = {
    'list': '[]',
    'empty_dict': '{}',
    'records_list': '{"records": []}',
    'bare_string': '"x"',
    'null': 'null',
    'empty_file': '',
    'not_json': '{{不是json',
    'record_missing_fields': json.dumps({'records': {'k': {'key': 'k'}}}),
    'record_key_mismatch': json.dumps({'records': {'a': {
        'key': 'b', 'character_id': 'ben', 'event_id': 'needle_caviar_can',
        'slot_text': 's', 'stage': 'completed', 'answered_steps': 1,
    }}}),
    'bad_stage': json.dumps({'records': {'k': {
        'key': 'k', 'character_id': 'ben', 'event_id': 'needle_caviar_can',
        'slot_text': 's', 'stage': '不存在的阶段', 'answered_steps': 1,
    }}}),
    'negative_steps': json.dumps({'records': {'k': {
        'key': 'k', 'character_id': 'ben', 'event_id': 'needle_caviar_can',
        'slot_text': 's', 'stage': 'completed', 'answered_steps': -1,
    }}}),
    'bool_steps': json.dumps({'records': {'k': {
        'key': 'k', 'character_id': 'ben', 'event_id': 'needle_caviar_can',
        'slot_text': 's', 'stage': 'completed', 'answered_steps': True,
    }}}),
    'str_steps': json.dumps({'records': {'k': {
        'key': 'k', 'character_id': 'ben', 'event_id': 'needle_caviar_can',
        'slot_text': 's', 'stage': 'completed', 'answered_steps': '2',
    }}}),
    'non_str_character': json.dumps({'records': {'k': {
        'key': 'k', 'character_id': 1, 'event_id': 'needle_caviar_can',
        'slot_text': 's', 'stage': 'completed', 'answered_steps': 1,
    }}}),
}


class TestCorruptShapes:
    @pytest.mark.parametrize('content', BAD_SHAPES.values(), ids=BAD_SHAPES.keys())
    def test_bad_shape_load_error(self, store_path: Path, content: str) -> None:
        store_path.write_text(content, encoding='utf-8')
        store = ProgressStore(store_path)
        assert store.load_error is True
        assert store.get(_key()) is None
        assert store.invite_possibly_sent(BEN) is True
        assert store.completed_count('ben', 'needle_caviar_can') == 0

    def test_undecodable_bytes(self, store_path: Path) -> None:
        store_path.write_bytes(b'\xff\xfe\x00\x01')
        store = ProgressStore(store_path)
        assert store.load_error is True

    def test_read_oserror(self, store_path: Path) -> None:
        # 目录冒充文件 → 读取 OSError
        store_path.mkdir()
        store = ProgressStore(store_path)
        assert store.load_error is True


class TestCorruptNeverOverwritten:
    def _corrupt_store(self, store_path: Path) -> tuple[ProgressStore, bytes]:
        bad = b'{"records": []}'
        store_path.write_bytes(bad)
        store = ProgressStore(store_path)
        assert store.load_error is True
        return store, bad

    def test_every_mutation_raises_and_file_untouched(self, store_path: Path) -> None:
        store, bad = self._corrupt_store(store_path)
        key = _key()
        from knock_knock_mac.trust.progress import AppointmentRecord
        rec = AppointmentRecord(
            key=key, character_id='ben', event_id='needle_caviar_can',
            slot_text='s', stage=Stage.IN_ENCOUNTER, answered_steps=0,
        )
        for mutate in (
            lambda: store.put(rec),
            lambda: store.mark_invite_unconfirmed(BEN),
            lambda: store.clear_pending(BEN),
            lambda: store.record_step(key, 1),
            lambda: store.record_completion(key),
        ):
            with pytest.raises(ProgressUnreadable):
                mutate()
            assert store_path.read_bytes() == bad, '坏文件被覆盖了'
