"""Run the plugin's Navigator for a tracked story NPC on the local MCP backend."""
from __future__ import annotations

import argparse
import json
import math
import time
from itertools import count
from pathlib import Path
from tempfile import mkdtemp
from typing import Any, TextIO
from urllib.request import Request, urlopen

import cv2
import numpy as np

from knock_knock_mac.quest.minimap import MarkerStyle
from knock_knock_mac.quest.navigator import NavConfig, Navigator, NavSensors, NavStatus
from knock_knock_mac.quest.observer import QuestObservation, build_observation
from knock_knock_mac.quest.ports import QuestPorts
from knock_knock_mac.quest.profiles import QuestContactName, QuestProfile, QuestSource
from knock_knock_mac.quest.screens import QuestScreen
from knock_knock_mac.trust.textnorm import normalize

URL = 'http://127.0.0.1:23001/mcp'
REPO = Path(__file__).resolve().parents[1]
OUT_ROOT = Path.home() / '.orca/bots/ceo/scratch/kk-nav/nav_runs'
PLAIN_WORLD = '\u5927\u4e16\u754c-\u666e\u901a'
INTERACT = {'x': 1577, 'y': 803}


def remaining(deadline: float) -> float:
    seconds = deadline - time.monotonic()
    if seconds <= 0.0:
        raise TimeoutError('Wall-clock limit reached')
    return seconds


class McpClient:
    def __init__(self) -> None:
        self.session_id: str | None = None
        self.protocol: str | None = None
        self.ids = count(1)

    def _post(self, body: dict, deadline: float) -> dict:
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if self.session_id is not None:
            headers['Mcp-Session-Id'] = self.session_id
        if self.protocol is not None:
            headers['MCP-Protocol-Version'] = self.protocol
        req = Request(URL, data=json.dumps(body).encode(), headers=headers)
        with urlopen(req, timeout=remaining(deadline)) as response:
            self.session_id = response.headers.get('Mcp-Session-Id') or self.session_id
            if 'id' not in body:
                return {}
            if response.headers.get_content_type() == 'text/event-stream':
                data = []
                for raw_line in response:
                    remaining(deadline)
                    line = raw_line.decode().rstrip('\r\n')
                    if line.startswith('data:'):
                        data.append(line[5:].lstrip(' '))
                    elif not line and data:
                        message = json.loads('\n'.join(data))
                        if message.get('id') == body['id']:
                            return message
                        data.clear()
                raise RuntimeError(f'Missing MCP response for request {body["id"]}')
            return json.load(response)

    def _request(self, method: str, params: dict, deadline: float) -> dict:
        request_id = next(self.ids)
        reply = self._post({'jsonrpc': '2.0', 'id': request_id, 'method': method, 'params': params}, deadline)
        if reply.get('id') != request_id:
            raise RuntimeError(f'Mismatched MCP response to {method}: expected id {request_id}')
        if 'error' in reply:
            raise RuntimeError(f'MCP {method}: {reply["error"]}')
        return reply['result']

    def call(self, tool: str, args: dict, deadline: float) -> Any:
        if self.protocol is None:
            init = self._request('initialize', {
                'protocolVersion': '2025-03-26',
                'capabilities': {},
                'clientInfo': {'name': 'knock-knock-live-nav', 'version': '1'},
            }, deadline)
            self.protocol = init['protocolVersion']
            self._post({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, deadline)
        response = self._request('tools/call', {'name': tool, 'arguments': args}, deadline)
        content = response.get('content', ())
        text = next((block['text'] for block in content if block.get('type') == 'text'), None)
        if response.get('isError'):
            raise RuntimeError(f'MCP {tool}: {text}')
        payload = response.get('structuredContent')
        if isinstance(payload, dict):
            return payload.get('result', payload)
        if text is None:
            raise RuntimeError(f'MCP {tool}: missing result')
        if tool == 'capture_game_screen':
            return text
        return json.loads(text)


class LivePorts:
    def __init__(
        self, mcp: McpClient, run_dir: Path, trace: TextIO, *,
        deadline: float, frame_every: int, dry_run: bool, anchor: str,
    ) -> None:
        self.mcp = mcp
        self.run_dir = run_dir
        self.trace = trace
        self.deadline = deadline
        self.frame_every = frame_every
        self.dry_run = dry_run
        self.anchor = normalize(anchor)
        self.started = time.monotonic()
        self.frame_number = 0
        self.input_number = 0
        self.frame_path: str | None = None
        self.world_seen = False
        self.stop_reason: str | None = None
        self.ports = QuestPorts(
            screenshot=self.screenshot, ocr=self.ocr, joystick=self.joystick, camera_drag=self.camera_drag,
            click=self.block_click, sleep=self.sleep, now=time.monotonic, is_stopped=self.is_stopped,
            input_context={'_event_sink': self.event},
        )

    def event(self, kind: str, fields: dict) -> None:
        row = {'event': kind, 'wall_s': time.monotonic() - self.started, **fields}
        if kind != 'navigator_log':
            row['frame'] = self.frame_number
        self.trace.write(json.dumps(row, ensure_ascii=False) + '\n')
        self.trace.flush()

    def is_stopped(self) -> bool:
        if self.stop_reason is None and time.monotonic() >= self.deadline:
            self.stop_reason = 'wall_clock_limit'
        return self.stop_reason is not None

    def sleep(self, seconds: float) -> None:
        time.sleep(min(seconds, remaining(self.deadline)))

    def screenshot(self) -> np.ndarray:
        path = self.mcp.call('capture_game_screen', {}, self.deadline)
        if not isinstance(path, str) or not Path(path).is_file():
            raise RuntimeError(f'Capture did not return a readable local file: {path!r}')
        frame = cv2.imread(path, cv2.IMREAD_COLOR)
        if frame is None or frame.shape != (1080, 1920, 3):
            raise RuntimeError('Expected a 1920x1080 BGR capture')
        self.frame_path = path
        self.frame_number += 1
        if (self.frame_number - 1) % self.frame_every == 0:
            filename = f'frame_{self.frame_number:04d}.png'
            redacted = frame.copy()
            redacted[1010:, 1380:] = 0
            if not cv2.imwrite(str(self.run_dir / filename), redacted):
                raise RuntimeError(f'Could not save {filename}')
            self.event('frame_saved', {'file': filename})
        return frame

    def analyze(self, args: dict, deadline: float) -> tuple[dict, str | None]:
        data = self.mcp.call('analyze_screen', args, deadline)
        if data.get('success') is not True:
            raise RuntimeError(f'Analysis failed: {data.get("error")}')
        screens = data.get('screens', [])
        screen = screens[0].get('screen_name') if screens else None
        return data, screen

    def ocr(self, frame: Any, rect: Any = None) -> list[dict]:
        assert self.frame_path is not None
        data, screen = self.analyze({'screenshot': self.frame_path}, self.deadline)
        self.event('screen', {'screen': screen})
        if screen != PLAIN_WORLD:
            self.stop_reason = 'not_plain_world'
        return data['ocr_texts']

    def observe(self, frame: Any) -> QuestObservation:
        # build_observation converts MCP's top-left boxes to centers without a second capture.
        obs = build_observation(frame, self.ocr(frame))
        if not self.world_seen and not self.is_stopped():
            if self.anchor not in normalize(obs.tracker_text or ''):
                self.stop_reason = 'tracker_anchor_missing'
            else:
                self.world_seen = True
            self.event('tracker_check', {'matched': self.world_seen})
        return obs

    def input(self, tool: str, args: dict, duration: float) -> bool:
        if self.is_stopped() or not self.world_seen:
            return False
        if time.monotonic() + duration >= self.deadline:
            self.stop_reason = 'wall_clock_limit'
            return False
        self.input_number += 1
        self.ports.input_context['_last_intent_id'] = self.input_number
        self.event('input_intent', {
            'tool': tool, 'args': args, 'simulated': self.dry_run, 'intent_id': self.input_number,
            'context': {k: v for k, v in self.ports.input_context.items() if not k.startswith('_')},
        })
        if self.dry_run:
            return True
        result = self.mcp.call(tool, args, self.deadline)
        success = result.get('success') is True
        self.event('input_result', {
            'tool': tool, 'intent_id': self.input_number, 'success': success, 'error': result.get('error'),
        })
        return success

    def joystick(self, x2: float, y2: float, move_time: float, hold_time: float) -> bool:
        return self.input('touch_drag', {
            'x1': 381, 'y1': 779, 'x2': round(x2), 'y2': round(y2),
            'move_time': move_time, 'hold_time': hold_time,
        }, move_time + hold_time)

    def camera_drag(self, dx: int) -> bool:
        return self.input('drag', {'x1': 960, 'y1': 459, 'x2': 960 + dx, 'y2': 459, 'duration': 0.2}, 0.2)

    def block_click(self, x: int, y: int, wait: float) -> bool:
        self.event('navigator_click_blocked', {'x': x, 'y': y})
        return False

    def finish_interact(self, status: NavStatus, enabled: bool) -> None:
        if status is not NavStatus.FOCUSED or not enabled or self.dry_run or self.is_stopped():
            return
        try:
            sent = self.input('click_game', INTERACT, 0.1)
        except Exception as exc:
            self.event('interact_check', {'left_plain_world': None, 'reason': 'click_result_unknown', 'error': str(exc)})
            raise
        if not sent:
            self.event('interact_check', {'left_plain_world': None, 'reason': 'click_failed_or_blocked'})
            return
        deadline = time.monotonic() + 1.5
        observed = False
        left = False
        error = None
        while time.monotonic() < deadline:
            try:
                _, screen = self.analyze({}, deadline)
            except (OSError, RuntimeError) as exc:
                error = str(exc)
                break
            if time.monotonic() > deadline:
                break
            self.event('post_click_screen', {'screen': screen})
            if screen:
                observed = True
                if screen != PLAIN_WORLD:
                    left = True
                    break
            time.sleep(min(0.1, max(0.0, deadline - time.monotonic())))
        self.event('interact_check', {'left_plain_world': left if observed else None, 'error': error})


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError('Expected a positive integer')
    return number


def positive_seconds(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('Expected a finite, positive number of seconds')
    return number


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--npc', required=True, help='NPC name as shown on the nameplate')
    parser.add_argument('--anchor', required=True, help='Expected text in the active quest tracker')
    parser.add_argument('--dry-run', action='store_true', help='Observe and trace planned input without sending it')
    parser.add_argument('--click-on-focused', action='store_true', help='Click interact once, only after FOCUSED')
    parser.add_argument('--max-pulses', type=positive_int, default=40)
    parser.add_argument('--max-seconds', type=positive_seconds, default=180.0)
    parser.add_argument('--frame-every', type=positive_int, default=5)
    parser.add_argument('--out-root', type=Path, default=OUT_ROOT)
    args = parser.parse_args()
    root = args.out_root.expanduser().resolve()
    if root.is_relative_to(REPO):
        parser.error('--out-root must be outside the plugin repository')
    if not normalize(args.npc) or not normalize(args.anchor):
        parser.error('--npc and --anchor must contain recognizable text')

    root.mkdir(parents=True, exist_ok=True)
    run_dir = Path(mkdtemp(prefix='story-nav-', dir=root))
    print(f'Trace: {run_dir}', flush=True)
    npc = QuestContactName(args.npc, QuestSource.OBSERVED, 'live navigation harness')
    profile = QuestProfile(
        character_id='story_npc', event_id='story_navigation', contact_names=(npc,), full_names=(npc,),
        card_title='Story navigation', meet_tracker_anchors=(args.anchor,), arrival_intertitles=(), steps=(),
        exit_confirm_patterns=(),
    )
    config = NavConfig(
        allowed_world_screens=(QuestScreen.WORLD_PLAIN,), marker_style=MarkerStyle.MAIN_QUEST,
        allow_dim_focus_arrow=True, max_pulses=args.max_pulses, max_seconds=args.max_seconds,
        hold_plausible_focus=True, close_joy_radius=45.0,
        marker_gap_rounds=2, close_camera_bearing_m=2.0,
        use_lit_interact=True,
    )
    with (run_dir / 'trace.jsonl').open('w', encoding='utf-8') as trace:
        live = LivePorts(
            McpClient(), run_dir, trace, deadline=time.monotonic() + args.max_seconds,
            frame_every=args.frame_every, dry_run=args.dry_run, anchor=args.anchor,
        )
        live.event('run_start', {
            'npc': args.npc, 'anchor': args.anchor, 'dry_run': args.dry_run,
            'click_on_focused': args.click_on_focused, 'max_pulses': args.max_pulses, 'max_seconds': args.max_seconds,
        })
        navigator = Navigator(live.ports, config, NavSensors(observe=live.observe))
        try:
            result = navigator.navigate(profile)
            live.finish_interact(result.status, enabled=args.click_on_focused)
        except Exception as exc:
            live.event('run_error', {'error': str(exc), 'type': type(exc).__name__})
            print(f'Harness stopped: {exc}', flush=True)
            return 2
        finally:
            for row in navigator.log:
                live.event('navigator_log', row)
        summary = {
            'status': result.status.value, 'pulses': result.pulses, 'elapsed_s': result.elapsed, 'note': result.note,
            'reason': result.reason.value if result.reason is not None else None,
            'signals': [s.value for s in result.signals], 'harness_stop': live.stop_reason,
            'focus_table': result.focus_table, 'facing_checks': result.facing_checks,
        }
        live.event('run_end', summary)
        print(json.dumps(summary, ensure_ascii=False))
        return 0 if result.status is NavStatus.FOCUSED else 1


if __name__ == '__main__':
    raise SystemExit(main())
