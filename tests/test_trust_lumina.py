"""Offline replay of masked PlayCover captures and their recorded OCR."""

from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import cv2
import pytest

from test_trust_app_target import Item, make_app

from knock_knock_mac.trust import lumina
from knock_knock_mac.trust.decisions import OcrItem, ScreenKind
from knock_knock_mac.trust.profiles import BEN_LUMINA_SQUARE
from knock_knock_mac.trust.progress import Stage


EVIDENCE = Path(__file__).resolve().parents[1] / '.od-test' / 'evidence'
DIALOGUE = (
    'after_interact_settled', 'after_mcp_click', 'after_mcp_click2', 's1_post_recheck',
    's2_post_recheck', 'c3_stable2', 'd1', 'd2b', 'd3', 'd4', 'd5', 'd6b',
    'e7pre_re', 'e8pre_re', 'e9pre_re', 'e10pre_re', 'e11', 'e12stable', 'e13',
    'g14pre_re1', 'g15stable', 'h16', 'i17stable', 'j18b', 'k19', 'k20pre_re1',
    'k21', 'k22', 'k23', 'k24', 'k25', 'k26pre_re3', 'k27stable', 'm2_stable',
    'n2_stable', 'p29', 'p30pre_re3', 'q31', 'q32stable', 'r3_stable2',
    's34', 's35pre_re1', 's36',
)
OTHER_CLICKS = {
    's2_post_recheck': (1510, 563),
    'e12stable': (1537, 660),
    'g15stable': (1550, 660),
    'k27stable': (960, 600),
    'm2_stable': (960, 600),
    'q32stable': (1555, 660),
}


@dataclass
class Capture:
    frame: object
    items: tuple[OcrItem, ...]
    world: bool


def capture(tag: str, *, has_ocr: bool = True) -> Capture:
    if not any(EVIDENCE.glob('ben_lumina_schedule_fresh_masked_*.png')):
        pytest.skip('Masked PlayCover evidence is local to this checkout')
    paths = list(EVIDENCE.glob(f'ben_lumina_{tag}_masked_*.png'))
    assert len(paths) == 1, tag
    frame = cv2.imread(str(paths[0]))
    assert frame is not None
    if not has_ocr:
        return Capture(frame, (), False)
    ocr_path = paths[0].with_name(paths[0].name.replace('_masked_', '_ocr_filtered_'))
    data = json.loads(ocr_path.with_suffix('.json').read_text())
    results = [json.loads(line) for line in data['ocr_texts_uid_filtered']]
    items = tuple(OcrItem(item['text'], item['x'] + item['width'] // 2,
                          item['y'] + item['height'] // 2) for item in results)
    world = any(s['screen_name'] == '大世界-普通' and s['is_precise'] for s in data['screens'])
    return Capture(frame, items, world)


class Replay:
    def __init__(self, app, monkeypatch):
        self.captures = {}
        self.transitions = {}
        self.clicks = []
        self.current = None
        self.pending = iter(())
        app.trust_ports.playcover_ben_route = True
        app.screenshot = self.screenshot
        app._ocr_results = self.ocr
        app._is_world_screen = lambda frame: self.current.world
        app._click = self.click
        monkeypatch.setattr('knock_knock_mac.app.time.sleep', lambda _: None)

    def queue(self, *tags):
        for tag in tags:
            if tag not in self.captures:
                self.captures[tag] = capture(tag, has_ocr=tag != 's37cap')
        self.pending = iter(tags)

    def screenshot(self):
        tag = next(self.pending, None)
        if tag is not None:
            self.tag = tag
            self.current = self.captures[tag]
        return self.current.frame

    def ocr(self, frame, rect=None):
        assert frame is self.current.frame
        return [Item(i.text, i.x, i.y) for i in self.current.items if rect is None
                or (rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2)]

    def click(self, point, wait=0):
        self.clicks.append((self.tag, point.x, point.y))
        tags = self.transitions.get(self.tag)
        if tags is not None:
            self.queue(*tags)
        return True


def test_replay_selected_via_map_then_resume_near_ben_and_finish(tmp_path, monkeypatch):
    app, _ = make_app(tmp_path)
    replay = Replay(app, monkeypatch)
    replay.transitions.update({
        'schedule_fresh': ('after_owner_plane', 'transport_map'),
        'transport_map': ('after_goto_settled',),
        'before_ben_settled': ('after_interact_settled',),
        'm2_stable': ('n1_early', 'n2_stable'),
        's36': ('s37cap', 's37', 's37stable', 's38_world_stable'),
    })
    for previous, following in pairwise(DIALOGUE):
        replay.transitions.setdefault(previous, (following,))

    replay.queue('schedule_fresh')
    assert app.transport_to_video_store().status == '目标模式'
    assert app.target_check_schedule().status == '需赴约'
    assert app._trust_key is None
    assert app.target_travel().status == '已定位目标'
    assert replay.clicks == [('schedule_fresh', 228, 922), ('transport_map', 1739, 858)]
    assert app.target_meet_lumina().status == '目标停止'
    assert app.trust_stop_reason == 'approach_ben_required'
    assert len(replay.clicks) == 2

    # The player moved to Ben between these captures and Run was restarted.
    replay.queue('before_ben_settled')
    app.handle_init()
    assert app.target_check_schedule().status == '已定位目标'
    assert app.target_meet_lumina().status == '已到达'
    key = app._trust_key
    assert app._trust_store().get(key).stage == Stage.IN_ENCOUNTER

    assert app.target_encounter().status == '赴约完成', app.trust_stop_reason
    assert replay.clicks[2] == ('before_ben_settled', 1577, 803)
    assert [(tag, x, y) for tag, x, y in replay.clicks[3:]] == [
        (tag, *OTHER_CLICKS.get(tag, (1545, 977))) for tag in DIALOGUE
    ]
    record = app._trust_store().get(key)
    assert record.stage == Stage.COMPLETED
    assert record.answered_steps == 4
    assert app._trust_store().completed_count('ben', BEN_LUMINA_SQUARE.event_id) == 1

    app.handle_init()
    assert app.target_check_schedule().status == '目标停止'
    assert len(replay.clicks) == 3 + len(DIALOGUE)
    assert app._trust_store().completed_count('ben', BEN_LUMINA_SQUARE.event_id) == 1


@pytest.mark.parametrize('tag, reason', [
    ('after_goto_settled', 'approach_ben_required'),
    ('s38_world_stable', 'appointment_tracker_missing'),
    ('transport_map', 'appointment_world_unverified'),
])
def test_interaction_needs_current_tracker_world_and_ben_prompt(tmp_path, monkeypatch, tag, reason):
    app, _ = make_app(tmp_path)
    replay = Replay(app, monkeypatch)
    app._trust_profile = BEN_LUMINA_SQUARE
    replay.queue(tag)
    assert app.target_meet_lumina().status == '目标停止'
    assert app.trust_stop_reason == reason
    assert not replay.clicks


def test_unconfirmed_ben_input_does_not_retry_or_create_appointment(tmp_path, monkeypatch):
    app, _ = make_app(tmp_path)
    replay = Replay(app, monkeypatch)
    app._trust_profile = BEN_LUMINA_SQUARE
    replay.queue('before_ben_settled')
    assert app.target_meet_lumina().status == '目标停止'
    assert app.trust_stop_reason == 'ben_interaction_unconfirmed'
    assert len(replay.clicks) == 1
    assert not app.trust_progress_path.exists()


def test_map_without_verified_arrival_never_clicks_again(tmp_path, monkeypatch):
    app, _ = make_app(tmp_path)
    replay = Replay(app, monkeypatch)
    replay.queue('schedule_fresh')
    replay.transitions['schedule_fresh'] = ('transport_map',)
    assert app.target_check_schedule().status == '需赴约'
    assert app.target_travel().status == '目标停止'
    assert app.trust_stop_reason == 'appointment_arrival_unverified'
    assert len(replay.clicks) == 2


def test_resume_revalidates_checkpoint_before_input(tmp_path, monkeypatch):
    app, _ = make_app(tmp_path)
    replay = Replay(app, monkeypatch)
    middle = capture('g15stable')
    obs = lumina.LuminaEncounter().observe(middle.frame, middle.items, lambda: False)
    store = app._trust_store()
    key = store.begin_encounter(BEN_LUMINA_SQUARE, lumina.checkpoint_for(obs), None)
    store.checkpoint_encounter(key, lumina.checkpoint_for(obs), answered=2)
    replay.queue('g15stable')
    assert app.target_check_schedule().status == '已到达'
    assert app._trust_key == key
    replay.queue('s1_post_recheck')
    assert app.target_encounter().status == '目标停止'
    assert app.trust_stop_reason == 'encounter_resume_unverified'
    assert not replay.clicks

    store.checkpoint_encounter(key, '')
    replay.queue('g15stable')
    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'encounter_resume_unverified'
    assert not replay.clicks


def test_anonymous_opening_is_not_enough_to_resume_old_appointment(tmp_path, monkeypatch):
    app, _ = make_app(tmp_path)
    replay = Replay(app, monkeypatch)
    shot = capture('after_interact_settled')
    obs = lumina.LuminaEncounter().observe(shot.frame, shot.items, lambda: False)
    app._trust_store().begin_encounter(BEN_LUMINA_SQUARE, lumina.checkpoint_for(obs), None)
    replay.queue('after_interact_settled')
    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'encounter_resume_unverified'
    assert not replay.clicks


def test_unread_choice_icon_cannot_advance_dialogue():
    shot = capture('s2_post_recheck')
    missing_one = tuple(i for i in shot.items if i.text != '发生什么事了！')
    obs = lumina.LuminaEncounter().observe(shot.frame, missing_one, lambda: False)
    assert obs.screen_kind == ScreenKind.TRANSITION
    assert not obs.advance_available


def test_wrong_avatar_or_stale_tracker_cannot_confirm_completion():
    encounter = lumina.LuminaEncounter()
    closing = capture('s36')
    obs = encounter.observe(closing.frame, closing.items, lambda: False)
    encounter.note_advance(obs)
    reward, world = capture('s37'), capture('s38_world_stable')
    for _ in range(3):
        assert encounter.observe(world.frame, reward.items, lambda: True).screen_kind != ScreenKind.TERMINAL
        assert encounter.observe(world.frame, world.items, lambda: True).screen_kind != ScreenKind.TERMINAL
    assert encounter.observe(reward.frame, reward.items, lambda: True).screen_kind != ScreenKind.TERMINAL
    partial_tracker = world.items + (OcrItem('观景看台』见面', 320, 268),)
    for _ in range(3):
        assert encounter.observe(world.frame, partial_tracker, lambda: True).screen_kind != ScreenKind.TERMINAL
        assert encounter.observe(reward.frame, world.items, lambda: True).screen_kind != ScreenKind.TERMINAL
