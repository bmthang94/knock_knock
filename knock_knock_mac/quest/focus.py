"""NPC 名牌的 ◀▶ 箭头（Focus 箭头）、交互按钮与屏外距离读数。纯函数，不碰游戏。

已测常量（来源：Phase 1 fixture `tests/fixtures/quest/focus`、`frames`、`ocr`，原型 `.od-test/nav_proto/focus_probe.py`）：

- 名牌文字是白色（灰度 > 200，``WHITE_LEVEL``）；有 Focus 时文字左右各有一个白色箭头块，
  箭头与文字间隔约 17 px、箭头宽约 18..22 px、高约 20..25 px。原型用"文字框外 5..55 px 内白点 ≥ 20"，
  左右得分 99/95（有箭头）与 0/0（无）。这里改成在文字行带（±22 px）里按列聚类，再检查箭头块的形状，
  避免亮背景被当成箭头。
- 名牌搜索区 ``LABEL_RECT = (250, 220, 1450, 880)``（排除左上 HUD 与右侧按钮；对白里的说话人名牌也会落在区内，
  调用方先用 ``screens.classify`` 判断是不是大世界）。
- 交互按钮模板 ``trust/assets/ben-interact.png``（100×88）固定在 (1576, 801) 附近：19 张大世界帧得分 0.89..0.973
  （N03 带箭头的一帧 0.896），Accompany 日志面板 0.78，其余界面 < 0.33。这个按钮在 NPC 没取景时也会匹配（0.97），
  所以只是必要条件，不能单独作为点击依据。阈值 ``INTERACT_THRESHOLD = 0.85``。
- 屏外距离读数 ``\\d+(\\.\\d)?m``（例如 ``11.9m``、``22.6m``、``3.9m``）来自 OCR，位置不固定，只看文字。
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Sequence

import cv2
import numpy as np

from ..trust.decisions import OcrItem
from ..trust.textnorm import normalize

LABEL_RECT: tuple[int, int, int, int] = (250, 40, 1450, 880)
_TRACKER_EXCLUSION: tuple[int, int, int, int] = (0, 130, 470, 340)
# The upper HUD may contain an NPC name but is never an overhead nameplate.
_HUD_TOP_EXCLUSION: tuple[int, int, int, int] = (0, 0, 700, 130)
WHITE_LEVEL = 200
_DIM_ARROW_LEVEL = 185
_DIM_PAIR_LEVEL = 175
_DIM_ARROW_MIN_AREA_RATIO = 0.25
INTERACT_THRESHOLD = 0.85
_LIT_INTERACT_MATCH_THRESHOLD = 0.75
_INTERACT_LIT_FRACTION = 0.035
INTERACT_CENTER: tuple[int, int] = (1576, 801)
INTERACT_TOLERANCE = 12
CLICK_STABLE_FRAMES = 2

_ASSET = Path(__file__).parent.parent / 'trust' / 'assets' / 'ben-interact.png'
_INTERACT_SEARCH = (1500, 740, 1650, 870)
_INTERACT_LIT_RECT = (1510, 740, 1645, 870)
_INTERACT_LIT_INNER = (1536, 756, 1616, 846)
_BAND_HALF_HEIGHT = 22
_SEARCH_HALF_WIDTH = 190
_CLUSTER_GAP = 10
_ARROW_GAP = (6, 45)
_ARROW_WIDTH = (8, 34)
_ARROW_MIN_AREA = 30
_ARROW_HEIGHT_RATIO = (0.45, 1.5)
_ARROW_VERTICAL_TOLERANCE = 9
_ARROW_AREA_RATIO = (0.4, 2.5)
_NOISE_AREA = 12
_TEXT_MIN_WIDTH = 20
_TEXT_CENTER_TOLERANCE = 14
_ARROW_GLYPHS = frozenset('<>〈〉《》‹›«»◀▶◁▷◂▸◄►▲▼く')
_METERS_RE = re.compile(r'^(\d{1,3}(?:\.\d)?)\s*[mM]$')


class FocusState(str, Enum):
    ARROWS = 'arrows'
    PLAIN = 'plain'
    ABSENT = 'absent'
    AMBIGUOUS = 'ambiguous'


@dataclass(frozen=True)
class _Cluster:
    x0: int
    x1: int
    y0: int
    y1: int
    area: int

    @property
    def width(self) -> int:
        return self.x1 - self.x0 + 1

    @property
    def height(self) -> int:
        return self.y1 - self.y0 + 1

    @property
    def center_y(self) -> float:
        return (self.y0 + self.y1) / 2.0


def _strip_arrows(text: str) -> str:
    return ''.join(ch for ch in text if ch not in _ARROW_GLYPHS)



def _name_matches(item_text: str, wanted_name: str) -> bool:
    """名牌包含规则；单字名必须 exact，否则「本月上新」之类店招会误中。"""
    item = normalize(_strip_arrows(item_text))
    name = normalize(wanted_name)
    if not item or not name:
        return False
    if len(name) <= 1:
        return item == name
    if name not in item:
        return False
    # Reject long HUD text that contains a name but is not a nameplate.
    return len(item) - len(name) <= 2

def find_label(ocr_items: Iterable[OcrItem], names: Sequence[str]) -> tuple[OcrItem | None, bool]:
    """在名牌区里找文字恰好等于 NPC 名的 OCR 项，返回 ``(item, ambiguous)``。

    没有 → ``(None, False)``；唯一 → ``(item, False)``；出现多个不同位置的项 → ``(None, True)``。
    名牌文字包含 NPC 名也算命中（例如带箭头/称呼的完整名牌）；任务追踪区不在 LABEL_RECT 内。
    """
    wanted = {name for name in names if normalize(name)}
    left, top, right, bottom = LABEL_RECT
    distinct: list[OcrItem] = []
    exclusions = (_TRACKER_EXCLUSION, _HUD_TOP_EXCLUSION)
    for item in ocr_items:
        if not (left <= item.x <= right and top <= item.y <= bottom):
            continue
        # Exclude the tracker and upper HUD, which may also contain the name.
        if any(ex1 <= item.x <= ex2 and ey1 <= item.y <= ey2 for ex1, ey1, ex2, ey2 in exclusions):
            continue
        if not any(_name_matches(item.text, name) for name in wanted):
            continue
        if all(abs(item.x - o.x) > 6 or abs(item.y - o.y) > 6 for o in distinct):
            distinct.append(item)
    if len(distinct) > 1:
        return None, True
    return (distinct[0] if distinct else None), False


def _clusters(mask: np.ndarray, x_offset: int, y_offset: int) -> list[_Cluster]:
    columns = np.flatnonzero(mask.any(axis=0))
    if len(columns) == 0:
        return []
    groups: list[list[int]] = [[int(columns[0])]]
    for column in columns[1:]:
        if int(column) - groups[-1][-1] > _CLUSTER_GAP:
            groups.append([])
        groups[-1].append(int(column))
    result: list[_Cluster] = []
    for group in groups:
        sub = mask[:, group[0]:group[-1] + 1]
        rows = np.flatnonzero(sub.any(axis=1))
        result.append(_Cluster(
            group[0] + x_offset, group[-1] + x_offset,
            int(rows[0]) + y_offset, int(rows[-1]) + y_offset, int(sub.sum()),
        ))
    return result


def _valid_arrow(cluster: _Cluster, text: _Cluster) -> bool:
    low, high = _ARROW_HEIGHT_RATIO
    return (
        _ARROW_WIDTH[0] <= cluster.width <= _ARROW_WIDTH[1]
        and cluster.area >= _ARROW_MIN_AREA
        and low * text.height <= cluster.height <= high * text.height
        and abs(cluster.center_y - text.center_y) <= _ARROW_VERTICAL_TOLERANCE
    )


def _arrow_sides(clusters: Iterable[_Cluster], text: _Cluster) -> tuple[list[_Cluster], list[_Cluster]]:
    left = [c for c in clusters if text.x0 - _ARROW_GAP[1] <= c.x1 <= text.x0 - _ARROW_GAP[0]]
    right = [c for c in clusters if text.x1 + _ARROW_GAP[0] <= c.x0 <= text.x1 + _ARROW_GAP[1]]
    return left, right


def _classify_label(frame: Any, item: OcrItem, *, allow_dim_arrow: bool = False) -> FocusState:
    if frame is None or getattr(frame, 'ndim', 0) != 3:
        return FocusState.AMBIGUOUS
    height, width = frame.shape[:2]
    x0 = max(0, item.x - _SEARCH_HALF_WIDTH)
    x1 = min(width, item.x + _SEARCH_HALF_WIDTH)
    y0 = max(0, item.y - _BAND_HALF_HEIGHT)
    y1 = min(height, item.y + _BAND_HALF_HEIGHT)
    if x1 - x0 < 2 * _TEXT_MIN_WIDTH or y1 - y0 < 8:
        return FocusState.AMBIGUOUS
    gray = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    clusters = _clusters(gray > WHITE_LEVEL, x0, y0)
    text_min_width = 12 if len(normalize(_strip_arrows(item.text))) <= 1 else _TEXT_MIN_WIDTH
    texts = [
        c for c in clusters
        if c.width >= text_min_width and c.x0 - _TEXT_CENTER_TOLERANCE <= item.x <= c.x1 + _TEXT_CENTER_TOLERANCE
    ]
    if not texts:
        return FocusState.AMBIGUOUS
    text = max(texts, key=lambda c: c.area)
    left, right = _arrow_sides(clusters, text)
    left_ok = [c for c in left if _valid_arrow(c, text)]
    right_ok = [c for c in right if _valid_arrow(c, text)]
    if len(left_ok) == 1 and len(right_ok) == 1:
        ratio = left_ok[0].area / max(right_ok[0].area, 1)
        if _ARROW_AREA_RATIO[0] <= ratio <= _ARROW_AREA_RATIO[1]:
            return FocusState.ARROWS
        return FocusState.AMBIGUOUS
    if allow_dim_arrow and len(left_ok) + len(right_ok) == 1:
        # Preserve a bright glyph as evidence; only allow its partner to be dimmer.
        dim_left, dim_right = _arrow_sides(_clusters(gray > _DIM_ARROW_LEVEL, x0, y0), text)
        bright_side, dim_side = (dim_left, dim_right) if left_ok else (dim_right, dim_left)
        bright_ok = [c for c in bright_side if _valid_arrow(c, text)]
        dim_ok = [c for c in dim_side if _valid_arrow(c, text)]
        if len(bright_ok) == len(dim_ok) == 1:
            ratio = dim_ok[0].area / bright_ok[0].area
            if _DIM_ARROW_MIN_AREA_RATIO <= ratio <= _ARROW_AREA_RATIO[1]:
                return FocusState.ARROWS
    if allow_dim_arrow:
        low_left, low_right = _arrow_sides(_clusters(gray > _DIM_PAIR_LEVEL, x0, y0), text)
        if len(low_left) == len(low_right) == 1:
            # A clipped or noisy text cluster can be taller than the arrows.
            # Validate the weaker glyph against its aligned, brighter partner.
            pairs = ((low_left[0], low_right[0], left), (low_right[0], low_left[0], right))
            for anchor, weak, cores in pairs:
                if (
                    _valid_arrow(anchor, text)
                    and any(
                        anchor.x0 <= core.x0 <= core.x1 <= anchor.x1 and core.area >= _ARROW_MIN_AREA
                        for core in cores
                    )
                    and _valid_arrow(weak, anchor)
                    and abs(weak.center_y - anchor.center_y) <= 4
                    and _DIM_ARROW_MIN_AREA_RATIO <= weak.area / anchor.area <= 1.0
                ):
                    return FocusState.ARROWS
    quiet = all(c.area < _NOISE_AREA for c in left + right)
    return FocusState.PLAIN if quiet else FocusState.AMBIGUOUS


def label_has_arrows(
    frame: Any, ocr_items: Iterable[OcrItem], names: Sequence[str], *, allow_dim_arrow: bool = False,
) -> FocusState:
    """名牌是否带 ◀▶：ARROWS / PLAIN / ABSENT（OCR 没找到名牌）/ AMBIGUOUS（多个名牌或图像不确定）。

    OCR 文字里的 ``<``、``>`` 之类只用来容忍识别误差，不作为证据；一定要在图像上看到左右对称的白色箭头块。
    AMBIGUOUS 视为没有取景。
    """
    label, ambiguous = find_label(ocr_items, names)
    if ambiguous:
        return FocusState.AMBIGUOUS
    if label is None:
        return FocusState.ABSENT
    return _classify_label(frame, label, allow_dim_arrow=allow_dim_arrow)


@lru_cache(maxsize=1)
def _interact_template() -> np.ndarray:
    template = cv2.imread(str(_ASSET), cv2.IMREAD_GRAYSCALE)
    if template is None:
        raise ValueError(f'模板不存在或不可读: {_ASSET}')
    return template


def interact_match(frame: Any) -> tuple[float, int, int] | None:
    """在固定区域找交互按钮，返回 ``(score, cx, cy)``；画面不可用返回 None。"""
    if frame is None or getattr(frame, 'ndim', 0) != 3:
        return None
    left, top, right, bottom = _INTERACT_SEARCH
    if frame.shape[0] < bottom or frame.shape[1] < right:
        return None
    template = _interact_template()
    gray = cv2.cvtColor(frame[top:bottom, left:right], cv2.COLOR_BGR2GRAY)
    result = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, location = cv2.minMaxLoc(result)
    return (
        float(score),
        left + location[0] + template.shape[1] // 2,
        top + location[1] + template.shape[0] // 2,
    )


def _interact_visible(frame: Any, threshold: float) -> bool:
    match = interact_match(frame)
    if match is None:
        return False
    score, cx, cy = match
    return (
        score >= threshold
        and abs(cx - INTERACT_CENTER[0]) <= INTERACT_TOLERANCE
        and abs(cy - INTERACT_CENTER[1]) <= INTERACT_TOLERANCE
    )


def interact_ready(frame: Any) -> bool:
    """交互按钮模板匹配成立。只是必要条件：NPC 没取景时也会匹配，不能单独当作点击依据。"""
    return _interact_visible(frame, INTERACT_THRESHOLD)


def _bright_fraction(frame: Any, rect: tuple[int, int, int, int]) -> float | None:
    left, top, right, bottom = rect
    if frame is None or getattr(frame, 'ndim', 0) != 3 or frame.shape[2] != 3:
        return None
    if frame.shape[0] < bottom or frame.shape[1] < right:
        return None
    gray = cv2.cvtColor(frame[top:bottom, left:right], cv2.COLOR_BGR2GRAY)
    return float(np.mean(gray > WHITE_LEVEL))


def interact_lit_score(frame: Any) -> float | None:
    """Return the bright-pixel fraction in the action-button crop, if available."""
    return _bright_fraction(frame, _INTERACT_LIT_RECT)


def interact_lit(frame: Any, *, score: float | None = None) -> bool:
    """Detect the illuminated action button, not just its visible outline."""
    if score is None:
        score = interact_lit_score(frame)
    if score is None or score < _INTERACT_LIT_FRACTION:
        return False
    # Bright pixels beside the button can leak into the outer crop.
    inner = _bright_fraction(frame, _INTERACT_LIT_INNER)
    # The moving highlight changes the template score, even when the button is unobstructed.
    return (
        inner is not None
        and inner >= _INTERACT_LIT_FRACTION
        and _interact_visible(frame, _LIT_INTERACT_MATCH_THRESHOLD)
    )


def can_click_interact(frame: Any, states: Sequence[FocusState]) -> bool:
    """可以点交互：最近两次名牌状态都是 ARROWS，且当前帧按钮模板匹配成立。"""
    recent = list(states)[-CLICK_STABLE_FRAMES:]
    if len(recent) < CLICK_STABLE_FRAMES or any(s is not FocusState.ARROWS for s in recent):
        return False
    return interact_ready(frame)


def offscreen_indicator(frame: Any, items: Iterable[OcrItem]) -> tuple[bool, float | None]:
    """读屏外距离 ``\\d+(\\.\\d)?m``，返回 ``(visible, meters)``。

    只看 OCR 文字（frame 目前不参与，保留以便以后加图像确认）。没有读数 → ``(False, None)``；
    出现多个不同读数 → ``(True, None)``，不猜。
    """
    values: set[float] = set()
    for item in items:
        match = _METERS_RE.match(item.text.strip())
        if match is None:
            continue
        value = float(match.group(1))
        if math.isfinite(value) and value > 0:
            values.add(value)
    if not values:
        return False, None
    if len(values) > 1:
        return True, None
    return True, next(iter(values))
