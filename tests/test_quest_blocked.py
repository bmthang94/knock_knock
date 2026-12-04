"""阻挡记忆测试。"""
from __future__ import annotations

from knock_knock_mac.quest.blocked import BlockedMemory, BlockKey, sector_of

KEY = BlockKey('meet', '下午', (3, 4))


def test_sector_math_nearest_45() -> None:
    assert sector_of(2.0) == 0.0
    assert sector_of(44.0) == 45.0
    assert sector_of(179.0) == 180.0
    assert sector_of(-91.0) == 270.0


def test_hard_block_goes_last_not_removed() -> None:
    memory = BlockedMemory()
    memory.mark_blocked(KEY, 0.0)
    order = memory.order_sectors(KEY, 0.0)
    assert order[0] == 45.0
    assert order[-1] == 0.0
    assert 0.0 in order


def test_expiry_after_six_later_pulses() -> None:
    memory = BlockedMemory()
    memory.mark_blocked(KEY, 0.0)
    for _ in range(6):
        memory.note_pulse(KEY)
    order = memory.order_sectors(KEY, 0.0)
    assert order[0] == 0.0


def test_retest_success_deletes_hard_block() -> None:
    memory = BlockedMemory()
    memory.mark_blocked(KEY, 0.0)
    memory.mark_moved(KEY, 0.0)
    assert memory.order_sectors(KEY, 0.0)[0] == 0.0


def test_all_blocked_falls_back_to_memoryless_order() -> None:
    memory = BlockedMemory()
    for bearing in (0, 45, 90, 135, 180, 225, 270, 315):
        memory.mark_blocked(KEY, bearing)
    assert memory.order_sectors(KEY, 100.0)[0] == 90.0


def test_period_change_uses_new_key_and_clear_wipes() -> None:
    memory = BlockedMemory()
    memory.mark_blocked(KEY, 0.0)
    night = BlockKey('meet', '夜晚', KEY.cell)
    assert memory.order_sectors(night, 0.0)[0] == 0.0
    memory.clear()
    assert memory.order_sectors(KEY, 0.0)[0] == 0.0
