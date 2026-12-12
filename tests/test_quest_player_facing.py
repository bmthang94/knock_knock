"""玩家箭头朝向读数测试：只用仓库内小地图 fixture，不触碰游戏。"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import cv2
import numpy as np

from knock_knock_mac.quest.minimap import player_facing

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'


def test_moved_fixture_post_frames_estimate_facing_within_30deg() -> None:
    rows = []
    with (FIXTURES / 'nav_csv' / 'quest2_log.csv').open(newline='', encoding='utf-8') as file:
        rows.extend(csv.DictReader(file))
    with (FIXTURES / 'nav_csv' / 'lucia_nav_log.csv').open(newline='', encoding='utf-8') as file:
        rows.extend(csv.DictReader(file))
    checked = 0
    for row in rows:
        if row.get('moved') != 'True' or not row.get('theta') or not row.get('crop_post'):
            continue
        path = FIXTURES / 'minimap' / row['crop_post']
        if not path.exists():
            continue
        reading = player_facing(cv2.imread(str(path)))
        assert reading is not None, row['crop_post']
        error = abs((reading.deg - float(row['theta']) + 180.0) % 360.0 - 180.0)
        assert error <= 30.0, (row['crop_post'], reading.deg, row['theta'], error)
        checked += 1
    assert checked >= 5


def test_player_facing_rejects_blank_frame() -> None:
    assert player_facing(np.zeros((1080, 1920, 3), dtype=np.uint8)) is None


def test_a01_a05_character_crops_are_not_minimap_facing_inputs() -> None:
    """A01-A05 是人物/名牌证据裁剪，不含原坐标小地图；读数必须拒绝而不是乱猜。"""
    for path in sorted((FIXTURES / 'frames').glob('A0*.png')):
        assert player_facing(cv2.imread(str(path))) is None
