"""导航几何测试：角度边界、摇杆公式与真实 CSV 行。"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import pytest

from knock_knock_mac.quest.geometry import (
    drag_offset,
    drag_target,
    expected_theta,
    heading_from_move,
    joystick_phi,
    move_progress,
    wrap180,
    wrap360,
)

CSV_DIR = Path(__file__).parent / 'fixtures' / 'quest' / 'nav_csv'
JOY_CENTER = (381.0, 779.0)


def read_rows(stem: str) -> list[dict[str, str]]:
    with (CSV_DIR / f'{stem}.csv').open(newline='', encoding='utf-8') as file:
        return list(csv.DictReader(file))


def row_key(row: dict[str, str]) -> str:
    return row.get('n') or row.get('pulse') or ''


def test_wrap_boundaries() -> None:
    assert wrap180(0.0) == pytest.approx(0.0)
    assert wrap180(180.0) == pytest.approx(-180.0)
    assert wrap180(-180.0) == pytest.approx(-180.0)
    assert wrap180(179.999) == pytest.approx(179.999)
    assert wrap180(540.0) == pytest.approx(-180.0)
    assert wrap360(0.0) == pytest.approx(0.0)
    assert wrap360(-1.0) == pytest.approx(359.0)
    assert wrap360(360.0) == pytest.approx(0.0)
    assert wrap360(725.0) == pytest.approx(5.0)


def test_drag_offset_cardinal_directions() -> None:
    assert drag_offset(0.0, 80.0) == pytest.approx((0.0, -80.0))
    assert drag_offset(90.0, 80.0) == pytest.approx((-80.0, 0.0))
    assert drag_offset(-90.0, 80.0) == pytest.approx((80.0, 0.0))
    assert drag_offset(180.0, 80.0) == pytest.approx((0.0, 80.0))


def assert_csv_geometry(stem: str, wanted: str) -> None:
    row = next(item for item in read_rows(stem) if row_key(item) == wanted)
    h = float(row.get('h_use') or row.get('h_fan') or row['h'])
    b = float(row['b'])
    phi = float(row.get('phi_joy') or row.get('phi'))
    x2 = float(row.get('x2') or row.get('joy_x2'))
    y2 = float(row.get('y2') or row.get('joy_y2'))
    calc_phi = joystick_phi(b, h)
    calc_x2, calc_y2 = drag_target(JOY_CENTER, calc_phi, 80.0)
    assert calc_phi == pytest.approx(phi, abs=0.01)
    assert calc_x2 == pytest.approx(x2, abs=0.01)
    assert calc_y2 == pytest.approx(y2, abs=0.01)


def test_joystick_log_pulse_three_matches_measured_log() -> None:
    """实测行：h=262、b=30.768542，phi=128.768542，终点 (318.625449,829.094066)。"""
    assert_csv_geometry('joystick_log', '3')


@pytest.mark.parametrize(('stem', 'row'), [
    ('joystick_log', '2'),
    ('lucia_nav_log', '1'),
    ('quest2_log', '1'),
    ('quest_nav_log', '1'),
])
def test_additional_real_rows_match_drag_formula(stem: str, row: str) -> None:
    assert_csv_geometry(stem, row)


def test_heading_from_move_matches_real_h_est() -> None:
    lucia = read_rows('lucia_nav_log')[0]
    quest2 = read_rows('quest2_log')[0]
    for row in (lucia, quest2):
        theta = float(row['theta'])
        phi = float(row['phi_joy'])
        logged = float(row['h_est']) % 360.0
        assert heading_from_move(theta, phi) == pytest.approx(logged, abs=0.01)
    assert heading_from_move(float(lucia['theta']), float(lucia['phi_joy'])) == pytest.approx(248.825334, abs=0.01)


def test_expected_theta_and_move_progress() -> None:
    assert expected_theta(262.0, 128.768542) == pytest.approx(30.768542)
    assert move_progress(10.0, 30.0, 30.0) == pytest.approx(10.0)
    assert move_progress(10.0, 90.0, 30.0) == pytest.approx(5.0)
    assert move_progress(10.0, 210.0, 30.0) == pytest.approx(-10.0)
    assert move_progress(31.4, 26.2, 30.768542) == pytest.approx(31.4 * math.cos(math.radians(26.2 - 30.768542)))
