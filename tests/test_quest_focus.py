"""NPC 名牌 Focus 箭头、交互按钮和屏外距离读数的离线回放测试。"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path

import cv2
import numpy as np
import pytest

from knock_knock_mac.quest.focus import (
    FocusState,
    can_click_interact,
    find_label,
    interact_match,
    interact_ready,
    label_has_arrows,
    offscreen_indicator,
)
from knock_knock_mac.quest.profile_loader import load_bundled_profiles
from knock_knock_mac.trust.decisions import OcrItem

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
FOCUS_DIR = FIXTURES / 'focus'
FRAMES_DIR = FIXTURES / 'frames'
OCR_DIR = FIXTURES / 'ocr'
PASTE_OFFSET = (600, 300)

PROFILES = load_bundled_profiles()
LUCIA_NAMES = tuple(PROFILES['lucia_special_recipe'].contact_name_texts)
NANGONG_NAMES = tuple(PROFILES['nangong_tycoon'].contact_name_texts)

ARROWS_CASES: dict[str, tuple[int, int]] = {
    'arrows_lucia_focus14.png': (170, 90),
    'arrows_lucia_focus14_confirm.png': (174, 86),
    'arrows_lucia_trans01.png': (160, 82),
    'arrows_nangong_c2p3_post_crop.png': (168, 85),
    'arrows_nangong_c2p3_zoom.png': (112, 61),
    'arrows_nangong_fp2.png': (117, 58),
    'arrows_nangong_fp2_confirm.png': (117, 58),
    'arrows_nangong_fp2_post_crop.png': (167, 83),
}
PLAIN_CASES: dict[str, tuple[int, int]] = {
    'plain_lucia_focus10.png': (161, 79),
    'plain_lucia_objective_back1.png': (164, 84),
    'plain_lucia_objective_back2.png': (192, 91),
    'plain_nangong_c2p4_after_sweep_crop.png': (168, 84),
    'plain_nangong_c2p4_sweep_pre_crop.png': (165, 83),
    'plain_nangong_interact_after1_crop.png': (168, 85),
    'plain_nangong_interact_after2_crop.png': (166, 82),
    'plain_nangong_w00_zoom.png': (112, 61),
}


def read_image(path: Path) -> np.ndarray:
    image = cv2.imread(str(path))
    assert image is not None, f'读不到图片: {path}'
    return image


def npc_names(filename: str) -> tuple[str, ...]:
    return LUCIA_NAMES if 'lucia' in filename else NANGONG_NAMES


def npc_text(filename: str) -> str:
    return LUCIA_NAMES[0] if 'lucia' in filename else NANGONG_NAMES[0]


def label_crop(filename: str) -> np.ndarray:
    """宽度 ≥500 的图是 3 倍放大取证图，先缩回游戏原比例。"""
    crop = read_image(FOCUS_DIR / filename)
    if crop.shape[1] >= 500:
        crop = cv2.resize(crop, None, fx=1.0 / 3.0, fy=1.0 / 3.0, interpolation=cv2.INTER_AREA)
    return crop


def make_label_frame(filename: str) -> np.ndarray:
    """把取证裁剪贴到黑色 1920×1080 画布，模拟全图坐标。"""
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    crop = label_crop(filename)
    ox, oy = PASTE_OFFSET
    height, width = crop.shape[:2]
    frame[oy:oy + height, ox:ox + width] = crop
    return frame


def label_item(filename: str, center: tuple[int, int], dx: int = 0, dy: int = 0) -> OcrItem:
    ox, oy = PASTE_OFFSET
    return OcrItem(npc_text(filename), ox + center[0] + dx, oy + center[1] + dy)


def assert_state_with_jitter(filename: str, center: tuple[int, int], expected: FocusState) -> None:
    """OCR 中心点在 x/y 各 ±4 px 抖动时不应改变判定。"""
    frame = make_label_frame(filename)
    names = npc_names(filename)
    for dx, dy in ((0, 0), (-4, -4), (-4, 4), (4, -4), (4, 4)):
        state = label_has_arrows(frame, [label_item(filename, center, dx, dy)], names)
        assert state is expected, f'{filename} jitter=({dx},{dy}) 得到 {state}'


@pytest.mark.parametrize('filename,center', list(ARROWS_CASES.items()))
def test_arrow_labels(filename: str, center: tuple[int, int]) -> None:
    assert_state_with_jitter(filename, center, FocusState.ARROWS)


@pytest.mark.parametrize('filename,center', list(PLAIN_CASES.items()))
def test_plain_labels(filename: str, center: tuple[int, int]) -> None:
    assert_state_with_jitter(filename, center, FocusState.PLAIN)


@pytest.mark.parametrize('filename', ['absent_lucia_focus12.png', 'absent_nangong_fp1.png'])
def test_absent_label_without_ocr(filename: str) -> None:
    frame = make_label_frame(filename)
    assert label_has_arrows(frame, [], npc_names(filename)) is FocusState.ABSENT


def test_tracker_text_and_outside_exact_name_are_absent() -> None:
    filename = 'arrows_lucia_focus14.png'
    frame = make_label_frame(filename)
    tracker = OcrItem('和南宫羽在光映广场见面', 240, 185)
    assert label_has_arrows(frame, [tracker], NANGONG_NAMES) is FocusState.ABSENT
    outside = OcrItem('南宫羽', 100, 100)
    assert label_has_arrows(frame, [outside], NANGONG_NAMES) is FocusState.ABSENT


def test_ocr_arrow_glyphs_are_not_evidence() -> None:
    arrows_file = 'arrows_nangong_fp2.png'
    arrows_frame = make_label_frame(arrows_file)
    center = ARROWS_CASES[arrows_file]
    ox, oy = PASTE_OFFSET
    glyph_item = OcrItem('>南宫羽<', ox + center[0], oy + center[1])
    assert label_has_arrows(arrows_frame, [glyph_item], NANGONG_NAMES) is FocusState.ARROWS

    plain_file = 'plain_nangong_interact_after1_crop.png'
    plain_frame = make_label_frame(plain_file)
    plain_center = PLAIN_CASES[plain_file]
    plain_glyph_item = OcrItem('>南宫羽<', ox + plain_center[0], oy + plain_center[1])
    assert label_has_arrows(plain_frame, [plain_glyph_item], NANGONG_NAMES) is FocusState.PLAIN


def test_duplicate_label_positions() -> None:
    filename = 'arrows_nangong_fp2.png'
    frame = make_label_frame(filename)
    center = ARROWS_CASES[filename]
    first = label_item(filename, center)
    far = OcrItem(first.text, first.x + 10, first.y)
    assert label_has_arrows(frame, [first, far], NANGONG_NAMES) is FocusState.AMBIGUOUS
    near = OcrItem(first.text, first.x + 5, first.y + 2)
    assert label_has_arrows(frame, [first, near], NANGONG_NAMES) is FocusState.ARROWS


def test_one_sided_white_blob_is_not_arrows() -> None:
    filename = 'plain_lucia_focus10.png'
    frame = make_label_frame(filename)
    center = PLAIN_CASES[filename]
    item = label_item(filename, center)
    # 名牌约 45 px 宽；这个 30×40 亮块右边缘离文字左边缘约 15 px，只出现在一侧。
    x1 = item.x - 55
    x0 = x1 - 30
    y0 = item.y - 20
    y1 = item.y + 20
    frame[y0:y1, x0:x1] = 255
    assert label_has_arrows(frame, [item], LUCIA_NAMES) is FocusState.AMBIGUOUS


def test_missing_or_empty_frame_is_ambiguous() -> None:
    filename = 'arrows_lucia_focus14.png'
    item = label_item(filename, ARROWS_CASES[filename])
    black = np.zeros((1080, 1920, 3), dtype=np.uint8)
    assert label_has_arrows(black, [item], LUCIA_NAMES) is FocusState.AMBIGUOUS
    assert label_has_arrows(None, [item], LUCIA_NAMES) is FocusState.AMBIGUOUS


def load_ocr_items(path: Path) -> list[OcrItem]:
    data = json.loads(path.read_text(encoding='utf-8'))
    return [
        OcrItem(str(raw['text']), int(raw['x']) + int(raw['width']) // 2, int(raw['y']) + int(raw['height']) // 2)
        for raw in data['ocr_texts']
    ]


def frame_by_prefix(prefix: str) -> np.ndarray:
    paths = sorted(FRAMES_DIR.glob(f'{prefix}_*.png'))
    assert paths, f'缺少整屏 fixture: {prefix}'
    return read_image(paths[0])


def test_full_frame_l05_arrows_from_real_ocr() -> None:
    frame = frame_by_prefix('L05')
    items = load_ocr_items(OCR_DIR / 'lucia' / 'trans01.json')
    assert any(item.text == '卢西娅' and (item.x, item.y) == (509, 335) for item in items)
    assert label_has_arrows(frame, items, LUCIA_NAMES) is FocusState.ARROWS


@pytest.mark.parametrize('prefix', ['L01', 'N02', 'N03', 'N04', 'N05', 'L10', 'L11', 'L15', 'N10', 'N11', 'N15'])
def test_interact_ready_positive_frames(prefix: str) -> None:
    assert interact_ready(frame_by_prefix(prefix))


@pytest.mark.parametrize('prefix', ['L02', 'L06', 'L12', 'L14', 'N01', 'N13'])
def test_interact_ready_negative_frames(prefix: str) -> None:
    assert not interact_ready(frame_by_prefix(prefix))


def test_interact_match_none() -> None:
    assert interact_match(None) is None


def test_can_click_interact_requires_two_arrow_states_and_button() -> None:
    n02 = frame_by_prefix('N02')
    assert can_click_interact(n02, [FocusState.ARROWS, FocusState.ARROWS])
    assert not can_click_interact(n02, [FocusState.PLAIN, FocusState.PLAIN])
    assert not can_click_interact(n02, [FocusState.ARROWS])
    assert not can_click_interact(n02, [FocusState.PLAIN, FocusState.ARROWS])
    assert not can_click_interact(n02, [FocusState.ARROWS, FocusState.PLAIN])
    assert not can_click_interact(n02, [FocusState.AMBIGUOUS, FocusState.ARROWS])
    assert not can_click_interact(frame_by_prefix('L06'), [FocusState.ARROWS, FocusState.ARROWS])
    # N02 的按钮存在（必要条件），但真实名牌是 PLAIN；click-ready 仍须另由连续 ARROWS 提供。
    assert interact_ready(n02)
    assert not can_click_interact(n02, [FocusState.PLAIN, FocusState.PLAIN])


@pytest.mark.parametrize('path,expected_visible,expected_meters', [
    (OCR_DIR / 'nangong' / 'owner_back.json', True, 3.9),
    (OCR_DIR / 'lucia' / 'lp3_pre.json', True, 22.6),
    (OCR_DIR / 'nangong' / 'c2p1_post.json', True, 4.2),
])
def test_offscreen_indicator_fixture_json(path: Path, expected_visible: bool, expected_meters: float) -> None:
    visible, meters = offscreen_indicator(None, load_ocr_items(path))
    assert visible is expected_visible
    assert meters == pytest.approx(expected_meters)


def test_offscreen_indicator_dialogue_fixture_has_no_distance() -> None:
    path = OCR_DIR / 'nangong' / 'dlg01.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    assert not any(re.fullmatch(r'\d{1,3}(?:\.\d)?\s*[mM]', str(raw['text']).strip()) for raw in data['ocr_texts'])
    assert offscreen_indicator(None, load_ocr_items(path)) == (False, None)


def simple_items(texts: Iterable[str]) -> list[OcrItem]:
    return [OcrItem(text, 500, 500) for text in texts]


def test_offscreen_indicator_text_units() -> None:
    assert offscreen_indicator(None, simple_items(['11.9m'])) == (True, pytest.approx(11.9))
    assert offscreen_indicator(None, simple_items(['15m'])) == (True, pytest.approx(15.0))
    assert offscreen_indicator(None, simple_items(['1.2.3m', 'abc m', 'm'])) == (False, None)
    assert offscreen_indicator(None, simple_items(['11.9m', '12.0m'])) == (True, None)
    assert offscreen_indicator(None, simple_items(['11.9m', '11.9m'])) == (True, pytest.approx(11.9))


def test_single_character_nameplate_is_exact_not_substring() -> None:
    """实机本名牌就是单字 本；店招 本月上新 不能误当名牌。"""
    from knock_knock_mac.quest.focus import find_label
    from knock_knock_mac.trust.decisions import OcrItem

    label, ambiguous = find_label((OcrItem('本', 300, 500),), ('本',))
    assert label is not None and not ambiguous
    label, ambiguous = find_label((OcrItem('◀本▶', 300, 500),), ('本',))
    assert label is not None and not ambiguous
    label, ambiguous = find_label((OcrItem('本月上新', 676, 363),), ('本',))
    assert label is None and not ambiguous


def test_live_ben_single_character_nameplate_arrows_masked() -> None:
    """2026-12-04 实机近距本名牌 y169：LABEL_RECT 不能只从 y220 开始。"""
    import cv2
    from pathlib import Path
    from knock_knock_mac.quest.focus import label_has_arrows
    from knock_knock_mac.trust.decisions import OcrItem

    path = Path(__file__).parent / 'fixtures' / 'quest' / 'focus' / 'ben_nameplate_arrows_masked.png'
    frame = cv2.imread(str(path))
    assert frame is not None
    items = (
        OcrItem('本', 640, 169),
        OcrItem('本月上新', 1198, 382),
        OcrItem('和本在『吟游唱针』见面', 234, 186),
    )
    assert label_has_arrows(frame, items, ('本',)).value == 'arrows'


# ---------------------------------------------------------------- Top-edge nameplate fixtures


def _video_b_items(name: str) -> list[OcrItem]:
    import json as _json

    dump = _json.loads((OCR_DIR / 'trust_ui' / f'{name}.json').read_text(encoding='utf-8'))
    return [OcrItem(i['text'], i['x'], i['y']) for i in dump['ocr_texts']]


def _video_b_frame(name: str) -> np.ndarray:
    return read_image(FRAMES_DIR / f'{name}.png')


def test_topedge_plate_is_found_and_arrows() -> None:
    """Detect a nameplate with arrows above the previous label area."""
    frame = _video_b_frame('B256_topedge_arrows')
    items = _video_b_items('B256_topedge_arrows')
    label, ambiguous = find_label(items, NANGONG_NAMES)
    assert not ambiguous
    assert label is not None and label.y < 120
    assert label_has_arrows(frame, items, NANGONG_NAMES) is FocusState.ARROWS
    # Two stable arrow states and a lit interaction button allow a click.
    assert can_click_interact(frame, [FocusState.ARROWS, FocusState.ARROWS]) is True


def test_hud_objective_line_never_becomes_label() -> None:
    """Hud objective line never becomes label."""
    for name in ('B256_topedge_arrows', 'B264_mid_plate', 'B272_topedge_plate'):
        items = _video_b_items(name)
        hud = [i for i in items if '和南宫羽' in i.text]
        assert hud, f'{name}  OCR should retain the objective row'
        for item in hud:
            label, _ = find_label([item], NANGONG_NAMES)
            assert label is None
        # The objective must not create a second, ambiguous nameplate match.
        _, ambiguous = find_label(items, NANGONG_NAMES)
        assert not ambiguous


def test_mid_frame_plate_not_arrows_no_click() -> None:
    """Do not interact when nameplate arrows are unstable."""
    frame = _video_b_frame('B264_mid_plate')
    items = _video_b_items('B264_mid_plate')
    state = label_has_arrows(frame, items, NANGONG_NAMES)
    assert state is not FocusState.ARROWS
    assert can_click_interact(frame, [state, state]) is False

    frame2 = _video_b_frame('B272_topedge_plate')
    items2 = _video_b_items('B272_topedge_plate')
    state2 = label_has_arrows(frame2, items2, NANGONG_NAMES)
    assert state2 is FocusState.PLAIN
    assert can_click_interact(frame2, [state2, state2]) is False


def test_no_plate_frame_stays_absent() -> None:
    black = np.zeros((1080, 1920, 3), dtype=np.uint8)
    assert label_has_arrows(black, [], NANGONG_NAMES) is FocusState.ABSENT
