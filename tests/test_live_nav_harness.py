import io
import json
import time
from pathlib import Path

import cv2
import pytest

from knock_knock_mac.quest.navigator import NavStatus
from scripts import live_nav_harness as harness

FIXTURE = Path(__file__).parent / 'fixtures' / 'quest' / 'main_quest' / 'plain.png'
ANCHOR = '\u548c\u6bd4\u5229\u4ea4\u8c08'


class FakeMcp:
    def __init__(self, screen=harness.PLAIN_WORLD, tracker=ANCHOR):
        self.calls = []
        self.screen = screen
        self.tracker = tracker

    def call(self, tool, args, deadline):
        self.calls.append((tool, args))
        if tool == 'capture_game_screen':
            return str(FIXTURE)
        if tool == 'analyze_screen':
            if 'screenshot' not in args:
                return {'success': True, 'screens': [{'screen_name': 'Dialogue'}]}
            return {
                'success': True,
                'screens': [{'screen_name': self.screen}] if self.screen else [],
                'ocr_texts': [{'text': self.tracker, 'x': 101, 'y': 184, 'width': 80, 'height': 14}],
            }
        return {'success': True}


def adapter(tmp_path, mcp, *, dry_run=False):
    return harness.LivePorts(
        mcp, tmp_path, io.StringIO(), deadline=time.monotonic() + 10,
        frame_every=2, dry_run=dry_run, anchor=ANCHOR,
    )


def test_dry_run_observes_the_exact_frame_and_never_calls_input(tmp_path) -> None:
    mcp = FakeMcp()
    live = adapter(tmp_path, mcp, dry_run=True)
    observation = live.observe(live.screenshot())
    assert observation.tracker_text == ANCHOR
    assert (observation.items[0].x, observation.items[0].y) == (141, 191)
    assert live.joystick(381, 750, 0.1, 0.08)
    assert live.camera_drag(65)
    assert not live.block_click(1577, 803, 0.1)
    live.finish_interact(NavStatus.FOCUSED, enabled=True)
    assert mcp.calls == [
        ('capture_game_screen', {}),
        ('analyze_screen', {'screenshot': str(FIXTURE)}),
    ]
    assert cv2.imread(str(tmp_path / 'frame_0001.png'))[1010:, 1380:].max() == 0
    trace = [json.loads(line) for line in live.trace.getvalue().splitlines()]
    assert [row['tool'] for row in trace if row['event'] == 'input_intent' and row['simulated']] == [
        'touch_drag', 'drag',
    ]


@pytest.mark.parametrize(('screen', 'tracker', 'reason'), [
    (None, ANCHOR, 'not_plain_world'),
    ('Menu', ANCHOR, 'not_plain_world'),
    (harness.PLAIN_WORLD, 'Different quest', 'tracker_anchor_missing'),
])
def test_first_screen_or_wrong_tracker_blocks_input(tmp_path, screen, tracker, reason) -> None:
    mcp = FakeMcp(screen, tracker)
    live = adapter(tmp_path, mcp)
    live.observe(live.screenshot())
    assert live.is_stopped() and live.stop_reason == reason
    assert not live.joystick(381, 750, 0.1, 0.08)
    live.finish_interact(NavStatus.FOCUSED, enabled=True)
    assert [tool for tool, _ in mcp.calls] == ['capture_game_screen', 'analyze_screen']


def test_interact_requires_opt_in_and_focused_then_checks_transition(tmp_path) -> None:
    mcp = FakeMcp()
    live = adapter(tmp_path, mcp)
    live.observe(live.screenshot())
    live.finish_interact(NavStatus.FOCUSED, enabled=False)
    live.finish_interact(NavStatus.LOST_TARGET, enabled=True)
    assert len(mcp.calls) == 2
    live.finish_interact(NavStatus.FOCUSED, enabled=True)
    assert mcp.calls[2:] == [('click_game', {'x': 1577, 'y': 803}), ('analyze_screen', {})]
    check = json.loads(live.trace.getvalue().splitlines()[-1])
    assert check['event'] == 'interact_check' and check['left_plain_world'] is True


def test_wall_budget_blocks_pulse_that_would_end_past_deadline(tmp_path) -> None:
    mcp = FakeMcp()
    live = adapter(tmp_path, mcp)
    live.observe(live.screenshot())
    live.deadline = time.monotonic() + 0.1
    assert not live.joystick(381, 750, 0.1, 0.08)
    assert live.is_stopped() and live.stop_reason == 'wall_clock_limit'
    assert len(mcp.calls) == 2


def test_mcp_client_matches_ids_and_decodes_both_tool_payload_formats(monkeypatch) -> None:
    client = harness.McpClient()
    requests = []
    replies = iter([
        {'id': 1, 'result': {'protocolVersion': '2025-03-26'}},
        {},
        {'id': 2, 'result': {'structuredContent': {'result': '/capture.png'}}},
        {'id': 3, 'result': {'content': [{'type': 'text', 'text': '{"success": true}'}]}},
        {'id': 3, 'result': {'content': [{'type': 'text', 'text': '{"success": true}'}]}},
    ])

    def post(body, deadline):
        requests.append(body)
        return next(replies)

    monkeypatch.setattr(client, '_post', post)
    deadline = time.monotonic() + 5
    assert client.call('capture_game_screen', {}, deadline) == '/capture.png'
    assert client.call('analyze_screen', {}, deadline) == {'success': True}
    with pytest.raises(RuntimeError, match='Mismatched MCP response'):
        client.call('analyze_screen', {}, deadline)
    assert [body.get('id') for body in requests] == [1, None, 2, 3, 4]
