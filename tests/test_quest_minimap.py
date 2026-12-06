"""小地图纯函数测试：真实裁剪读数、负样本、合成扇区与玩家中心偏差。"""
from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np
import pytest

from knock_knock_mac.quest.minimap import (
    CENTER,
    PLAYER_CENTER,
    Marker,
    angle_delta,
    as_minimap,
    camera_heading,
    crop_minimap,
    estimate_player_center,
    find_marker,
    heading_median,
    marker_stable,
    purple_mask,
    target_bearing,
)

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
MINIMAP_DIR = FIXTURES / 'minimap'
FRAMES_DIR = FIXTURES / 'frames'

INIT7_REFS: dict[str, tuple[float, float, float, str]] = {
    '142119': (14.17, 122.0, 100.0, 'inside'),
    '142144': (22.75, 106.0, 105.0, 'inside'),
    '142203': (17.67, 115.0, 105.0, 'inside'),
    '142356': (17.33, 172.0, 119.0, 'edge'),
    '142413': (346.67, 166.0, 74.0, 'edge'),
    '142539': (290.33, 173.0, 49.0, 'edge'),
    '142603': (266.0, 187.0, 51.0, 'edge'),
}


def read_image(path: Path) -> np.ndarray:
    image = cv2.imread(str(path))
    assert image is not None, f'读不到图片: {path}'
    return image


def read_mini(name: str) -> np.ndarray:
    """读取 210×255 fixture，并转成模块统一的 201×201 坐标。"""
    return as_minimap(read_image(MINIMAP_DIR / name))


def init7_crop(key: str) -> np.ndarray:
    return read_mini(f'init7_{key}.png')


def hsv_fill(shape: tuple[int, int], hsv: tuple[int, int, int]) -> np.ndarray:
    image = np.zeros((*shape, 3), dtype=np.uint8)
    image[:] = hsv
    return cv2.cvtColor(image, cv2.COLOR_HSV2BGR)


@pytest.mark.parametrize('key', sorted(INIT7_REFS))
def test_init7_camera_heading_and_marker(key: str) -> None:
    """7 张初始化裁剪：原型参考朝向 ±8°，星标类型与位置 ±15 px。"""
    ref_heading, ref_x, ref_y, ref_kind = INIT7_REFS[key]
    crop = init7_crop(key)
    heading = camera_heading(crop)
    assert heading is not None
    assert abs(angle_delta(heading, ref_heading)) <= 8.0
    marker = find_marker(crop)
    assert marker is not None
    assert marker.kind == ref_kind
    assert abs(marker.x - ref_x) <= 15.0
    assert abs(marker.y - ref_y) <= 15.0


def test_crop_minimap_full_frames_match_init_crops() -> None:
    """整屏裁剪得到 201×201；同一来源画面的朝向与 init7 裁剪相差 ≤0.5°。"""
    prefix_to_key = {'N02': '142119', 'N03': '142203', 'N04': '142356', 'N05': '142539'}
    for prefix, key in prefix_to_key.items():
        paths = sorted(FRAMES_DIR.glob(f'{prefix}_*.png'))
        assert paths, f'缺少 {prefix} 整屏 fixture'
        frame = read_image(paths[0])
        cropped = crop_minimap(frame)
        assert cropped.shape == (201, 201, 3)
        frame_heading = camera_heading(frame)
        crop_heading = camera_heading(init7_crop(key))
        assert frame_heading is not None
        assert crop_heading is not None
        assert abs(angle_delta(frame_heading, crop_heading)) <= 0.5


def test_crop_and_heading_reject_invalid_input() -> None:
    with pytest.raises(ValueError):
        crop_minimap(None)
    with pytest.raises(ValueError):
        crop_minimap(np.zeros((100, 100, 3), dtype=np.uint8))
    assert camera_heading(None) is None


def test_heading_median_rules() -> None:
    """三帧中位数：同帧零散布；黑色或任一帧读不出即失败；少于三帧失败。"""
    crop = init7_crop('142203')
    result = heading_median([crop, crop, crop])
    assert result is not None
    heading, spread = result
    assert abs(angle_delta(heading, camera_heading(crop) or 0.0)) < 1e-6
    assert spread == pytest.approx(0.0, abs=1e-6)

    close = heading_median([init7_crop('142119'), init7_crop('142203'), init7_crop('142356')])
    assert close is not None
    close_heading, close_spread = close
    assert close_spread < 8.0
    assert abs(angle_delta(close_heading, 17.7)) <= 1.0

    assert heading_median([init7_crop('142119'), init7_crop('142144'), init7_crop('142203')]) is None
    black = np.zeros((201, 201, 3), dtype=np.uint8)
    assert heading_median([init7_crop('142119'), black, init7_crop('142203')]) is None
    assert heading_median([crop, crop]) is None


def test_marker_stable_threshold() -> None:
    assert not marker_stable(None, Marker(100.0, 100.0, 'inside'))
    assert marker_stable(Marker(100.0, 100.0, 'inside'), Marker(105.9, 100.0, 'inside'))
    assert not marker_stable(Marker(100.0, 100.0, 'inside'), Marker(106.0, 100.0, 'inside'))


def test_target_bearing_cardinal_directions() -> None:
    assert target_bearing(Marker(100.0, 50.0, 'inside')) == pytest.approx(90.0)
    assert target_bearing(Marker(150.0, 100.0, 'inside')) == pytest.approx(0.0)
    assert target_bearing(Marker(50.0, 100.0, 'inside')) == pytest.approx(180.0)
    assert target_bearing(Marker(100.0, 150.0, 'inside')) == pytest.approx(270.0)
    assert target_bearing(Marker(110.0, 90.0, 'inside'), center=(105.0, 95.0)) == pytest.approx(45.0)


def test_estimate_player_center_and_documented_center_bias() -> None:
    """记录 CENTER 不是玩家位置：7 张图的箭头均值偏右约 13 px。"""
    crops = [init7_crop(key) for key in sorted(INIT7_REFS)]
    centers = [estimate_player_center(crop) for crop in crops]
    assert all(center is not None for center in centers)
    xs = np.array([center[0] for center in centers if center is not None])
    ys = np.array([center[1] for center in centers if center is not None])
    mean_x = float(xs.mean())
    mean_y = float(ys.mean())
    assert abs(mean_x - PLAYER_CENTER[0]) <= 1.5
    assert abs(mean_y - PLAYER_CENTER[1]) <= 1.5
    assert float(xs.std()) < 3.0
    assert float(ys.std()) < 3.0
    center_distance = math.hypot(mean_x - CENTER[0], mean_y - CENTER[1])
    assert 10.0 < center_distance < 16.0

    biased = 0
    for crop in crops:
        default_heading = camera_heading(crop)
        player_heading = camera_heading(crop, center=PLAYER_CENTER)
        assert player_heading is not None
        assert default_heading is not None
        if abs(angle_delta(default_heading, player_heading)) > 8.0:
            biased += 1
    assert biased >= 5


def noisy_wall(base: np.ndarray, amplitude: int) -> np.ndarray:
    rng = np.random.default_rng(0)
    noise = rng.integers(-amplitude, amplitude + 1, size=base.shape)
    return np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def test_camera_heading_negative_images() -> None:
    """纯色墙、噪声墙、黑色和孤立黄点都不能读成扇区朝向。"""
    wall = hsv_fill((201, 201), (20, 200, 60))
    bright_yellow = hsv_fill((201, 201), (20, 200, 200))
    black = np.zeros((201, 201, 3), dtype=np.uint8)
    single_pixel = black.copy()
    single_pixel[5, 5] = (0, 204, 255)
    for image in (wall, noisy_wall(wall, 25), noisy_wall(wall, 60), bright_yellow, black, single_pixel):
        assert camera_heading(image) is None


def test_hidden_or_absent_marker_is_not_found() -> None:
    mini = init7_crop('142539').copy()
    hidden = cv2.dilate(purple_mask(as_minimap(mini)), np.ones((5, 5), np.uint8)) > 0
    mini[hidden] = (40, 40, 40)
    assert find_marker(mini) is None
    assert find_marker(np.zeros((201, 201, 3), dtype=np.uint8)) is None


def synthetic_fan(theta: float) -> np.ndarray:
    """合成黄色扇区：0° 向右、逆时针增加，图像 y 轴向下。"""
    image = hsv_fill((201, 201), (0, 0, 35))
    yy, xx = np.mgrid[:201, :201]
    dx = xx - 100.0
    dy_up = 100.0 - yy
    distance = np.hypot(dx, dy_up)
    angle = (np.degrees(np.arctan2(dy_up, dx)) + 360.0) % 360.0
    delta = np.abs((angle - theta + 180.0) % 360.0 - 180.0)
    wedge = (distance >= 18.0) & (distance <= 45.0) & (delta <= 55.0)
    color = cv2.cvtColor(np.uint8([[[24, 180, 180]]]), cv2.COLOR_HSV2BGR)[0, 0]
    image[wedge] = color
    return image


@pytest.mark.parametrize('theta', [0.0, 45.0, 90.0, 180.0, 270.0])
def test_camera_heading_synthetic_fan(theta: float) -> None:
    heading = camera_heading(synthetic_fan(theta))
    assert heading is not None
    assert abs(angle_delta(heading, theta)) <= 3.0


def test_ben_record_store_ringed_avatar_marker() -> None:
    """2026-12-04 实机：本熊头圆形头像只有稀疏紫环证据，但仍应读作目标。"""
    mini = read_mini('ben_record_store_avatar.png')
    marker = find_marker(mini)
    assert marker is not None
    assert marker.kind == 'inside'
    assert abs(marker.x - 126.5) <= 3.0
    assert abs(marker.y - 145.5) <= 3.0


def test_ringed_avatar_does_not_fire_on_player_arrow_false_circle() -> None:
    """自由同行无目标帧里，玩家箭头形成的伪圆没有紫色外环证据。"""
    for name in ('extra_nangong_dlg38_free_no_marker.png', 'extra_nangong_post_dialogue_free_no_marker.png'):
        assert find_marker(read_mini(name)) is None


def test_remiel_pier_bright_route_end_marker_beats_dim_ring() -> None:
    """2026-12-05 实机：右上暗残环不是路线终点；亮圆在线路下端，必须选亮圆。"""
    marker = find_marker(read_mini('remiel_pier_two_markers.png'))
    assert marker is not None
    assert abs(marker.x - 91.5) <= 3.0
    assert abs(marker.y - 188.5) <= 3.0
    assert marker.kind == 'edge'


def test_remiel_pier_faint_cone_does_not_flip_heading() -> None:
    """2026-12-05 pier frame：橙褐色地面在宽黄通道里压过淡 cone；高色相cone读数约为319°。"""
    heading = camera_heading(read_mini('remiel_pier_faint_cone_heading.png'))
    assert heading is not None
    # 真实朝向由画面cone方向定为约325°；允许 ±25° 覆盖扇区宽度和采样量化。
    assert abs(angle_delta(heading, 325.0)) <= 25.0
