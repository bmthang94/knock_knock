"""把一帧画面和一次 OCR 结果整理成同伴任务观察。这里只观察，不分类、不点击。"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from ..trust.decisions import OcrItem
from ..trust.textnorm import contains

_PRIVACY_REGION = (1380, 1010, 1920, 1080)
_TRACKER_REGION = (65, 145, 455, 330)
_TOAST_REGION = (840, 54, 1060, 108)
_ASSET_DIR = Path(__file__).parent.parent / 'trust' / 'assets'
_OPTION_TEMPLATE = _ASSET_DIR / 'option-icon.png'
_ARROW_TEMPLATES = (
    _ASSET_DIR / 'dialogue-arrow.png',
    _ASSET_DIR / 'dialogue-arrow-right.png',
    _ASSET_DIR / 'dialogue-arrow-both.png',
    _ASSET_DIR / 'narration-arrow.png',
)


@dataclass(frozen=True)
class QuestObservation:
    """一帧的纯观察结果；OCR 中心点都是 1920×1080 全图坐标。"""

    items: tuple[OcrItem, ...]
    option_icon_rows: tuple[int, ...]
    continue_arrow: tuple[int, int] | None
    tracker_text: str | None
    toast_text: str | None
    hud_accompany: bool


def _inside(x: int, y: int, region: tuple[int, int, int, int]) -> bool:
    return region[0] <= x <= region[2] and region[1] <= y <= region[3]


def _center_from_mapping(data: dict[str, Any]) -> tuple[str, int, int] | None:
    text = data.get('text')
    x = data.get('x')
    y = data.get('y')
    if not isinstance(text, str) or isinstance(x, bool) or isinstance(y, bool):
        return None
    if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
        return None
    width = data.get('width')
    height = data.get('height')
    # fixture JSON 的 x/y 是框左上角；没有宽高时按调用方已经给了中心点处理
    if isinstance(width, (int, float)) and not isinstance(width, bool):
        x = x + width / 2
    if isinstance(height, (int, float)) and not isinstance(height, bool):
        y = y + height / 2
    return text, int(round(x)), int(round(y))


def _coerce_one(item: Any) -> OcrItem | None:
    if isinstance(item, OcrItem):
        return item
    if isinstance(item, dict):
        converted = _center_from_mapping(item)
        if converted is None:
            return None
        text, x, y = converted
        return OcrItem(text=text, x=x, y=y)
    data = getattr(item, 'data', None)
    center = getattr(item, 'center', None)
    if isinstance(data, str) and center is not None:
        x = getattr(center, 'x', None)
        y = getattr(center, 'y', None)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            width = getattr(item, 'w', getattr(item, 'width', None))
            height = getattr(item, 'h', getattr(item, 'height', None))
            return OcrItem(
                text=data,
                x=int(round(x)),
                y=int(round(y)),
                w=int(width) if isinstance(width, (int, float)) else None,
                h=int(height) if isinstance(height, (int, float)) else None,
            )
    return None


def _coerce_items(ocr: Any) -> tuple[OcrItem, ...]:
    if isinstance(ocr, dict):
        raw_items: Iterable[Any] = ocr.get('ocr_texts', ocr.get('ocr', ()))
    elif ocr is None:
        raw_items = ()
    else:
        raw_items = ocr
    result: list[OcrItem] = []
    try:
        iterator = iter(raw_items)
    except TypeError:
        return ()
    for raw in iterator:
        item = _coerce_one(raw)
        if item is None:
            continue
        if _inside(item.x, item.y, _PRIVACY_REGION):
            continue
        result.append(item)
    return tuple(result)


@lru_cache(maxsize=8)
def _gray_template(path: str) -> Any:
    import cv2

    template = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if template is None:
        raise ValueError(f'模板不存在或不可读: {path}')
    return template


def _gray_frame(frame: Any) -> Any | None:
    import cv2

    if frame is None:
        return None
    shape = getattr(frame, 'shape', None)
    if shape is None or len(shape) not in (2, 3):
        return None
    if len(shape) == 2:
        return frame
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def _match_centers(gray: Any, template: Any, threshold: float) -> list[tuple[float, int, int]]:
    import cv2
    import numpy as np

    if gray.shape[0] < template.shape[0] or gray.shape[1] < template.shape[1]:
        return []
    result = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED)
    ys, xs = np.where(result >= threshold)
    half_w = template.shape[1] // 2
    half_h = template.shape[0] // 2
    candidates = [
        (float(result[y, x]), int(x) + half_w, int(y) + half_h)
        for y, x in zip(ys, xs)
    ]
    candidates.sort(reverse=True)
    selected: list[tuple[float, int, int]] = []
    for score, x, y in candidates:
        if all(abs(x - old_x) > 12 or abs(y - old_y) > 12 for _, old_x, old_y in selected):
            selected.append((score, x, y))
    return selected


def _option_rows(gray: Any | None) -> tuple[int, ...]:
    if gray is None:
        return ()
    try:
        matches = _match_centers(gray, _gray_template(str(_OPTION_TEMPLATE)), 0.85)
    except (ValueError, RuntimeError):
        return ()
    rows = sorted({y for _, x, y in matches if 1380 <= x <= 1450})
    merged: list[int] = []
    for y in rows:
        if not merged or y - merged[-1] > 20:
            merged.append(y)
    return tuple(merged)


def _continue_arrow(gray: Any | None) -> tuple[int, int] | None:
    if gray is None:
        return None
    candidates: list[tuple[float, int, int]] = []
    for path in _ARROW_TEMPLATES:
        try:
            candidates.extend(_match_centers(gray, _gray_template(str(path)), 0.88))
        except (ValueError, RuntimeError):
            continue
    candidates.sort(reverse=True)
    selected: list[tuple[float, int, int]] = []
    for score, x, y in candidates:
        if all(abs(x - old_x) > 24 or abs(y - old_y) > 24 for _, old_x, old_y in selected):
            selected.append((score, x, y))
    if not selected:
        return None
    _, x, y = selected[0]
    return x, y


def _region_text(items: tuple[OcrItem, ...], region: tuple[int, int, int, int]) -> str | None:
    hits = sorted(
        (item for item in items if _inside(item.x, item.y, region)),
        key=lambda item: (item.y, item.x),
    )
    if not hits:
        return None
    return ''.join(item.text for item in hits)


def build_observation(frame: Any, ocr: Any) -> QuestObservation:
    """整理一帧观察；ocr 可传 fixture 字典、OcrItem 列表或 OD OCR 对象列表。"""
    items = _coerce_items(ocr)
    gray = _gray_frame(frame)
    return QuestObservation(
        items=items,
        option_icon_rows=_option_rows(gray),
        continue_arrow=_continue_arrow(gray),
        tracker_text=_region_text(items, _TRACKER_REGION),
        toast_text=_region_text(items, _TOAST_REGION),
        hud_accompany=any(contains(item.text, '邀约同行') for item in items),
    )

def _fully_black(frame: object) -> bool:
    """Recognize black transition frames; reject missing or empty images."""
    try:
        return bool(frame.max() <= 8)
    except (AttributeError, ValueError):
        return False


def _mostly_black(frame: object) -> bool:
    """Recognize near-black loading frames with at least 97% dark pixels."""
    try:
        import cv2

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return bool((gray <= 12).mean() >= 0.97)
    except Exception:
        return False
