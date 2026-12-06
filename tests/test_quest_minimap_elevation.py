"""小地图目标头像层级箭头的离线测试。"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from knock_knock_mac.quest.minimap import MarkerElevation, read_marker_elevation

MINIMAP_DIR = Path(__file__).parent / 'fixtures' / 'quest' / 'minimap'


def read_image(name: str) -> np.ndarray:
    image = cv2.imread(str(MINIMAP_DIR / name))
    assert image is not None, f'读不到图片: {name}'
    return image


def labels() -> dict[str, dict[str, str]]:
    return json.loads((MINIMAP_DIR / 'marker_elev_labels.json').read_text(encoding='utf-8'))


def test_positive_crop_reads_up() -> None:
    assert read_marker_elevation(read_image('marker_avatar_up_arrow_ground_crop.png')) is MarkerElevation.UP


def test_confident_labels_match_reader() -> None:
    expected = {
        'arrow_up': MarkerElevation.UP,
        'no_arrow': MarkerElevation.NONE,
        'marker_absent': MarkerElevation.UNKNOWN,
    }
    checked = 0
    for name, row in labels().items():
        if row['label'] == 'unsure':
            continue
        assert read_marker_elevation(read_image(name)) is expected[row['label']], name
        checked += 1
    assert checked == 6


def test_shifted_positive_crop_still_reads_up() -> None:
    crop = read_image('marker_avatar_up_arrow_ground_crop.png')
    canvas = np.zeros((400, 430, 3), dtype=np.uint8)
    canvas[40:360, 30:380] = crop
    assert read_marker_elevation(canvas) is MarkerElevation.UP


def test_black_image_is_unknown() -> None:
    assert read_marker_elevation(np.zeros((320, 350, 3), dtype=np.uint8)) is MarkerElevation.UNKNOWN


def test_old_probe_fixtures_without_avatar_are_unknown() -> None:
    for name in ('extra_nangong_dlg38_free_no_marker.png', 'camera_live_01.png'):
        assert read_marker_elevation(read_image(name)) is MarkerElevation.UNKNOWN
