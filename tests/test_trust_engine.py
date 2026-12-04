"""目标模式 OPERATION-ENGINE 端到端测试：真 execute() 循环 + 反应式假游戏。

全部 SYNTHETIC：帧是空数组、OCR/选项条/观察全部脚本注入；只证明引擎路由 +
节点编排 + 计数/零输入保证。看门狗有界，无 sleep。
"""
from __future__ import annotations

import dataclasses
import os
import sys
from pathlib import Path

import pytest

OD_ROOT = Path(os.environ.get('OD_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac'))
OD_SRC = OD_ROOT / 'src'
OD_TEST = OD_ROOT / 'zzz-od-test'
for p in (str(OD_SRC), str(OD_TEST)):
    if p not in sys.path:
        sys.path.insert(0, p)
if not OD_SRC.is_dir() or not (OD_TEST / 'test' / 'harness' / 'fixture_controller.py').exists():
    pytest.skip('missing_prereq', allow_module_level=True)

import numpy as np

from one_dragon.base.geometry.point import Point
from one_dragon.base.operation.operation_base import OperationResult

from knock_knock_mac import screen as sc
from knock_knock_mac.app import KnockKnockApp
from knock_knock_mac.trust.decisions import (
    EncounterObservation,
    ScheduleEntry,
    ScheduleObservation,
    ScreenEvidence,
    ScreenKind,
)
from knock_knock_mac.trust.ports import PeriodButton, PeriodState, TrustPorts
from knock_knock_mac.trust.profiles import BEN, Source, Step

import time as _time_module

REAL_SLEEP = _time_module.sleep  # 真 sleep：build_app 会把 time.sleep patch 成 no-op

from test.conftest import TestContext
from test.harness.fixture_controller import (
    FixtureController,
    WatchdogOperationMixin,
    enter_running_state,
    reset_running_state,
)

# ─── SYNTHETIC 档案：单步必选 + 测试用结束锚点（真实 BEN 无此证据，仅测试用）──
SYN_PROMPT = '测试提示'
SYN_ANSWER = '测试答案'
SYN_TERMINAL = '测试结束锚点'
BEN_SYN = dataclasses.replace(
    BEN,
    steps=(Step('q1', (SYN_ANSWER,), Source.GUIDE, prompt_anchors=(SYN_PROMPT,), required=True),),
    terminal_anchors=(SYN_TERMINAL,),
    terminal_source=Source.GUIDE,
)


class _Watched(WatchdogOperationMixin, KnockKnockApp):
    watchdog_max_rounds = 120


class FakeConfig:
    daily_invite_limit = 3
    max_invite_attempts = 5
    continue_after_trust_full = False
    ben_trust_enabled = True
    ben_trust_period = '上午'


class ScriptedGame:
    """反应式假游戏：状态机随点击推进。"""

    def __init__(self, schedule_mode: str = 'absent') -> None:
        self.state = 'contact_list'
        self.invited = False
        self.schedule_mode = schedule_mode  # 'absent' | 'matching' | 'live_none'
        self.encounter_clicks = 0

    def items_for(self, rect) -> list:
        """按状态给出脚本 OCR 项。坐标全部落在对应 rect 内。"""
        out = []

        def add(text, x, y):
            if rect is None or (rect.x1 <= x <= rect.x2 and rect.y1 <= y <= rect.y2):
                out.append(type('I', (), {'data': text, 'x': x, 'y': y,
                                          'center': Point(x, y)})())
        # knock knock 标题始终在（界面内）
        add('knock knock', sc.TITLE_AREA.x1 + 5, sc.TITLE_AREA.y1 + 5)
        if self.state in ('contact_list', 'card'):
            add('剩余邀约 0/3' if self.schedule_mode in ('zero', 'matching') else '剩余邀约 3/3',
                sc.REMAIN_AREA.x1 + 10, sc.REMAIN_AREA.y1 + 10)
            add('本', sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + 30)
            add('在线', sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + 59)
        if self.state == 'card':
            add('本', sc.CARD_NAME_AREA.x1 + 50, sc.CARD_NAME_AREA.y1 + 20)
            add('邀约', sc.INVITE_BTN_AREA.x1 + 30, sc.INVITE_BTN_AREA.y1 + 30)
        if self.state == 'dm_reply':
            add('REPLY', sc.CHAT_AREA.x1 + 50, sc.CHAT_AREA.y1 + 50)
            add('一起去埃珐的音像店听CD吧？', 800, 800)
        if self.state == 'period_panel':
            add('加入日程', sc.CHAT_AREA.x1 + 300, sc.CHAT_AREA.y1 + 400)
        if self.state == 'dm_done':
            add('[待办]', sc.CHAT_AREA.x1 + 100, sc.CHAT_AREA.y1 + 100)
            add('唱针和鱼子酱罐头', sc.CHAT_AREA.x1 + 200, sc.CHAT_AREA.y1 + 150)
        return out

    def on_click(self, x: int, y: int) -> None:
        if self.state == 'contact_list' and abs(y - (sc.LIST_AREA.y1 + 30)) < 20:
            self.state = 'card'
        elif self.state == 'card':
            self.state = 'dm_reply'
        elif self.state == 'dm_reply':
            self.state = 'period_panel'
        elif self.state == 'period_panel' and abs(x - (sc.CHAT_AREA.x1 + 300)) < 30:
            # 只有点「加入日程」按钮才推进；点时段按钮不推进对话状态
            self.state = 'dm_done'


def build_app(tmp_path, game: ScriptedGame, ports: TrustPorts,
              monkeypatch, pause_after: int | None = None):
    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None
    controller = FixtureController(ctx)
    # 补 fixture 没有的键鼠 stub（app 用前台键鼠路径）
    controller.active_window = lambda: None
    controller.enable_foreground_mode = lambda: None
    controller.background_mode = False
    ctx.controller = controller
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    # 内容无关（OCR 全脚本注入）；直接覆盖 screenshot，避免 fixture 相位机制
    controller.screenshot = lambda independent=False: (0.0, frame)

    app = _Watched(ctx)
    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    app.trust_ports = ports
    if ports is not None and ports.read_schedule is not None:
        app._trust_profile_override = BEN_SYN
    clicks_since = {'n': 0}

    real_click = app._click

    def click_hook(point, wait=0.0, pc_alt=False):
        clicks_since['n'] += 1
        if pause_after is not None and clicks_since['n'] > pause_after:
            # 引擎级用 STOP（框架对 PAUSE 的语义是挂起等恢复，会让 execute 永远等下去 ——
            # 那本身就是正确的「暂停不再输入」；node 级参数化测试已覆盖 PAUSE 零输入）
            from one_dragon.base.operation.application.application_run_context import (
                ApplicationRunContextStateEnum,
            )
            ctx.run_context._run_state = ApplicationRunContextStateEnum.STOP
        game.on_click(point.x, point.y)
        return real_click(point, wait, pc_alt)

    app._click = click_hook

    def fake_ocr(screen, rect=None):
        return game.items_for(rect)

    app._ocr_results = fake_ocr
    bar = (600, 780, 1400, 830)
    app._find_option_bars = lambda screen: [bar] if game.state == 'dm_reply' else []

    transports = []

    class FakeTransport:
        def __init__(self, ctx2, area, place):
            transports.append((area, place))

        def execute(self):
            if self_state[0] == 'world':
                pass
            return OperationResult(True, 'ok')

    self_state = [game.state]
    monkeypatch.setattr('knock_knock_mac.app.Transport', FakeTransport)
    monkeypatch.setattr('time.sleep', lambda *a: None)

    # encounter 观察脚本：选项点击后变终态
    def scripted_observe(*a, **k):
        if game.encounter_clicks > 0:
            return EncounterObservation(
                screen_kind=ScreenKind.TERMINAL, dialogue_visible=False, options=(),
                terminal_texts=(SYN_TERMINAL,), trust_increase_seen=False, prompt_texts=())
        from knock_knock_mac.trust.decisions import OcrItem
        return EncounterObservation(
            screen_kind=ScreenKind.ENCOUNTER_DIALOGUE, dialogue_visible=True,
            options=(OcrItem(SYN_ANSWER, 500, 500),), terminal_texts=(),
            trust_increase_seen=False, prompt_texts=(SYN_PROMPT,))

    monkeypatch.setattr('knock_knock_mac.app.observe_encounter', scripted_observe)
    # encounter 的点击也推进脚本（通过 act -> _target_click -> _click hook -> on_click）
    orig_on_click = game.on_click

    def on_click2(x, y):
        # encounter 选项坐标 (500,500) = SYNTHETIC 答案位置；按坐标认，不靠状态机
        if (x, y) == (500, 500):
            game.encounter_clicks += 1
        orig_on_click(x, y)

    game.on_click = on_click2
    app._profile_override = BEN_SYN
    return app, ctx, controller, transports


def run_app(app, ctx):
    app._init_watchdog()
    enter_running_state(ctx)
    # 用 SYNTHETIC 档案跑（真实 BEN 无结束证据，永远完不成 —— 那是设计意图）
    orig_init = app.handle_init

    def init2():
        orig_init()
        if app._trust_profile is not None:
            app._trust_profile = BEN_SYN

    app.handle_init = init2
    try:
        return app.execute()
    finally:
        reset_running_state(ctx, app)


def full_ports(game):
    entry_holder = {'invited': False}

    def read_schedule(frame):
        if game.state == 'dm_done' or game.invited:
            return ScheduleObservation(True, (
                ScheduleEntry('本', '唱针和鱼子酱罐头', '上午', date_text='12-01', destination=BEN.destination),), False)
        if game.schedule_mode == 'matching':
            return ScheduleObservation(True, (
                ScheduleEntry('本', '唱针和鱼子酱罐头', '上午', date_text='12-01', destination=BEN.destination),), False)
        return ScheduleObservation(True, (), True)

    am = {'btn': PeriodButton('上午', 100, 100, PeriodState.ENABLED)}

    def period_buttons(frame):
        return [am['btn'], PeriodButton('下午', 200, 100, PeriodState.ENABLED)]

    orig_on_click = game.on_click

    def on_click3(x, y):
        if (x, y) == (100, 100):
            am['btn'] = PeriodButton('上午', 100, 100, PeriodState.SELECTED)
        if game.state == 'dm_done':
            game.invited = True
        orig_on_click(x, y)

    game.on_click = on_click3
    return TrustPorts(
        read_schedule=read_schedule,
        open_schedule=lambda: True,
        period_buttons=period_buttons,
        travel_gate=lambda e: True,
    )


def test_engine_missing_appointment_stops_without_invite(tmp_path, monkeypatch):
    """只有赴约接手流程：日程明确为空也不会打开联系人。"""
    game = ScriptedGame()
    ports = full_ports(game)
    app, ctx, controller, transports = build_app(tmp_path, game, ports, monkeypatch)
    result = run_app(app, ctx)
    assert result.success, f'引擎未成功结束: {result}'
    assert app.trust_stop_reason == 'schedule_absent'
    assert app.trust_invites_sent == app.invite_done == app.trust_completed == 0
    assert not controller.recorded_clicks
    assert not transports


def test_engine_live_default_ports_zero_input(tmp_path, monkeypatch):
    """C：没有日程端口时零输入停手。"""
    game = ScriptedGame()
    app, ctx, controller, transports = build_app(tmp_path, game, TrustPorts(), monkeypatch)
    result = run_app(app, ctx)
    assert app.trust_stop_reason == 'schedule_unreadable'
    assert app.trust_invites_sent == 0
    assert not controller.recorded_clicks
    assert not transports


def test_engine_stop_before_schedule_zero_target_input(tmp_path, monkeypatch):
    """D：invoke 之后用户停止 => 目标节点全零输入（PAUSE 见 node 级参数化测试）。"""
    game = ScriptedGame()
    ports = full_ports(game)
    app, ctx, controller, transports = build_app(tmp_path, game, ports, monkeypatch,
                                                 pause_after=0)
    result = run_app(app, ctx)
    assert len(controller.recorded_clicks) <= 1
    assert app.trust_invites_sent == 0


def test_option_bars_consistency_with_legacy_finder():
    """_find_option_bars 与 _find_dialog_option 判据一致：第一根条中心=legacy返回点。"""
    import cv2
    app_ctx = TestContext()
    app_ctx.run_context.get_run_record = lambda **kw: None
    app_ctx.run_context.get_config = lambda **kw: None

    class SC:
        background_mode = False

        def active_window(self):
            pass

    app_ctx.controller = SC()
    app = KnockKnockApp(app_ctx)
    for bar_y, bar_h in ((780, 44), (700, 40), (850, 60)):
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        x1 = sc.CHAT_AREA.x1 + 100
        x2 = sc.CHAT_AREA.x2 - 100
        cv2.rectangle(frame, (x1, sc.CHAT_AREA.y1 + bar_y - 500),
                      (x2, sc.CHAT_AREA.y1 + bar_y - 500 + bar_h), (255, 255, 255), -1)
        bars = app._find_option_bars(frame)
        legacy = app._find_dialog_option(frame)
        if legacy is None:
            assert len(bars) == 0
            continue
        assert len(bars) >= 1
        first = bars[0]
        assert abs((first[0] + first[2]) // 2 - legacy.x) <= 2
        assert abs((first[1] + first[3]) // 2 - legacy.y) <= 2


# ─── B：已有 Ben 约会 + 0/3 => 直接赴约，绝不发邀约 ───


def test_engine_matching_at_zero_quota_resumes_no_invite(tmp_path, monkeypatch):
    """B：日程已有 Ben 约会（次数 0/3）=> 零邀请路径点击，赴约完成一次；
    同进度文件二次运行 => already_completed，不再进对话、不重复计数。"""
    INVITE_PATH_COORDS = [
        (sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + 30),   # Ben 联系人行
        (sc.INVITE_BTN_AREA.x1 + 30, sc.INVITE_BTN_AREA.y1 + 30),  # 邀约按钮
        (1000, 805),                                      # 回复条中心（A 场景用）
        (100, 100),                                       # 时段按钮
    ]

    def fresh_app(subdir):
        game = ScriptedGame(schedule_mode='matching')
        game.state = 'contact_list'
        ports = full_ports(game)
        ports.travel_gate = lambda e: True
        app, ctx, controller, transports = build_app(subdir, game, ports, monkeypatch)
        # read_schedule 始终返回匹配 entry（matching 模式已在 full_ports 里处理）
        return app, ctx, controller, transports, game

    app, ctx, controller, transports, game = fresh_app(tmp_path)
    result = run_app(app, ctx)
    assert result.success
    clicks = [(p.x, p.y) for p in controller.recorded_clicks]
    for coord in INVITE_PATH_COORDS:
        assert coord not in clicks, f'邀请路径不应有点击 {coord}'
    add_schedule_clicks = [c for c in clicks if abs(c[0] - (sc.CHAT_AREA.x1 + 300)) < 30]
    assert add_schedule_clicks == [], '不应点加入日程'
    assert transports == [('六分街', '音像店')]  # 起始帧已在 knock knock 内 => 跳过录像店传送（事故后新规则）
    assert app.trust_completed == 1
    assert app.trust_invites_sent == 0
    assert app.invite_done == 0
    store = app._trust_store()
    assert store.completed_count('ben', 'needle_caviar_can') == 1
    encounter_clicks_first = game.encounter_clicks
    assert encounter_clicks_first >= 1

    # 二次运行：同进度文件 => already_completed，零额外对话点击
    app2, ctx2, controller2, transports2, game2 = fresh_app(tmp_path)
    result2 = run_app(app2, ctx2)
    assert app2.trust_completed == 0  # already_completed 不重复计数
    assert game2.encounter_clicks == 0
    store2 = app2._trust_store()
    assert store2.completed_count('ben', 'needle_caviar_can') == 1


# ─── D2：引擎级 PAUSE（真运行态）───


def _run_in_thread(app, ctx):
    import threading
    holder = {}

    def target():
        try:
            holder['result'] = run_app(app, ctx)
        except Exception as e:  # noqa: BLE001
            holder['error'] = e

    t = threading.Thread(target=target, daemon=True)
    return t, holder


def test_engine_pause_at_schedule_entry_zero_input(tmp_path, monkeypatch):
    """D2a：读取日程时置 PAUSE，赴约节点不能传送；转 STOP 后有界退出。"""
    import threading
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )

    game = ScriptedGame(schedule_mode='matching')
    ports = full_ports(game)
    app, ctx, controller, transports = build_app(tmp_path, game, ports, monkeypatch)
    read_schedule = ports.read_schedule
    paused = threading.Event()

    def pause_during_schedule(frame):
        ctx.run_context._run_state = ApplicationRunContextStateEnum.PAUSE
        paused.set()
        return read_schedule(frame)

    ports.read_schedule = pause_during_schedule
    t, holder = _run_in_thread(app, ctx)
    t.start()
    try:
        assert paused.wait(timeout=5)
        REAL_SLEEP(0.3)
        assert t.is_alive()
        assert not transports and not controller.recorded_clicks
    finally:
        ctx.run_context._run_state = ApplicationRunContextStateEnum.STOP
        t.join(timeout=15)
    assert not t.is_alive(), '引擎未在 15s 内退出（可能死循环）'
    assert not transports and not controller.recorded_clicks
    if 'error' in holder:
        raise holder['error']


def test_engine_pause_mid_encounter_zero_further_acts(tmp_path, monkeypatch):
    """D2b：赴约对话首次点击后 PAUSE => 不再有任何 encounter act；STOP 后有界退出。

    变种校验（mutation）：把 _trust_input_blocked 废掉后，encounter 入口即 PAUSE
    时点击**会**发生 —— 证明测试真的能抓住守卫失效。
    """
    import threading
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )

    def build_and_run(neuter_guard: bool):
        game = ScriptedGame(schedule_mode='matching')
        ports = full_ports(game)
        sub = tmp_path / ('neutered' if neuter_guard else 'normal')
        sub.mkdir(exist_ok=True)
        app, ctx, controller, transports = build_app(sub, game, ports, monkeypatch)
        if neuter_guard:
            app._trust_input_blocked = lambda: False  # type: ignore  # MUTATION
        # 在 encounter 第一次观察时就 PAUSE：此后任何 encounter 点击都是违规
        import knock_knock_mac.app as app_mod
        base_observe = app_mod.observe_encounter

        def pausing_observe(*a, **k):
            ctx.run_context._run_state = ApplicationRunContextStateEnum.PAUSE
            return base_observe(*a, **k)

        monkeypatch.setattr('knock_knock_mac.app.observe_encounter', pausing_observe)
        t, holder = _run_in_thread(app, ctx)
        t.start()
        # 轮询等引擎推进（真 sleep；patched time 不影响）
        for _ in range(100):
            REAL_SLEEP(0.05)
            if sum(1 for p in controller.recorded_clicks if (p.x, p.y) == (500, 500)) > 0:
                break
            if not t.is_alive():
                break
        else:
            pass
        REAL_SLEEP(0.5)  # 给潜在的违规点击一个发生的机会
        encounter_clicks = sum(
            1 for p in controller.recorded_clicks if (p.x, p.y) == (500, 500))
        ctx.run_context._run_state = ApplicationRunContextStateEnum.STOP
        t.join(timeout=15)
        assert not t.is_alive(), '引擎未在 15s 内退出'
        if 'error' in holder:
            raise holder['error']
        return encounter_clicks

    normal_clicks = build_and_run(neuter_guard=False)
    assert normal_clicks == 0, 'PAUSE 后 encounter 不应有任何点击'

    # mutation：废掉守卫后同一脚本必须出现点击（证明测试有效）
    assert not hasattr(build_and_run, '_mutation_done')
    # 用独立 monkeypatch 避免污染：直接临时替换
    mp2 = pytest.MonkeyPatch()
    try:
        game = ScriptedGame(schedule_mode='matching')
        ports = full_ports(game)
        sub = tmp_path / 'mutation'
        sub.mkdir(exist_ok=True)
        app, ctx, controller, transports = build_app(sub, game, ports, mp2)
        app._trust_input_blocked = lambda: False  # type: ignore  # MUTATION: 守卫失效
        import knock_knock_mac.app as app_mod
        base_observe = app_mod.observe_encounter

        def pausing_observe(*a, **k):
            ctx.run_context._run_state = ApplicationRunContextStateEnum.PAUSE
            return base_observe(*a, **k)

        mp2.setattr('knock_knock_mac.app.observe_encounter', pausing_observe)
        t, holder = _run_in_thread(app, ctx)
        t.start()
        for _ in range(100):
            REAL_SLEEP(0.05)
            if sum(1 for p in controller.recorded_clicks if (p.x, p.y) == (500, 500)) > 0:
                break
            if not t.is_alive():
                break
        REAL_SLEEP(0.3)
        mutated_clicks = sum(
            1 for p in controller.recorded_clicks if (p.x, p.y) == (500, 500))
        ctx.run_context._run_state = ApplicationRunContextStateEnum.STOP
        t.join(timeout=15)
        assert mutated_clicks >= 1, 'mutation 校验失败：守卫失效时点击仍未发生（测试无判别力）'
    finally:
        mp2.undo()


class FixtureGame(ScriptedGame):
    """脚本游戏变体：OCR 源自真实画面。"""

    def __init__(self, fixture_name: str) -> None:
        super().__init__('live_none')
        import json
        data = json.loads(
            (Path(__file__).parent / 'fixtures' / fixture_name).read_text(encoding='utf-8'))
        self.fixture_rows = data['ocr']

    def items_for(self, rect) -> list:
        out = []
        for it in self.fixture_rows:
            x, y = it['x'], it['y']
            if rect is None or (rect.x1 <= x <= rect.x2 and rect.y1 <= y <= rect.y2):
                out.append(type('I', (), {'data': it['text'], 'x': x, 'y': y,
                                          'center': Point(x, y)})())
        return out


@pytest.mark.parametrize(('fixture_name', 'expected_reason'), [
    ('live_hud_schedule_view_ocr.json', 'identity_unknown'),
    ('live_ben_lumina_square_schedule_ocr.json', 'identity_unknown'),
    ('live_chat_tab_ocr.json', 'schedule_unreadable'),
    ('live_hud_world_ocr.json', 'schedule_unreadable'),
])
def test_engine_current_frame_stops_without_navigation(tmp_path, monkeypatch, fixture_name, expected_reason):
    """真引擎从开始节点读取当前画面，不传送、不翻页、不点击。"""
    game = FixtureGame(fixture_name)
    app, ctx, controller, transports = build_app(tmp_path, game, TrustPorts(), monkeypatch)
    app.trust_ports = TrustPorts(read_schedule=app._live_read_schedule)

    def unexpected_scroll(*args, **kwargs):
        pytest.fail('appointment handoff must not scroll the chat list')

    app._trust_scroll_list = unexpected_scroll
    result = run_app(app, ctx)
    assert result.success
    assert app.trust_stop_reason == expected_reason
    assert app.trust_invites_sent == 0 and app.trust_completed == 0
    assert not transports
    assert not controller.recorded_clicks
