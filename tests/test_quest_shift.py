"""小地图位移测试：合成平移/旋转、相机对照、真实 CSV 回放与分类阈值。"""
from __future__ import annotations

import csv
import math
from itertools import pairwise
from pathlib import Path

import cv2
import numpy as np
import pytest

from knock_knock_mac.quest.minimap import as_minimap
from knock_knock_mac.quest.shift import (
    ORIG_SCALE,
    MoveState,
    Shift,
    agree,
    classify_move,
    measure,
    rotation_angle,
    theta_move,
)

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
MINIMAP_DIR = FIXTURES / 'minimap'
CSV_DIR = FIXTURES / 'nav_csv'

REAL_CSVS = ('block_probe_log', 'block2_log', 'quest_nav_log', 'quest2_log', 'lucia_nav_log', 'focus_probe_log')
DISTANCE_COLUMN = {
    'block_probe_log': 'd_px',
    'block2_log': 'd',
    'quest_nav_log': 'd',
    'quest2_log': 'd',
    'lucia_nav_log': 'd',
    'focus_probe_log': 'd',
}


def read_image(path: Path) -> np.ndarray:
    image = cv2.imread(str(path))
    assert image is not None, f'读不到图片: {path}'
    return image


def read_mini(name: str) -> np.ndarray:
    return as_minimap(read_image(MINIMAP_DIR / name))


def row_id(row: dict[str, str]) -> str:
    return row.get('n') or row.get('pulse') or ''


def shift_magnitude(shift: Shift) -> float:
    return math.hypot(shift.dx, shift.dy)


def read_csv_rows(stem: str) -> list[dict[str, str]]:
    with (CSV_DIR / f'{stem}.csv').open(newline='', encoding='utf-8') as file:
        return list(csv.DictReader(file))


@pytest.fixture(scope='module')
def csv_measurements() -> dict[tuple[str, str], tuple[dict[str, str], Shift]]:
    """全部 CSV pre/post 只测一次；模板块共识很慢，module 缓存避免重复。"""
    results: dict[tuple[str, str], tuple[dict[str, str], Shift]] = {}
    for path in sorted(CSV_DIR.glob('*.csv')):
        stem = path.stem
        for row in read_csv_rows(stem):
            shift = measure(read_mini(row['crop_pre']), read_mini(row['crop_post']))
            results[(stem, row_id(row))] = (row, shift)
    return results


def translate_image(image: np.ndarray, dx: float, dy: float) -> np.ndarray:
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(image, matrix, (image.shape[1], image.shape[0]), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))


@pytest.mark.parametrize('dx,dy,expected_state', [(0.0, 0.0, MoveState.STILL), (7.0, -4.0, MoveState.MOVED), (15.0, 10.0, MoveState.MOVED)])
def test_measure_synthetic_translation(dx: float, dy: float, expected_state: MoveState) -> None:
    """warpAffine 合成平移应被恢复原方向；响应强度高于 0.05。"""
    base = read_mini('static_initial.png')
    shifted = translate_image(base, dx, dy)
    shift = measure(base, shifted)
    assert shift.dx / ORIG_SCALE[0] == pytest.approx(dx, abs=0.5)
    assert shift.dy / ORIG_SCALE[1] == pytest.approx(dy, abs=0.5)
    assert shift.response > 0.05
    assert classify_move(shift) is expected_state
    if dx == 0.0 and dy == 0.0:
        assert theta_move(shift) is None


def test_rotation_is_not_reported_as_translation() -> None:
    base = read_mini('static_initial.png')
    matrix = cv2.getRotationMatrix2D((100.0, 100.0), 12.0, 1.0)
    rotated = cv2.warpAffine(base, matrix, (201, 201), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    assert rotation_angle(base, rotated) == pytest.approx(12.0, abs=0.5)
    assert classify_move(measure(base, rotated)) is not MoveState.MOVED


def test_camera_only_and_static_pairs_have_near_zero_shift() -> None:
    """只转相机的 14 个相邻对，以及静止对照，都远低于移动阈值。"""
    camera = [read_mini(f'camera_live_{index:02d}.png') for index in range(1, 16)]
    for before, after in pairwise(camera):
        assert shift_magnitude(measure(before, after)) < 0.3
    assert shift_magnitude(measure(read_mini('static_initial.png'), read_mini('static_pulse2_pre.png'))) < 0.1
    for pre, post in (
        ('joystick_log_02_post.png', 'joystick_log_03_pre.png'),
        ('joystick_log_04_post.png', 'joystick_log_05_pre.png'),
    ):
        assert shift_magnitude(measure(read_mini(pre), read_mini(post))) < 0.3


def csv_shift(csv_measurements: dict[tuple[str, str], tuple[dict[str, str], Shift]], stem: str, number: int | str) -> tuple[dict[str, str], Shift]:
    return csv_measurements[(stem, str(number))]


def test_csv_replay_matches_prototype_distances(csv_measurements: dict[tuple[str, str], tuple[dict[str, str], Shift]]) -> None:
    """所有 CSV 行重放相位+模板测量；位移幅度须贴合原型 d/d_px。"""
    for (stem, _), (row, shift) in csv_measurements.items():
        column = DISTANCE_COLUMN.get(stem)
        if column and row.get(column):
            assert shift_magnitude(shift) == pytest.approx(float(row[column]), abs=0.05), f'{stem} 行 {row_id(row)}'

    real = [(stem, key, row, shift) for (stem, key), (row, shift) in csv_measurements.items() if stem in REAL_CSVS]
    assert len(real) == 44
    large = [(stem, key, row, shift) for stem, key, row, shift in real if shift_magnitude(shift) >= 3.0]
    assert len(large) >= 20
    agreeing = [item for item in large if agree(item[3])]
    assert len(agreeing) / len(large) >= 0.75
    for stem, key, row, shift in large:
        if not agree(shift):
            assert classify_move(shift) is MoveState.AMBIGUOUS, f'{stem} 行 {key}'
    for stem, key, row, shift in real:
        if row.get('moved') == 'False':
            assert classify_move(shift) is not MoveState.MOVED, f'{stem} 行 {key}'


@pytest.mark.parametrize('stem,number,expected_d', [
    ('joystick_log', 3, 31.44),
    ('block_probe_log', 4, 15.3),
    ('block_probe_log', 6, 7.3),
    ('block2_log', 3, 16.7),
    ('block2_log', 4, 33.0),
])
def test_csv_known_moved_rows(csv_measurements: dict[tuple[str, str], tuple[dict[str, str], Shift]], stem: str, number: int, expected_d: float) -> None:
    _, shift = csv_shift(csv_measurements, stem, number)
    assert shift_magnitude(shift) == pytest.approx(expected_d, abs=0.3)
    assert classify_move(shift) is MoveState.MOVED


@pytest.mark.parametrize('stem,numbers', [
    ('joystick_log', (2, 4, 5)),
    ('block_probe_log', (1, 3, 5, 7, 8, 10)),
    ('block2_log', (1, 2, 10)),
    ('quest_nav_log', (1, 2, 7, 8, 9, 10, 11)),
])
def test_csv_known_not_moved_rows(csv_measurements: dict[tuple[str, str], tuple[dict[str, str], Shift]], stem: str, numbers: tuple[int, ...]) -> None:
    for number in numbers:
        _, shift = csv_shift(csv_measurements, stem, number)
        assert shift_magnitude(shift) < 0.5, f'{stem} 行 {number}'
        assert classify_move(shift) is not MoveState.MOVED, f'{stem} 行 {number}'


@pytest.mark.parametrize('stem,number', [('block_probe_log', 2), ('block2_log', 5)])
def test_csv_known_ambiguous_rows(csv_measurements: dict[tuple[str, str], tuple[dict[str, str], Shift]], stem: str, number: int) -> None:
    _, shift = csv_shift(csv_measurements, stem, number)
    assert classify_move(shift) is MoveState.AMBIGUOUS


def test_theta_move_for_joystick_pulse_three(csv_measurements: dict[tuple[str, str], tuple[dict[str, str], Shift]]) -> None:
    _, shift = csv_shift(csv_measurements, 'joystick_log', 3)
    theta = theta_move(shift)
    assert theta is not None
    assert theta == pytest.approx(26.1, abs=1.0)


def test_center_mask_radius_sensitivity(csv_measurements: dict[tuple[str, str], tuple[dict[str, str], Shift]]) -> None:
    """joystick pulse 3：半径 28 与 36 几乎一致；半径 20 会残留扇区，实测不采信。"""
    row, _ = csv_shift(csv_measurements, 'joystick_log', 3)
    pre = read_mini(row['crop_pre'])
    post = read_mini(row['crop_post'])
    shift28 = measure(pre, post, center_mask_radius=28)
    shift36 = measure(pre, post, center_mask_radius=36)
    difference = math.hypot(shift28.dx - shift36.dx, shift28.dy - shift36.dy)
    assert difference < 0.5
    shift20 = measure(pre, post, center_mask_radius=20)
    # 实测记录：半径 20 残留玩家扇区，位移幅度约 0.22 px，小于半径 28 的约 31.44 px；只作回归参考。
    assert shift_magnitude(shift20) < shift_magnitude(shift28)


def test_agree_and_classify_move_unit_cases() -> None:
    no_template = Shift(10.0, 0.0, 0.5, 10.0, 0.0, template_cluster=0)
    assert not agree(no_template)
    assert classify_move(no_template) is MoveState.AMBIGUOUS

    mismatch = Shift(10.0, 0.0, 0.5, 10.0, 4.0, template_cluster=3)
    assert not agree(mismatch)
    assert classify_move(mismatch) is MoveState.AMBIGUOUS

    moved = Shift(10.0, 0.0, 0.5, 10.2, 0.0, template_cluster=3)
    assert agree(moved)
    assert classify_move(moved) is MoveState.MOVED

    still = Shift(2.9, 0.0, 0.5, 2.9, 0.0, template_cluster=3)
    assert agree(still)
    assert classify_move(still) is MoveState.STILL

    boundary = Shift(3.0, 0.0, 0.5, 3.0, 0.0, template_cluster=3)
    assert agree(boundary)
    assert classify_move(boundary) is MoveState.MOVED
