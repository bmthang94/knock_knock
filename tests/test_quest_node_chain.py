"""Phase 8 同行节点链接线测试：注解图、quest-only 入口、停手零输入、dry/probe。"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace

import numpy as np
import pytest

OD_ROOT = Path(os.environ.get('OD_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac'))
OD_SRC = OD_ROOT / 'src'
OD_TEST = OD_ROOT / 'zzz-od-test'
for p in (str(OD_SRC), str(OD_TEST)):
    if p not in sys.path:
        sys.path.insert(0, p)
if not OD_SRC.is_dir():
    pytest.skip('missing_prereq', allow_module_level=True)

from one_dragon.base.geometry.point import Point  # noqa: E402
from one_dragon.base.operation.operation_base import OperationResult  # noqa: E402
from one_dragon.base.operation.operation_round_result import OperationRoundResultEnum  # noqa: E402
from test.conftest import TestContext  # noqa: E402

import knock_knock_mac.app as app_module  # noqa: E402
from knock_knock_mac.quest import chain  # noqa: E402
from knock_knock_mac.quest.errors import REASON_GROUPS, ReasonCode, ReasonGroup  # noqa: E402
from knock_knock_mac.quest.runner import ConfirmSummary  # noqa: E402
from knock_knock_mac.quest.runlog import RunResult, RunSummary  # noqa: E402


def network() -> tuple[set[str], set[tuple[str, str | None, str]], dict]:
    """返回节点、(from,status,to)、带 ignore_status 的边表。"""
    nodes: set[str] = set()
    edges: set[tuple[str, str | None, str]] = set()
    rich: dict[tuple[str, str | None, str], bool] = {}
    for attr in dir(app_module.KnockKnockApp):
        func = getattr(app_module.KnockKnockApp, attr, None)
        node = getattr(func, 'operation_node_annotation', None)
        if node is None:
            continue
        nodes.add(node.cn)
        for edge in getattr(func, 'operation_edge_annotation', []):
            key = (edge.node_from_name, edge.status, node.cn)
            edges.add(key)
            rich[key] = bool(edge.ignore_status)
    return nodes, edges, rich


class FakeController:
    background_mode = False

    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []
        self.drags: list[tuple] = []
        self.keys: list[str] = []

    def active_window(self) -> None:
        pass

    def click(self, point, pc_alt: bool = False) -> bool:
        self.clicks.append((point.x, point.y))
        return True

    def touch_drag_hold(self, start, end, move_time: float, hold_time: float) -> bool:
        self.drags.append((start, end, move_time, hold_time))
        return True

    def key_tap(self, key: str) -> None:
        self.keys.append(key)

    def btn_tap(self, key: str) -> None:
        self.keys.append(key)

    def scroll(self, down, point) -> bool:
        return True


class FakeConfig:
    ben_trust_enabled = False
    ben_trust_period = '上午'
    trust_learn_enabled = False
    trust_clock_check_enabled = False
    quest_runner_enabled = False
    quest_character_ids: list[str] = []
    max_quests_per_run = 3
    quest_allow_imported = False
    quest_dry_run = False
    quest_perception_probe = False
    trust_task_enabled = False
    file_path = 'knock_knock_mac.yml'


def make_app(tmp_path: Path, config: FakeConfig | None = None):
    from one_dragon.base.operation.application.application_run_context import ApplicationRunContextStateEnum

    ctx = TestContext()
    ctx.run_context._run_state = ApplicationRunContextStateEnum.RUNNING
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None
    controller = FakeController()
    ctx.controller = controller
    app = app_module.KnockKnockApp(ctx)
    app.config = config or FakeConfig()
    app.trust_progress_path = tmp_path / 'quest_progress.json'
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    app.screenshot = lambda: frame
    app._ocr_results = lambda screen, rect=None: []
    app.handle_init()
    return app, controller


def test_quest_edge_annotations_match_chain_and_finish_edge() -> None:
    nodes, edges, rich = network()
    assert {chain.NODE_RUN, chain.NODE_CONFIRM, chain.NODE_STOP} <= nodes
    for edge in chain.QUEST_ONLY_EDGES:
        assert edge in edges
    assert (chain.NODE_CONFIRM, chain.STATUS_CONFIRM_DONE, chain.NODE_END) in edges
    # transport 同时有 legacy ignore_status 兜底边和 quest exact 边
    assert (chain.NODE_TRANSPORT, None, '唤出 knock knock') in edges
    assert rich[(chain.NODE_TRANSPORT, None, '唤出 knock knock')] is True
    assert (chain.NODE_TRANSPORT, chain.STATUS_COMPANION_MODE, chain.NODE_RUN) in edges


def test_next_node_exact_status_wins_over_legacy_fallback() -> None:
    """复制 Operation._get_next_node 的匹配规则：exact status 优先，ignore_status 只兜底。"""
    _nodes, edges, rich = network()
    by_src: dict[str, list[tuple[str | None, str, bool]]] = {}
    for src, status, dst in edges:
        by_src.setdefault(src, []).append((status, dst, rich[(src, status, dst)]))

    def next_name(src: str, status: str | None) -> str | None:
        fallback = None
        for edge_status, dst, ignore in by_src.get(src, []):
            if ignore:
                fallback = dst
            if edge_status == status:
                return dst
        return fallback

    assert next_name(chain.NODE_TRANSPORT, chain.STATUS_COMPANION_MODE) == chain.NODE_RUN
    assert next_name(chain.NODE_TRANSPORT, chain.STATUS_TRUST_TASK) == chain.NODE_TRUST_RUN
    assert next_name(chain.NODE_TRANSPORT, chain.STATUS_STOP) == chain.NODE_STOP
    assert next_name(chain.NODE_TRANSPORT, None) == '唤出 knock knock'
    assert chain.next_node(chain.NODE_TRANSPORT, chain.STATUS_TRUST_TASK) == chain.NODE_TRUST_RUN
    assert chain.next_node(chain.NODE_TRUST_RUN, chain.STATUS_RUN_DONE) == chain.NODE_END
    assert chain.next_node(chain.NODE_TRUST_RUN, chain.STATUS_STOP) == chain.NODE_STOP


def test_transport_disabled_calls_legacy_transport(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple] = []

    class StubTransport:
        def __init__(self, ctx, area: str, target: str) -> None:
            calls.append((area, target))

        def execute(self):
            return OperationResult(True, 'ok')

    monkeypatch.setattr(app_module, 'Transport', StubTransport)
    app, controller = make_app(tmp_path)
    result = app.transport_to_video_store()
    assert calls == [('录像店', '房间')]
    assert result.status == 'ok'
    assert result.status != chain.STATUS_COMPANION_MODE


def test_transport_quest_only_no_transport_no_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*args, **kwargs):
        raise AssertionError('quest-only 不应 Transport')

    monkeypatch.setattr(app_module, 'Transport', explode)
    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    app, controller = make_app(tmp_path, cfg)
    result = app.transport_to_video_store()
    assert result.status == chain.STATUS_COMPANION_MODE
    assert controller.clicks == [] and controller.drags == [] and controller.keys == []


@pytest.mark.parametrize('mode', ['ben', 'learn', 'clock'])
def test_transport_conflict_wins_before_other_modes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    monkeypatch.setattr(app_module, 'Transport', lambda *a, **k: (_ for _ in ()).throw(AssertionError('不应 Transport')))
    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    if mode == 'ben':
        cfg.ben_trust_enabled = True
    elif mode == 'learn':
        cfg.trust_learn_enabled = True
    else:
        cfg.trust_clock_check_enabled = True
    app, controller = make_app(tmp_path, cfg)
    result = app.transport_to_video_store()
    assert result.status == chain.STATUS_STOP
    assert app._quest_stop_code is ReasonCode.CONFIG_CONFLICT
    assert controller.clicks == [] and controller.drags == [] and controller.keys == []


def _summary(run_id: str, code: ReasonCode) -> RunSummary:
    return RunSummary(run_id, (RunResult(run_id, '', '', code),))


def test_quest_run_node_calls_run_logged_and_routes_success(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict] = []

    def fake_run_logged(*args, **kwargs):
        calls.append(kwargs)
        return _summary(kwargs['run_id'], ReasonCode.NO_PENDING_CARD)

    monkeypatch.setattr(app_module, 'run_logged', fake_run_logged)
    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    app, _controller = make_app(tmp_path, cfg)
    result = app.quest_run_node()
    assert len(calls) == 1
    assert result.status == chain.STATUS_RUN_DONE
    assert app._quest_summary is not None


@pytest.mark.parametrize('code', [
    code for code, group in REASON_GROUPS.items()
    if group in (ReasonGroup.STOP_FOR_HUMAN, ReasonGroup.CLICK_FORBIDDEN)
])
def test_quest_stop_chain_sends_no_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: ReasonCode) -> None:
    monkeypatch.setattr(app_module, 'run_logged', lambda *a, **kw: _summary(kw['run_id'], code))
    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    app, controller = make_app(tmp_path, cfg)
    result = app.quest_run_node()
    assert result.status == chain.STATUS_STOP
    assert app._quest_stop_code is code
    stop = app.quest_stop_node()
    assert stop.result is OperationRoundResultEnum.FAIL
    assert stop.status == code.value
    assert controller.clicks == [] and controller.drags == [] and controller.keys == []


def test_walker_normal_chain_and_stop_chain(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_module, 'run_logged', lambda *a, **kw: _summary(kw['run_id'], ReasonCode.MAX_QUESTS_REACHED))
    row = SimpleNamespace(profile=None, reason=ReasonCode.NO_PENDING_CARD)
    monkeypatch.setattr(
        app_module, 'confirm_contacts',
        lambda *a, **kw: ConfirmSummary(('x',), (row,), (), None, ()),
    )
    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    app, _controller = make_app(tmp_path, cfg)
    visited = [chain.NODE_TRANSPORT]
    r1 = app.transport_to_video_store()
    assert r1.status == chain.STATUS_COMPANION_MODE
    visited.append(chain.NODE_RUN)
    r2 = app.quest_run_node()
    assert r2.status == chain.STATUS_RUN_DONE
    visited.append(chain.NODE_CONFIRM)
    r3 = app.quest_confirm_node()
    assert r3.status == chain.STATUS_CONFIRM_DONE
    visited.append(chain.NODE_END)
    assert visited == [chain.NODE_TRANSPORT, chain.NODE_RUN, chain.NODE_CONFIRM, chain.NODE_END]

    monkeypatch.setattr(app_module, 'run_logged', lambda *a, **kw: _summary(kw['run_id'], ReasonCode.UNEXPECTED_SCREEN))
    app2, _ = make_app(tmp_path / 'b', cfg)
    assert app2.quest_run_node().status == chain.STATUS_STOP
    assert app2.quest_stop_node().status == ReasonCode.UNEXPECTED_SCREEN.value


def test_quest_confirm_node_readonly_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    row1 = SimpleNamespace(profile=None, reason=ReasonCode.AWAITING_DONE)
    row2 = SimpleNamespace(profile=None, reason=ReasonCode.SKIPPED_NO_PROFILE)
    monkeypatch.setattr(
        app_module, 'confirm_contacts',
        lambda *a, **kw: ConfirmSummary(('lucia|lucia_special_recipe',), (row1, row2), (), None, ()),
    )
    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    app, controller = make_app(tmp_path, cfg)
    result = app.quest_confirm_node()
    assert result.status == chain.STATUS_CONFIRM_DONE
    assert result.data == 'closed=1, awaiting_done=1, skipped_no_profile=1'
    assert controller.clicks == [] and controller.drags == []


def test_quest_confirm_stop_routes_to_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        app_module, 'confirm_contacts',
        lambda *a, **kw: ConfirmSummary((), (), (), ReasonCode.PROGRESS_UNREADABLE, ()),
    )
    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    app, controller = make_app(tmp_path, cfg)
    result = app.quest_confirm_node()
    assert result.status == chain.STATUS_STOP
    assert app._quest_stop_code is ReasonCode.PROGRESS_UNREADABLE
    assert controller.clicks == [] and controller.drags == []


def test_dry_run_and_probe_through_node_send_no_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import knock_knock_mac.quest.probe as probe_module
    from knock_knock_mac.quest.observer import QuestObservation

    cheap_obs = QuestObservation((), (), None, None, None, False)
    monkeypatch.setattr(probe_module, 'build_observation', lambda frame_obj, ocr_obj: cheap_obs)
    monkeypatch.setattr(probe_module, 'camera_heading', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'find_marker', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'measure', lambda a, b: (_ for _ in ()).throw(ValueError('synthetic')))
    for dry, probe, expected in (
        (True, False, ReasonCode.DRY_RUN),
        (False, True, ReasonCode.DRY_RUN),
        (True, True, ReasonCode.CONFIG_CONFLICT),
    ):
        cfg = FakeConfig()
        cfg.quest_runner_enabled = True
        cfg.quest_dry_run = dry
        cfg.quest_perception_probe = probe
        app, controller = make_app(tmp_path / f'{dry}-{probe}', cfg)
        if probe and not dry:
            # 保留真 adapter 的 screenshot/ocr/click/joystick，只把时钟换成虚拟时钟。
            clock = {'t': 0.0}
            real_factory = app._quest_ports

            def fast_factory():
                ports = real_factory()
                return replace(
                    ports,
                    sleep=lambda seconds: clock.__setitem__('t', clock['t'] + seconds),
                    now=lambda: clock['t'],
                )

            app._quest_ports = fast_factory
        result = app.quest_run_node()
        assert result.status == chain.STATUS_STOP
        assert app._quest_stop_code is expected
        assert controller.clicks == [] and controller.drags == [] and controller.keys == []


def test_seam_pure_routing_and_entry_violations() -> None:
    assert chain.next_node('结束-legacy', chain.STATUS_TO_COMPANION, seam=True) == chain.NODE_RUN
    assert chain.next_node(chain.NODE_TRANSPORT, chain.STATUS_COMPANION_MODE) == chain.NODE_RUN

    _nodes, real_edges, _rich = network()
    assert not any(status == chain.STATUS_TO_COMPANION for _src, status, _dst in real_edges)
    assert chain.entry_violations(real_edges) == []
    fake_with_both = set(real_edges) | {('legacy-end', chain.STATUS_TO_COMPANION, chain.NODE_RUN)}
    assert chain.entry_violations(fake_with_both)
    fake_only_seam = (set(real_edges) - {edge for edge in real_edges if edge[0] == chain.NODE_TRANSPORT and edge[2] == chain.NODE_RUN}) | {
        ('legacy-end', chain.STATUS_TO_COMPANION, chain.NODE_RUN),
    }
    assert chain.entry_violations(fake_only_seam) == []



def test_quest_confirm_node_real_scan_closes_done_with_at_most_open_click(tmp_path: Path) -> None:
    """真实 confirm_contacts 扫 [已办]：关锁、最多一次「...」开门点击、0 次卡片点击。"""
    sys.path.insert(0, str(Path(__file__).parent))
    from quest_harness import frame, ocr, rect_around, ScriptedGame
    from knock_knock_mac.quest.profile_loader import load_bundled_profiles
    from knock_knock_mac.quest.progress import LockState, QuestProgressStore, quest_progress_path

    profiles = load_bundled_profiles()
    nangong = profiles['nangong_tycoon']
    scan_ocr = ocr('lucia/contacts.json')
    scenes = {
        'world': (frame('L01_world_normal_before_open.png'), ocr('lucia/start.json')),
        'contacts': (frame('L02_contacts_card_lucia_todo.png'), scan_ocr),
    }
    game = ScriptedGame(scenes, 'world')
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')

    cfg = FakeConfig()
    cfg.quest_runner_enabled = True
    app, controller = make_app(tmp_path, cfg)
    app.screenshot = game.screenshot

    class OcrObj:
        def __init__(self, data: dict) -> None:
            self.data = data['text']
            self.center = Point(
                round(data.get('x', 0) + data.get('width', 0) / 2),
                round(data.get('y', 0) + data.get('height', 0) / 2),
            )

    def game_ocr(frame_obj, rect=None):
        raw = game.ocr(frame_obj, None)
        return [OcrObj(item) for item in raw.get('ocr_texts', [])]

    app._ocr_results = game_ocr
    real_click = controller.click

    def click_both(point, pc_alt: bool = False) -> bool:
        real_click(point, pc_alt=pc_alt)
        return game.click(point.x, point.y)

    controller.click = click_both  # type: ignore[method-assign]

    store = QuestProgressStore(quest_progress_path(app._quest_base_dir()))
    store.mark_pending(nangong.character_id, nangong.event_id, nangong.card_title)
    store.mark_in_progress(nangong.character_id, nangong.event_id)
    store.mark_completed(nangong.character_id, nangong.event_id)

    result = app.quest_confirm_node()
    assert result.status == chain.STATUS_CONFIRM_DONE
    store_after = QuestProgressStore(quest_progress_path(app._quest_base_dir()))
    assert store_after.state(nangong.character_id, nangong.event_id) is LockState.CLOSED_DONE
    assert len(game.clicks) <= 1
    if game.clicks:
        assert abs(game.clicks[0][0] - 1417) <= 25 and abs(game.clicks[0][1] - 901) <= 25
    assert controller.drags == []


def test_trust_task_edge_annotations_exist_alongside_legacy_edges() -> None:
    nodes, edges, _rich = network()
    assert chain.NODE_TRUST_RUN in nodes
    for edge in chain.TRUST_TASK_EDGES:
        assert edge in edges
    # flag-independent graph additions do not remove or rewrite quest-only/legacy edges.
    for edge in chain.QUEST_ONLY_EDGES:
        assert edge in edges
    assert (chain.NODE_TRANSPORT, None, '唤出 knock knock') in edges


def test_transport_trust_task_mode_no_transport_no_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*args, **kwargs):
        raise AssertionError('trust task 不应 Transport')

    monkeypatch.setattr(app_module, 'Transport', explode)
    cfg = FakeConfig()
    cfg.trust_task_enabled = True
    app, controller = make_app(tmp_path, cfg)
    result = app.transport_to_video_store()
    assert result.status == chain.STATUS_TRUST_TASK
    assert controller.clicks == [] and controller.drags == [] and controller.keys == []


@pytest.mark.parametrize('mode', ['quest', 'ben', 'learn', 'clock'])
def test_transport_trust_task_conflicts_stop_before_any_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    monkeypatch.setattr(app_module, 'Transport', lambda *a, **k: (_ for _ in ()).throw(AssertionError('不应 Transport')))
    cfg = FakeConfig()
    cfg.trust_task_enabled = True
    if mode == 'quest':
        cfg.quest_runner_enabled = True
    elif mode == 'ben':
        cfg.ben_trust_enabled = True
    elif mode == 'learn':
        cfg.trust_learn_enabled = True
    else:
        cfg.trust_clock_check_enabled = True
    app, controller = make_app(tmp_path, cfg)
    result = app.transport_to_video_store()
    assert result.status == chain.STATUS_STOP
    assert app._quest_stop_code is ReasonCode.CONFIG_CONFLICT
    assert controller.clicks == [] and controller.drags == [] and controller.keys == []


def test_trust_task_node_dry_run_sends_no_input_and_writes_runlog(tmp_path: Path) -> None:
    cfg = FakeConfig()
    cfg.trust_task_enabled = True
    cfg.quest_dry_run = True
    app, controller = make_app(tmp_path, cfg)
    result = app.trust_task_run_node()
    assert result.status == chain.STATUS_STOP
    assert app._quest_stop_code is ReasonCode.DRY_RUN
    assert controller.clicks == [] and controller.drags == [] and controller.keys == []
    path = tmp_path / 'quest_runs' / f'{app._quest_run_id}.jsonl'
    assert path.is_file()
    text = path.read_text(encoding='utf-8')
    assert '"kind": "run_start"' in text
    assert '"kind": "run_result"' in text
    assert '"dry_run": true' in text


def test_trust_task_node_progress_unreadable_and_profile_invalid_stop(tmp_path: Path) -> None:
    cfg = FakeConfig()
    cfg.trust_task_enabled = True
    app, _controller = make_app(tmp_path, cfg)
    (tmp_path / 'quest_progress.json').write_text('{{bad json', encoding='utf-8')
    result = app.trust_task_run_node()
    assert result.status == chain.STATUS_STOP
    assert app._quest_stop_code is ReasonCode.PROGRESS_UNREADABLE

    app2, _controller2 = make_app(tmp_path / 'empty', cfg)
    cfg.quest_character_ids = ['nobody']
    app2.config = cfg
    result = app2.trust_task_run_node()
    assert result.status == chain.STATUS_STOP
    assert app2._quest_stop_code is ReasonCode.PROFILE_INVALID


def test_trust_task_node_continues_after_none_but_never_after_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[object] = []

    class FakeTrustRunner:
        queue: list[ReasonCode] = []

        def __init__(self, *args, **kwargs):
            created.append(self)

        def run(self, profile):
            code = self.queue.pop(0)
            return RunResult('r', profile.character_id, profile.trust_task.event_id, code)

    monkeypatch.setattr(app_module, 'TrustTaskRunner', FakeTrustRunner)
    cfg = FakeConfig()
    cfg.trust_task_enabled = True

    FakeTrustRunner.queue = [ReasonCode.TRUST_TASK_NONE, ReasonCode.COMPLETED]
    app, _controller = make_app(tmp_path / 'done', cfg)
    result = app.trust_task_run_node()
    assert result.status == chain.STATUS_RUN_DONE
    assert len(created) == 2

    created.clear()
    FakeTrustRunner.queue = [ReasonCode.SCHEDULE_NOT_REACHED, ReasonCode.COMPLETED]
    app, _controller = make_app(tmp_path / 'stop', cfg)
    result = app.trust_task_run_node()
    assert result.status == chain.STATUS_STOP
    assert app._quest_stop_code is ReasonCode.SCHEDULE_NOT_REACHED
    assert len(created) == 1


def test_trust_node_ports_allow_plain_world_but_quest_node_keeps_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Trust 节点的实机端口放行普通大世界摇杆；quest-only 节点保持默认。"""
    from knock_knock_mac.quest.screens import QuestScreen

    seen: list[object] = []
    real_factory = app_module.make_quest_ports

    def spy_make_ports(**kwargs):
        seen.append(kwargs.get('joystick_screens', 'default'))
        return real_factory(**kwargs)

    monkeypatch.setattr(app_module, 'make_quest_ports', spy_make_ports)

    cfg = FakeConfig()
    cfg.trust_task_enabled = True
    cfg.quest_dry_run = True
    app, _controller = make_app(tmp_path / 'trust', cfg)
    app.trust_task_run_node()
    assert seen and seen[-1] == (QuestScreen.WORLD_PLAIN,)

    monkeypatch.setattr(app_module, 'run_logged', lambda *a, **kw: _summary(kw['run_id'], ReasonCode.NO_PENDING_CARD))
    cfg2 = FakeConfig()
    cfg2.quest_runner_enabled = True
    app2, _controller2 = make_app(tmp_path / 'quest', cfg2)
    app2.quest_run_node()
    assert seen[-1] == 'default'
