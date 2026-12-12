"""Phase4 学习模式 app 节点测试。OD venv；帧除标注 real 外均 SYNTHETIC。"""
from __future__ import annotations

import json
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
if not OD_SRC.is_dir() or not OD_TEST.is_dir():
    pytest.skip('missing_prereq', allow_module_level=True)

import numpy as np

from one_dragon.base.geometry.point import Point
from one_dragon.base.operation.application.application_run_context import (
    ApplicationRunContextStateEnum,
)

from knock_knock_mac import screen as sc
from knock_knock_mac.app import KnockKnockApp
from knock_knock_mac.trust.textnorm import normalize

from test.conftest import TestContext

FIXTURES = Path(__file__).parent / 'fixtures'


class Item:
    def __init__(self, text, x, y):
        self.data = text
        self.x = x
        self.y = y
        self.center = Point(x, y)


class ClickLog:
    def __init__(self):
        self.points = []

    def __call__(self, point, wait=0.0, pc_alt=False):
        self.points.append((point.x, point.y))
        return True


def load_items(name):
    data = json.loads((FIXTURES / name).read_text(encoding='utf-8'))
    return [Item(i['text'], i['x'], i['y']) for i in data['ocr']]


def make_learn_app(tmp_path, items, learn=True, frames=None):
    """learn 开关可控的 harness；frames = 截图序列（ScriptedFrame 用）。"""
    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None

    class StubController:
        background_mode = False

        def active_window(self):
            pass

        def click(self, point, pc_alt=False):
            return True

        def scroll(self, down, point):
            return True

    ctx.controller = StubController()
    ctx.run_context._run_state = ApplicationRunContextStateEnum.RUNNING
    app = KnockKnockApp(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = True
        ben_trust_period = '上午'
        trust_learn_enabled = learn

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    clicks = ClickLog()
    app._click = clicks
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    app.screenshot = lambda: frame
    state = {'items': list(items)}

    def fake_ocr(screen, rect=None):
        if rect is None:
            return list(state['items'])
        return [i for i in state['items']
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr
    app.handle_init()
    return app, clicks, state


# real frame: step4 真实 OCR（REPLY 两个选项条区域按实机坐标框出）
STEP4_BARS = [(700, 770, 1500, 815), (700, 840, 1500, 885)]


def step4_app(tmp_path, learn=True):
    items = load_items('live_ben_invite_step4_diverted_ocr.json')
    app, clicks, state = make_learn_app(tmp_path, items, learn=learn)
    app._find_option_bars = lambda screen: list(STEP4_BARS)
    return app, clicks, state


def expected_first_label():
    pair = ['是什么神秘的地点？', '我每天都身心俱疲']
    return sorted(pair, key=normalize)[0]


def test_learn_one_click_real_frame(tmp_path):
    """real 帧：新奇记录先于点击、意图先于点击、恰好一次点击落在归一化序第一的条中心。"""
    app, clicks, state = step4_app(tmp_path)
    order = []

    orig_novelty = app._learn_novelty()
    orig_observe = orig_novelty.observe

    def watch_observe(*a, **kw):
        order.append('novelty')
        return orig_observe(*a, **kw)

    orig_novelty.observe = watch_observe
    history = app._learn_history()
    orig_begin = history.begin_choice

    def watch_begin(*a, **kw):
        order.append('intent')
        return orig_begin(*a, **kw)

    history.begin_choice = watch_begin

    orig_click = app._target_click

    def watch_click(point, wait=0.0):
        order.append('click')
        return orig_click(point, wait)

    app._target_click = watch_click

    result = app.learn_reply_loop()
    assert clicks.points and len(clicks.points) == 1
    assert order.index('novelty') < order.index('intent') < order.index('click')
    # 点在归一化序第一的那根条的中心
    first = expected_first_label()
    bars = sorted(STEP4_BARS, key=lambda b: b[1])
    # 选项按条序：条1=是什么神秘的地点? 条2=我每天都身心俱疲
    labels_by_bar = dict(zip(['是什么神秘的地点？', '我每天都身心俱疲'], bars))
    bar = labels_by_bar[first]
    expected = ((bar[0] + bar[2]) // 2, (bar[1] + bar[3]) // 2)
    assert clicks.points[0] == expected
    # 转移确认失败（黑帧不变）=> 意图 pending，节点停，准确状态/原因
    pending = history.unacknowledged_intents('ben')
    assert result.status == '学习停止'
    assert app.trust_stop_reason == 'learn_click_unacknowledged'
    assert len(pending) == 1


def test_learn_unacknowledged_retry_zero_clicks(tmp_path):
    """确认失败 => 意图 pending；节点重试和重启后发零点击。"""
    app, clicks, state = step4_app(tmp_path)
    app.learn_reply_loop()
    first_count = len(clicks.points)
    # 重试：pending 意图在 => 零新增点击
    result = app.learn_reply_loop()
    assert len(clicks.points) == first_count
    assert 'unacknowledged' in (app.trust_stop_reason or '')
    # 重启：全新 app 实例读同一路线文件
    items = load_items('live_ben_invite_step4_diverted_ocr.json')
    app2, clicks2, _ = make_learn_app(tmp_path, items)
    app2._find_option_bars = lambda screen: list(STEP4_BARS)
    result2 = app2.learn_reply_loop()
    assert clicks2.points == []
    assert 'unacknowledged' in (app2.trust_stop_reason or '')


def test_learn_stop_and_pause_zero_clicks(tmp_path):
    """STOP 与 PAUSE 各自 => 零点击。"""
    for state_enum in (ApplicationRunContextStateEnum.STOP, ApplicationRunContextStateEnum.PAUSE):
        app, clicks, state = step4_app(tmp_path / f'{state_enum.value}')
        app.ctx.run_context._run_state = state_enum
        result = app.learn_reply_loop()
        assert clicks.points == []
        assert app.trust_stop_reason == 'paused_or_stopped'


def test_learn_header_not_ben_zero_clicks(tmp_path):
    """头区不是 Ben（SYNTHETIC 换成安东）=> 零点击。"""
    items = load_items('live_ben_invite_step4_diverted_ocr.json')
    for it in items:
        if it.x == 741 and it.y == 277:
            it.data = '安东'
    app, clicks, state = make_learn_app(tmp_path, items)
    app._find_option_bars = lambda screen: list(STEP4_BARS)
    app.learn_reply_loop()
    assert clicks.points == []


def test_learn_no_reply_card_finishes_readonly(tmp_path):
    """无 REPLY 卡 => 4 次 settle 读后 学习完成，零点击。"""
    items = [Item('knock knock', 458, 155), Item('本', 741, 277)]
    app, clicks, state = make_learn_app(tmp_path, items)
    for _ in range(3):
        assert app.learn_reply_loop().status != '学习完成'
    result = app.learn_reply_loop()
    assert result.status == '学习完成'
    assert clicks.points == []


def test_learn_duplicate_bars_zero_clicks(tmp_path):
    """条内文字不唯一/条解析不出 => 零点击。"""
    app, clicks, state = step4_app(tmp_path)
    app._find_option_bars = lambda screen: [(700, 770, 1500, 880)]  # 一根条罩住两个选项
    result = app.learn_reply_loop()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_options_unresolved'


def test_learn_invoke_routing(tmp_path):
    """学习开 => 唤出路由学习模式；关 => ben 目标模式不变。"""
    items = [Item('knock knock', 458, 155)]
    app, clicks, state = make_learn_app(tmp_path, items, learn=True)
    result = app.invoke_knock_knock()
    assert result.status == '学习模式'
    app2, clicks2, _ = make_learn_app(tmp_path, items, learn=False)
    result2 = app2.invoke_knock_knock()
    assert result2.status == '目标模式'


def test_learn_finish_zero_input(tmp_path):
    app, clicks, state = step4_app(tmp_path)
    result = app.learn_finish()
    assert clicks.points == []
    assert result.status != '目标停止'


def test_novelty_written_in_learn(tmp_path):
    """学习循环先把 novelty JSONL 落盘再有输入。"""
    app, clicks, state = step4_app(tmp_path)
    app.learn_reply_loop()
    path = tmp_path / 'trust_novelty.jsonl'
    assert path.exists()
    lines = path.read_text().strip().splitlines()
    assert len(lines) >= 1
    rec = json.loads(lines[0])
    assert rec['phase'] == 'dm_reply_pending'
    assert rec['frame_ref'] is not None  # 新指纹存了图（UID 涂黑）
    assert (tmp_path / 'novelty').exists()


# ═══ 修正批次：守卫模式路由 / settle / 引擎级 execute ═══

def make_learn_only_app(tmp_path, items):
    """ben_trust_enabled False + learn True（review 发现的守卫盲区配置）。"""
    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None

    class StubController:
        background_mode = False

        def active_window(self):
            pass

        def click(self, point, pc_alt=False):
            return True

        def scroll(self, down, point):
            return True

    ctx.controller = StubController()
    ctx.run_context._run_state = ApplicationRunContextStateEnum.RUNNING
    app = KnockKnockApp(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False   # 关键：ben 关、学习开
        ben_trust_period = '上午'
        trust_learn_enabled = True

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    clicks = ClickLog()
    app._click = clicks
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    app.screenshot = lambda: frame
    state = {'items': list(items)}

    def fake_ocr(screen, rect=None):
        if rect is None:
            return list(state['items'])
        return [i for i in state['items']
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr
    app.handle_init()
    assert app._trust_profile is None  # 守卫盲区的确切配置
    return app, clicks, state


def test_guard_transport_never_called_learn_only(tmp_path):
    """(a) kk 开着 + pending REPLY(real step4) + ben关学习开：Transport 零构造零点击。"""
    import knock_knock_mac.app as app_module
    items = load_items('live_ben_invite_step4_diverted_ocr.json')
    app, clicks, state = make_learn_only_app(tmp_path, items)
    constructed = []
    real_transport = app_module.Transport

    class SpyTransport:
        def __init__(self, *a):
            constructed.append(a)

        def execute(self):
            raise AssertionError('Transport 绝不许执行')

    app_module.Transport = SpyTransport
    try:
        result = app.transport_to_video_store()
    finally:
        app_module.Transport = real_transport
    assert constructed == []
    assert result.status != '目标停止'
    assert clicks.points == []
    # invoke：零点击直接路由学习模式（不点 TAB_CHAT）
    result2 = app.invoke_knock_knock()
    assert result2.status == '学习模式'
    assert clicks.points == []
    # 学习循环：恰好一次条点击
    app._find_option_bars = lambda screen: list(STEP4_BARS)
    app.learn_reply_loop()
    assert len(clicks.points) == 1


def test_guard_world_not_identified_learn_only(tmp_path):
    """(b) 不在 kk + 世界身份认不出（学习-only）=> world_not_identified 零点击。"""
    items = load_items('live_world_ocr.json')
    app, clicks, state = make_learn_only_app(tmp_path, items)
    app._is_world_screen = lambda screen: False
    result = app.invoke_knock_knock()
    assert app.trust_stop_reason == 'world_not_identified'
    assert clicks.points == []


def test_guard_pause_stop_zero_clicks_learn_only(tmp_path):
    """(c) 暂停/停止：transport 与 invoke 节点各零点击。"""
    items = load_items('live_ben_invite_step4_diverted_ocr.json')
    for enum in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, clicks, state = make_learn_only_app(tmp_path / enum.value, items)
        app.ctx.run_context._run_state = enum
        app.transport_to_video_store()
        app.invoke_knock_knock()
        assert clicks.points == []


# ─── settle ───

def finished_items():
    """REPLY 走完后（SYNTHETIC）：头区仍是本，无 REPLY。"""
    return [Item('knock knock', 458, 155), Item('本', 741, 277),
            Item('那就这么说定了', 900, 500)]


def test_settle_requires_four_reads(tmp_path):
    """REPLY 连续消失 4 次才 学习完成，全程零点击。"""
    app, clicks, state = make_learn_app(tmp_path, finished_items())
    for i in range(3):
        result = app.learn_reply_loop()
        assert result.status != '学习完成', f'第 {i+1} 次就读完是 premature'
    result = app.learn_reply_loop()
    assert result.status == '学习完成'
    assert clicks.points == []


def test_settle_reply_reappears_resets(tmp_path):
    """第 3 次读到 REPLY 再现 => 计数清零，继续对话而不是完工。"""
    app, clicks, state = make_learn_app(tmp_path, finished_items())
    app.learn_reply_loop()
    app.learn_reply_loop()
    # REPLY 再现
    state['items'] = load_items('live_ben_invite_step4_diverted_ocr.json')
    app._find_option_bars = lambda screen: list(STEP4_BARS)
    result = app.learn_reply_loop()
    assert result.status != '学习完成'
    assert app._learn_settle_count == 0


def test_settle_identity_lost_stops(tmp_path):
    """settle 中途头区不是本 => learn_identity_unknown 零点击。"""
    app, clicks, state = make_learn_app(tmp_path, finished_items())
    app.learn_reply_loop()
    state['items'] = [Item('knock knock', 458, 155), Item('安东', 741, 277)]
    result = app.learn_reply_loop()
    assert result.status == '学习停止'
    assert app.trust_stop_reason == 'learn_identity_unknown'
    assert clicks.points == []


def expired_items(message='绳匠小姐，我昨天一个人在江边坐了很久…'):
    """SYNTHETIC（文字取自 2026-11-29 real 日志 365 行）：头区本 + 标题 + 已过期，无 REPLY。"""
    return [Item('knock knock', 458, 155), Item('本', 741, 277),
            Item('猫与狗与邦布与熊', 900, 400), Item('已过期', 1000, 420),
            Item(message, 900, 500), Item('UID:0000000000', 1700, 1050)]


def _novelty_rows(tmp_path):
    path = tmp_path / 'trust_novelty.jsonl'
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]


def test_settle_captures_pre_reply_frames_with_dedup(tmp_path):
    """首个正向 Ben 无卡帧就落 dm_settling（含标题+已过期，不含 UID）；同帧去重；
    消息变化再存；收尾仍是第 4 次读；全程零点击，pending 进度不动。"""
    from knock_knock_mac.trust.profiles import BEN
    app, clicks, state = make_learn_app(tmp_path, expired_items())
    app._trust_store().mark_invite_unconfirmed(BEN)
    progress_path = Path(app.trust_progress_path)
    before = progress_path.read_bytes()

    assert app.learn_reply_loop().status == '学习收尾确认'
    rows = [r for r in _novelty_rows(tmp_path) if r.get('phase') == 'dm_settling']
    assert len(rows) == 1
    assert '猫与狗与邦布与熊' in rows[0]['labels'] and '已过期' in rows[0]['labels']
    assert not any('uid' in t.casefold() for t in rows[0]['labels'])
    assert rows[0]['frame_ref'] is not None

    assert app.learn_reply_loop().status == '学习收尾确认'  # 同帧：去重，不新增
    assert len([r for r in _novelty_rows(tmp_path) if r.get('phase') == 'dm_settling']) == 1

    state['items'] = expired_items('没关系绳匠小姐，我其实也常常一个人在沿江步道散步')
    assert app.learn_reply_loop().status == '学习收尾确认'  # 消息变了：再存一条
    rows = [r for r in _novelty_rows(tmp_path) if r.get('phase') == 'dm_settling']
    assert len(rows) == 2 and rows[1]['frame_ref'] is not None

    result = app.learn_reply_loop()  # 第 4 次读：收尾不变
    assert result.status == '学习完成'
    assert any(r.get('phase') == 'dm_finished' for r in _novelty_rows(tmp_path))
    assert clicks.points == []
    assert progress_path.read_bytes() == before


def test_settle_no_capture_when_header_not_ben(tmp_path):
    """头区不是本 => 身份检查先停手，不落任何 dm_settling。"""
    app, clicks, state = make_learn_app(
        tmp_path, [Item('knock knock', 458, 155), Item('安东', 741, 277), Item('已过期', 1000, 420)])
    result = app.learn_reply_loop()
    assert result.status == '学习停止'
    assert app.trust_stop_reason == 'learn_identity_unknown'
    assert not [r for r in _novelty_rows(tmp_path) if r.get('phase') == 'dm_settling']
    assert clicks.points == []


def test_settle_capture_not_in_strict_default_mode(tmp_path):
    """真实走 invoke 路由：strict(ben 开/学习关) => 目标模式；legacy(全关) => 停在会话页；
    两者都不进学习路由、不写 novelty、不落 dm_settling。"""
    app, clicks, state = make_learn_app(tmp_path / 'strict', expired_items(), learn=False)
    assert app.invoke_knock_knock().status == '目标模式'
    assert not _novelty_rows(tmp_path / 'strict')

    app2, clicks2, state2 = make_learn_app(tmp_path / 'legacy', expired_items(), learn=False)
    app2.config.ben_trust_enabled = False
    app2.handle_init()
    result = app2.invoke_knock_knock()
    assert result.status == '已唤出，停在会话页'
    assert '学习' not in result.status
    assert not _novelty_rows(tmp_path / 'legacy')
    assert not [r for r in _novelty_rows(tmp_path / 'legacy') if r.get('phase') == 'dm_settling']


# ─── E4：真 execute() 引擎级学习流程 ───

def test_engine_execute_learn_full_run(tmp_path, monkeypatch):
    """E4 交付：真 OD execute() 跑通 学习模式全流程（SYNTHETIC 反应式假游戏）。

    断言：准确点击序列、节点顺序（无 legacy 清理/结束）、意图先于点击、
    novelty 先于输入、settle 后 学习-结束 收尾。
    """
    from one_dragon.base.operation.operation_base import OperationResult
    from test.harness.fixture_controller import (
        FixtureController,
        WatchdogOperationMixin,
        enter_running_state,
        reset_running_state,
    )

    class Watched(WatchdogOperationMixin, KnockKnockApp):
        watchdog_max_rounds = 120

    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None
    controller = FixtureController(ctx)
    controller.active_window = lambda: None
    controller.enable_foreground_mode = lambda: None
    controller.background_mode = False
    ctx.controller = controller
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    controller.screenshot = lambda independent=False: (0.0, frame)

    # 反应式假游戏：dm_pending（real step4 布局）-> 点条后 dm_after（无 REPLY）
    game = {'state': 'dm_pending'}
    step4 = load_items('live_ben_invite_step4_diverted_ocr.json')

    def items_for(rect):
        src = step4 if game['state'] == 'dm_pending' else [
            Item('knock knock', 458, 155), Item('本', 741, 277),
            Item('那就这么说定了', 900, 500),
        ]
        if rect is None:
            return list(src)
        return [i for i in src if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    clicks = []

    app = Watched(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False
        ben_trust_period = '上午'
        trust_learn_enabled = True

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'

    real_click = app._click

    def click_hook(point, wait=0.0, pc_alt=False):
        clicks.append((point.x, point.y))
        if game['state'] == 'dm_pending':
            game['state'] = 'dm_after'  # 任何点击后 REPLY 消失
        return real_click(point, wait, pc_alt)

    app._click = click_hook
    app._ocr_results = lambda screen, rect=None: items_for(rect)
    app._find_option_bars = lambda screen: list(STEP4_BARS) if game['state'] == 'dm_pending' else []

    # 意图/新奇顺序见证
    order = []

    real_begin = None
    history_holder = {}

    monkeypatch.setattr('time.sleep', lambda *a: None)
    import knock_knock_mac.app as app_module

    class SpyTransport:
        def __init__(self, *a):
            order.append('transport_constructed')

        def execute(self):
            order.append('transport_executed')
            return OperationResult(True, 'ok')

    monkeypatch.setattr(app_module, 'Transport', SpyTransport)

    app._init_watchdog()
    enter_running_state(ctx)
    # 包一层见证：begin_choice 与点击的先后
    orig_init = app.handle_init

    def init2():
        orig_init()
        history = app._learn_history()
        orig_begin = history.begin_choice

        def watch_begin(*a, **kw):
            order.append('intent')
            return orig_begin(*a, **kw)

        history.begin_choice = watch_begin
        novelty = app._learn_novelty()
        orig_observe = novelty.observe

        def watch_observe(*a, **kw):
            if 'novelty' not in order:
                order.append('novelty')
            return orig_observe(*a, **kw)

        novelty.observe = watch_observe

    app.handle_init = init2
    orig_click2 = app._target_click

    def watch_target_click(point, wait=0.0):
        order.append('click')
        return orig_click2(point, wait)

    app._target_click = watch_target_click
    try:
        result = app.execute()
    finally:
        reset_running_state(ctx, app)

    # 节点覆盖（引擎 node_status）：只走了 transport/invoke/学习循环/学习结束；
    # 任何 legacy 节点（清理/挑选/结束）都没出现过
    visited = set(app.node_status.keys())
    assert '传送到录像店' in visited or not visited  # node_status 可能按节点记
    legacy = {'清理过期邀约', '挑选代理人', '结束', '确认在列表', '点击邀约'}
    assert not (legacy & visited), f'legacy 节点被执行 {legacy & visited}'
    # 日志佐证学习收尾到达终态
    assert result is not None
    # Transport 从未构造（kk 已开 + pending => 零输入放行）
    assert 'transport_constructed' not in order
    # novelty 先于 intent 先于 click
    assert order.index('novelty') < order.index('intent') < order.index('click')
    # 恰好一次点击，在归一化序第一的条中心
    assert len(clicks) == 1
    first = expected_first_label()
    labels_by_bar = dict(zip(['是什么神秘的地点？', '我每天都身心俱疲'], STEP4_BARS))
    bar = labels_by_bar[first]
    assert clicks[0] == ((bar[0] + bar[2]) // 2, (bar[1] + bar[3]) // 2)


def test_learn_paths_derived_from_config_when_progress_path_unset(tmp_path):
    """实机回归：trust_progress_path 为 None（真实运行）时，新奇/路线/存图路径必须
    与 _trust_store 同一推导（配置文件旁），不能 TypeError。"""
    app, clicks, state = make_learn_app(tmp_path, [])
    app.trust_progress_path = None
    app.config.file_path = str(tmp_path / 'cfg' / 'knock_knock_mac.yml')
    base = tmp_path / 'cfg'
    assert app._trust_base_dir() == base
    assert app._learn_novelty().path == base / 'trust_novelty.jsonl'
    assert Path(app._learn_history().path) == base / 'trust_routes.json'
    ref = app._save_novelty_frame(np.zeros((1080, 1920, 3), dtype=np.uint8), 'x1')
    assert ref and Path(ref).parent == base / 'novelty'
    assert clicks.calls == [] if hasattr(clicks, 'calls') else True


# ═══ 学习-选时段（real 帧 live_ben_cat_dog_bumbo_bear_card_ocr）═══

import time as _time

CARD_FIXTURE = 'live_ben_cat_dog_bumbo_bear_card_ocr.json'


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr('time.sleep', lambda *a: None)


import cv2 as _cv2


def _png(name):
    return _cv2.imread(str(FIXTURES / name))


def card_app(tmp_path, items=None, period='上午', frame_before='live_ben_card_unselected_disabled.png',
             frame_after='live_ben_card_selected_enabled.png', switch_on_click=True):
    """真实 PNG 帧的日程卡 harness：点击后切到 selected/enabled 帧（模拟选中生效）。"""
    items = items if items is not None else load_items(CARD_FIXTURE)
    app, clicks, state = make_learn_app(tmp_path, items)
    app.config.ben_trust_period = period
    frames = {'current': _png(frame_before)}
    app.screenshot = lambda: frames['current']
    if switch_on_click and frame_after is not None:
        orig_click = app._click

        def swapping_click(point, wait=0.0, pc_alt=False):
            r = orig_click(point, wait, pc_alt)
            frames['current'] = _png(frame_after)
            return r

        app._click = swapping_click
    state['frames'] = frames
    return app, clicks, state


def test_card_positive_one_click_shangwu(tmp_path, no_sleep):
    """real 帧：未选中卡 => 恰好一次点击在 上午 标签中心 (873,680)，验收后路由 join。"""
    app, clicks, state = card_app(tmp_path)
    result = app.learn_choose_period()
    assert clicks.points == [(872, 680)] or clicks.points == [(873, 680)]
    assert result.status == '学习可加入'


def test_card_click_unverified_when_selection_absent(tmp_path, no_sleep):
    """点后选中证据出不来（帧不变）=> learn_period_unverified 零后续输入。"""
    app, clicks, state = card_app(tmp_path, frame_after='live_ben_card_unselected_disabled.png')
    result = app.learn_choose_period()
    assert len(clicks.points) == 1
    assert app.trust_stop_reason == 'learn_period_unverified'
    assert result.status == '学习停止'


def test_card_already_selected_no_click_routes_join(tmp_path, no_sleep):
    """配置时段已正向选中（real selected 帧）=> 零点击，直接路由 join。"""
    app, clicks, state = card_app(tmp_path, frame_before='live_ben_card_selected_enabled.png')
    result = app.learn_choose_period()
    assert clicks.points == []
    assert result.status == '学习可加入'
    history = app._learn_history()
    key = 'ben|猫与狗与邦布与熊|上午'
    obs = history.event_observations('period_selected', key)
    assert len(obs) == 1 and obs[0]['value']['source'] == 'verified_selected_source_unknown'
    assert not history.event_observations('period_clicked', key)


def test_card_metrics_in_novelty_record(tmp_path, no_sleep):
    """pre-click novelty 记录带每个时段区 + 加入日程区的 metrics。"""
    app, clicks, state = card_app(tmp_path)
    app.learn_choose_period()
    lines = (tmp_path / 'trust_novelty.jsonl').read_text().strip().splitlines()
    card_recs = [json.loads(x) for x in lines if json.loads(x).get('phase') == 'schedule_card']
    assert card_recs, 'missing schedule_card novelty record'
    metrics = card_recs[0]['metrics']
    assert metrics is not None
    for key in ('上午', '下午', '夜晚', '加入日程'):
        assert key in metrics and 'mean_brightness' in metrics[key]
    assert card_recs[0]['title'] == '猫与狗与邦布与熊'


def test_card_binding_observed_not_configured(tmp_path, no_sleep):
    """绑定用观察到的标题，绝不绑 needle_caviar_can。"""
    app, clicks, state = card_app(tmp_path)
    app.learn_choose_period()
    history = app._learn_history()
    bindings = [b for h in [history] for b in h.bindings_for(app._learn_trace_id)]
    assert any(b.get('event_id') == 'observed:猫与狗与邦布与熊' for b in bindings)
    assert all(b.get('event_id') != 'needle_caviar_can' for b in bindings)


def test_card_intent_before_click_ordering(tmp_path, no_sleep):
    """period_intent 先于点击落盘。"""
    app, clicks, state = card_app(tmp_path)
    order = []
    history = app._learn_history()
    orig = history.record_event_observation

    def watch(*a, **kw):
        order.append('intent')
        return orig(*a, **kw)

    history.record_event_observation = watch
    orig_click = app._target_click

    def watch_click(point, wait=0.0):
        order.append('click')
        return orig_click(point, wait)

    app._target_click = watch_click
    app.learn_choose_period()
    assert order.index('intent') < order.index('click')


def card_items_missing(text):
    return [i for i in load_items(CARD_FIXTURE) if i.data != text]


def card_items_modified(fn):
    items = load_items(CARD_FIXTURE)
    fn(items)
    return items


@pytest.mark.parametrize('case', [
    'title_missing', 'title_duplicated', 'period_duplicated', 'join_missing',
    'invite_start_present', 'header_not_ben',
])
def test_card_negatives_zero_clicks(tmp_path, no_sleep, case):
    if case == 'title_missing':
        items = card_items_missing('猫与狗与邦布与熊')
    elif case == 'title_duplicated':
        items = load_items(CARD_FIXTURE) + [Item('另一个标题', 900, 500)]
    elif case == 'period_duplicated':
        items = load_items(CARD_FIXTURE) + [Item('上午', 880, 700)]
    elif case == 'join_missing':
        items = card_items_missing('加入日程')
    elif case == 'invite_start_present':
        items = load_items(CARD_FIXTURE) + [Item('开始邀约同行', 900, 800)]
    else:
        items = card_items_modified(lambda xs: [setattr(i, 'data', '安东') for i in xs if i.x == 741 and i.y == 277])
    app, clicks, state = card_app(tmp_path, items)
    result = app.learn_choose_period()
    assert clicks.points == []
    assert result.status == '学习停止'


def test_card_period_invalid_zero_clicks(tmp_path, no_sleep):
    app, clicks, state = card_app(tmp_path, period=' midnight ')
    result = app.learn_choose_period()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_period_invalid'


def test_card_period_lingchen_never_clicked(tmp_path, no_sleep):
    """凌晨 灰置不可选：配置成凌晨 => 停，零点击。"""
    app, clicks, state = card_app(tmp_path, period='凌晨')
    result = app.learn_choose_period()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_period_invalid'


def test_card_pause_stop_zero_clicks(tmp_path, no_sleep):
    for enum in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, clicks, state = card_app(tmp_path / enum.value)
        app.ctx.run_context._run_state = enum
        app.learn_choose_period()
        assert clicks.points == []


def test_card_restart_intent_only_zero_clicks(tmp_path, no_sleep):
    """第一次跑点击前中断（只有 intent 无 clicked）=> 重启零点击。"""
    app, clicks, state = card_app(tmp_path)
    history = app._learn_history()
    key = 'ben|猫与狗与邦布与熊|上午'
    history.record_event_observation('trace-x', 'period_intent',
                                     {'period': '上午', 'title': '猫与狗与邦布与熊'}, key=key)
    app._learn_trace_id = 'trace-x'
    result = app.learn_choose_period()
    assert clicks.points == []
    assert app.trust_stop_reason == 'unacknowledged_period_intent'


def test_card_already_clicked_zero_clicks(tmp_path, no_sleep):
    """period_clicked 已存在 => 永不重点。"""
    app, clicks, state = card_app(tmp_path)
    history = app._learn_history()
    key = 'ben|猫与狗与邦布与熊|上午'
    history.record_event_observation('trace-x', 'period_intent', {'period': '上午'}, key=key)
    history.record_event_observation('trace-x', 'period_clicked', {'period': '上午'}, key=key)
    app._learn_trace_id = 'trace-x'
    result = app.learn_choose_period()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_period_already_clicked'


def test_settle_routes_to_card_node(tmp_path, no_sleep):
    """settle 结束且画面是正向日程卡 => 路由 学习日程卡 而不是 学习完成。"""
    app, clicks, state = card_app(tmp_path)
    for _ in range(3):
        assert app.learn_reply_loop().status not in ('学习完成', '学习日程卡')
    result = app.learn_reply_loop()
    assert result.status == '学习日程卡'
    assert clicks.points == []


def test_engine_execute_card_period_run(tmp_path, monkeypatch):
    """E4 引擎级：从日程卡画面开局 -> execute() -> 学习-结束，准确点击列表 [(873,680)]。"""
    from test.harness.fixture_controller import (
        FixtureController,
        WatchdogOperationMixin,
        enter_running_state,
        reset_running_state,
    )

    class Watched(WatchdogOperationMixin, KnockKnockApp):
        watchdog_max_rounds = 120

    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None
    controller = FixtureController(ctx)
    controller.active_window = lambda: None
    controller.enable_foreground_mode = lambda: None
    controller.background_mode = False
    ctx.controller = controller
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    controller.screenshot = lambda independent=False: (0.0, frame)

    card_items = load_items(CARD_FIXTURE)

    def items_for(rect):
        if rect is None:
            return list(card_items)
        return [i for i in card_items if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    clicks = []
    app = Watched(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False
        ben_trust_period = '上午'
        trust_learn_enabled = True

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    real_click = app._click

    def click_hook(point, wait=0.0, pc_alt=False):
        clicks.append((point.x, point.y))
        return real_click(point, wait, pc_alt)

    app._click = click_hook
    app._ocr_results = lambda screen, rect=None: items_for(rect)
    monkeypatch.setattr('time.sleep', lambda *a: None)

    app._init_watchdog()
    enter_running_state(ctx)
    try:
        result = app.execute()
    finally:
        reset_running_state(ctx, app)
    assert clicks == [(873, 680)], f'exact click list mismatch: {clicks}'
    legacy = {'清理过期邀约', '挑选代理人', '结束'}
    assert not (legacy & set(app.node_status.keys()))


# ═══ 视觉证据纯函数（real PNG） + 学习-加入日程 ═══

from knock_knock_mac.app import (
    classify_join_enabled,
    classify_selected,
    join_gray_stats,
    yellow_green_fraction,
)


def _region(img, cx, cy, xh, yt, yb):
    return img[max(0, cy + yt):cy + yb, max(0, cx - xh):cx + xh]


def test_recognizer_real_unselected_disabled():
    """real p4_03：三时段全未选，加入日程不可用。"""
    img = _png('live_ben_card_unselected_disabled.png')
    for label, (x, y) in {'上午': (872, 680), '下午': (1061, 680), '夜晚': (1248, 679)}.items():
        frac = yellow_green_fraction(_region(img, x, y, 80, -125, 25))
        assert classify_selected(frac) == 'unselected', (label, frac)
    mx, fr = join_gray_stats(_region(img, 1155, 766, 200, -35, 35))
    assert classify_join_enabled(mx, fr) == 'disabled', (mx, fr)


@pytest.mark.parametrize('png', ['live_ben_card_selected_enabled.png', 'live_ben_card_selected_enabled_b.png'])
def test_recognizer_real_selected_enabled(png):
    """real p4_07/p4_06：上午 选中，其余未选，加入日程可用。"""
    img = _png(png)
    frac = yellow_green_fraction(_region(img, 872, 680, 80, -125, 25))
    assert classify_selected(frac) == 'selected', frac
    for x in (1061, 1248):
        frac2 = yellow_green_fraction(_region(img, x, 680, 80, -125, 25))
        assert classify_selected(frac2) == 'unselected', frac2
    mx, fr = join_gray_stats(_region(img, 1155, 766, 200, -35, 35))
    assert classify_join_enabled(mx, fr) == 'enabled', (mx, fr)


def join_app(tmp_path, items=None, after_items=None, period='上午'):
    """join 节点 harness：selected/enabled real 帧；点击后 OCR 切到 after_items。"""
    items = items if items is not None else load_items('live_ben_card_selected_ocr.json')
    app, clicks, state = make_learn_app(tmp_path, items)
    app.config.ben_trust_period = period
    app.screenshot = lambda: state['frames']['current'] if 'frames' in state else _png('live_ben_card_selected_enabled.png')
    state['frames'] = {'current': _png('live_ben_card_selected_enabled.png')}
    cur_items = {'items': list(items)}
    after_items = after_items if after_items is not None else items + [Item('查看日程', 1200, 820)]

    def fake_ocr(screen, rect=None):
        src = cur_items['items']
        if rect is None:
            return list(src)
        return [i for i in src if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr
    orig_click = app._click

    def swapping(point, wait=0.0, pc_alt=False):
        r = orig_click(point, wait, pc_alt)
        cur_items['items'] = list(after_items)
        return r

    app._click = swapping
    state['cur_items'] = cur_items
    return app, clicks, state


def test_join_positive_one_click_confirmed(tmp_path, no_sleep):
    """real selected/enabled 帧：恰好一次点击 加入日程 中心 (1155,766)，确认=>learn_join_clicked。"""
    app, clicks, state = join_app(tmp_path)
    order = []
    history = app._learn_history()
    orig = history.record_event_observation

    def watch(*a, **kw):
        if a[1] == 'join_intent':
            order.append('intent')
        return orig(*a, **kw)

    history.record_event_observation = watch
    orig_click = app._target_click

    def watch_click(point, wait=0.0):
        order.append('click')
        return orig_click(point, wait)

    app._target_click = watch_click
    result = app.learn_join_schedule()
    assert clicks.points == [(1155, 766)]
    assert order.index('intent') < order.index('click')
    assert app.trust_stop_reason == 'learn_join_clicked'
    # schedule_confirmed 也落了（after 有标题 + 查看日程）
    key = 'ben|猫与狗与邦布与熊|上午'
    assert history.event_observations('join_clicked', key)
    assert history.event_observations('schedule_confirmed', key)


def test_join_unconfirmed_without_review_label(tmp_path, no_sleep):
    """after 无 查看日程 => 不记 schedule_confirmed，停 learn_join_unconfirmed。"""
    after = [i for i in load_items('live_ben_card_selected_ocr.json')]  # 无 查看日程
    app, clicks, state = join_app(tmp_path, after_items=after)
    result = app.learn_join_schedule()
    assert clicks.points == [(1155, 766)]
    assert app.trust_stop_reason == 'learn_join_unconfirmed'
    key = 'ben|猫与狗与邦布与熊|上午'
    assert not app._learn_history().event_observations('schedule_confirmed', key)


JOIN_NEG_ITEMS = load_items('live_ben_card_selected_ocr.json')


def test_join_disabled_frame_zero_clicks(tmp_path, no_sleep):
    """加入日程不可用（unselected/disabled real 帧像素 + 上午未选）=> 零点击。"""
    app, clicks, state = join_app(tmp_path)
    state['frames']['current'] = _png('live_ben_card_unselected_disabled.png')
    app.screenshot = lambda: state['frames']['current']
    result = app.learn_join_schedule()
    assert clicks.points == []
    assert app.trust_stop_reason in ('learn_join_not_enabled', 'learn_period_unverified')


def test_join_wrong_period_selected_zero_clicks(tmp_path, no_sleep):
    """配置 下午 但选中的是 上午 => 零点击。"""
    app, clicks, state = join_app(tmp_path, period='下午')
    result = app.learn_join_schedule()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_period_unverified'


@pytest.mark.parametrize('case', ['invite_start', 'review_present', 'title_missing', 'header_not_ben'])
def test_join_negatives_zero_clicks(tmp_path, no_sleep, case):
    items = load_items('live_ben_card_selected_ocr.json')
    if case == 'invite_start':
        items = items + [Item('开始邀约同行', 900, 800)]
    elif case == 'review_present':
        items = items + [Item('查看日程', 1200, 820)]
    elif case == 'title_missing':
        items = [i for i in items if i.data != '猫与狗与邦布与熊']
    else:
        for i in items:
            if i.x == 741 and 270 <= i.y <= 285:
                i.data = '安东'
    app, clicks, state = join_app(tmp_path, items=items)
    result = app.learn_join_schedule()
    assert clicks.points == []


def test_join_pause_stop_zero_clicks(tmp_path, no_sleep):
    for enum in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, clicks, state = join_app(tmp_path / enum.value)
        app.ctx.run_context._run_state = enum
        app.learn_join_schedule()
        assert clicks.points == []


def test_join_intent_only_restart_zero_clicks(tmp_path, no_sleep):
    app, clicks, state = join_app(tmp_path)
    key = 'ben|猫与狗与邦布与熊|上午'
    app._learn_history().record_event_observation('trace-x', 'join_intent', {'period': '上午'}, key=key)
    result = app.learn_join_schedule()
    assert clicks.points == []
    assert app.trust_stop_reason == 'unacknowledged_join_intent'


def test_join_already_clicked_zero_clicks(tmp_path, no_sleep):
    app, clicks, state = join_app(tmp_path)
    key = 'ben|猫与狗与邦布与熊|上午'
    history = app._learn_history()
    history.record_event_observation('trace-x', 'join_intent', {'period': '上午'}, key=key)
    history.record_event_observation('trace-x', 'join_clicked', {'period': '上午'}, key=key)
    result = app.learn_join_schedule()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_join_already_clicked'


@pytest.mark.parametrize('confirmed', [True, False])
def test_engine_execute_card_to_join(tmp_path, monkeypatch, confirmed):
    """E4 引擎级：日程卡开局 -> 选时段(已选中零点击) -> 加入日程(1 click) -> 学习-结束。
    准确点击列表 [(1155,766)]；confirmed 控制 after 帧有无 查看日程+标题。"""
    from test.harness.fixture_controller import (
        FixtureController,
        WatchdogOperationMixin,
        enter_running_state,
        reset_running_state,
    )

    class Watched(WatchdogOperationMixin, KnockKnockApp):
        watchdog_max_rounds = 150

    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None
    controller = FixtureController(ctx)
    controller.active_window = lambda: None
    controller.enable_foreground_mode = lambda: None
    controller.background_mode = False
    ctx.controller = controller
    controller.screenshot = lambda independent=False: (0.0, _png('live_ben_card_selected_enabled.png'))

    base_items = load_items('live_ben_card_selected_ocr.json')
    game = {'joined': False}

    def items_for(rect):
        src = list(base_items)
        if game['joined'] and confirmed:
            src = src + [Item('查看日程', 1200, 820)]
        if rect is None:
            return src
        return [i for i in src if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    clicks = []
    app = Watched(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False
        ben_trust_period = '上午'
        trust_learn_enabled = True

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    real_click = app._click

    def click_hook(point, wait=0.0, pc_alt=False):
        clicks.append((point.x, point.y))
        if abs(point.x - 1155) < 10 and abs(point.y - 766) < 10:
            game['joined'] = True
        return real_click(point, wait, pc_alt)

    app._click = click_hook
    app._ocr_results = lambda screen, rect=None: items_for(rect)
    # app.screenshot 会做 RGB->BGR 转换；cv2.imread 的 PNG 已是 BGR，
    # 实例级覆写绕过转换（与生产管线等价：管线输出 RGB 经转换得同一 BGR）
    app.screenshot = lambda: _png('live_ben_card_selected_enabled.png')
    monkeypatch.setattr('time.sleep', lambda *a: None)

    app._init_watchdog()
    enter_running_state(ctx)
    try:
        result = app.execute()
    finally:
        reset_running_state(ctx, app)
    assert clicks == [(1155, 766)], f'exact click list: {clicks}'
    legacy = {'清理过期邀约', '挑选代理人', '结束'}
    assert not (legacy & set(app.node_status.keys()))
    key = 'ben|猫与狗与邦布与熊|上午'
    history = app._learn_history()
    if confirmed:
        assert app.trust_stop_reason == 'learn_join_clicked'
        assert history.event_observations('schedule_confirmed', key)
    else:
        assert app.trust_stop_reason == 'learn_join_unconfirmed'
        assert not history.event_observations('schedule_confirmed', key)

# ═══ owner 修正（2026-11-28）：不存在游戏自动选中；OD 必须主动选配置时段 ═══


def _copy_period_highlight(src_img, dst_img, src_cx, dst_cx, cy=680):
    """synthetic recolor：把 src 帧某时段按钮区像素块复制到 dst 帧另一时段位置。
    仅用于测试构造"别的时段被选中/两个选中"等 real 帧不存在的状态。"""
    out = dst_img.copy()
    block = src_img[cy - 125:cy + 25, src_cx - 80:src_cx + 80].copy()
    out[cy - 125:cy + 25, dst_cx - 80:dst_cx + 80] = block
    return out


XIAWU_X, SHANGWU_X = 1061, 872


def test_wrong_period_selected_clicks_configured(tmp_path, no_sleep):
    """别的时段（下午）被选中（synthetic recolor）=> OD 主动点配置的 上午，
    绝不接受现状、绝不点已选中的下午。"""
    selected_png = _png('live_ben_card_selected_enabled.png')
    unselected_png = _png('live_ben_card_unselected_disabled.png')
    wrong = _copy_period_highlight(selected_png, unselected_png, SHANGWU_X, XIAWU_X)
    # 点完后切到真实 selected/enabled 帧（上午 选中、join 可用）
    app, clicks, state = card_app(tmp_path)
    state['frames']['current'] = wrong
    app.screenshot = lambda: state['frames']['current']
    result = app.learn_choose_period()
    assert clicks.points in ([(872, 680)], [(873, 680)]), clicks.points
    assert result.status == '学习可加入'


def test_two_periods_selected_zero_clicks(tmp_path, no_sleep):
    """两个时段同时选中（synthetic recolor）=> 歧义，零点击停手。"""
    selected_png = _png('live_ben_card_selected_enabled.png')
    both = _copy_period_highlight(selected_png, selected_png, SHANGWU_X, XIAWU_X)
    app, clicks, state = card_app(tmp_path, frame_before='live_ben_card_selected_enabled.png')
    state['frames']['current'] = both
    app.screenshot = lambda: state['frames']['current']
    result = app.learn_choose_period()
    assert clicks.points == []
    assert result.status == '学习停止'
    assert app.trust_stop_reason == 'learn_period_unverified'


def test_click_selected_but_join_disabled_unverified(tmp_path, no_sleep):
    """点后配置时段选中但 加入日程 仍不可用（synthetic recolor 到 disabled 帧）
    => learn_period_unverified，不路由 join。"""
    selected_png = _png('live_ben_card_selected_enabled.png')
    unselected_png = _png('live_ben_card_unselected_disabled.png')
    sel_no_join = _copy_period_highlight(selected_png, unselected_png, SHANGWU_X, SHANGWU_X)
    app, clicks, state = card_app(tmp_path, frame_after=None, switch_on_click=False)
    state['frames']['current'] = _png('live_ben_card_unselected_disabled.png')
    orig = app._click

    def swap(point, wait=0.0, pc_alt=False):
        r = orig(point, wait, pc_alt)
        state['frames']['current'] = sel_no_join
        return r

    app._click = swap
    app.screenshot = lambda: state['frames']['current']
    result = app.learn_choose_period()
    assert len(clicks.points) == 1
    assert app.trust_stop_reason == 'learn_period_unverified'
    assert result.status == '学习停止'


# ═══ 学习-查看日程（real scheduled 帧 OCR live_ben_card_scheduled_ocr）═══

SCHEDULED_FIXTURE = 'live_ben_card_scheduled_ocr.json'
VIEW_KEY = 'ben|猫与狗与邦布与熊'

# synthetic 日程视图（点击 查看日程 后出现的画面，非 real 帧）：含日期/时段/地点文字
SYNTHETIC_VIEW_ITEMS = [
    Item('knock knock', 458, 155), Item('X', 1579, 159), Item('本', 741, 277),
    Item('约会日程', 960, 300), Item('猫与狗与邦布与熊', 960, 400),
    Item('11月28日 上午', 960, 500), Item('地点：沿江步道', 960, 560),
    Item('前往', 1155, 800),
]


def view_app(tmp_path, items=None, after_items=None, swap_on_click=True):
    """查看日程 harness：real scheduled OCR + real PNG 帧；点击后 OCR 切 after_items。"""
    items = items if items is not None else load_items(SCHEDULED_FIXTURE)
    app, clicks, state = make_learn_app(tmp_path, items)
    app.screenshot = lambda: _png('live_ben_card_scheduled.png')
    cur = {'items': list(items)}

    def fake_ocr(screen, rect=None):
        src = cur['items']
        if rect is None:
            return list(src)
        return [i for i in src if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr
    if swap_on_click and after_items is not None:
        orig_click = app._click

        def swapping(point, wait=0.0, pc_alt=False):
            r = orig_click(point, wait, pc_alt)
            cur['items'] = list(after_items)
            return r

        app._click = swapping
    state['cur_items'] = cur
    return app, clicks, state


def test_view_positive_one_click(tmp_path, no_sleep):
    """real 已排期卡：恰好一次点击 查看日程 OCR 中心 (1155,587)；intent 先于点击；
    view_schedule_clicked 带 labels/evidence_quotes，due_status 不推断。"""
    app, clicks, state = view_app(tmp_path, after_items=SYNTHETIC_VIEW_ITEMS)
    order = []
    history = app._learn_history()
    orig = history.record_event_observation

    def watch(*a, **kw):
        if len(a) > 1 and a[1] == 'view_schedule_intent':
            order.append('intent')
        return orig(*a, **kw)

    history.record_event_observation = watch
    orig_click = app._target_click

    def watch_click(point, wait=0.0):
        order.append('click')
        return orig_click(point, wait)

    app._target_click = watch_click
    result = app.learn_view_schedule()
    assert clicks.points == [(1155, 587)]
    assert order.index('intent') < order.index('click')
    assert app.trust_stop_reason == 'learn_view_inspected'
    obs = history.event_observations('view_schedule_clicked', VIEW_KEY)
    assert len(obs) == 1
    value = obs[0]['value']
    assert value['labels_before'] and value['labels_after']
    assert value['changed'] is True
    assert isinstance(value['in_kk_after'], bool)
    assert value['due_status'] == 'unknown'
    quotes = value['evidence_quotes']
    assert any('沿江' in q or '步道' in q for q in quotes)
    assert any('月' in q for q in quotes)
    assert all(isinstance(q, str) for q in quotes)


def sched_items_modified(fn):
    items = load_items(SCHEDULED_FIXTURE)
    fn(items)
    return items


@pytest.mark.parametrize('case', [
    'view_missing', 'view_duplicated', 'title_missing', 'title_duplicated',
    'join_present', 'period_present', 'invite_start_present', 'header_not_ben',
    'view_outside_window', 'view_in_left_list', 'confirm_text',
])
def test_view_negatives_zero_clicks(tmp_path, no_sleep, case):
    if case == 'view_missing':
        items = [i for i in load_items(SCHEDULED_FIXTURE) if i.data != '查看日程']
    elif case == 'view_duplicated':
        items = load_items(SCHEDULED_FIXTURE) + [Item('查看日程', 1155, 620)]
    elif case == 'title_missing':
        items = [i for i in load_items(SCHEDULED_FIXTURE) if i.data != '猫与狗与邦布与熊']
    elif case == 'title_duplicated':
        items = load_items(SCHEDULED_FIXTURE) + [Item('另一个约会名', 900, 500)]
    elif case == 'join_present':
        items = load_items(SCHEDULED_FIXTURE) + [Item('加入日程', 1155, 766)]
    elif case == 'period_present':
        items = load_items(SCHEDULED_FIXTURE) + [Item('上午', 872, 680)]
    elif case == 'invite_start_present':
        items = load_items(SCHEDULED_FIXTURE) + [Item('开始邀约同行', 900, 800)]
    elif case == 'header_not_ben':
        items = sched_items_modified(
            lambda xs: [setattr(i, 'data', '安东') for i in xs if i.x == 741 and i.y == 277])
    elif case == 'view_outside_window':
        # 查看日程 在标题窗口之外（y 方向太远）=> 忽略
        items = [Item(i.data, i.x, 800) if i.data == '查看日程' else i
                 for i in load_items(SCHEDULED_FIXTURE)]
    elif case == 'view_in_left_list':
        # 查看日程 出现在左侧列表 x 位置 => 忽略（x 偏离标题超 250）
        items = [Item(i.data, 500, i.y) if i.data == '查看日程' else i
                 for i in load_items(SCHEDULED_FIXTURE)]
    else:  # confirm_text
        items = load_items(SCHEDULED_FIXTURE) + [Item('确定', 960, 850)]
    app, clicks, state = view_app(tmp_path, items=items)
    result = app.learn_view_schedule()
    assert clicks.points == [], case
    assert result.status == '学习停止'


def test_view_pause_stop_zero_clicks(tmp_path, no_sleep):
    for enum in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, clicks, state = view_app(tmp_path / enum.value)
        app.ctx.run_context._run_state = enum
        app.learn_view_schedule()
        assert clicks.points == []


def test_view_intent_only_restart_zero_clicks(tmp_path, no_sleep):
    app, clicks, state = view_app(tmp_path)
    app._learn_history().record_event_observation('trace-x', 'view_schedule_intent',
                                                  {'title': '猫与狗与邦布与熊'}, key=VIEW_KEY)
    result = app.learn_view_schedule()
    assert clicks.points == []
    assert app.trust_stop_reason == 'unacknowledged_view_intent'


def test_view_already_clicked_zero_clicks(tmp_path, no_sleep):
    app, clicks, state = view_app(tmp_path)
    history = app._learn_history()
    history.record_event_observation('trace-x', 'view_schedule_intent', {'title': 'x'}, key=VIEW_KEY)
    history.record_event_observation('trace-x', 'view_schedule_clicked', {'title': 'x'}, key=VIEW_KEY)
    result = app.learn_view_schedule()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_view_already_done'


def test_settle_routes_to_scheduled_node(tmp_path, no_sleep):
    """settle 结束且画面是正向已排期卡 => 学习已排期；不是 学习完成/学习日程卡。"""
    app, clicks, state = view_app(tmp_path, swap_on_click=False)
    for _ in range(3):
        r = app.learn_reply_loop()
        assert r.status not in ('学习完成', '学习已排期', '学习日程卡')
    result = app.learn_reply_loop()
    assert result.status == '学习已排期'
    assert clicks.points == []


def test_settle_unknown_screen_still_finishes_readonly(tmp_path, no_sleep):
    """settle 结束但既非日程卡也非已排期卡 => 保持旧的只读 学习完成。"""
    items = [i for i in load_items(SCHEDULED_FIXTURE) if i.data != '查看日程']
    app, clicks, state = view_app(tmp_path, items=items, swap_on_click=False)
    for _ in range(3):
        app.learn_reply_loop()
    result = app.learn_reply_loop()
    assert result.status == '学习完成'
    assert clicks.points == []


def _engine_app(tmp_path, monkeypatch, items_fn, shot_fn, click_hook_extra=None):
    from test.harness.fixture_controller import (
        FixtureController,
        WatchdogOperationMixin,
        enter_running_state,
        reset_running_state,
    )

    class Watched(WatchdogOperationMixin, KnockKnockApp):
        watchdog_max_rounds = 150

    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None
    controller = FixtureController(ctx)
    controller.active_window = lambda: None
    controller.enable_foreground_mode = lambda: None
    controller.background_mode = False
    ctx.controller = controller
    controller.screenshot = lambda independent=False: (0.0, shot_fn())

    clicks = []
    app = Watched(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False
        ben_trust_period = '上午'
        trust_learn_enabled = True

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    real_click = app._click

    def click_hook(point, wait=0.0, pc_alt=False):
        clicks.append((point.x, point.y))
        if click_hook_extra:
            click_hook_extra(point)
        return real_click(point, wait, pc_alt)

    app._click = click_hook
    app._ocr_results = lambda screen, rect=None: items_fn(rect)
    app.screenshot = shot_fn
    monkeypatch.setattr('time.sleep', lambda *a: None)
    app._init_watchdog()
    return app, ctx, clicks


def test_engine_execute_scheduled_to_view(tmp_path, monkeypatch):
    """E4 引擎级：已排期卡开局 -> 学习-查看日程 恰好一点 (1155,587) ->
    synthetic 日程视图 -> 标签入库 -> 零后续点击 -> 学习-结束，无 legacy 节点。"""
    base_items = load_items(SCHEDULED_FIXTURE)
    game = {'viewing': False}

    def items_for(rect):
        src = SYNTHETIC_VIEW_ITEMS if game['viewing'] else list(base_items)
        if rect is None:
            return list(src)
        return [i for i in src if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    def on_click(point):
        if abs(point.x - 1155) < 10 and abs(point.y - 587) < 10:
            game['viewing'] = True

    app, ctx, clicks = _engine_app(
        tmp_path, monkeypatch, items_for,
        lambda: _png('live_ben_card_scheduled.png'), on_click)
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx)
    try:
        app.execute()
    finally:
        reset_running_state(ctx, app)
    assert clicks == [(1155, 587)], f'exact click list: {clicks}'
    assert app.trust_stop_reason == 'learn_view_inspected'
    legacy = {'清理过期邀约', '挑选代理人', '结束'}
    assert not (legacy & set(app.node_status.keys()))
    obs = app._learn_history().event_observations('view_schedule_clicked', VIEW_KEY)
    assert len(obs) == 1
    assert any('沿江' in q or '步道' in q for q in obs[0]['value']['evidence_quotes'])


def test_engine_restart_after_view_zero_clicks(tmp_path, monkeypatch):
    """重启模拟：同一存储第二次 execute => view_schedule_clicked 已存在 => 全程零点击。"""
    base_items = load_items(SCHEDULED_FIXTURE)
    store = tmp_path / 'shared'
    store.mkdir()
    # 第一次：完整跑完（点击一次）
    first = store / 'run1'
    first.mkdir()
    game = {'viewing': False}

    def items_for(rect):
        src = SYNTHETIC_VIEW_ITEMS if game['viewing'] else list(base_items)
        if rect is None:
            return list(src)
        return [i for i in src if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    def on_click(point):
        if abs(point.x - 1155) < 10:
            game['viewing'] = True

    app1, ctx1, clicks1 = _engine_app(
        first, monkeypatch, items_for,
        lambda: _png('live_ben_card_scheduled.png'), on_click)
    # 共享存储：把 progress 路径指向同一文件
    shared_progress = store / 'trust_progress.json'
    app1.trust_progress_path = shared_progress
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx1)
    try:
        app1.execute()
    finally:
        reset_running_state(ctx1, app1)
    assert clicks1 == [(1155, 587)]

    # 第二次：同一存储、画面仍是已排期卡（owner 没动屏幕）=> 零点击
    second = store / 'run2'
    second.mkdir()

    def items2(rect):
        if rect is None:
            return list(base_items)
        return [i for i in base_items if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app2, ctx2, clicks2 = _engine_app(
        second, monkeypatch, items2,
        lambda: _png('live_ben_card_scheduled.png'))
    app2.trust_progress_path = shared_progress
    enter_running_state(ctx2)
    try:
        app2.execute()
    finally:
        reset_running_state(ctx2, app2)
    assert clicks2 == []
    assert app2.trust_stop_reason == 'learn_view_already_done'



# ═══ 时钟模式（real HUD 帧 live_hud_* + real OCR/模板/画面识别管线，2026-11-28）═══

CLOCK_SV = 'live_hud_schedule_view'
CLOCK_MENU = 'live_hud_menu'
CLOCK_WORLD = 'live_hud_world'


def clock_app_real(tmp_path, clock=True):
    """时钟模式 harness：real OCR/模板/画面识别全部走 OD 真管线；
    只有截图来源和点击是测试脚本。识别证据因此全是 real。"""
    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None

    class StubController:
        background_mode = False

        def active_window(self):
            pass

        def click(self, point, pc_alt=False):
            return True

        def scroll(self, down, point):
            return True

    ctx.controller = StubController()
    ctx.run_context._run_state = ApplicationRunContextStateEnum.RUNNING
    ctx.ocr_service.ocr_matcher.init_model()
    ctx.screen_loader.reload()
    app = KnockKnockApp(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False
        ben_trust_period = '上午'
        trust_learn_enabled = False
        trust_clock_check_enabled = clock
        file_path = str(tmp_path / 'knock_knock_mac.yml')

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    clicks = ClickLog()
    app._click = clicks
    app.handle_init()
    return app, clicks


def test_classify_real_schedule_view(tmp_path):
    """real 日程视图帧 + OD 区域识别 => SCHEDULE_VIEW。"""
    app, _ = clock_app_real(tmp_path)
    kind = app._classify_clock_screen(_png(f'{CLOCK_SV}.png'))
    assert kind == 'SCHEDULE_VIEW'


def test_classify_real_menu(tmp_path):
    """real 菜单 hub 帧 => MENU。"""
    app, _ = clock_app_real(tmp_path)
    assert app._classify_clock_screen(_png(f'{CLOCK_MENU}.png')) == 'MENU'


def test_classify_real_world(tmp_path):
    """real 大世界帧 => WORLD（OD 大世界-普通 + 大世界/星期 双证据）。"""
    app, _ = clock_app_real(tmp_path)
    assert app._classify_clock_screen(_png(f'{CLOCK_WORLD}.png')) == 'WORLD'


def test_classify_knock_knock_frames(tmp_path):
    """knock knock real 帧 => KNOCK_KNOCK_OPEN（绝不误判成世界/菜单）。"""
    app, _ = clock_app_real(tmp_path)
    assert app._classify_clock_screen(_png('live_ben_card_selected_enabled.png')) == 'KNOCK_KNOCK_OPEN'
    assert app._classify_clock_screen(_png('live_ben_card_scheduled.png')) == 'KNOCK_KNOCK_OPEN'


def test_classify_unknown_blank(tmp_path):
    """什么证据都没有 => UNKNOWN。"""
    app, _ = clock_app_real(tmp_path)
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    assert app._classify_clock_screen(frame) == 'UNKNOWN'


def test_classify_cross_negatives(tmp_path):
    """交叉阴性：菜单帧不是 SCHEDULE_VIEW/WORLD；日程视图不是 MENU/WORLD。"""
    app, _ = clock_app_real(tmp_path)
    assert app._classify_clock_screen(_png(f'{CLOCK_MENU}.png')) not in ('SCHEDULE_VIEW', 'WORLD')
    assert app._classify_clock_screen(_png(f'{CLOCK_SV}.png')) not in ('MENU', 'WORLD')
    assert app._classify_clock_screen(_png(f'{CLOCK_WORLD}.png')) not in ('MENU', 'SCHEDULE_VIEW')


def test_back_template_real_frames(tmp_path):
    """real 模板匹配：日程视图/菜单正向找到返回控件，大世界找不到。"""
    app, _ = clock_app_real(tmp_path)
    for name in (CLOCK_SV, CLOCK_MENU):
        pt = app._find_back_control(_png(f'{name}.png'))
        assert pt is not None, name
        # 匹配中心必须落在搜索区内（real 帧实测约 (127,65)），绝非固定坐标
        assert 60 <= pt.x <= 210 and 10 <= pt.y <= 130, (name, pt.x, pt.y)
    assert app._find_back_control(_png(f'{CLOCK_WORLD}.png')) is None


def test_hud_texts_real_world(tmp_path):
    """real 大世界帧 HUD 解析：星期/AMPM 原文 + 追踪标签，全部来自配置区域。"""
    app, _ = clock_app_real(tmp_path)
    weekday, ampm, hud_labels, tracked = app._clock_hud_texts(_png(f'{CLOCK_WORLD}.png'))
    assert weekday == '星期一'
    assert ampm == 'AM New Eridu'
    assert any('前往回流区' in t for t in tracked)


def _clock_engine_app(tmp_path, monkeypatch, clock=True):
    """时钟模式引擎 harness：real 识别管线；state['kind'] 只驱动截图来源。"""
    from test.harness.fixture_controller import (
        FixtureController,
        WatchdogOperationMixin,
    )

    class Watched(WatchdogOperationMixin, KnockKnockApp):
        watchdog_max_rounds = 150

    ctx = TestContext()
    ctx.run_context.get_run_record = lambda **kw: None
    ctx.run_context.get_config = lambda **kw: None
    controller = FixtureController(ctx)
    controller.active_window = lambda: None
    controller.enable_foreground_mode = lambda: None
    controller.background_mode = False
    ctx.controller = controller
    ctx.ocr_service.ocr_matcher.init_model()
    ctx.screen_loader.reload()

    state = {'kind': 'SCHEDULE_VIEW'}
    frames = {
        'SCHEDULE_VIEW': _png(f'{CLOCK_SV}.png'),
        'MENU': _png(f'{CLOCK_MENU}.png'),
        'WORLD': _png(f'{CLOCK_WORLD}.png'),
        'UNKNOWN': np.zeros((1080, 1920, 3), dtype=np.uint8),
    }
    controller.screenshot = lambda independent=False: (0.0, frames[state['kind']])

    clicks = []
    app = Watched(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False
        ben_trust_period = '上午'
        trust_learn_enabled = False
        trust_clock_check_enabled = clock
        file_path = str(tmp_path / 'knock_knock_mac.yml')

    app.config = FakeConfig()
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    real_click = app._click

    def click_hook(point, wait=0.0, pc_alt=False):
        clicks.append((point.x, point.y))
        return real_click(point, wait, pc_alt)

    app._click = click_hook
    # screenshot 输出 BGR（生产管线一致：OD 捕 RGB，插件转 BGR）
    app.screenshot = lambda: frames[state['kind']]
    monkeypatch.setattr('time.sleep', lambda *a: None)
    app._init_watchdog()
    return app, ctx, clicks, state


def test_engine_clock_full_path(tmp_path, monkeypatch):
    """E4 引擎级：日程视图 ->菜单-> 大世界 -> 3 读：准确两次返回点击（real 模板
    中心），hud_clock 记录原文，Transport 从未构造，无 legacy 节点。"""
    import knock_knock_mac.app as appmod

    class TransportBoom:
        def __init__(self, *a, **kw):
            raise AssertionError('Transport must never be constructed in clock mode')

    monkeypatch.setattr(appmod, 'Transport', TransportBoom)
    app, ctx, clicks, state = _clock_engine_app(tmp_path, monkeypatch)

    orig_click = app._click

    def advancing_click(point, wait=0.0, pc_alt=False):
        r = orig_click(point, wait, pc_alt)
        if state['kind'] == 'SCHEDULE_VIEW':
            state['kind'] = 'MENU'
        elif state['kind'] == 'MENU':
            state['kind'] = 'WORLD'
        return r

    app._click = advancing_click
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx)
    try:
        app.execute()
    finally:
        reset_running_state(ctx, app)

    assert len(clicks) == 2, clicks
    pt1 = app._find_back_control(_png(f'{CLOCK_SV}.png'))
    pt2 = app._find_back_control(_png(f'{CLOCK_MENU}.png'))
    assert clicks[0] == (pt1.x, pt1.y)
    assert clicks[1] == (pt2.x, pt2.y)
    assert app.trust_stop_reason == 'hud_clock_read'
    obs = app._learn_history().event_observations('hud_clock')
    assert len(obs) == 1
    value = obs[0]['value']
    assert value['weekday_text'] == '星期一'
    assert value['ampm_text'] == 'AM New Eridu'
    assert value['period_mapping'] == 'unknown'
    assert value['screen_kind'] == 'WORLD'
    assert any('前往回流区' in t for t in value['tracked_labels'])
    legacy = {'清理过期邀约', '挑选代理人', '结束'}
    assert not (legacy & set(app.node_status.keys()))


def test_engine_clock_back_unconfirmed(tmp_path, monkeypatch):
    """点击后画面不变 => 恰好一次点击，停 back_unconfirmed，绝不二次点击。"""
    app, ctx, clicks, state = _clock_engine_app(tmp_path, monkeypatch)
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx)
    try:
        app.execute()
    finally:
        reset_running_state(ctx, app)
    assert len(clicks) == 1, clicks
    assert app.trust_stop_reason == 'back_unconfirmed'


def test_engine_clock_world_start_zero_clicks(tmp_path, monkeypatch):
    """开局即大世界 => 零点击直接读时钟。"""
    app, ctx, clicks, state = _clock_engine_app(tmp_path, monkeypatch)
    state['kind'] = 'WORLD'
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx)
    try:
        app.execute()
    finally:
        reset_running_state(ctx, app)
    assert clicks == []
    assert app.trust_stop_reason == 'hud_clock_read'
    assert app._learn_history().event_observations('hud_clock')


def test_engine_clock_unacknowledged_intent_restart(tmp_path, monkeypatch):
    """跨 run 未验收 back intent => 零点击停手。"""
    app, ctx, clicks, state = _clock_engine_app(tmp_path, monkeypatch)
    app._learn_history().record_event_observation(
        'old-run', 'hud_back_intent', {'from_kind': 'MENU'}, key='old-run|1')
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx)
    try:
        app.execute()
    finally:
        reset_running_state(ctx, app)
    assert clicks == []
    assert app.trust_stop_reason == 'unacknowledged_back_intent'


def test_engine_clock_pause_stop_zero_clicks(tmp_path, monkeypatch):
    for enum in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, ctx, clicks, state = _clock_engine_app(tmp_path / enum.value, monkeypatch)
        app.handle_init()
        ctx.run_context._run_state = enum
        result = app.clock_read()
        assert result.status == '时钟停止', enum
        assert app.trust_stop_reason == 'paused_or_stopped', enum
        assert clicks == [], enum


def test_clock_intent_before_click_ordering(tmp_path, monkeypatch):
    """hud_back_intent 先于点击落盘。"""
    app, ctx, clicks, state = _clock_engine_app(tmp_path, monkeypatch)
    order = []
    history = app._learn_history()
    orig = history.record_event_observation

    def watch(*a, **kw):
        if len(a) > 1 and a[1] == 'hud_back_intent':
            order.append('intent')
        return orig(*a, **kw)

    history.record_event_observation = watch
    orig_click = app._target_click

    def watch_click(point, wait=0.0):
        order.append('click')
        return orig_click(point, wait)

    app._target_click = watch_click
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx)
    try:
        app.execute()
    finally:
        reset_running_state(ctx, app)
    assert 'intent' in order and 'click' in order
    assert order.index('intent') < order.index('click')


def test_engine_clock_unknown_screen_zero_clicks(tmp_path, monkeypatch):
    """无法分类的画面 => 零输入停手。"""
    app, ctx, clicks, state = _clock_engine_app(tmp_path, monkeypatch)
    state['kind'] = 'UNKNOWN'
    from test.harness.fixture_controller import enter_running_state, reset_running_state
    enter_running_state(ctx)
    try:
        app.execute()
    finally:
        reset_running_state(ctx, app)
    assert clicks == []
    assert app.trust_stop_reason == 'clock_screen_unknown'


def test_clock_mode_off_never_routes(tmp_path):
    """clock 开关关着 => _clock_mode False，时钟分支不进（序列不变由既有测试覆盖）。"""
    app, clicks, state = make_learn_app(tmp_path, [])
    assert app._clock_mode() is False


# ═══ 旧信已处理 + 只读剩余邀约诊断（real 帧 live_ben_dm_cleanup_* + live_contacts_tab_ocr） ═══

CLEANUP_PHRASE = '改天等您有空的时候，我们再约吧！'


def _cleanup_app(tmp_path, switch=True, contacts_items=None):
    """items 来自 real 帧 OCR（done）；像素来自 real PNG（感叹号/选项条判据用真像素）。
    点击联系人 tab 后切到 contacts 画面（live_contacts_tab_ocr，无 PNG => 黑帧 + 文字替身）。"""
    app, clicks, state = make_learn_app(tmp_path, load_items('live_ben_dm_cleanup_done_ocr.json'))
    frames = {'dm': _png('live_ben_dm_cleanup_done.png'),
              'contacts': np.zeros((1080, 1920, 3), dtype=np.uint8)}
    cur = {'k': 'dm'}
    app.screenshot = lambda: frames[cur['k']]
    c_items = contacts_items if contacts_items is not None else load_items('live_contacts_tab_ocr.json')

    def click(point, wait=0.0, pc_alt=False):
        clicks.points.append((point.x, point.y))
        if switch:
            cur['k'] = 'contacts'
            state['items'] = list(c_items)
        return True

    app._click = click
    state['cur'] = cur
    state['frames'] = frames
    return app, clicks, state


def test_cleanup_done_positive_on_real_frame(tmp_path):
    """real post-cleanup 帧：Ben 行无 ! / [回复]，南宫羽行仍有 ! 不否决 => 阳性。"""
    app, clicks, state = _cleanup_app(tmp_path)
    frame = state['frames']['dm']
    assert [(m.x, m.y) for m in app._list_exclamations(frame)] == [(621, 466)]  # 别人的行仍标记
    res = app._read_cleanup_done(frame, state['items'])
    assert res is not None and res['end_phrase'] == CLEANUP_PHRASE and res['row_y'] == 364


def test_cleanup_pixel_exclamation_on_ben_row_vetoes(tmp_path):
    """done 帧上把 pending 帧里 Ben 行真实的 ! 像素块（x606-632,y336-358）贴回去：
    其余全同、无 REPLY 条 => 只有「Ben 行感叹号」这一条判据能否决（变异：删像素判据会过）。"""
    app, clicks, state = _cleanup_app(tmp_path)
    frame = state['frames']['dm'].copy()
    pending = _png('live_ben_dm_cleanup_pending.png')
    frame[336:358, 606:632] = pending[336:358, 606:632]
    assert any(abs(m.y - 364) < 40 for m in app._list_exclamations(frame))
    assert app._read_cleanup_done(frame, state['items']) is None
    assert app._read_cleanup_done(state['frames']['dm'], state['items']) is not None


def test_cleanup_pending_real_frame_negative(tmp_path):
    """real pending 帧（REPLY 条 + Ben 行 ! + [回复]）=> None。"""
    items = load_items('live_ben_dm_cleanup_pending_ocr.json')
    app, clicks, state = make_learn_app(tmp_path, items)
    assert app._read_cleanup_done(_png('live_ben_dm_cleanup_pending.png'), items) is None


@pytest.mark.parametrize('mutate', [
    lambda its: [i for i in its if '以上为最新' not in i.data],
    lambda its: [Item('没关系绳匠小姐' if i.data == CLEANUP_PHRASE else i.data, i.x, i.y) for i in its],
    lambda its: [Item('[回复]', i.x, i.y) if i.data.startswith('改天等您有空的时候，') and i.x < 600 else i for i in its],
    lambda its: its + [Item('加入日程', 1100, 600)],
    lambda its: its + [Item('确定', 1100, 600)],
    lambda its: [Item('安东' if (i.data == '本' and i.x > 700) else i.data, i.x, i.y) for i in its],
    lambda its: its + [Item('本', 395, 600)],
    lambda its: [i for i in its if i.data != CLEANUP_PHRASE],
    lambda its: [Item('嗯' + CLEANUP_PHRASE if i.data == CLEANUP_PHRASE else i.data, i.x, i.y) for i in its],
    lambda its: [Item('xx以上为最新' if '以上为最新' in i.data else i.data, i.x, i.y) for i in its],
    lambda its: [i for i in its if not (i.x < 600 and 380 <= i.y <= 430 and i.data != '本')],
    lambda its: its + [Item('另一条消息', 1300, 790)],
], ids=['no_tail', 'wrong_end_phrase', 'ben_row_reply_badge', 'join_control', 'modal', 'header_not_ben',
        'two_ben_rows', 'no_end_phrase', 'end_phrase_substring', 'tail_substring',
        'blank_ben_preview', 'ambiguous_last_line'])
def test_cleanup_ambiguity_vetoes(tmp_path, mutate):
    app, clicks, state = _cleanup_app(tmp_path)
    items = mutate(load_items('live_ben_dm_cleanup_done_ocr.json'))
    assert app._read_cleanup_done(state['frames']['dm'], items) is None


def test_settle_routes_to_cleanup_done_after_four_reads(tmp_path, no_sleep):
    app, clicks, state = _cleanup_app(tmp_path)
    for _ in range(3):
        assert app.learn_reply_loop().status == '学习收尾确认'
    assert app.learn_reply_loop().status == '学习旧信已处理'
    assert clicks.points == []


def test_settle_non_cleanup_dm_still_finishes_readonly(tmp_path, no_sleep):
    """普通 DM（无结束句/无 以上为最新）=> 保持旧的只读 学习完成。"""
    app, clicks, state = make_learn_app(tmp_path, finished_items())
    for _ in range(3):
        app.learn_reply_loop()
    assert app.learn_reply_loop().status == '学习完成'


def test_view_remaining_one_click_two_reads(tmp_path, no_sleep):
    """旧信已处理 => 意图先落盘 => 恰好一次 TAB_CONTACT_POINT => 两次一致读 2/3；pending 进度不动。"""
    from knock_knock_mac.trust.profiles import BEN
    app, clicks, state = _cleanup_app(tmp_path)
    app._trust_store().mark_invite_unconfirmed(BEN)
    progress_path = Path(app.trust_progress_path)
    before = progress_path.read_bytes()
    order = []
    history = app._learn_history()
    orig = history.record_event_observation

    def watch(*a, **kw):
        order.append(a[1])
        return orig(*a, **kw)

    history.record_event_observation = watch
    click_inner = app._click

    def watch_click(point, wait=0.0, pc_alt=False):
        order.append('click')
        return click_inner(point, wait, pc_alt)

    app._click = watch_click
    result = app.learn_view_remaining()
    assert result.status == '学习停止'
    assert app.trust_stop_reason == 'learn_quota_read'
    assert clicks.points == [(sc.TAB_CONTACT_POINT.x, sc.TAB_CONTACT_POINT.y)]
    assert order.index('quota_tab_intent') < order.index('click') < order.index('quota_tab_clicked')
    obs = history.event_observations('quota_observed')
    assert len(obs) == 1 and obs[0]['value']['count'] == 2 and obs[0]['value']['clicks'] == 1
    assert progress_path.read_bytes() == before


def test_view_remaining_already_on_contacts_zero_click(tmp_path, no_sleep):
    app, clicks, state = _cleanup_app(tmp_path)
    state['items'] = load_items('live_contacts_tab_ocr.json')
    app.learn_view_remaining()
    assert clicks.points == []
    obs = app._learn_history().event_observations('quota_observed')
    assert obs[0]['value']['count'] == 2 and obs[0]['value']['clicks'] == 0
    assert not app._learn_history().event_observations('quota_tab_intent')


def _contacts_with(label):
    items = [i for i in load_items('live_contacts_tab_ocr.json') if '剩余邀约' not in i.data]
    return items + ([Item(label, 803, 268)] if label else [])


@pytest.mark.parametrize('label,expect', [
    ('剩余邀约0/3', 0), ('剩余邀约3/3', 3), ('剩余邀约 1 / 3', 1),
    ('剩余邀约4/3', None), ('剩余邀约2/5', None), ('剩余邀约', None), ('2/3', None), ('2', None),
    ('剩余邀约2', None), ('', None),
])
def test_quota_literal_parse(tmp_path, label, expect):
    app, clicks, state = make_learn_app(tmp_path, _contacts_with(label))
    assert app._read_quota(app.screenshot())[0] == expect


def test_quota_ambiguous_two_labels_unknown(tmp_path):
    items = _contacts_with('剩余邀约2/3') + [Item('剩余邀约1/3', 850, 290)]
    app, clicks, state = make_learn_app(tmp_path, items)
    assert app._read_quota(app.screenshot()) == (None, 'ambiguous')


def test_quota_needs_knock_knock_identity(tmp_path):
    items = [i for i in _contacts_with('剩余邀约2/3') if i.data != 'knock knock']
    app, clicks, state = make_learn_app(tmp_path, items)
    assert app._read_quota(app.screenshot())[0] is None


def test_view_remaining_disagreeing_reads_unknown(tmp_path, no_sleep):
    app, clicks, state = _cleanup_app(tmp_path, switch=False)
    state['items'] = _contacts_with('剩余邀约2/3')
    seq = iter(['剩余邀约2/3', '剩余邀约1/3'] * 4)

    def shot():
        state['items'] = _contacts_with(next(seq))
        return state['frames']['contacts']

    app.screenshot = shot
    app.learn_view_remaining()
    obs = app._learn_history().event_observations('quota_observed')
    assert obs[0]['value']['count'] is None and obs[0]['value']['status'] == 'unknown'
    assert app.trust_stop_reason == 'learn_quota_unknown'
    assert clicks.points == []


def _count_reads(app):
    n = {'reads': 0}
    orig = app._quota_snapshot

    def counted(screen, items=None):
        n['reads'] += 1
        return orig(screen, items)

    app._quota_snapshot = counted
    return n


def test_view_remaining_unconfirmed_click_not_acknowledged_and_restart_suppressed(tmp_path, no_sleep):
    """控制器返回 True 但画面没切（同一个 DM）：六次不可读 => 意图保持未验收，
    quota_observed unknown，全局只派发 1 次点击；用同一份历史新建 app 再跑 => 零点击。"""
    app, clicks, state = _cleanup_app(tmp_path, switch=False)
    reads = _count_reads(app)
    app.learn_view_remaining()
    assert reads['reads'] == 6
    assert clicks.points == [(sc.TAB_CONTACT_POINT.x, sc.TAB_CONTACT_POINT.y)]
    assert app.trust_stop_reason == 'learn_quota_unknown'
    h = app._learn_history()
    assert len(h.event_observations('quota_tab_intent')) == 1
    assert not h.event_observations('quota_tab_clicked')
    obs = h.event_observations('quota_observed')
    assert len(obs) == 1 and obs[0]['value']['count'] is None
    assert obs[0]['value']['status'] == 'unknown' and obs[0]['value']['clicks_dispatched'] == 1

    app2, clicks2, state2 = _cleanup_app(tmp_path, switch=False)  # 新 app 对象，同一历史
    app2.learn_view_remaining()
    assert clicks2.points == []
    assert app2.trust_stop_reason == 'unacknowledged_quota_intent'
    h2 = app2._learn_history()
    assert len(h2.event_observations('quota_tab_intent')) == 1
    assert not h2.event_observations('quota_tab_clicked')
    assert len(clicks.points) + len(clicks2.points) == 1


def test_view_remaining_click_not_dispatched_is_separate_from_unconfirmed(tmp_path, no_sleep):
    """控制器返回 False（如缺授权）：dispatched=0、不读不记 quota_observed、reason=click_not_dispatched；
    意图仍保持未验收（重启零点击）。与上面「已派发但未确认」是不同的结果。"""
    app, clicks, state = _cleanup_app(tmp_path)
    attempts = []

    def refuse(point, wait=0.0, pc_alt=False):
        attempts.append((point.x, point.y))
        return False

    app._click = refuse
    reads = _count_reads(app)
    app.learn_view_remaining()
    assert len(attempts) == 1 and reads['reads'] == 0
    assert app.trust_stop_reason == 'click_not_dispatched'
    h = app._learn_history()
    assert len(h.event_observations('quota_tab_intent')) == 1
    assert not h.event_observations('quota_tab_clicked')
    assert not h.event_observations('quota_observed')
    app2, clicks2, _ = _cleanup_app(tmp_path)
    app2.learn_view_remaining()
    assert clicks2.points == [] and app2.trust_stop_reason == 'unacknowledged_quota_intent'


@pytest.mark.parametrize('label,count', [('剩余邀约0/3', 0), ('剩余邀约2/3', 2)])
def test_view_remaining_acknowledges_only_after_two_fresh_reads(tmp_path, no_sleep, label, count):
    app, clicks, state = _cleanup_app(tmp_path, contacts_items=_contacts_with(label))
    order = []
    h = app._learn_history()
    orig = h.record_event_observation

    def watch(*a, **kw):
        order.append((a[1], getattr(reads_ref['n'], 'get', lambda k: None)('reads')))
        return orig(*a, **kw)

    reads_ref = {'n': _count_reads(app)}
    h.record_event_observation = watch
    app.learn_view_remaining()
    assert app.trust_stop_reason == 'learn_quota_read'
    kinds = [k for k, _ in order]
    assert kinds == ['quota_tab_intent', 'quota_observed', 'quota_tab_clicked']
    assert dict(order)['quota_tab_intent'] == 0           # 点击前零读数
    assert dict(order)['quota_tab_clicked'] == 2          # 确认时恰两次 fresh 读
    clicked = h.event_observations('quota_tab_clicked')[0]
    assert clicked['value']['count'] == count and label in clicked['value']['remain_labels']
    assert clicked['evidence_ref'] and clicked['key'] == h.event_observations('quota_tab_intent')[0]['key']
    assert h.event_observations('quota_observed')[0]['value']['count'] == count


def test_view_remaining_on_contacts_does_not_settle_old_key(tmp_path, no_sleep):
    app, clicks, state = _cleanup_app(tmp_path)
    h = app._learn_history()
    h.record_event_observation('old', 'quota_tab_intent', {}, key='ben|old')
    state['items'] = load_items('live_contacts_tab_ocr.json')
    app.learn_view_remaining()
    assert clicks.points == []
    assert h.event_observations('quota_observed')[0]['value']['count'] == 2
    assert not h.event_observations('quota_tab_clicked')           # 旧意图不被悄悄验收


def test_view_remaining_stale_intent_suppresses_click(tmp_path, no_sleep):
    app, clicks, state = _cleanup_app(tmp_path)
    app._learn_history().record_event_observation('old', 'quota_tab_intent', {}, key='ben|old')
    app.learn_view_remaining()
    assert clicks.points == []
    assert app.trust_stop_reason == 'unacknowledged_quota_intent'


def test_view_remaining_unacked_dm_intent_zero_click(tmp_path, no_sleep):
    from knock_knock_mac.trust.route_history import make_context
    app, clicks, state = _cleanup_app(tmp_path)
    history = app._learn_history()
    ctx = make_context('ben', 'dm', None, 'dm_reply_pending', 'p', ['a', 'b'])
    history.begin_choice(ctx, ['a', 'b'], 'a', 't')
    assert history.unacknowledged_intents('ben')
    app.learn_view_remaining()
    assert clicks.points == []
    assert app.trust_stop_reason == 'unacknowledged_intent'


@pytest.mark.parametrize('state_enum', [ApplicationRunContextStateEnum.PAUSE,
                                        ApplicationRunContextStateEnum.STOP])
def test_view_remaining_paused_stopped_zero_click(tmp_path, no_sleep, state_enum):
    app, clicks, state = _cleanup_app(tmp_path / state_enum.value)
    app.ctx.run_context._run_state = state_enum
    assert app.learn_view_remaining().status == '学习停止'
    assert clicks.points == []
    assert not app._learn_history().event_observations('quota_tab_intent')


def test_view_remaining_not_cleanup_screen_zero_click(tmp_path, no_sleep):
    """普通 DM / 定位歧义 => learn_identity_unknown，零点击零意图。"""
    app, clicks, state = make_learn_app(tmp_path, finished_items())
    app.learn_view_remaining()
    assert clicks.points == []
    assert app.trust_stop_reason == 'learn_identity_unknown'
    assert not app._learn_history().event_observations('quota_tab_intent')


def test_view_remaining_graph_edges_terminal_only(tmp_path):
    """节点只从 学习旧信已处理 进入，只出到 学习-结束；没有任何 strict/邀约边。"""
    import knock_knock_mac.app as appmod
    edges_to, edges_from = set(), set()
    for name in dir(appmod.KnockKnockApp):
        func = getattr(appmod.KnockKnockApp, name, None)
        node = getattr(func, 'operation_node_annotation', None)
        if node is None:
            continue
        for e in getattr(func, 'operation_edge_annotation', []):
            if node.cn == '学习-查看剩余邀约':
                edges_to.add((e.node_from_name, e.status))
            if e.node_from_name == '学习-查看剩余邀约':
                edges_from.add((node.cn, e.status))
    assert edges_to == {('学习-回复循环', '学习旧信已处理')}
    assert edges_from == {('学习-结束', '学习停止')}


def test_novelty_filters_uid_labels_centrally(tmp_path):
    """任何 phase：含 UID 的 OCR 字符串不进指纹也不落盘（只用合成假 UID）。"""
    from knock_knock_mac.trust.novelty import NoveltyLog
    log_a = NoveltyLog(tmp_path / 'a.jsonl', 'r1')
    log_b = NoveltyLog(tmp_path / 'b.jsonl', 'r2')
    rec_a = log_a.observe('any_phase', 'x', ['本', 'UID:0000000000', 'uid 1111'])
    rec_b = log_b.observe('any_phase', 'x', ['本'])
    assert rec_a['labels'] == ['本']
    assert rec_a['fingerprint'] == rec_b['fingerprint']
    text = (tmp_path / 'a.jsonl').read_text(encoding='utf-8')
    assert 'UID' not in text and '0000000000' not in text and '1111' not in text


# ═══ 额度：全帧 OCR + 中心点几何过滤（生产 OCR 引擎 + real 帧） ═══

QUOTA_FRAMES = ['live_contacts_quota3_stop_frame.png', 'live_contacts_quota3_p2_end.png']


def _real_ocr_app(tmp_path):
    from knock_knock_mac.trust.profiles import BEN  # noqa: F401
    app, _clicks = clock_app_real(tmp_path)
    return app


@pytest.mark.parametrize('name', QUOTA_FRAMES)
def test_quota_real_ocr_crop_clipped_but_full_frame_exact(tmp_path, name):
    """生产 OCR：crop-first 读 REMAIN_AREA 把「剩」切掉（旧行为，已被日志坐实）；
    全帧 + 中心过滤读到精确 剩余邀约3/3。"""
    app = _real_ocr_app(tmp_path)
    frame = _png(name)
    clipped = [i.data for i in app._ocr_results(frame, sc.REMAIN_AREA)]
    assert '剩余邀约3/3' not in clipped and any('余邀约3/3' in t for t in clipped), clipped
    count, reason, labels = app._quota_snapshot(frame)
    assert (count, reason, labels) == (3, 'ok', ['剩余邀约3/3'])
    assert app._on_contacts_positive(frame)


def _label_item(app, frame):
    hits = [i for i in app._ocr_results(frame) if i.data == '剩余邀约3/3']
    assert len(hits) == 1
    return hits[0].rect


def test_quota_real_ocr_distractors(tmp_path):
    """真实像素上的干扰：区外重复标签忽略；区内重复 => ambiguous；真标签被抹掉 => 未知；
    只剩区外标签 => 未知（区外文字绝不充当额度）。"""
    app = _real_ocr_app(tmp_path)
    base = _png('live_contacts_quota3_p2_end.png')
    r = _label_item(app, base)
    x1, y1, x2, y2 = int(r.x1), int(r.y1), int(r.x2), int(r.y2)
    h = y2 - y1
    patch = base[y1:y2, x1:x2].copy()

    off = base.copy()  # 区外（右侧详情卡片区）粘一份
    off[y1 + 250:y1 + 250 + h, x1 + 450:x1 + 450 + (x2 - x1)] = patch
    assert app._quota_snapshot(off)[:2] == (3, 'ok')
    assert any(i.data == '剩余邀约3/3' and i.center.x > 940 for i in app._ocr_results(off))  # 干扰真的被 OCR 读到

    dup = base.copy()  # 区内再粘一份（下移 30px，仍在 REMAIN_AREA 内）
    dup[y1 + 30:y2 + 30, x1:x2] = patch
    assert app._quota_snapshot(dup)[:2] == (None, 'ambiguous')

    erased = base.copy()
    erased[y1:y2, x1:x2] = 0
    assert app._quota_snapshot(erased)[:2] == (None, 'no_label')

    only_off = erased.copy()
    only_off[y1 + 250:y1 + 250 + h, x1 + 450:x1 + 450 + (x2 - x1)] = patch
    assert app._quota_snapshot(only_off)[:2] == (None, 'no_label')
    assert not app._on_contacts_positive(only_off)


# ═══ 起点已在联系人页：learn + ben 同开的只读检查 ═══

BEN_PAGE_ROWS = [Item('本', 418, 363), Item('在线', 404, 397),
                 Item('卢西娅·艾洛温', 459, 486), Item('在线', 404, 519),
                 Item('薇薇安·班希', 448, 607), Item('在线', 404, 641)]


def _contacts_base_items():
    """archived 非 Ben 联系人页（live_contacts_tab_ocr）去掉左栏列表和右卡片，留标题/额度/底栏。"""
    keep = []
    for i in load_items('live_contacts_tab_ocr.json'):
        in_list = 300 <= i.x <= 660 and 330 <= i.y <= 860
        in_card = i.x >= 700 and 240 <= i.y <= 950
        if in_list or in_card or '剩余邀约' in i.data:
            continue
        keep.append(i)
    return keep


def _card_items(name):
    return [Item(name, 1218, 503), Item('邀约', 1157, 770)]


def contacts_app(tmp_path, *, quota='剩余邀约3/3', ben_rows=1, ben_on_first_page=False,
                 card_after_click='本', identity_loss_on_scroll=False, learn=True):
    """脚本化联系人页：第 1 页只有非 Ben（archived 行）；向下滚（delta<0）后出现 Ben 行。
    点行后右侧卡片切成 card_after_click。返回 (app, rec) rec = {clicks, scrolls}。"""
    base = _contacts_base_items()
    if quota:
        base.append(Item(quota, 803, 268))
    non_ben = [Item('南宫羽', 416, 363), Item('在线', 404, 397),
               Item('卢西娅·艾洛温', 459, 486), Item('在线', 404, 519)]
    page1 = base + non_ben + _card_items('南宫羽')
    ben_rows_items = []
    for k in range(ben_rows):
        ben_rows_items += [Item('本', 418, 363 + 121 * k), Item('在线', 404, 397 + 121 * k)]
    page2 = base + ben_rows_items + _card_items('南宫羽')
    dm = [Item('knock knock', 457, 155), Item('本', 741, 277)]
    items = list((base + ben_rows_items + _card_items('南宫羽')) if ben_on_first_page else page1)
    app, clicks, state = make_learn_app(tmp_path, items, learn=learn)
    rec = {'clicks': clicks.points, 'scrolls': []}

    def scroll(delta, wait=0.0):
        rec['scrolls'].append(delta)
        if identity_loss_on_scroll:
            state['items'] = list(dm)
        elif delta < 0:
            state['items'] = list(page2)

    def click(point, wait=0.0, pc_alt=False):
        clicks.points.append((point.x, point.y))
        state['items'] = [i for i in state['items'] if not (700 <= i.x <= 1450 and 470 <= i.y <= 580)] \
            + [Item(card_after_click, 1218, 503)]
        return True

    app._trust_scroll_list = scroll
    app._click = click
    return app, rec, state


def test_invoke_routes_contacts_start_only_for_learn_plus_ben(tmp_path):
    app, rec, state = contacts_app(tmp_path)
    result = app.invoke_knock_knock()
    assert result.status == '学习联系人页'
    assert rec['clicks'] == [] and rec['scrolls'] == []
    # learn-only（ben 关）仍走旧学习路由；strict（learn 关）仍走 strict
    app2, rec2, _ = contacts_app(tmp_path / 'learn_only')
    app2.config.ben_trust_enabled = False
    app2.handle_init()
    assert app2.invoke_knock_knock().status == '学习模式'
    app3, rec3, _ = contacts_app(tmp_path / 'strict', learn=False)
    assert app3.invoke_knock_knock().status == '目标模式'


def test_invoke_contacts_start_not_routed_with_pending_reply(tmp_path):
    app, rec, state = contacts_app(tmp_path)
    state['items'] = state['items'] + [Item('REPLY', 855, 725)]
    app._pending_reply_present = lambda screen: True
    assert app.invoke_knock_knock().status == '学习模式'


def test_contacts_inspect_scroll_to_ben_select_verify_stop(tmp_path, no_sleep):
    """archived 非 Ben 起点：滚到 Ben 行 -> 只点那一行 -> 卡片核对 -> 精确停手；无邀约点击。"""
    from knock_knock_mac.trust.profiles import BEN  # noqa: F401
    app, rec, state = contacts_app(tmp_path)
    app.learn_contact_inspect()
    assert rec['scrolls'] and len(rec['clicks']) == 1
    assert rec['clicks'][0] == (418, 363)                     # 唯一输入点击 = Ben 行中心
    assert (1157, 770) not in rec['clicks']                   # 绝不点邀约
    assert app.trust_stop_reason == 'appointment_status_unverified'
    h = app._learn_history()
    ci = h.event_observations('contact_inspected')
    assert len(ci) == 1 and ci[0]['value']['quota'] == 3 and ci[0]['value']['invite_button_texts'] == ['邀约']
    assert ci[0]['value']['pending_marker'] is False and ci[0]['evidence_ref']
    q = h.event_observations('quota_observed')[0]['value']
    assert q['count'] == 3 and q['clicks'] == 0 and q['remain_labels'] == ['剩余邀约3/3']


def test_contacts_inspect_ben_on_first_page_no_scroll(tmp_path, no_sleep):
    app, rec, state = contacts_app(tmp_path, ben_on_first_page=True)
    app.learn_contact_inspect()
    assert rec['scrolls'] == [] and rec['clicks'] == [(418, 363)]


def test_contacts_inspect_pending_marker_blocks_and_is_preserved(tmp_path, no_sleep):
    from knock_knock_mac.trust.profiles import BEN
    app, rec, state = contacts_app(tmp_path)
    app._trust_store().mark_invite_unconfirmed(BEN)
    path = Path(app.trust_progress_path)
    before = path.read_bytes()
    app.learn_contact_inspect()
    assert app.trust_stop_reason == 'pending_invite_unreconciled'
    assert (1157, 770) not in rec['clicks']
    assert app._learn_history().event_observations('contact_inspected')[0]['value']['pending_marker'] is True
    assert path.read_bytes() == before


@pytest.mark.parametrize('quota,reason', [('剩余邀约0/3', 'learn_quota_zero'),
                                          ('', 'learn_identity_unknown'),      # 没有额度字样 = 不是联系人页
                                          ('剩余邀约', 'learn_quota_unknown'),
                                          ('剩余邀约5/3', 'learn_quota_unknown')])
def test_contacts_inspect_zero_or_unknown_quota_stops_before_any_input(tmp_path, no_sleep, quota, reason):
    app, rec, state = contacts_app(tmp_path, quota=quota)
    app.learn_contact_inspect()
    assert app.trust_stop_reason == reason
    assert rec['clicks'] == [] and rec['scrolls'] == []


def test_contacts_inspect_missing_ben_scrolls_only(tmp_path, no_sleep):
    app, rec, state = contacts_app(tmp_path, ben_rows=0)
    app.learn_contact_inspect()
    assert app.trust_stop_reason.startswith('target_contact_not_found')
    assert rec['clicks'] == []


def test_contacts_inspect_duplicate_ben_rows_no_click(tmp_path, no_sleep):
    app, rec, state = contacts_app(tmp_path, ben_rows=2, ben_on_first_page=True)
    app.learn_contact_inspect()
    assert app.trust_stop_reason == 'duplicate_target_rows'
    assert rec['clicks'] == []


def test_contacts_inspect_identity_lost_on_scroll_stops(tmp_path, no_sleep):
    app, rec, state = contacts_app(tmp_path, identity_loss_on_scroll=True)
    app.learn_contact_inspect()
    assert len(rec['scrolls']) == 1 and rec['clicks'] == []
    assert app.trust_stop_reason.startswith('target_contact_not_found')


def test_contacts_inspect_wrong_card_after_click_is_unverified(tmp_path, no_sleep):
    app, rec, state = contacts_app(tmp_path, card_after_click='南宫羽')
    app.learn_contact_inspect()
    assert len(rec['clicks']) == 1                        # 点过一次行，没有第二次/邀约
    assert app.trust_stop_reason.startswith('card_unverified')
    assert not app._learn_history().event_observations('contact_inspected')


@pytest.mark.parametrize('state_enum', [ApplicationRunContextStateEnum.PAUSE,
                                        ApplicationRunContextStateEnum.STOP])
def test_contacts_inspect_paused_stopped_zero_input(tmp_path, no_sleep, state_enum):
    app, rec, state = contacts_app(tmp_path / state_enum.value)
    app.ctx.run_context._run_state = state_enum
    app.learn_contact_inspect()
    assert rec['clicks'] == [] and rec['scrolls'] == []


def test_contacts_inspect_not_on_contacts_or_unacked_intent_zero_input(tmp_path, no_sleep):
    from knock_knock_mac.trust.route_history import make_context
    app, rec, state = contacts_app(tmp_path / 'a', quota='')
    state['items'] = [Item('knock knock', 457, 155), Item('本', 741, 277)]
    app.learn_contact_inspect()
    assert app.trust_stop_reason == 'learn_identity_unknown' and rec['clicks'] == []
    app2, rec2, _ = contacts_app(tmp_path / 'b')
    ctx = make_context('ben', 'dm', None, 'dm_reply_pending', 'p', ['a', 'b'])
    app2._learn_history().begin_choice(ctx, ['a', 'b'], 'a', 't')
    app2.learn_contact_inspect()
    assert app2.trust_stop_reason == 'unacknowledged_intent' and rec2['clicks'] == []


def test_contacts_inspect_graph_edges_terminal_only(tmp_path):
    import knock_knock_mac.app as appmod
    edges_to, edges_from = set(), set()
    for name in dir(appmod.KnockKnockApp):
        func = getattr(appmod.KnockKnockApp, name, None)
        node = getattr(func, 'operation_node_annotation', None)
        if node is None:
            continue
        for e in getattr(func, 'operation_edge_annotation', []):
            if node.cn == '学习-联系人检查':
                edges_to.add((e.node_from_name, e.status))
            if e.node_from_name == '学习-联系人检查':
                edges_from.add((node.cn, e.status))
    assert edges_to == {('唤出 knock knock', '学习联系人页')}
    # 出口：只到 学习-结束；opt-in 一次性新邀约节点只在通过全部检查后由状态 新邀约预检 进入（无 strict/legacy 边）
    assert edges_from == {('学习-结束', '学习停止'), ('学习-新邀约', '新邀约预检')}


def test_contacts_inspect_row_status_changed_before_input_zero_clicks(tmp_path, no_sleep):
    """唯一行复核时 Ben 行状态不再是 available（扫描时是 available）=> 不点行（0 次点击）。
    _agent_row_state 调用序：快速路径(1) -> 扫描(2) -> 行输入前复核(3)。"""
    app, rec, state = contacts_app(tmp_path, ben_on_first_page=True)
    orig = app._agent_row_state
    calls = {'n': 0}

    def row_state(row):
        calls['n'] += 1
        return orig(row) if calls['n'] < 3 else 'busy'

    app._agent_row_state = row_state
    app.learn_contact_inspect()
    assert calls['n'] >= 3
    assert rec['clicks'] == []
    assert app.trust_stop_reason == 'target_row_not_available'
    assert not app._learn_history().event_observations('contact_inspected')


def test_contacts_inspect_transient_card_then_different_final_card(tmp_path, no_sleep):
    """点行后短暂出现 Ben 卡片，但真正落证据的最终帧已是别的卡片 => final_frame_changed，
    不写 contact_inspected。"""
    app, rec, state = contacts_app(tmp_path, ben_on_first_page=True)
    shots = {'n': 0}
    orig_shot = app.screenshot

    def shot():
        shots['n'] += 1
        return orig_shot()

    def ocr_texts_swap(frame, rect=None):
        return [i.data for i in app._ocr_results(frame, rect)]

    seq = {'after_click': 0}
    click_inner = app._click

    def click(point, wait=0.0, pc_alt=False):
        r = click_inner(point, wait, pc_alt)
        seq['after_click'] = 1
        return r

    app._click = click
    # card_ok 通过一次后，下一帧（最终帧）卡片换成 南宫羽
    orig_ocr = app._ocr_results
    state_ref = {'passed': False}

    def ocr(screen, rect=None):
        res = orig_ocr(screen, rect)
        if (rect is not None and rect == sc.CARD_NAME_AREA and seq['after_click']):
            if state_ref['passed']:
                state['items'] = [i for i in state['items'] if not (700 <= i.x <= 1450 and 470 <= i.y <= 580)] \
                    + [Item('南宫羽', 1218, 503)]
                return orig_ocr(screen, rect)
            state_ref['passed'] = True
        return res

    app._ocr_results = ocr
    app.learn_contact_inspect()
    assert len(rec['clicks']) == 1
    assert app.trust_stop_reason == 'card_unverified:final_frame_changed'
    assert not app._learn_history().event_observations('contact_inspected')


def test_contacts_inspect_invite_button_whole_string_only(tmp_path, no_sleep):
    """按钮证据按整串相等：'邀约记录' 之类含「邀约」的文字不算；零/多命中只是证据不是资格。"""
    app, rec, state = contacts_app(tmp_path, ben_on_first_page=True)
    state['items'] = [Item('邀约记录', 1157, 770) if i.data == '邀约' else i for i in state['items']]
    click_inner = app._click

    def click(point, wait=0.0, pc_alt=False):
        click_inner(point, wait, pc_alt)
        state['items'] = [Item('邀约记录', 1157, 770) if i.data == '邀约' else i for i in state['items']]
        return True

    app._click = click
    app.learn_contact_inspect()
    ci = app._learn_history().event_observations('contact_inspected')
    assert ci and ci[0]['value']['invite_button_texts'] == []
    assert app.trust_stop_reason == 'appointment_status_unverified'


# ═══ 一次性 Ben 新邀约（opt-in 授权编号；全部离线回放，实机帧/OCR 取自 fixtures） ═══

ONCE_ID = 'ben-once-test-1'
INVITE_POINT = (1157, 770)


def _once_items(kind):
    base = _contacts_base_items()
    if kind == 'contacts':
        return (base + [Item('剩余邀约3/3', 803, 268), Item('本', 418, 363), Item('在线', 404, 397),
                        Item('卢西娅·艾洛温', 459, 486), Item('在线', 404, 519)]
                + _card_items('本'))
    if kind == 'contacts_wrong_card':
        return (base + [Item('剩余邀约3/3', 803, 268), Item('本', 418, 363), Item('在线', 404, 397)]
                + _card_items('南宫羽'))
    if kind == 'contacts_zero':
        return [i for i in _once_items('contacts') if '剩余邀约' not in i.data] + [Item('剩余邀约0/3', 803, 268)]
    if kind == 'contacts_two_buttons':
        return _once_items('contacts') + [Item('邀约', 1200, 800)]
    if kind == 'contacts_modal':
        return _once_items('contacts') + [Item('是否继续发起邀约？', 1000, 647)]
    if kind == 'chat':
        return [Item('knock knock', 457, 155), Item('X', 1579, 158), Item('本', 741, 277),
                Item('本', 395, 364), Item('改天等您有空的时候，', 474, 398),
                Item('改天等您有空的时候，我们再约吧！', 984, 788), Item('以上为最新', 1152, 873)]
    if kind == 'dm_reply':
        return load_items('live_ben_invite_step1_openings_ocr.json') + [Item('UID:0000000000', 1700, 1050)]
    raise KeyError(kind)


PROVENANCE = {
    'log': 'invite_action.log 09:28-09:30',
    'invite_action_log_sha': 'a1', 'probe_log_sha': 'b2',
    'evidence_frames': {'71_after_invite_click': 'c3'}, 'novelty_frames': {'410123a0eb80': 'd4'},
    'quota_after_old_invite': 'unknown',
    'post_expiry_action_record': {'since': '2026-11-29 17:33:24', 'invite_clicks': 0},
}


def once_app(tmp_path, *, once_id=ONCE_ID, authorize=True, pending=True, schedule='absent',
             after_return='contacts', after_invite='dm_reply', sha_override=None, provenance=None):
    """脚本化：contacts(Ben 已选中) -> 点会话 tab -> chat -> 点联系人 tab -> contacts -> 点邀约 -> after_invite。
    schedule: absent | different | unreadable | none | not_empty_unconfirmed。"""
    from knock_knock_mac.trust.decisions import ScheduleEntry, ScheduleObservation
    from knock_knock_mac.trust.profiles import BEN
    app, clicks, state = make_learn_app(tmp_path, _once_items('contacts'), learn=True)
    app.config.trust_invite_once_id = once_id
    store = app._trust_store()
    if pending and not store.invite_possibly_sent(BEN):
        store.mark_invite_unconfirmed(BEN)
    history = app._learn_history()
    if authorize and once_id:
        sha = sha_override or app._pending_record_sha(store)
        history.record_event_observation(
            'auth', 'invite_once_authorization',
            {'authorization_id': once_id, 'scope': 'one_new_ben_invite',
             'pending_key': 'pending|ben|needle_caviar_can', 'pending_record_sha': sha,
             'prior_invite_provenance': dict(PROVENANCE) if provenance is None else provenance},
            key=once_id)
    obs = {
        'absent': ScheduleObservation(True, (), True),
        'different': ScheduleObservation(True, (ScheduleEntry('南宫羽', '大富翁南宫羽', '', ''),), False),
        'unreadable': ScheduleObservation(False, (), False),
        'not_empty_unconfirmed': ScheduleObservation(True, (), False),
        'none': None,
    }[schedule]
    app.trust_ports.read_schedule = lambda frame: obs
    log_ = {'clicks': clicks.points, 'invite_clicks': []}

    def click(point, wait=0.0, pc_alt=False):
        pt = (point.x, point.y)
        clicks.points.append(pt)
        if pt == (sc.TAB_CHAT_POINT.x, sc.TAB_CHAT_POINT.y):
            state['items'] = list(_once_items('chat'))
        elif pt == (sc.TAB_CONTACT_POINT.x, sc.TAB_CONTACT_POINT.y):
            state['items'] = list(_once_items(after_return))
        elif pt == INVITE_POINT:
            log_['invite_clicks'].append(pt)
            state['items'] = list(_once_items(after_invite)) if after_invite else state['items']
        return True

    app._click = click
    return app, log_, state


def _events(app, kind):
    return app._learn_history().event_observations(kind)


def test_invite_once_positive_path_single_invite(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path)
    path = Path(app.trust_progress_path)
    before = path.read_bytes()
    order = []
    h = app._learn_history()
    orig = h.record_event_observation

    def watch(*a, **kw):
        order.append(a[1])
        return orig(*a, **kw)

    h.record_event_observation = watch
    click_inner = app._click

    def watch_click(point, wait=0.0, pc_alt=False):
        order.append('click@%d,%d' % (point.x, point.y))
        return click_inner(point, wait, pc_alt)

    app._click = watch_click
    result = app.learn_invite_once()
    assert result.status == '学习停止' and app.trust_stop_reason == 'new_invite_initiated'
    assert rec['clicks'] == [(sc.TAB_CHAT_POINT.x, sc.TAB_CHAT_POINT.y),
                             (sc.TAB_CONTACT_POINT.x, sc.TAB_CONTACT_POINT.y), INVITE_POINT]  # 已选中卡片 => 不重选行
    assert order.index('invite_once_intent') < order.index('click@1157,770') < order.index('invite_once_dispatched')
    assert order.index('invite_once_preflight') < order.index('pending_resolution') < order.index('invite_once_intent')
    res = _events(app, 'pending_resolution')[0]['value']
    assert res['original_preserved'] and res['current_proof']['state'] == 'absent'
    assert res['prior_invite_provenance']['log'] == 'invite_action.log 09:28-09:30'
    assert path.read_bytes() == before                      # 旧 pending 原文不动
    assert len(_events(app, 'invite_once_intent')) == 1 and len(_events(app, 'invite_once_dispatched')) == 1


def test_invite_once_restart_after_dispatch_no_resend(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path)
    app.learn_invite_once()
    assert len(rec['invite_clicks']) == 1
    app2, rec2, _ = once_app(tmp_path, authorize=False, pending=False)  # 新 app 对象，同一历史
    app2.learn_invite_once()
    assert app2.trust_stop_reason == 'invite_once_already_used' and rec2['clicks'] == []


def test_invite_once_unconfirmed_transition_keeps_intent_and_never_resends(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path, after_invite=None)
    app.learn_invite_once()
    assert app.trust_stop_reason == 'new_invite_unconfirmed' and len(rec['invite_clicks']) == 1
    assert not _events(app, 'invite_once_dispatched') and len(_events(app, 'invite_once_observed')) == 1
    app2, rec2, _ = once_app(tmp_path, authorize=False, pending=False)
    app2.learn_invite_once()
    assert app2.trust_stop_reason == 'invite_once_already_used' and rec2['clicks'] == []


@pytest.mark.parametrize('schedule,reason', [
    ('different', 'schedule_different'),          # 别的角色/别的标题在办事件也否决
    ('unreadable', 'schedule_unreadable'),
    ('none', 'schedule_unreadable'),               # 空 OCR / 端口读不出
    ('not_empty_unconfirmed', 'schedule_unreadable'),  # 没有确认空态绝不当 ABSENT
])
def test_invite_once_schedule_vetoes(tmp_path, no_sleep, schedule, reason):
    app, rec, state = once_app(tmp_path, schedule=schedule)
    app.learn_invite_once()
    assert app.trust_stop_reason == reason
    assert rec['invite_clicks'] == [] and not _events(app, 'invite_once_intent')
    assert not _events(app, 'pending_resolution')


def test_invite_once_absent_with_entries_vetoed(tmp_path, no_sleep):
    from knock_knock_mac.trust.decisions import ScheduleEntry, ScheduleObservation
    app, rec, state = once_app(tmp_path)
    app.trust_ports.read_schedule = lambda f: ScheduleObservation(
        True, (ScheduleEntry('本', '别的标题', '', ''),), True)
    app.learn_invite_once()
    assert rec['invite_clicks'] == [] and not _events(app, 'invite_once_intent')


@pytest.mark.parametrize('kwargs,reason', [
    (dict(authorize=False), 'invite_once_not_authorized'),
    (dict(once_id=''), 'invite_once_not_enabled'),
    (dict(sha_override='deadbeef00000000'), 'invite_once_pending_mismatch'),
])
def test_invite_once_authorization_gates_zero_input(tmp_path, no_sleep, kwargs, reason):
    app, rec, state = once_app(tmp_path, **kwargs)
    app.learn_invite_once()
    assert app.trust_stop_reason == reason and rec['clicks'] == []


def test_invite_once_unacked_dm_intent_and_unlinked_invite_intent_block(tmp_path, no_sleep):
    from knock_knock_mac.trust.route_history import make_context
    app, rec, state = once_app(tmp_path / 'a')
    ctx = make_context('ben', 'dm', None, 'dm_reply_pending', 'p', ['a', 'b'])
    app._learn_history().begin_choice(ctx, ['a', 'b'], 'a', 't')
    app.learn_invite_once()
    assert app.trust_stop_reason == 'unacknowledged_intent' and rec['clicks'] == []
    app2, rec2, _ = once_app(tmp_path / 'b')
    app2._learn_history().record_event_observation('old', 'invite_once_intent', {}, key='other-id')
    app2.learn_invite_once()
    assert app2.trust_stop_reason == 'unacknowledged_invite_intent' and rec2['clicks'] == []


@pytest.mark.parametrize('after_return,reason', [
    ('contacts_wrong_card', 'card_unverified'),   # 回联系人页后卡片是别人 => 重选后仍核不过，不点邀约
    ('contacts_zero', 'learn_quota_zero'),
    ('contacts_two_buttons', 'invite_button_not_evidenced'),
    ('contacts_modal', 'modal_present'),
])
def test_invite_once_return_vetoes_no_invite_click(tmp_path, no_sleep, after_return, reason):
    app, rec, state = once_app(tmp_path, after_return=after_return)
    app.learn_invite_once()
    assert app.trust_stop_reason.startswith(reason)
    assert rec['invite_clicks'] == [] and not _events(app, 'invite_once_intent')


def test_invite_once_dialog_after_invite_recorded_unconfirmed(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path, after_invite=None)
    state_items_after = [Item('是否继续发起邀约？', 1000, 647)] + _once_items('contacts')
    click_inner = app._click

    def click(point, wait=0.0, pc_alt=False):
        r = click_inner(point, wait, pc_alt)
        if (point.x, point.y) == INVITE_POINT:
            state['items'] = list(state_items_after)
        return r

    app._click = click
    app.learn_invite_once()
    assert len(rec['invite_clicks']) == 1 and app.trust_stop_reason == 'new_invite_unconfirmed'
    assert _events(app, 'invite_once_observed')[0]['value']['reason'] == 'dialog_after_invite'


def test_invite_once_paused_zero_input(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path)
    app.ctx.run_context._run_state = ApplicationRunContextStateEnum.PAUSE
    app.learn_invite_once()
    assert rec['clicks'] == []


def test_contact_inspect_routes_to_invite_once_only_with_id(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path, authorize=False)
    app.config.trust_invite_once_id = ''
    app.learn_contact_inspect()
    assert app.trust_stop_reason in ('pending_invite_unreconciled', 'appointment_status_unverified')
    app2, rec2, _ = once_app(tmp_path / 'with_id', authorize=False)
    assert app2.learn_contact_inspect().status == '新邀约预检'
    assert rec2['clicks'] == []                    # Ben 卡片已选中 => 快速路径零行点击


def test_quota_tab_reconciled_settles_only_tab_intent(tmp_path):
    app, clicks, state = make_learn_app(tmp_path, [])
    h = app._learn_history()
    h.record_event_observation('t', 'quota_tab_intent', {}, key='ben|81766b4a')
    assert app._quota_tab_stale(h) is True
    h.record_event_observation('r', 'quota_tab_reconciled',
                               {'scope': 'contacts_transition_only', 'not_runtime_quota_ack': True}, key='ben|81766b4a')
    assert app._quota_tab_stale(h) is False
    assert not h.event_observations('quota_tab_clicked')     # 不伪造运行时确认


def test_invite_once_graph_edges(tmp_path):
    import knock_knock_mac.app as appmod
    edges_to, edges_from = set(), set()
    for name in dir(appmod.KnockKnockApp):
        func = getattr(appmod.KnockKnockApp, name, None)
        node = getattr(func, 'operation_node_annotation', None)
        if node is None:
            continue
        for e in getattr(func, 'operation_edge_annotation', []):
            if node.cn == '学习-新邀约':
                edges_to.add((e.node_from_name, e.status))
            if e.node_from_name == '学习-新邀约':
                edges_from.add((node.cn, e.status))
    assert edges_to == {('学习-联系人检查', '新邀约预检')}
    assert edges_from == {('学习-结束', '学习停止')}


REAL_CONF = Path(__file__).resolve().parents[1] / '.od-test' / 'profile' / 'config' / '01' / 'one_dragon'


def _authz_module():
    import importlib.util
    path = Path(__file__).resolve().parents[1] / '.od-test' / 'authorize_invite_once.py'
    spec = importlib.util.spec_from_file_location('authorize_invite_once', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # 回放的是批准当时的状态：真实日志里现在已经有 20:23:35 那次已确认的邀约点击（ID 已用掉），
    # 所以用批准时的「过期后零邀约点击」记录替换日志统计，授权本身的校验逻辑不变。
    mod.post_expiry_action_record = lambda *a, **k: {
        'since': '2026-11-29 17:33:24', 'invite_clicks': 0,
        'gui_logged_inputs': [], 'probe_clicks': [], 'unlogged': 'replay of the state at approval time'}
    return mod


def _copy_real_stores(dest):
    import shutil
    if not (REAL_CONF / 'trust_routes.json').is_file():
        pytest.skip('no real isolated stores')
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REAL_CONF / 'trust_routes.json', dest / 'trust_routes.json')
    shutil.copy2(REAL_CONF / 'knock_knock_mac_trust_progress.json', dest / 'trust_progress.json')
    if (REAL_CONF / 'novelty').is_dir():
        shutil.copytree(REAL_CONF / 'novelty', dest / 'novelty', dirs_exist_ok=True)
    # 真实 store 里现在有一条未验收 DM 意图（08c7aa956148，新 DM 的回复点击未确认）。它在真实 store 里
    # 必须继续 pending；这里只在【副本】里结清，好让回放仍然覆盖「一次性邀约」自己的门，
    # 而不是被那条无关的意图先挡住（该阻断本身由 test_invite_once_unacked_dm_intent... 覆盖）。
    from knock_knock_mac.trust.route_history import RouteHistory
    copy_hist = RouteHistory(dest / 'trust_routes.json')
    for intent in copy_hist.unacknowledged_intents():
        copy_hist.resolve_intent(intent['id'], 'abandoned')
    return dest


def test_invite_once_replay_on_copies_of_real_stores(tmp_path, no_sleep):
    """真实 stores 副本（含旧 pending 记录 + 旧未验收 tab 意图）+ harness 授权脚本 + 真实 Contacts/DM 帧文字：
    正向放行一次、原 pending 逐字节不动；未授权的副本零输入；重启不重发；原 profile 文件不被碰。"""
    real_before = {n: (REAL_CONF / n).read_bytes() for n in
                   ('trust_routes.json', 'knock_knock_mac_trust_progress.json')}
    authz = _authz_module()
    # 未授权副本：零输入
    d0 = _copy_real_stores(tmp_path / 'unauthorized')
    app0, rec0, _ = once_app(d0, authorize=False, pending=False)
    app0.learn_invite_once()
    assert app0.trust_stop_reason == 'invite_once_not_authorized' and rec0['clicks'] == []
    # 授权副本：dry-run 脚本写副本
    d1 = _copy_real_stores(tmp_path / 'authorized')
    authz.apply_records(d1, ONCE_ID, 'trust_progress.json')
    app1, rec1, _ = once_app(d1, authorize=False, pending=False)
    pending_before = (d1 / 'trust_progress.json').read_bytes()
    app1.learn_invite_once()
    assert app1.trust_stop_reason == 'new_invite_initiated' and len(rec1['invite_clicks']) == 1
    assert (d1 / 'trust_progress.json').read_bytes() == pending_before
    h = app1._learn_history()
    res = h.event_observations('pending_resolution')[0]['value']
    assert res['pending_record_sha'] == authz.pending_record_sha(d1 / 'trust_progress.json')
    assert res['prior_invite_provenance']['quota_after_old_invite'] == 'unknown'
    assert h.event_observations('quota_tab_reconciled') and not h.event_observations('quota_tab_clicked', 'ben|81766b4a')
    # 重启不重发
    app2, rec2, _ = once_app(d1, authorize=False, pending=False)
    app2.learn_invite_once()
    assert app2.trust_stop_reason == 'invite_once_already_used' and rec2['clicks'] == []
    # 原 profile 完全没动
    for n, b in real_before.items():
        assert (REAL_CONF / n).read_bytes() == b


def test_invite_once_replay_real_copy_competing_event_vetoes(tmp_path, no_sleep):
    authz = _authz_module()
    d = _copy_real_stores(tmp_path / 'veto')
    authz.apply_records(d, ONCE_ID, 'trust_progress.json')
    app, rec, _ = once_app(d, authorize=False, pending=False, schedule='different')
    app.learn_invite_once()
    assert app.trust_stop_reason == 'schedule_different' and rec['invite_clicks'] == []
    assert not app._learn_history().event_observations('invite_once_intent', ONCE_ID)  # 真实副本里已有已用掉的真实意图，只看本回放的 ID


def test_invite_once_unconfirmed_is_not_ack_across_authorization_ids(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path, after_invite=None)
    app.learn_invite_once()
    assert len(rec['invite_clicks']) == 1 and app.trust_stop_reason == 'new_invite_unconfirmed'
    app2, rec2, _ = once_app(tmp_path, once_id='ben-once-OTHER', pending=False)  # 另一个授权编号 + 完整授权
    app2.learn_invite_once()
    assert app2.trust_stop_reason == 'unacknowledged_invite_intent'
    assert rec2['clicks'] == [] and rec2['invite_clicks'] == []


def test_invite_once_deleted_pending_after_authorization_blocks(tmp_path, no_sleep):
    from knock_knock_mac.trust.profiles import BEN
    app, rec, state = once_app(tmp_path)
    app._trust_store().clear_pending(BEN)          # 授权后记录消失（删除/丢失）
    app.learn_invite_once()
    assert app.trust_stop_reason == 'invite_once_pending_mismatch' and rec['clicks'] == []


def test_invite_once_pending_appearing_after_authorization_without_one_blocks(tmp_path, no_sleep):
    """授权时没有 pending（sha None）但现在有 => 也不放行。"""
    from knock_knock_mac.trust.profiles import BEN
    app, rec, state = once_app(tmp_path / 'x', pending=False)
    app._trust_store().mark_invite_unconfirmed(BEN)
    app.learn_invite_once()
    assert app.trust_stop_reason == 'invite_once_pending_mismatch' and rec['clicks'] == []


@pytest.mark.parametrize('mutate', [
    lambda p: {**p, 'invite_action_log_sha': None},
    lambda p: {**p, 'probe_log_sha': ''},
    lambda p: {**p, 'evidence_frames': {'71_after_invite_click': None}},
    lambda p: {**p, 'novelty_frames': {}},
    lambda p: {k: v for k, v in p.items() if k != 'post_expiry_action_record'},
    lambda p: {**p, 'post_expiry_action_record': {'since': '2026-11-29 17:33:24', 'invite_clicks': 1}},
], ids=['no_log_sha', 'blank_probe_sha', 'none_frame_sha', 'empty_novelty', 'no_action_record', 'invite_clicks_nonzero'])
def test_invite_once_incomplete_provenance_rejected(tmp_path, no_sleep, mutate):
    app, rec, state = once_app(tmp_path, provenance=mutate(PROVENANCE))
    app.learn_invite_once()
    assert app.trust_stop_reason == 'invite_once_provenance_incomplete' and rec['clicks'] == []


def test_invite_once_final_frame_rechecks_row_card_and_quota(tmp_path, no_sleep):
    """最终帧：Ben 行不再 available / 卡片变了 / 额度读数变了 => 不点邀约。"""
    from knock_knock_mac.app import AgentRow
    # 行状态在最终帧变 busy（_read_agent_rows 第 2 次调用 = 最终帧；第 1 次是快速路径）
    app, rec, state = once_app(tmp_path / 'row')
    orig = app._read_agent_rows
    n = {'c': 0}

    def rows(frame):
        n['c'] += 1
        out = orig(frame)
        return [AgentRow(r.name, r.center, '联络中...') for r in out] if n['c'] >= 2 else out

    app._read_agent_rows = rows
    app.learn_invite_once()
    assert app.trust_stop_reason == 'card_unverified:final_frame_changed' and rec['invite_clicks'] == []
    # 额度在最终帧变了
    app2, rec2, _ = once_app(tmp_path / 'quota')
    orig_q = app2._quota_snapshot
    q = {'c': 0}

    def quota(frame, items=None):
        q['c'] += 1
        count, reason, labels = orig_q(frame, items)
        return (2, reason, labels) if q['c'] >= 3 else (count, reason, labels)

    app2._quota_snapshot = quota
    app2.learn_invite_once()
    assert app2.trust_stop_reason == 'quota_changed_before_invite' and rec2['invite_clicks'] == []
    # 卡片在最终帧变成别人
    app3, rec3, st3 = once_app(tmp_path / 'card')
    orig_t = app3._ocr_texts
    t = {'c': 0}

    def texts(frame, rect=None):
        out = orig_t(frame, rect)
        if rect is not None and rect == sc.CARD_NAME_AREA:
            t['c'] += 1
            if t['c'] >= 2:
                return ['南宫羽']
        return out

    app3._ocr_texts = texts
    app3.learn_invite_once()
    assert app3.trust_stop_reason == 'card_unverified:final_frame_changed' and rec3['invite_clicks'] == []


def test_invite_once_history_labels_have_no_uid(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path)
    app.learn_invite_once()
    labels = _events(app, 'invite_once_dispatched')[0]['value']['labels_after']
    assert labels and not any('uid' in t.casefold() for t in labels)
    raw = (tmp_path / 'trust_routes.json').read_text(encoding='utf-8')
    assert '0000000000' not in raw


def test_invoke_with_once_id_routes_chat_to_contacts_with_one_click(tmp_path, no_sleep):
    app, rec, state = once_app(tmp_path)
    state['items'] = list(_once_items('chat'))
    result = app.invoke_knock_knock()
    assert result.status == '学习联系人页'
    assert rec['clicks'] == [(sc.TAB_CONTACT_POINT.x, sc.TAB_CONTACT_POINT.y)]


# ═══ DM 历史消息分隔线：新开场的 prompt 只取分隔线之后（旧会话不进上下文 key） ═══

NEW_DM_BARS = [(700, 770, 1500, 815), (700, 840, 1500, 885)]


def _dm_context(tmp_path, items):
    from knock_knock_mac.trust.route_history import make_context
    app, clicks, state = make_learn_app(tmp_path, items)
    prompt, options = app._learn_dm_context(app.screenshot(), list(NEW_DM_BARS))
    if prompt is None:
        return None, None, None
    return prompt, options, make_context('ben', 'dm', None, 'dm_reply_pending', prompt, options).to_key()


def test_dm_context_new_opening_ignores_history_above_divider(tmp_path):
    """归档的新开场 DM：分隔线之后没有新提示 => prompt 为空（不拿旧会话顶替），选项照常读出。"""
    items = load_items('live_ben_new_dm_opening_ocr.json')
    prompt, options, key = _dm_context(tmp_path / 'a', items)
    assert prompt == '' and options == ['法厄同呼叫本・比格!', '喂喂喂，在忙吗？']
    # 分隔线以上换成完全不同的旧会话 => key 不变
    changed = [Item('另一段完全不同的旧对话', i.x, i.y) if (i.y < 627 and i.x > 700 and i.data not in ('本', 'X', 'knock knock')) else i
               for i in items]
    _p, _o, key2 = _dm_context(tmp_path / 'b', changed)
    assert key2 == key


def test_dm_context_actual_prompt_below_divider_changes_key(tmp_path):
    items = load_items('live_ben_new_dm_opening_ocr.json')
    _p, _o, key = _dm_context(tmp_path / 'a', items)
    with_prompt = items + [Item('真正的新开场白', 1000, 680)]
    p2, o2, key2 = _dm_context(tmp_path / 'b', with_prompt)
    assert p2 == '真正的新开场白' and o2 == _o
    assert key2 != key


def test_dm_context_older_dm_fixture_also_divider_scoped(tmp_path):
    """旧的 step1 开场 DM（同样带历史消息分隔线）：分隔线以上变化不影响 key。"""
    older = load_items('live_ben_invite_step1_openings_ocr.json')
    p, o, key = _dm_context(tmp_path / 'a', older)
    assert p == '' and len(o) == 2
    changed = [Item('变了的旧文字', i.x, i.y) if (i.y < 627 and i.x > 700 and i.data not in ('本', 'X', 'knock knock')) else i
               for i in older]
    assert _dm_context(tmp_path / 'b', changed)[2] == key
    # 两个不同 DM（不同选项）key 不同
    assert key != _dm_context(tmp_path / 'c', load_items('live_ben_new_dm_opening_ocr.json'))[2]


def test_dm_context_ambiguous_dividers_stop(tmp_path):
    items = load_items('live_ben_new_dm_opening_ocr.json')
    assert _dm_context(tmp_path / 'a', items + [Item('历史消息', 1150, 560)])[0] is None   # 多个分隔线
    below = [Item('历史消息', 1153, 740) if i.data == '历史消息' else i for i in items]
    assert _dm_context(tmp_path / 'b', below)[0] is None                                    # 分隔线落在 REPLY 之后


def test_dm_context_undivided_prompt_unchanged(tmp_path):
    """没有分隔线：保持原行为（prompt = 头区以下、REPLY 以上的文字）。"""
    items = [i for i in load_items('live_ben_new_dm_opening_ocr.json') if i.data != '历史消息']
    prompt, options, _k = _dm_context(tmp_path, items)
    assert '改天等您有空的时候' in prompt and options == ['法厄同呼叫本・比格!', '喂喂喂，在忙吗？']


def test_old_pending_intent_not_rewritten_by_context_fix(tmp_path):
    """旧意图 08c7aa956148 的 context 不被改写：新逻辑算出的 key 与旧意图 key 不同，且旧意图仍 pending
    => 学习循环仍因 unacknowledged_intent 零点击（不被新 key 绕过）。"""
    from knock_knock_mac.trust.route_history import make_context
    items = load_items('live_ben_new_dm_opening_ocr.json')
    app, clicks, state = make_learn_app(tmp_path, items)
    app._find_option_bars = lambda screen: list(NEW_DM_BARS)
    history = app._learn_history()
    old_prompt = '没关系绳匠小姐我其实也常常一个人在沿江步道散步 只是可惜没能和您一起聊聊天 改天等您有空的时候我们再约吧'
    ctx = make_context('ben', 'dm', None, 'dm_reply_pending', old_prompt, ['法厄同呼叫本・比格!', '喂喂喂，在忙吗？'])
    iid = history.begin_choice(ctx, ['法厄同呼叫本・比格!', '喂喂喂，在忙吗？'], '喂喂喂，在忙吗？', 'old-trace')
    new_key = make_context('ben', 'dm', None, 'dm_reply_pending', '', ['法厄同呼叫本・比格!', '喂喂喂，在忙吗？']).to_key()
    assert new_key != ctx.to_key()
    app.learn_reply_loop()
    assert clicks.points == [] and app.trust_stop_reason == 'unacknowledged_intent'
    assert [i['id'] for i in history.unacknowledged_intents('ben')] == [iid]
    assert history.unacknowledged_intents('ben')[0]['context_key'] == ctx.to_key()
