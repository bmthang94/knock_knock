"""路线点模块测试：合成链为主，roof 裁剪存在时做冒烟回归。"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from knock_knock_mac.quest.minimap import PLAYER_CENTER
from knock_knock_mac.quest.route import PX_PER_M, RouteDot, find_route_dots, lookahead, order_chain

C = PLAYER_CENTER


def dot(x: float, y: float) -> RouteDot:
    return RouteDot(x, y, 40)


def test_straight_chain_orders_and_lookahead() -> None:
    chain = order_chain([dot(C[0] + 45, C[1]), dot(C[0] + 15, C[1]), dot(C[0] + 30, C[1])])
    assert [(round(d.x), round(d.y)) for d in chain] == [(round(C[0] + 15), round(C[1])), (round(C[0] + 30), round(C[1])), (round(C[0] + 45), round(C[1]))]
    target = lookahead(chain, px=30)
    assert target is not None
    assert target.index == 2
    assert target.bearing == pytest.approx(0.0)


def test_l_shaped_chain_follows_turn() -> None:
    dots = [dot(C[0] + 15, C[1]), dot(C[0] + 30, C[1]), dot(C[0] + 30, C[1] + 15), dot(C[0] + 30, C[1] + 30)]
    chain = order_chain(dots)
    assert len(chain) == 4
    assert chain[-1].y == pytest.approx(C[1] + 30)


def test_gap_over_limit_breaks_chain() -> None:
    chain = order_chain([dot(C[0] + 15, C[1]), dot(C[0] + 50, C[1])])
    assert len(chain) == 1


def test_doubled_dots_are_not_duplicated_away() -> None:
    chain = order_chain([dot(C[0] + 15, C[1]), dot(C[0] + 21, C[1] + 3), dot(C[0] + 36, C[1])])
    assert len(chain) >= 2
    assert lookahead(chain, px=30) is not None


def test_branch_hysteresis_keeps_previous_bearing() -> None:
    chain = [dot(C[0] + 15, C[1]), dot(C[0] + 30, C[1])]
    forward = lookahead(chain, prev_bearing=10)
    assert forward is not None
    assert abs(forward.bearing - 0.0) < 1.0


def test_roof_crop_smoke_when_available() -> None:
    paths = sorted(Path('.od-test/nav_trace').glob('roof7/00*.png'))
    if not paths:
        pytest.skip('roof trace crops are local-only and absent')
    counts = []
    for path in paths[:8]:
        raw = cv2.imread(str(path))
        assert raw is not None
        mini = cv2.resize(raw[53:308, 36:246], (201, 201), interpolation=cv2.INTER_LINEAR)
        counts.append(len(find_route_dots(mini)))
    assert sum(count >= 3 for count in counts) >= len(counts) // 2


def test_stair_branch_prefers_not_marker_end() -> None:
    # 从玩家向右后到分叉：一支继续到头像，一支向下绕楼梯。stair_flag 下不应选直达头像支。
    junction = dot(C[0] + 20, C[1])
    marker_branch = [dot(C[0] + 35, C[1]), dot(C[0] + 50, C[1])]
    stair_branch = [dot(C[0] + 20, C[1] + 18), dot(C[0] + 20, C[1] + 34)]
    dots = [dot(C[0] + 10, C[1]), junction, *marker_branch, *stair_branch]
    chain = order_chain(dots, stair_flag=True, marker=(C[0] + 50, C[1]))
    assert chain
    assert not (chain[-1].x == pytest.approx(C[0] + 50) and chain[-1].y == pytest.approx(C[1]))
