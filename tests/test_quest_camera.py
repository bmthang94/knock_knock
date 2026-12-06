"""镜头转向换算测试。"""
from __future__ import annotations

import pytest

from knock_knock_mac.quest.camera import camera_dx_for_degrees, facing_error_deg


def test_camera_dx_deadzone_min_clamp_and_sign() -> None:
    assert camera_dx_for_degrees(0.0) == 0
    assert camera_dx_for_degrees(1.0) == 65
    assert camera_dx_for_degrees(-1.0) == -65
    assert camera_dx_for_degrees(1000.0) == 260
    assert camera_dx_for_degrees(20.0) == pytest.approx(62, abs=1) or camera_dx_for_degrees(20.0) == 65


def test_facing_error_pixels_per_degree() -> None:
    assert facing_error_deg(960.0) == 0.0
    assert facing_error_deg(979.5) == pytest.approx(1.0)
    assert facing_error_deg(760.0) == pytest.approx(-10.256, abs=0.001)
