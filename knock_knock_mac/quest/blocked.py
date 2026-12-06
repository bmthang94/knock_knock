"""被挡方向记忆。只是提示：永远要用下一次移动重新验证，不当作地图事实。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

SECTORS: tuple[float, ...] = (0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0)


def wrap180(angle: float) -> float:
    """归一到 [-180,180)。"""
    return (angle + 180.0) % 360.0 - 180.0


def sector_of(bearing: float) -> float:
    """把小地图世界方位归入最近的 45° 扇区中心。"""
    return min(SECTORS, key=lambda s: abs(wrap180(bearing - s)))


@dataclass(frozen=True)
class BlockKey:
    """阻挡提示键：任务步、时段与粗略位置共同限定有效期。"""

    quest_step: str
    period: str | None
    cell: tuple[int, int]


@dataclass
class _HardBlock:
    sector: float
    pulse_index: int


@dataclass
class BlockedMemory:
    """同一次运行的阻挡记忆；跨时段/换场景/点击“前往”时应整体清空。"""

    expire_after_pulses: int = 6
    hard: dict[BlockKey, dict[float, _HardBlock]] = field(default_factory=dict)
    soft: dict[BlockKey, dict[float, int]] = field(default_factory=dict)
    pulse_index: dict[BlockKey, int] = field(default_factory=dict)

    def note_pulse(self, key: BlockKey) -> int:
        """每发一次摇杆都调用，驱动“6 次后重试”的硬阻挡过期。"""
        value = self.pulse_index.get(key, 0) + 1
        self.pulse_index[key] = value
        return value

    def mark_blocked(self, key: BlockKey, bearing: float) -> float:
        """记录一个硬阻挡扇区，返回扇区中心。"""
        index = self.pulse_index.get(key, 0)
        sector = sector_of(bearing)
        self.hard.setdefault(key, {})[sector] = _HardBlock(sector, index)
        return sector

    def mark_moved(self, key: BlockKey, bearing: float) -> None:
        """某方向重新移动成功：硬记录立即删除；软记忆只影响排序。"""
        sector = sector_of(bearing)
        self.hard.get(key, {}).pop(sector, None)
        self.soft.setdefault(key, {})[sector] = self.soft.setdefault(key, {}).get(sector, 0) + 1

    def clear(self) -> None:
        """时段变化、场景加载或点击“前往”后清空。"""
        self.hard.clear()
        self.soft.clear()
        self.pulse_index.clear()

    def active_hard(self, key: BlockKey) -> set[float]:
        """当前仍生效的硬扇区；超过约 6 次后续脉冲自动失效。"""
        current = self.pulse_index.get(key, 0)
        rows = self.hard.get(key, {})
        active = {
            sector for sector, row in rows.items()
            if current - row.pulse_index < self.expire_after_pulses
        }
        for sector in list(rows):
            if sector not in active and current - rows[sector].pulse_index >= self.expire_after_pulses:
                rows.pop(sector, None)
        return active

    def order_sectors(self, key: BlockKey, desired_bearing: float) -> list[float]:
        """8 个世界扇区按目标角排序；硬阻挡排最后，全部受阻时忽略记忆。"""
        hard = self.active_hard(key)
        soft = self.soft.get(key, {})

        def closeness(sector: float) -> float:
            return abs(wrap180(sector - desired_bearing))

        normal = sorted(SECTORS, key=lambda s: (closeness(s), -soft.get(s, 0)))
        if hard and len(hard) < len(SECTORS):
            normal = sorted(SECTORS, key=lambda s: (s in hard, closeness(s), -soft.get(s, 0)))
        return normal
