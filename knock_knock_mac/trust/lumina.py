"""PlayCover observations for Ben's appointment at the Lumina Square lookout."""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .decisions import EncounterObservation, OcrItem, ScreenKind
from .profiles import BEN_LUMINA_COMPLETION, BEN_LUMINA_SQUARE
from .textnorm import contains, equals, normalize

_LAYOUT = (1080, 1920, 3)
_REWARD_TEXT = '信赖度大幅提升'
_CLOSING_LINE = '下次有机会再一起散步吧我会避开猫和狗和邦布的'
_SPEAKERS = ('本', '愤怒的猫咪', '急眼的狗子', '气恼的治安布')
_NARRATION = (
    ('在愠怒的低吼声中', '本也加入了一狗一猫一邦布的战团'),
    ('在事态演变成战争之前', '当然这次来的治安官是人类没错'),
)


def _inside(items, x1, y1, x2, y2):
    return tuple(item for item in items if x1 <= item.x <= x2 and y1 <= item.y <= y2)


def _unique(items, text):
    hits = [item for item in items if equals(item.text, text)]
    return hits[0] if len(hits) == 1 else None


@lru_cache(maxsize=None)
def _template(name: str):
    asset = Path(__file__).with_name('assets') / f'{name}.png'
    return cv2.imread(str(asset), cv2.IMREAD_COLOR)


def _match(frame, name: str, rect: tuple[int, int, int, int], threshold: float):
    if getattr(frame, 'shape', None) != _LAYOUT:
        return None
    image = _template(name)
    if image is None:
        return None
    x1, y1, x2, y2 = rect
    # Both OD screenshot channel orders are in use. Mean intensity is order independent.
    region = np.mean(frame[y1:y2, x1:x2], axis=2, dtype=np.float32)
    pattern = np.mean(image, axis=2, dtype=np.float32)
    score, _, (x, y), _ = cv2.minMaxLoc(
        cv2.matchTemplate(region, pattern, cv2.TM_SQDIFF_NORMED)
    )
    if score > threshold:
        return None
    return x1 + x + image.shape[1] // 2, y1 + y + image.shape[0] // 2


def schedule_plane(frame, items: tuple[OcrItem, ...]) -> tuple[int, int] | None:
    if not _unique(_inside(items, 260, 860, 610, 940), '停止追踪'):
        return None
    return _match(frame, 'schedule-plane', (150, 860, 305, 980), 0.065)


def map_go(items: tuple[OcrItem, ...]) -> OcrItem | None:
    area, _ = BEN_LUMINA_SQUARE.destination
    if not _unique(_inside(items, 190, 32, 355, 100), area):
        return None
    if not _unique(_inside(items, 1330, 155, 1715, 235), '和本的相遇'):
        return None
    if not _unique(_inside(items, 1300, 800, 1540, 878), '停止追踪'):
        return None
    return _unique(_inside(items, 1570, 800, 1820, 878), '前往')


def tracker_visible(items: tuple[OcrItem, ...]) -> bool:
    area, place = BEN_LUMINA_SQUARE.destination
    return any(equals(i.text, f'和本在{area}的「{place}」见面')
               for i in _inside(items, 65, 145, 455, 330))


def interact_point(frame, items: tuple[OcrItem, ...]) -> tuple[int, int] | None:
    labels = _inside(items, 870, 120, 1050, 215)
    if sum(bool(re.fullmatch(r'[♡>›＞]*本[く<‹＜]*', i.text.strip())) for i in labels) != 1:
        return None
    if not tracker_visible(items):
        return None
    ready = _match(frame, 'ben-interact', (1516, 735, 1637, 870), 0.11)
    return (1577, 803) if ready else None


def arrival_visible(frame, items: tuple[OcrItem, ...]) -> bool:
    if not tracker_visible(items):
        return False
    if interact_point(frame, items) is not None:
        return True
    kiosk = _inside(items, 630, 160, 1000, 315)
    markers = _inside(items, 520, 240, 1780, 815)
    return bool(_unique(kiosk, '朝露') and _unique(kiosk, 'dew')
                and any(re.fullmatch(r'\d+(?:\.\d+)?\s*m', i.text.strip()) for i in markers))


def _observation(kind, *, prompt=(), options=(), advance=False, terminal=()):
    return EncounterObservation(
        dialogue_visible=kind == ScreenKind.ENCOUNTER_DIALOGUE,
        options=options, terminal_texts=terminal, trust_increase_seen=bool(terminal),
        prompt_texts=prompt, screen_kind=kind, advance_available=advance,
    )


def checkpoint_for(obs: EncounterObservation) -> str:
    """Only a positively recognized dialogue state can authorize a restart."""
    if obs.screen_kind != ScreenKind.ENCOUNTER_DIALOGUE:
        return ''
    value = (obs.prompt_texts, sorted(normalize(option.text) for option in obs.options))
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()


def is_opening(obs: EncounterObservation) -> bool:
    speaker, *lines = obs.prompt_texts or ('',)
    return (obs.screen_kind == ScreenKind.ENCOUNTER_DIALOGUE and not obs.options
            and speaker == '愤怒的猫咪' and len(lines) == 1
            and bool(re.fullmatch(r'喵喵喵喵[—-]*', lines[0])))


def _arrow(frame, items, names, bounds, point):
    if any(re.fullmatch(r'[»〉》>›]+', item.text.strip()) for item in _inside(items, *bounds)):
        return point
    if any(_match(frame, name, bounds, 0.055) is not None for name in names):
        return point
    return None


def _joined(items) -> str:
    # OCR sometimes splits the same line into several boxes. Join in reading order.
    return normalize(''.join(i.text for i in sorted(items, key=lambda i: (i.y // 16, i.x))))


class LuminaEncounter:
    """State from a single witnessed encounter. Generic world and Trust toasts are insufficient."""

    def __init__(self) -> None:
        self.advance_point: tuple[int, int] | None = None
        self._closing_advanced = False
        self._reward_seen = False
        self._tracker_cleared = 0

    def note_advance(self, obs: EncounterObservation) -> None:
        if obs.prompt_texts == ('本', _CLOSING_LINE) and not obs.options:
            self._closing_advanced = True

    def observe(self, frame, items: tuple[OcrItem, ...], is_world) -> EncounterObservation:
        self.advance_point = None
        if getattr(frame, 'shape', None) != _LAYOUT:
            return _observation(ScreenKind.UNKNOWN)
        if is_world():
            return self._world(frame, items)
        self._tracker_cleared = 0

        narration = _joined(_inside(items, 450, 435, 1460, 570))
        if frame[::8, ::8].mean() < 10:
            for lines in _NARRATION:
                if all(contains(narration, line) for line in lines):
                    self.advance_point = _arrow(
                        frame, items, ('narration-arrow',), (930, 578, 990, 630), (960, 600),
                    )
                    return _observation(ScreenKind.ENCOUNTER_DIALOGUE, prompt=lines,
                                        advance=self.advance_point is not None)
            # A fully black or still typing card can occur after a known advance.
            return _observation(ScreenKind.TRANSITION)

        names = [i for i in _inside(items, 840, 718, 1075, 779)
                 if any(equals(i.text, name) for name in _SPEAKERS)]
        line = _joined(_inside(items, 350, 832, 1569, 939))
        if len(names) != 1 or not line:
            if self._closing_advanced:
                return _observation(ScreenKind.TRANSITION)
            return _observation(ScreenKind.UNKNOWN)
        options = []
        for y in (563, 660):
            row = _inside(items, 1450, y - 21, 1840, y + 21)
            icon = _match(frame, 'option-icon', (1370, y - 24, 1435, y + 25), 0.075)
            if icon is None and not row:
                continue
            if icon is None or len(row) != 1:
                # An unread, partially rendered or ambiguous option must never become ADVANCE.
                return _observation(ScreenKind.TRANSITION)
            options.append(row[0])
        if not options:
            self.advance_point = _arrow(
                frame, items, ('dialogue-arrow', 'dialogue-arrow-both', 'dialogue-arrow-right'),
                (1519, 954, 1565, 999), (1545, 977),
            )
        return _observation(ScreenKind.ENCOUNTER_DIALOGUE, prompt=(normalize(names[0].text), line),
                            options=tuple(options), advance=self.advance_point is not None)

    def _world(self, frame, items) -> EncounterObservation:
        if not self._closing_advanced:
            return _observation(ScreenKind.WORLD)
        reward = _unique(_inside(items, 840, 54, 1060, 108), _REWARD_TEXT)
        if reward and _match(frame, 'ben-reward-avatar', (775, 48, 875, 132), 0.085):
            self._reward_seen = True
        # Require readable tracker UI so a single missed OCR read cannot confirm disappearance.
        tracker = _inside(items, 65, 145, 455, 330)
        hud_readable = any(contains(i.text, 'New Eridu') for i in _inside(items, 140, 74, 410, 139))
        _, place = BEN_LUMINA_SQUARE.destination
        target_remains = any(contains(i.text, place) or normalize(i.text).startswith('和本')
                             for i in tracker)
        # The magenta tracker badge survives OCR misses and changes from star to ellipsis.
        badges = frame[155:293, 85:115]
        magenta = (badges[:, :, 0] >= 145) & (badges[:, :, 2] >= 145) & (badges[:, :, 1] < 130)
        if self._reward_seen and hud_readable and not target_remains and magenta.sum() < 20:
            self._tracker_cleared += 1
            if self._tracker_cleared >= 2:
                return _observation(ScreenKind.TERMINAL, terminal=(BEN_LUMINA_COMPLETION,))
        else:
            self._tracker_cleared = 0
        return _observation(ScreenKind.TRANSITION)
