"""HUD 布局识别与 normal-HUD minimap 回归。"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from knock_knock_mac.quest.minimap import (
    HudLayout,
    PLAYER_CENTER,
    camera_heading,
    crop_minimap,
    detect_hud_layout,
)

FRAMES = Path(__file__).parent / 'fixtures' / 'quest' / 'frames'


def read_frame(name: str) -> np.ndarray:
    image = cv2.imread(str(FRAMES / name))
    assert image is not None
    return image


def orange_frame(x: int, y: int) -> np.ndarray:
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    cv2.circle(frame, (x, y), 9, (0, 190, 255), -1)
    return frame


def test_real_frame_layouts() -> None:
    expected = {
        'L01_world_normal_before_open.png': HudLayout.NORMAL,
        'L15_world_after_exit.png': HudLayout.NORMAL,
        'N15_world_after_exit.png': HudLayout.NORMAL,
        'L05_world_hud_accompany_label_arrows.png': HudLayout.ACCOMPANY,
        'L10_world_after_dialogue_toast_ocr_only.png': HudLayout.ACCOMPANY,
        'L11_world_free_companion.png': HudLayout.ACCOMPANY,
        'N02_world_after_invite_star_above_npc.png': HudLayout.ACCOMPANY,
        'N03_world_label_with_arrows.png': HudLayout.ACCOMPANY,
        'N04_world_offscreen_indicator_11_9m.png': HudLayout.ACCOMPANY,
        'N05_world_offscreen_indicator_15_8m.png': HudLayout.ACCOMPANY,
        'N10_world_after_dialogue_tracker_unchanged.png': HudLayout.ACCOMPANY,
        'N11_world_free_companion.png': HudLayout.ACCOMPANY,
    }
    missing = [name for name in expected if not (FRAMES / name).exists()]
    if missing:
        pytest.skip(f'local-only full-frame fixtures absent: {missing}')
    for name, layout in expected.items():
        assert detect_hud_layout(read_frame(name)) is layout


def test_synthetic_orange_arrow_positions() -> None:
    assert detect_hud_layout(orange_frame(1603, 283)) is HudLayout.NORMAL
    assert detect_hud_layout(orange_frame(1668, 284)) is HudLayout.ACCOMPANY
    both = orange_frame(1603, 283)
    cv2.circle(both, (1668, 284), 9, (0, 190, 255), -1)
    assert detect_hud_layout(both) is HudLayout.UNKNOWN
    assert detect_hud_layout(np.zeros((1080, 1920, 3), dtype=np.uint8)) is HudLayout.UNKNOWN


def test_roof_crops_no_180_flip_with_normal_layout() -> None:
    paths = sorted(Path('.od-test/nav_trace').glob('roof7/00[0-3].png'))
    if len(paths) < 4:
        pytest.skip('roof trace crops are local-only and absent')
    headings: list[float] = []
    for path in paths:
        raw = cv2.imread(str(path))
        assert raw is not None
        # roof crop starts at screen x=1450,y=100; NORMAL minimap rect starts at x=1486,y=153.
        mini = cv2.resize(raw[53:308, 36:246], (201, 201), interpolation=cv2.INTER_LINEAR)
        heading = camera_heading(mini, center=PLAYER_CENTER)
        assert heading is not None
        headings.append(heading)
    deltas = [abs((b - a + 180) % 360 - 180) for a, b in zip(headings, headings[1:])]
    assert max(deltas) < 90.0


def test_orange_billboard_does_not_mask_accompany_layout() -> None:
    """2026-12-05  pier frame：左侧橙色招牌伸进 normal 搜索窗，不能因此误判 UNKNOWN。"""
    path = FRAMES / 'R04_hud_accompany_orange_signage_masked.png'
    if not path.exists():
        pytest.skip('local masked fixture absent')
    assert detect_hud_layout(read_frame(path.name)) is HudLayout.ACCOMPANY


def test_tan_minimap_patch_does_not_mask_accompany_layout() -> None:
    """2026-12-05 pier frame：低饱和橙褐小地图碎块不是玩家箭头。"""
    assert detect_hud_layout(read_frame('R05_hud_accompany_tan_minimap_masked.png')) is HudLayout.ACCOMPANY
