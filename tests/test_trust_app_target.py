"""目标模式（Ben trust）app 节点接线测试。需要 OD venv。

全部 SYNTHETIC：截图是假的 np 数组、OCR 结果是脚本注入、点击只记录不落实机。
节点方法直接调用（不跑 Operation 引擎）；证明的是节点逻辑/状态流转/零输入保证。
"""
from __future__ import annotations

import dataclasses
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
    pytest.skip('missing_prereq: OD src/test 不存在', allow_module_level=True)

import numpy as np

from one_dragon.base.geometry.point import Point

from knock_knock_mac import screen as sc
from knock_knock_mac.app import KnockKnockApp
from knock_knock_mac.trust.decisions import (
    OcrItem,
    ScheduleEntry,
    ScheduleObservation,
)
from knock_knock_mac.trust.ports import TrustPorts
from knock_knock_mac.trust.profiles import BEN, BEN_LUMINA_SQUARE
from knock_knock_mac.trust.progress import AppointmentRecord, ProgressStore, Stage, appointment_key

from test.conftest import TestContext


@pytest.fixture(autouse=True)
def _non_darwin_platform(monkeypatch, request):
    """本文件既有的联系人扫描夹具按「原 delta」语义写（delta=行数）。联系人页 macOS 缩放
    （每步 ±0.2）有单独的 darwin 测试；其余测试固定成非 darwin 平台，证明非 darwin 不变。"""
    import types

    import knock_knock_mac.app as appmod
    if 'world' in request.node.name:
        return  # 世界入口点击测试依赖真实平台的打开方式，不受联系人滚动缩放影响
    monkeypatch.setattr(appmod, 'sys', types.SimpleNamespace(platform='linux'))

CHECKOUT_ROOT = Path(__file__).parent.parent.resolve()


class FakeConfig:
    """纯内存配置：不进 OD config 目录。"""

    def __init__(self, ben_enabled: bool = True, period: str = '上午') -> None:
        self.daily_invite_limit = 3
        self.max_invite_attempts = 5
        self.continue_after_trust_full = False
        self.ben_trust_enabled = ben_enabled
        self.ben_trust_period = period


class ClickLog:
    def __init__(self) -> None:
        self.points: list[tuple[int, int]] = []

    def __call__(self, point, wait: float = 0.0, pc_alt: bool = False):
        self.points.append((point.x, point.y))
        return True


class Item:
    """脚本 OCR item。"""

    def __init__(self, text: str, x: int, y: int) -> None:
        self.data = text
        self.x = x
        self.y = y
        self.center = Point(x, y)


def make_app(tmp_path, ben_enabled: bool = True, period: str = '上午',
             ocr_items: list[Item] | None = None):
    ctx = TestContext()
    # 插件没注册进测试工厂：run_record/config 都跳过（config 之后整体换成内存假配置）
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
    # 测试上下文默认是 STOP（正确行为）：置 RUNNING 模拟运行中（不 patch 类属性，避免泄漏）
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )
    ctx.run_context._run_state = ApplicationRunContextStateEnum.RUNNING
    app = KnockKnockApp(ctx)
    app.config = FakeConfig(ben_enabled, period)
    app.trust_progress_path = tmp_path / 'trust_progress.json'
    clicks = ClickLog()
    app._click = clicks  # type: ignore
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    app.screenshot = lambda: frame  # type: ignore
    items = ocr_items if ocr_items is not None else []

    def fake_ocr(screen, rect=None):
        if rect is None:
            return list(items)
        return [i for i in items
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr  # type: ignore
    app.handle_init()
    return app, clicks


def contact_items(rows: list[tuple[str, str, int]]) -> list[Item]:
    """rows: (名字, 状态, y) —— 状态行在名字下方 29px。"""
    items: list[Item] = []
    for name, status, y in rows:
        items.append(Item(name, sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + y))
        items.append(Item(status, sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + y + 29))
    items.append(Item('剩余邀约 1/3', sc.REMAIN_AREA.x1 + 10, sc.REMAIN_AREA.y1 + 10))
    return items


def test_module_origin():
    import knock_knock_mac.app as app_mod
    import knock_knock_mac.trust as trust_mod
    assert Path(app_mod.__file__).resolve() == CHECKOUT_ROOT / 'knock_knock_mac' / 'app.py'
    assert Path(trust_mod.__file__).resolve() == CHECKOUT_ROOT / 'knock_knock_mac' / 'trust' / '__init__.py'


def store_of(app) -> ProgressStore:
    return app._trust_store()


# ─── (h) 默认关闭：目标模式不进 ───

def test_disabled_invoke_original_status(tmp_path):
    app, clicks = make_app(tmp_path, ben_enabled=False,
                           ocr_items=[Item('knock knock', sc.TITLE_AREA.x1 + 5, sc.TITLE_AREA.y1 + 5)])
    result = app.invoke_knock_knock()
    assert result.status == '已唤出，停在会话页'
    assert app._trust_profile is None


def test_enabled_invoke_target_status(tmp_path):
    app, _ = make_app(tmp_path, ben_enabled=True,
                      ocr_items=[Item('knock knock', sc.TITLE_AREA.x1 + 5, sc.TITLE_AREA.y1 + 5)])
    result = app.invoke_knock_knock()
    assert result.status == '目标模式'
    assert app._trust_profile is BEN


# ─── (c)(d) 日程核对：读不出/不同 => 零输入停手 ───

def test_schedule_port_none_stops(tmp_path):
    """live 默认：read_schedule port 是 None => UNREADABLE => 停，零输入。"""
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts()  # 全 None
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'schedule_unreadable'
    assert clicks.points == []


def test_schedule_unreadable_two_conflicting(tmp_path):
    app, clicks = make_app(tmp_path)
    entry1 = ScheduleEntry('本', '唱针和鱼子酱罐头', '上午')
    entry2 = ScheduleEntry('本', '唱针和鱼子酱罐头', '下午')
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry1, entry2), False))
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert clicks.points == []


def test_schedule_different_stops(tmp_path):
    app, clicks = make_app(tmp_path)
    entry = ScheduleEntry('安东', '全金属音浪', '上午')
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry,), False))
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'schedule_different'
    assert clicks.points == []


# ─── (a) MATCHING => 需赴约；travel gate 缺失 => 停 ───

def test_matching_resume_then_travel_gate_unavailable(tmp_path):
    app, clicks = make_app(tmp_path)
    entry = ScheduleEntry('本·比格', '唱针和鱼子酱罐头', '上午', date_text='12-01', destination=BEN.destination)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry,), False))
    result = app.target_check_schedule()
    assert result.status == '需赴约'
    # travel_gate 是 None => 停，零输入
    result2 = app.target_travel()
    assert result2.status == '目标停止'
    assert app.trust_stop_reason == 'travel_gate_unavailable'
    assert clicks.points == []


def test_travel_with_gate_calls_transport(tmp_path, monkeypatch):
    app, clicks = make_app(tmp_path)
    entry = ScheduleEntry('本', '唱针和鱼子酱罐头', '下午', date_text='12-01', destination=BEN.destination)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry,), False),
        travel_gate=lambda e: True)
    app.target_check_schedule()
    called = []

    class FakeTransport:
        def __init__(self, ctx, area, place) -> None:
            called.append((area, place))

        def execute(self):
            from one_dragon.base.operation.operation_base import OperationResult
            return OperationResult(True, 'ok')

    monkeypatch.setattr('knock_knock_mac.app.Transport', FakeTransport)
    result = app.target_travel()
    assert result.status == '已到达'
    assert called == [('六分街', '音像店')]


# ─── (b) pending/corrupt store => 停 ───

def test_absent_with_pending_marker_stops(tmp_path):
    app, clicks = make_app(tmp_path)
    store = store_of(app)
    store.mark_invite_unconfirmed(BEN)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (), True))
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert 'possible_prior_invite' in app.trust_stop_reason
    assert clicks.points == []


def test_corrupt_store_progress_unreadable(tmp_path):
    app, clicks = make_app(tmp_path)
    app.trust_progress_path.write_text('[]', encoding='utf-8')
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'progress_unreadable'
    assert clicks.points == []


def test_absent_stops_even_without_pending(tmp_path):
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (), True))
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'schedule_absent'
    assert clicks.points == []


def test_matching_title_without_appointment_identity_preserves_pending(tmp_path):
    app, clicks = make_app(tmp_path)
    store_of(app).mark_invite_unconfirmed(BEN)
    entry = ScheduleEntry('本', BEN.title, '', destination=BEN.destination)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry,), False))

    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'identity_unknown'
    assert app._trust_entry is None and app._trust_key is None
    assert store_of(app).invite_possibly_sent(BEN)
    assert not clicks.points


def test_second_possible_appointment_preserves_pending(tmp_path):
    app, clicks = make_app(tmp_path)
    store_of(app).mark_invite_unconfirmed(BEN)
    entries = (
        ScheduleEntry('本', BEN.title, '上午', date_text='12-01', destination=BEN.destination),
        ScheduleEntry('本', BEN.title + '附录', '上午', date_text='12-02'),
    )
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, entries, False))

    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'schedule_unreadable'
    assert store_of(app).invite_possibly_sent(BEN)
    assert not clicks.points


def test_replacement_appointment_has_its_own_progress_key(tmp_path):
    app, clicks = make_app(tmp_path)
    old_key = appointment_key(BEN, '12-01', '上午')
    store_of(app).put(AppointmentRecord(old_key, BEN.character_id, BEN.event_id, '上午', Stage.COMPLETED, 0))
    old_entry = ScheduleEntry('本', BEN.title, '上午', date_text='12-01', destination=BEN.destination)
    new_entry = ScheduleEntry('本', BEN.title, '上午', date_text='12-02', destination=BEN.destination)
    snapshots = iter((
        ScheduleObservation(True, (old_entry,), False),
        ScheduleObservation(True, (), True),
        ScheduleObservation(True, (new_entry,), False),
    ))
    app.trust_ports = TrustPorts(read_schedule=lambda frame: next(snapshots))

    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'already_completed'
    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'schedule_absent'
    assert app._trust_key is None
    assert app.target_check_schedule().status == '需赴约'
    assert app._trust_key == appointment_key(BEN, '12-02', '上午')
    assert store_of(app).get(old_key).stage == Stage.COMPLETED
    assert not clicks.points


# ─── (e) 目标行遍历 ───

def pick_rows(tmp_path, rows):
    items = contact_items(rows)
    app, clicks = make_app(tmp_path, ocr_items=items)
    return app, clicks


def test_select_row_exact_alias_only(tmp_path):
    """安东/本田/XX本·比格 都不选；忙碌的本不选。"""
    app, _ = pick_rows(tmp_path, [
        ('安东', '在线', 0), ('本田', '在线', 80), ('XX本·比格', '在线', 160),
        ('本', '联络中', 240),
    ])
    rows = app._read_agent_rows(app.screenshot())
    target, _idx = app._select_row(rows)
    assert target is None


def test_select_row_ben_available(tmp_path):
    for name in ('本', '本·比格'):
        app, _ = pick_rows(tmp_path, [(name, '在线', 0)])
        rows = app._read_agent_rows(app.screenshot())
        target, _idx = app._select_row(rows)
        assert target is not None, name


def test_pick_agent_target_status(tmp_path):
    app, _ = pick_rows(tmp_path, [('本', '在线', 0)])
    result = app.pick_agent()
    assert result.status == '目标已选中'


def test_pick_agent_default_status_unchanged(tmp_path):
    """默认模式（非目标）：'已选中' 原状态不变。"""
    app, _ = make_app(tmp_path, ben_enabled=False,
                      ocr_items=contact_items([('安东', '在线', 0)]))
    result = app.pick_agent()
    assert result.status == '已选中'


# ─── (f) 邀约路径 ───

def invite_ready_app(tmp_path, card_name='本', row_name='本'):
    """构造站在 Ben 联系人卡片页的 app（目标已选中），下游闸门端口齐备。"""
    from knock_knock_mac.trust.decisions import ScheduleObservation
    from knock_knock_mac.trust.ports import PeriodButton, PeriodState
    items = contact_items([(row_name, '在线', 0)])
    items.append(Item(card_name, sc.CARD_NAME_AREA.x1 + 50, sc.CARD_NAME_AREA.y1 + 20))
    items.append(Item('邀约', sc.INVITE_BTN_AREA.x1 + 30, sc.INVITE_BTN_AREA.y1 + 30))
    app, clicks = make_app(tmp_path, ocr_items=items)
    app.current_agent = row_name
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (), True),
        period_buttons=lambda frame: [
            PeriodButton('上午', 100, 100, PeriodState.ENABLED),
            PeriodButton('下午', 200, 100, PeriodState.ENABLED),
        ],
    )
    return app, clicks, items


def test_invite_card_conflict_zero_clicks(tmp_path):
    app, clicks, _ = invite_ready_app(tmp_path, card_name='安东')
    result = app.target_click_invite()
    assert result.status == '目标停止'
    assert 'target_unverified' in app.trust_stop_reason
    assert clicks.points == []


def test_invite_quota_zero_stops(tmp_path):
    """实读剩余 0 => 零点击。"""
    app, clicks, items = invite_ready_app(tmp_path)
    # 覆盖 remain 为 0
    items[:] = [i for i in items if '剩余' not in i.data]
    items.append(Item('剩余邀约 0/3', sc.REMAIN_AREA.x1 + 10, sc.REMAIN_AREA.y1 + 10))
    result = app.target_click_invite()
    assert result.status == '目标停止'
    assert clicks.points == []


def test_invite_period_invalid_stops(tmp_path):
    app, clicks, _ = invite_ready_app(tmp_path)
    app.config.ben_trust_period = ''
    result = app.target_click_invite()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'period_not_configured'
    assert clicks.points == []


def test_invite_happy_pending_before_click(tmp_path):
    app, clicks, items = invite_ready_app(tmp_path)
    order = []
    orig_click = clicks.__call__

    def spy(point, wait=0.0, pc_alt=False):
        if store_of(app).invite_possibly_sent(BEN):
            order.append('click_after_pending')
        else:
            order.append('click_before_pending')
        return orig_click(point, wait, pc_alt)

    app._click = spy  # type: ignore
    # 点完邀约后出现 REPLY => 进对话
    def fake_click_then_reply(point, wait=0.0, pc_alt=False):
        spy(point, wait, pc_alt)
        items.append(Item('REPLY', sc.CHAT_AREA.x1 + 50, sc.CHAT_AREA.y1 + 50))
        return True

    app._click = fake_click_then_reply  # type: ignore
    result = app.target_click_invite()
    assert result.status == '目标已进对话'
    assert 'click_after_pending' in order
    assert 'click_before_pending' not in order


def _reply_app(tmp_path, items, bars):
    """构造回复场景的 app：选项条由脚本注入（形状检测本身另有 cv2 一致性测试）。"""
    app, clicks = make_app(tmp_path, ocr_items=items)
    app._find_option_bars = lambda screen: list(bars)  # type: ignore
    return app, clicks


BAR1 = (sc.CHAT_AREA.x1 + 200, sc.CHAT_AREA.y1 + 500, sc.CHAT_AREA.x1 + 800, sc.CHAT_AREA.y1 + 550)
BAR2 = (sc.CHAT_AREA.x1 + 200, sc.CHAT_AREA.y1 + 570, sc.CHAT_AREA.x1 + 800, sc.CHAT_AREA.y1 + 620)


def test_reply_not_evidenced_zero_click(tmp_path):
    """锚点不在任何选项条内 => 停，零点击。"""
    app, clicks = _reply_app(tmp_path, [
        Item('REPLY', sc.CHAT_AREA.x1 + 50, sc.CHAT_AREA.y1 + 50),
    ], [BAR1])
    app.node_retry_times = 99
    result = app.target_choose_reply()
    assert result.status == '目标停止'
    # REPLY 已渲染出选项条但锚点不在 => 事故后新规则：不是可点的步骤
    assert app.trust_stop_reason == 'invite_step_not_evidenced'
    assert clicks.points == []


def test_reply_text_outside_bar_not_counted(tmp_path):
    """锚点文字在普通对话流（不在条内）=> 不算证据。"""
    items = [Item('一起去埃珐的音像店听CD吧？', sc.CHAT_AREA.x1 + 300, sc.CHAT_AREA.y1 + 200)]
    app, clicks = _reply_app(tmp_path, items, [BAR1])
    app.node_retry_times = 99
    result = app.target_choose_reply()
    assert result.status == '目标停止'
    assert clicks.points == []


def test_reply_two_bars_ambiguous(tmp_path):
    items = [
        Item('一起去埃珐的音像店听CD吧？', (BAR1[0] + BAR1[2]) // 2, (BAR1[1] + BAR1[3]) // 2),
        Item('一起去埃珐的音像店听CD吧？', (BAR2[0] + BAR2[2]) // 2, (BAR2[1] + BAR2[3]) // 2),
    ]
    app, clicks = _reply_app(tmp_path, items, [BAR1, BAR2])
    app.node_retry_times = 99
    result = app.target_choose_reply()
    assert result.status == '目标停止'
    assert clicks.points == []


def test_reply_clicked_once_never_reclicked(tmp_path):
    """点过一次后 retry 重入：绝不重点；没验收 => reply_unacknowledged。"""
    cx, cy = (BAR1[0] + BAR1[2]) // 2, (BAR1[1] + BAR1[3]) // 2
    items = [Item('一起去埃珐的音像店听CD吧？', cx, cy)]
    app, clicks = _reply_app(tmp_path, items, [BAR1])
    r1 = app.target_choose_reply()
    assert len(clicks.points) == 1
    assert clicks.points == [(cx, cy)]
    # 重入（时段面板始终不出现）
    app.node_retry_times = 99
    r2 = app.target_choose_reply()
    assert r2.status == '目标停止'
    assert app.trust_stop_reason == 'reply_unacknowledged'
    assert len(clicks.points) == 1  # 全程只点一次


def test_reply_anchor_clicked_bar_center(tmp_path):
    cx, cy = (BAR1[0] + BAR1[2]) // 2, (BAR1[1] + BAR1[3]) // 2
    items = [Item('一起去埃珐的音像店听CD吧？', cx, cy)]
    app, clicks = _reply_app(tmp_path, items, [BAR1])

    def fake_click(point, wait=0.0, pc_alt=False):
        clicks(point, wait, pc_alt)
        items.append(Item('加入日程', sc.CHAT_AREA.x1 + 300, sc.CHAT_AREA.y1 + 100))
        return True

    app._click = fake_click  # type: ignore
    result = app.target_choose_reply()
    assert result.status == '目标选时段'
    assert clicks.points == [(cx, cy)]


def _period_app(tmp_path, buttons):
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts(period_buttons=lambda frame: list(buttons))
    return app, clicks


def test_period_exactly_one_clicked(tmp_path):
    from knock_knock_mac.trust.ports import PeriodButton, PeriodState

    class BtnState:
        """脚本按钮：上午被点后变 SELECTED。"""

        def __init__(self):
            self.am = PeriodButton('上午', 100, 100, PeriodState.ENABLED)
            self.pm = PeriodButton('下午', 200, 100, PeriodState.ENABLED)

        def read(self):
            return [self.am, self.pm]

    state = BtnState()
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts(period_buttons=lambda frame: state.read())
    orig_click = clicks.__call__

    def fake_click(point, wait=0.0, pc_alt=False):
        r = orig_click(point, wait, pc_alt)
        state.am = PeriodButton('上午', 100, 100, PeriodState.SELECTED)
        return r

    app._click = fake_click  # type: ignore
    result = app.target_choose_period()
    assert result.status == '目标加入日程'
    assert clicks.points == [(100, 100)]
    for p in sc.PERIOD_POINTS:
        assert (p.x, p.y) not in clicks.points


def test_period_port_none_zero_click(tmp_path):
    """live 默认：端口 None => 零点击。"""
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts()
    result = app.target_choose_period()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'period_not_evidenced'
    assert clicks.points == []


def test_period_disabled_stops(tmp_path):
    from knock_knock_mac.trust.ports import PeriodButton, PeriodState
    app, clicks = _period_app(tmp_path, [PeriodButton('上午', 100, 100, PeriodState.DISABLED)])
    result = app.target_choose_period()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'period_disabled'
    assert clicks.points == []


def test_period_ambiguous_zero_click(tmp_path):
    from knock_knock_mac.trust.ports import PeriodButton, PeriodState
    app, clicks = _period_app(tmp_path, [
        PeriodButton('上午', 100, 100, PeriodState.ENABLED),
        PeriodButton('上午', 200, 100, PeriodState.ENABLED),
    ])
    result = app.target_choose_period()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'period_not_evidenced'
    assert clicks.points == []


def test_period_unselected_after_click_stops(tmp_path):
    from knock_knock_mac.trust.ports import PeriodButton, PeriodState
    app, clicks = _period_app(tmp_path, [PeriodButton('上午', 100, 100, PeriodState.ENABLED)])
    result = app.target_choose_period()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'period_selected_unverified'
    assert len(clicks.points) == 1  # 点了一次但验收不过，绝不重点


def test_period_already_selected_no_click(tmp_path):
    from knock_knock_mac.trust.ports import PeriodButton, PeriodState
    app, clicks = _period_app(tmp_path, [
        PeriodButton('上午', 100, 100, PeriodState.SELECTED),
        PeriodButton('下午', 200, 100, PeriodState.ENABLED),
    ])
    result = app.target_choose_period()
    assert result.status == '目标加入日程'
    assert clicks.points == []


def test_period_other_selected_stops(tmp_path):
    from knock_knock_mac.trust.ports import PeriodButton, PeriodState
    app, clicks = _period_app(tmp_path, [
        PeriodButton('上午', 100, 100, PeriodState.ENABLED),
        PeriodButton('下午', 200, 100, PeriodState.SELECTED),
    ])
    result = app.target_choose_period()
    assert result.status == '目标停止'
    assert clicks.points == []


def test_add_schedule_verified_no_count_here(tmp_path):
    """加入日程验收通过 => '目标已加入'，但计数不在这步（留给核对邀约结果）。"""
    y = int(sc.CHAT_AREA.y1 + sc.CHAT_AREA.height * 0.5)
    items = [
        Item('加入日程', sc.CHAT_AREA.x1 + 300, y),
        Item('[待办]', sc.CHAT_AREA.x1 + 100, sc.CHAT_AREA.y1 + 100),
        Item('唱针和鱼子酱罐头', sc.CHAT_AREA.x1 + 200, sc.CHAT_AREA.y1 + 150),
    ]
    app, clicks = make_app(tmp_path, ocr_items=items)
    app._trust_period_verified = True

    def fake_click(point, wait=0.0, pc_alt=False):
        clicks(point, wait, pc_alt)
        items[:] = [i for i in items if i.data != '加入日程']
        return True

    app._click = fake_click  # type: ignore
    result = app.target_add_schedule()
    assert result.status == '目标已加入'
    assert app.invite_done == 0
    assert app.trust_invites_sent == 0


def test_add_schedule_without_period_flag_stops(tmp_path):
    """没有选中验收旗帜 => 零点击停手。"""
    y = int(sc.CHAT_AREA.y1 + sc.CHAT_AREA.height * 0.5)
    items = [Item('加入日程', sc.CHAT_AREA.x1 + 300, y)]
    app, clicks = make_app(tmp_path, ocr_items=items)
    result = app.target_add_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'period_selected_unverified'
    assert clicks.points == []


def test_add_schedule_duplicate_button_zero_click(tmp_path):
    y = int(sc.CHAT_AREA.y1 + sc.CHAT_AREA.height * 0.5)
    items = [
        Item('加入日程', sc.CHAT_AREA.x1 + 300, y),
        Item('确认加入日程', sc.CHAT_AREA.x1 + 500, y + 80),
    ]
    app, clicks = make_app(tmp_path, ocr_items=items)
    app._trust_period_verified = True
    app.node_retry_times = 99
    result = app.target_add_schedule()
    assert result.status == '目标停止'
    assert clicks.points == []


def test_add_schedule_unverified(tmp_path):
    y = int(sc.CHAT_AREA.y1 + sc.CHAT_AREA.height * 0.5)
    items = [Item('加入日程', sc.CHAT_AREA.x1 + 300, y)]
    app, clicks = make_app(tmp_path, ocr_items=items)
    app._trust_period_verified = True
    result = app.target_add_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'schedule_not_verified'
    assert app.invite_done == 0
    assert app.trust_invites_sent == 0


def test_trust_dialog_cancel_only(tmp_path):
    """信赖弹窗 => 只点取消，绝不确认（即使 continue_after_trust_full=True）。"""
    app, clicks, items = invite_ready_app(tmp_path)
    app.config.continue_after_trust_full = True

    def fake_click(point, wait=0.0, pc_alt=False):
        clicks(point, wait, pc_alt)
        if len(clicks.points) == 1:
            items.append(Item('是否继续发起邀约', sc.TRUST_DIALOG_AREA.x1 + 50, sc.TRUST_DIALOG_AREA.y1 + 30))
            items.append(Item('取消', sc.TRUST_DIALOG_AREA.x1 + 100, sc.TRUST_DIALOG_AREA.y1 + 100))
        return True

    app._click = fake_click  # type: ignore
    result = app.target_click_invite()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'trust_dialog'
    # 第二次点击必须是取消按钮区域文字点击，绝不是确认坐标
    assert len(clicks.points) == 2
    assert clicks.points[-1] != (sc.TRUST_CONFIRM_POINT.x, sc.TRUST_CONFIRM_POINT.y)


# ─── (g) 赴约对话节点 ───

def make_encounter_app(tmp_path, monkeypatch, obs_sequence):
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts(
        encounter_regions=None, screen_recognizer=None, advance_point=None,
    )
    store = store_of(app)
    store.put_record_key = None
    # 直接写入身份 key
    from knock_knock_mac.trust.progress import appointment_key
    key = appointment_key(BEN, '12-01', '上午')
    app._trust_key = key
    it = iter(obs_sequence)
    monkeypatch.setattr(
        'knock_knock_mac.app.observe_encounter',
        lambda *a, **k: next(it),
    )
    return app, clicks, key


def unknown_obs():
    from knock_knock_mac.trust.decisions import EncounterObservation, ScreenKind
    return EncounterObservation(
        screen_kind=ScreenKind.UNKNOWN, dialogue_visible=False, options=(),
        terminal_texts=(), trust_increase_seen=False, prompt_texts=())


def test_encounter_unknown_screen_zero_acts(tmp_path, monkeypatch):
    app, clicks, key = make_encounter_app(tmp_path, monkeypatch, [unknown_obs()] * 3)
    result = app.target_encounter()
    assert result.status == '目标停止'
    assert clicks.points == []


def test_encounter_completed_counts_once(tmp_path, monkeypatch):
    from knock_knock_mac.trust.decisions import EncounterObservation, ScreenKind
    terminal = EncounterObservation(
        screen_kind=ScreenKind.TERMINAL, dialogue_visible=False, options=(),
        terminal_texts=('<SYNTHETIC-TERMINAL>',), trust_increase_seen=False, prompt_texts=())
    import dataclasses as dc
    syn = dc.replace(BEN, terminal_anchors=('<SYNTHETIC-TERMINAL>',))
    app, clicks, key = make_encounter_app(tmp_path, monkeypatch, [terminal] * 3)
    app._trust_profile = syn
    result = app.target_encounter()
    assert result.status == '赴约完成'
    assert app.trust_completed == 1
    assert app.invite_done == 0
    store = store_of(app)
    assert store.completed_count('ben', 'needle_caviar_can') == 1


# ─── 网络可达性 ───

def test_target_edges_only_from_target_statuses():
    """目标节点的入边只能来自目标状态/目标节点或允许的既有节点。"""
    edges = []
    for name in dir(KnockKnockApp):
        func = getattr(KnockKnockApp, name, None)
        edge_list = getattr(func, 'operation_edge_annotation', None)
        node = getattr(func, 'operation_node_annotation', None)
        if edge_list and node:
            for edge in edge_list:
                edges.append((node.cn, edge.node_from_name, edge.status))
    target_nodes = {cn for cn, _, _ in edges if cn.startswith('目标-')}
    assert len(target_nodes) >= 6
    allowed_from = {'唤出 knock knock', '挑选代理人', '目标已选中'} | target_nodes
    for cn, from_name, status in edges:
        if cn in target_nodes:
            if from_name == '传送到录像店':
                assert (cn, status) in {('目标-核对日程', '目标模式'), ('目标-结束', '目标停止')}
                continue
            assert (from_name in allowed_from or (from_name or '').startswith('目标-')), \
                f'{cn} <- {from_name}/{status}'


# ─── 重复行 / 邀约按钮 / 核对邀约结果 / 暂停停止 ───


def test_select_row_duplicate_stops(tmp_path):
    for rows in (
        [('本', '在线', 0), ('本', '联络中', 80)],
        [('本', '在线', 0), ('本·比格', '在线', 80)],
    ):
        app, clicks = make_app(tmp_path, ocr_items=contact_items(rows))
        result = app.pick_agent()
        assert result.status == '目标停止', rows
        assert app.trust_stop_reason == 'duplicate_target_rows'
        assert clicks.points == []


def test_invite_button_not_evidenced(tmp_path):
    """按钮区没有/多条邀约文字 => 零点击。类似文字（剩余邀约计数）不算。"""
    app, clicks, items = invite_ready_app(tmp_path)
    items[:] = [i for i in items if i.data != '邀约']
    result = app.target_click_invite()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'invite_button_not_evidenced'
    assert clicks.points == []


def test_invite_gates_unavailable(tmp_path):
    """下游端口缺失 => 绝不开始不可逆私信。"""
    app, clicks, items = invite_ready_app(tmp_path)
    app.trust_ports = TrustPorts()  # 全 None
    result = app.target_click_invite()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'invite_gates_unavailable'
    assert clicks.points == []


def _reconcile_app(tmp_path, entries):
    from knock_knock_mac.trust.decisions import ScheduleObservation
    nav = []
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts(
        open_schedule=lambda: nav.append(1) or True,
        read_schedule=lambda frame: ScheduleObservation(True, tuple(entries), False),
    )
    return app, clicks, nav


def test_reconcile_counts_once(tmp_path):
    entry = ScheduleEntry('本', '唱针和鱼子酱罐头', '上午', date_text='12-01', destination=BEN.destination)
    app, clicks, nav = _reconcile_app(tmp_path, [entry])
    r = app.target_reconcile()
    assert r.status == '目标停止'  # travel_gate None => invited_not_due
    assert app.trust_stop_reason == 'invited_not_due'
    assert app.invite_done == 1
    assert app.trust_invites_sent == 1
    assert nav == [1]
    assert clicks.points == []  # 本节点自身零点击
    # 重复核对同 key 不加
    r2 = app.target_reconcile()
    assert app.invite_done == 1
    assert app.trust_invites_sent == 1


def test_reconcile_due_goes_travel(tmp_path):
    entry = ScheduleEntry('本', '唱针和鱼子酱罐头', '上午', date_text='12-01', destination=BEN.destination)
    app, clicks, nav = _reconcile_app(tmp_path, [entry])
    app.trust_ports.travel_gate = lambda e: True
    r = app.target_reconcile()
    assert r.status == '需赴约'


def test_reconcile_wrong_time(tmp_path):
    entry = ScheduleEntry('本', '唱针和鱼子酱罐头', '下午', date_text='12-01', destination=BEN.destination)
    app, clicks, nav = _reconcile_app(tmp_path, [entry])
    r = app.target_reconcile()
    assert app.trust_stop_reason == 'reconcile_wrong_time'
    assert app.invite_done == 0


def test_reconcile_ambiguous_and_identity(tmp_path):
    e1 = ScheduleEntry('本', '唱针和鱼子酱罐头', '上午', date_text='12-01', destination=BEN.destination)
    e2 = ScheduleEntry('本·比格', '唱针和鱼子酱罐头', '上午', date_text='12-01', destination=BEN.destination)
    app, _, _ = _reconcile_app(tmp_path, [e1, e2])
    app.target_reconcile()
    assert app.trust_stop_reason == 'reconcile_ambiguous'
    e3 = ScheduleEntry('本', '唱针和鱼子酱罐头', '', date_text='')
    app2, _, _ = _reconcile_app(tmp_path / 'b', [e3])
    app2.target_reconcile()
    assert app2.trust_stop_reason == 'reconcile_identity_missing'


def test_reconcile_port_none_unreadable(tmp_path):
    app, clicks = make_app(tmp_path)
    app.trust_ports = TrustPorts()
    app.target_reconcile()
    assert app.trust_stop_reason == 'reconcile_unreadable'
    assert clicks.points == []


def test_transport_failure_stops(tmp_path, monkeypatch):
    """Transport 失败 => transport_failed，无重试无补输入。"""
    app, clicks = make_app(tmp_path)
    entry = ScheduleEntry('本', '唱针和鱼子酱罐头', '下午', date_text='12-01', destination=BEN.destination)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry,), False),
        travel_gate=lambda e: True)
    app.target_check_schedule()
    from one_dragon.base.operation.operation_base import OperationResult

    class FakeTransport:
        def __init__(self, ctx, area, place):
            pass

        def execute(self):
            return OperationResult(False, 'fail')

    monkeypatch.setattr('knock_knock_mac.app.Transport', FakeTransport)
    r = app.target_travel()
    assert r.status == '目标停止'
    assert app.trust_stop_reason == 'transport_failed'


def test_transport_result_without_success_fails_closed(tmp_path, monkeypatch):
    """返回对象没有 .success => 绝不当成功。"""
    app, clicks = make_app(tmp_path)
    entry = ScheduleEntry('本', '唱针和鱼子酱罐头', '下午', date_text='12-01', destination=BEN.destination)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry,), False),
        travel_gate=lambda e: True)
    app.target_check_schedule()

    class FakeTransport:
        def __init__(self, ctx, area, place):
            pass

        def execute(self):
            return object()

    monkeypatch.setattr('knock_knock_mac.app.Transport', FakeTransport)
    r = app.target_travel()
    assert r.status == '目标停止'
    assert app.trust_stop_reason == 'transport_failed'


def test_pause_stop_zero_input_all_nodes(tmp_path):
    """暂停/停止时每个目标节点零输入。"""
    import knock_knock_mac.app as app_mod

    nodes = ['target_check_schedule', 'target_travel', 'target_encounter',
             'target_click_invite', 'target_choose_reply', 'target_choose_period',
             'target_add_schedule', 'target_reconcile']
    for node in nodes:
        sub = tmp_path / node
        sub.mkdir()
        app, clicks = make_app(sub)
        from one_dragon.base.operation.application.application_run_context import (
            ApplicationRunContextStateEnum,
        )
        app.ctx.run_context._run_state = ApplicationRunContextStateEnum.PAUSE
        try:
            result = getattr(app, node)()
            assert result.status == '目标停止', node
            assert app.trust_stop_reason == 'paused_or_stopped', node
            assert clicks.points == [], node
        finally:
            app.ctx.run_context._run_state = ApplicationRunContextStateEnum.RUNNING


def test_terminal_statuses_reach_target_end_not_legacy():
    """所有目标终态只到「目标-结束」，绝不到 legacy「结束」（它会点关闭/取消）。"""
    edges = []
    for name in dir(KnockKnockApp):
        func = getattr(KnockKnockApp, name, None)
        node = getattr(func, 'operation_node_annotation', None)
        if node is None:
            continue
        for edge in getattr(func, 'operation_edge_annotation', []):
            edges.append((node.cn, edge.node_from_name, edge.status))
    legacy_finish = [(fn, st) for cn, fn, st in edges if cn == '结束']
    assert not any((fn or '').startswith('目标-') or (st or '').startswith('目标')
                   for fn, st in legacy_finish), legacy_finish
    target_end = [(fn, st) for cn, fn, st in edges if cn == '目标-结束']
    assert any(st == '目标停止' for _fn, st in target_end)
    assert any(st == '赴约完成' for _fn, st in target_end)
    # 需邀约不再流向 legacy 清理过期邀约
    clear = [(fn, st) for cn, fn, st in edges if cn == '清理过期邀约']
    assert not any((fn or '').startswith('目标-') for fn, st in clear)


# ─── 真实 fixture 驱动的默认日程读取器 ───

FIXTURE_DIR = Path(__file__).parent / 'fixtures'


def _fixture_items(name: str) -> list[Item]:
    import json
    data = json.loads((FIXTURE_DIR / name).read_text(encoding='utf-8'))
    return [Item(it['text'], it['x'], it['y']) for it in data['ocr']]


def test_default_ports_reader_set_rest_none(tmp_path):
    """新 app 的默认端口：read_schedule 已接线，其余全 None（失败关闭）。"""
    app, _ = make_app(tmp_path)
    ports = app.trust_ports
    assert ports.read_schedule is not None
    assert ports.period_buttons is None
    assert ports.screen_recognizer is None
    assert ports.encounter_regions is None
    assert ports.advance_point is None
    assert ports.travel_gate is None
    assert ports.open_schedule is None


def test_check_schedule_real_chat_tab_unreadable_zero_click(tmp_path):
    """接手模式不使用会话中的待办条目。"""
    app, clicks = make_app(tmp_path, ocr_items=_fixture_items('live_chat_tab_ocr.json'))
    # 不传 trust_ports => 用默认真实读取器
    app._trust_scroll_list = lambda down, wait=0.0: None  # 静止视口扫描，不等待真实 SCROLL_WAIT
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'schedule_unreadable'
    assert clicks.points == []


def test_check_schedule_real_contacts_tab_unreadable_zero_click(tmp_path):
    """真实联系人 tab fixture：不是会话 tab => unreadable，零输入。"""
    app, clicks = make_app(tmp_path, ocr_items=_fixture_items('live_contacts_tab_ocr.json'))
    app._trust_scroll_list = lambda down, wait=0.0: None  # 静止视口扫描，不等待真实 SCROLL_WAIT
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'schedule_unreadable'
    assert clicks.points == []


def test_check_schedule_real_world_unreadable_zero_click(tmp_path):
    """真实大世界 fixture：不是 knock knock 界面 => unreadable，零输入。"""
    app, clicks = make_app(tmp_path, ocr_items=_fixture_items('live_world_ocr.json'))
    app._trust_scroll_list = lambda down, wait=0.0: None  # 静止视口扫描，不等待真实 SCROLL_WAIT
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'schedule_unreadable'
    assert clicks.points == []


# ─── 双向扫描日程列表（真实 fixture 第一页 + SYNTHETIC 后续页）───

class ScriptedChatPages:
    """脚本化聊天列表分页。positive delta 表示向列表尾部滚动。

    第一页可以使用真实 fixture；后续页是 SYNTHETIC（真实多页滚动捕获不存在）。
    """

    def __init__(self, row_sequence, viewport=5, use_real_first_page=True, moves=True,
                 reverse=False):
        self.row_sequence = list(row_sequence)
        self.viewport = viewport
        self.use_real_first_page = use_real_first_page
        self.moves = moves
        self.reverse = reverse  # True = 实机观察符号：正 delta 顶端 no-op、负 delta 向列表尾部
        self.pos = 0
        self.scroll_calls: list[int] = []

    def current_items(self) -> list[Item]:
        if self.pos == 0 and self.use_real_first_page:
            return _fixture_items('live_chat_tab_ocr.json')
        return self._synthetic_page_items()

    def _synthetic_page_items(self) -> list[Item]:
        # SYNTHETIC page geometry：沿用真实行坐标模板（名字行 y + 预览行 dy≈34）。
        # 最后一行 y=848 的预览会落在 LIST_AREA 外，和真实 fixture 的末行一致。
        items = [Item('knock knock', 458, 155), Item('日常信息', 373, 893)]
        row_y = [363, 486, 607, 729, 848]
        visible = self.row_sequence[self.pos:self.pos + self.viewport]
        for idx, (name, preview) in enumerate(visible):
            y = row_y[idx]
            items.append(Item(name, 416, y))
            if preview:
                items.append(Item(preview, 470, y + 34))
        return items

    def scroll(self, delta: int, wait: float = 0.0) -> None:
        self.scroll_calls.append(delta)
        if not self.moves:
            return
        max_pos = max(0, len(self.row_sequence) - self.viewport)
        movement = -delta if self.reverse else delta
        self.pos = max(0, min(max_pos, self.pos + movement))


def install_chat_pages(app, pages: ScriptedChatPages) -> None:
    def fake_ocr(screen, rect=None):
        items = pages.current_items()
        if rect is None:
            return list(items)
        return [i for i in items
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr  # type: ignore
    app._trust_scroll_list = pages.scroll  # type: ignore


def ben_scan_rows() -> list[tuple[str, str]]:
    # 前 5 行对应真实 fixture 的可见列表；后面是 SYNTHETIC 延伸行。
    return [
        ('南宫羽', '[待办]大富翁南宫羽'),
        ('丽娜', '[图片]'),
        ('苍角', '下次再一起玩吧，说好'),
        ('卢西娅', '我知道了，下次我还是'),
        ('克垃蕾', ''),
        ('联系人甲', '普通聊天'),
        ('本', '[待办]唱针和鱼子酱罐头'),  # SYNTHETIC：真实 Ben 约会行未捕获
        ('联系人乙', '普通聊天'),
    ]


def no_pending_scan_rows() -> list[tuple[str, str]]:
    return [
        ('南宫羽', '普通聊天'),
        ('丽娜', '[图片]'),
        ('苍角', '下次再一起玩吧，说好'),
        ('卢西娅', '我知道了，下次我还是'),
        ('克垃蕾', ''),
        ('联系人甲', '普通聊天'),
        ('联系人丙', '普通聊天'),
        ('联系人乙', '普通聊天'),
    ]


def test_chat_scan_finds_ben_on_second_page_without_appointment_identity(tmp_path):
    """第一页真实 fixture、第二页 SYNTHETIC Ben 行：会话预览没有日期/时间。"""
    app, clicks = make_app(tmp_path)
    pages = ScriptedChatPages(ben_scan_rows())
    install_chat_pages(app, pages)

    obs = app._read_chat_schedule(app.screenshot())
    assert obs is not None
    entry = next(e for e in obs.entries if e.character == '本')
    assert entry.title == BEN.title
    assert not entry.date_text and not entry.time_text
    # stop_when 命中 Ben 行 => 恰好一次只读会话查看点击（无邀约路径点击）
    assert clicks.points == [(416, 729)]
    assert len(pages.scroll_calls) <= 45


def test_scan_pause_and_stop_allow_gate_blocks_scrolling(tmp_path):
    """进入节点后才 PAUSE：第一帧已读，但 allow_scroll 在任何滚轮前阻断。"""
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )

    for state in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, clicks = make_app(tmp_path / f'case-{state.name}')
        pages = ScriptedChatPages(ben_scan_rows())
        install_chat_pages(app, pages)
        real_screenshot = app.screenshot

        def pause_after_first_frame(state=state, real_screenshot=real_screenshot):
            frame = real_screenshot()
            app.ctx.run_context._run_state = state
            return frame

        app.screenshot = pause_after_first_frame  # type: ignore
        app._read_chat_schedule(app.screenshot())
        assert pages.scroll_calls == []
        assert clicks.points == []


def test_scan_stationary_scroll_never_confirms_empty_or_absent(tmp_path):
    """滚动不移动（坏滚轮/单视口无法区分）=> complete False；他人的[待办]仍是 DIFFERENT。"""
    app, clicks = make_app(tmp_path)
    pages = ScriptedChatPages(ben_scan_rows(), moves=False)
    install_chat_pages(app, pages)

    obs = app._read_chat_schedule(app.screenshot())
    assert obs is not None
    assert obs.empty_confirmed is False
    assert any(e.character == '南宫羽' for e in obs.entries)

    assert clicks.points == []


def test_chat_scan_complete_without_pending_rows_confirms_empty(tmp_path):
    app, clicks = make_app(tmp_path)
    pages = ScriptedChatPages(no_pending_scan_rows(), use_real_first_page=False)
    install_chat_pages(app, pages)

    obs = app._read_chat_schedule(app.screenshot())
    assert obs == ScheduleObservation(True, (), True)
    assert clicks.points == []
    assert len(pages.scroll_calls) <= 45


def test_scan_pending_row_eroded_by_later_cutoff_still_different(tmp_path):
    """DEFECT-1 app 级回归：实机符号（正 delta 顶端 no-op、负 delta 向尾部）下扫描
    在列表底部结束；底部视口里同名行以空预览再现（边缘裁切/噪声，实机 2026-11-28）。
    latest-wins 的 rows union 会把第一视口的待办预览冲刷掉 => 修复前无条目且扫描
    完整会变 ABSENT/需邀约；修复后累积保留 => schedule_different 停手，输入只有滚动。"""
    rows = [
        ('南宫羽', '[待办]大富翁南宫羽'),
        ('丽娜', '[图片]'),
        ('苍角', '下次再一起玩吧，说好'),
        ('卢西娅', '我知道了，下次我还是'),
        ('克垃蕾', ''),
        ('联系人甲', '普通聊天'),
        ('南宫羽', ''),  # SYNTHETIC：同名行后以空预览再现（实机 2026-11-28 观察）
        ('联系人乙', '普通聊天'),
    ]
    app, clicks = make_app(tmp_path)
    pages = ScriptedChatPages(rows, reverse=True)
    install_chat_pages(app, pages)

    obs = app._read_chat_schedule(app.screenshot())
    assert obs is not None
    assert [(e.character, e.title) for e in obs.entries] == [('南宫羽', '大富翁南宫羽')]
    assert clicks.points == []
    assert len(pages.scroll_calls) <= 45


# ─── stop_when 只读查看 Ben 会话（实机 2026-11-28 第二次扫描证据）───

def test_scan_stops_on_ben_row_clicks_once_readonly(tmp_path, caplog):
    """Ben 别名行在后续视口出现 => 扫描停止，恰好一次点击该行名字中心，
    除滚动外无其他输入；本次扫描不完整。"""
    import logging
    rows = [
        ('南宫羽', '[待办]大富翁南宫羽'),
        ('丽娜', '[图片]'),
        ('苍角', '下次再一起玩吧，说好'),
        ('卢西娅', '我知道了，下次我还是'),
        ('克垃蕾', ''),
        ('联系人甲', '普通聊天'),
        ('本', '普通聊天'),  # SYNTHETIC：实机 08:28 本行无 [待办] 预览
        ('联系人乙', '普通聊天'),
    ]
    app, clicks = make_app(tmp_path)
    pages = ScriptedChatPages(rows)
    install_chat_pages(app, pages)

    with caplog.at_level(logging.INFO):
        obs = app._read_chat_schedule(app.screenshot())

    # 恰好一次点击：本 在 pos3 视口的 idx3 => (416, 729)
    assert clicks.points == [(416, 729)], clicks.points
    # 扫描滚动发生过但预算内
    assert 0 < len(pages.scroll_calls) <= 70
    assert all(abs(d) == 4 for d in pages.scroll_calls)  # 新常量步长 4
    assert obs is not None and not obs.empty_confirmed
    assert any('目标模式Ben会话读取：' in r.message for r in caplog.records)
    # 没有邀约路径点击：唯一的点击就是那一行
    assert app.trust_invites_sent == 0


def test_inspect_dm_pause_blocks_click(tmp_path):
    """点击一刻处于 PAUSE/STOP => _target_click 被拒，零点击。"""
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )
    for state in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, clicks = make_app(tmp_path / f'inspect-{state.name}')
        app._trust_last_items = [type('I', (), {'text': '本', 'x': 416, 'y': 500})()]
        app.ctx.run_context._run_state = state
        app._inspect_target_dm(tuple(BEN.contact_names),
                               (sc.LIST_AREA.x1, sc.LIST_AREA.y1, sc.LIST_AREA.x2, sc.LIST_AREA.y2))
        assert clicks.points == []


def test_duplicate_ben_rows_no_click(tmp_path):
    """视口里两个 '本' 行 => 不唯一，零点击。"""
    rows = [
        ('南宫羽', '普通'),
        ('丽娜', '[图片]'),
        ('苍角', '普通'),
        ('本', '普通一'),  # SYNTHETIC 重名噪声（实机日志确有重名行）：两行同视口
        ('本', '普通二'),
        ('联系人乙', '普通'),
    ]
    app, clicks = make_app(tmp_path)
    pages = ScriptedChatPages(rows, use_real_first_page=False)
    install_chat_pages(app, pages)
    app._read_chat_schedule(app.screenshot())
    assert clicks.points == []


# ─── A. Ben 自己会话的缺席证明 + B. 目标模式联系人扫描寻找（实机 2026-11-28 09:03 证据）───

def _ben_dm_fixture_items() -> list[Item]:
    import json
    data = json.loads((FIXTURE_DIR / 'live_ben_dm_ocr.json').read_text(encoding='utf-8'))
    return [Item(it['text'], it['x'], it['y']) for it in data['ocr']]


def dm_proof_rows() -> list[tuple[str, str]]:
    """无任何 [待办] 行的聊天列表；本 在初始视口可见。"""
    return [
        ('南宫羽', '普通聊天'),
        ('丽娜', '[图片]'),
        ('苍角', '普通'),
        ('本', '有空我就来取！'),  # SYNTHETIC：实机 09:03 本行预览
        ('联系人乙', '普通'),
    ]


def make_dm_proof_app(tmp_path, dm_items, rows=None):
    """chat 扫描在本行停止 -> 点击后 OCR 切到 DM frame 的脚本环境。"""
    app, clicks = make_app(tmp_path)
    pages = ScriptedChatPages(rows if rows is not None else dm_proof_rows(),
                              use_real_first_page=False)
    install_chat_pages(app, pages)
    state = {'dm': False}
    base_ocr = app._ocr_results

    def ocr(screen, rect=None):
        items = list(dm_items) if state['dm'] else pages.current_items()
        if rect is None:
            return items
        return [i for i in items
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = ocr  # type: ignore
    real_click = app._click

    def click_hook(point, wait=0.0, pc_alt=False):
        result = real_click(point, wait, pc_alt)
        state['dm'] = True  # 这个流程里唯一的点击就是本行
        return result

    app._click = click_hook  # type: ignore
    return app, clicks, pages


def test_chat_scan_ben_dm_absence_proof(tmp_path):
    """真实 Ben DM fixture（无约会卡片、有「以上为最新」）+ 扫描无待办 =>
    empty_confirmed True。"""
    app, clicks, pages = make_dm_proof_app(tmp_path, _ben_dm_fixture_items())
    assert app._read_chat_schedule(app.screenshot()) == ScheduleObservation(True, (), True)
    # 唯一输入是本行的只读点击 + 扫描滚动（本在初始视口 => 零滚动）
    assert len(clicks.points) == 1
    assert len(pages.scroll_calls) == 0


def _dm_variant(exclude_end=False, extra_texts=()):
    items = _ben_dm_fixture_items()
    if exclude_end:
        items = [i for i in items if '以上为最新' not in i.data]
    for text in extra_texts:
        items.append(Item(text, 1000, 500))
    return items


def test_ben_dm_with_pending_card_no_proof(tmp_path):
    app, clicks, _ = make_dm_proof_app(
        tmp_path, _dm_variant(extra_texts=('[待办]唱针和鱼子酱罐头',)))
    assert app._read_chat_schedule(app.screenshot()) == ScheduleObservation(True, (), False)


def test_ben_dm_with_view_schedule_button_no_proof(tmp_path):
    app, clicks, _ = make_dm_proof_app(
        tmp_path, _dm_variant(extra_texts=('查看日程',)))
    assert app._read_chat_schedule(app.screenshot()) == ScheduleObservation(True, (), False)


def test_ben_dm_no_end_marker_no_proof(tmp_path):
    """没有「以上为最新」（重读一次也没有）=> 不证明缺席。"""
    app, clicks, _ = make_dm_proof_app(tmp_path, _dm_variant(exclude_end=True))
    assert app._read_chat_schedule(app.screenshot()) == ScheduleObservation(True, (), False)


def test_ben_dm_proof_negated_by_other_pending_row(tmp_path):
    """别人有待办行 => 即使 Ben DM 干净也不 ABSENT（DIFFERENT 停手）。"""
    rows = dm_proof_rows()
    rows[0] = ('南宫羽', '[待办]大富翁南宫羽')
    app, clicks, _ = make_dm_proof_app(tmp_path, _ben_dm_fixture_items(), rows=rows)
    obs = app._read_chat_schedule(app.screenshot())
    assert obs is not None and not obs.empty_confirmed
    assert [(e.character, e.title) for e in obs.entries] == [('南宫羽', '大富翁南宫羽')]


# ─── B. 联系人扫描寻找 ───

class ContactPages:
    """脚本化联系人列表分页。行 = 名字 + 29px 下状态行；reverse=True 为实机符号。"""

    def __init__(self, row_sequence, viewport=5, reverse=True, moves=True):
        self.row_sequence = list(row_sequence)  # (name, status)
        self.viewport = viewport
        self.reverse = reverse
        self.moves = moves
        self.pos = 0
        self.scroll_calls: list[int] = []

    ROW_Y = [360, 480, 600, 720, 840]

    def current_items(self) -> list[Item]:
        items = [Item('剩余邀约 1/3', sc.REMAIN_AREA.x1 + 10, sc.REMAIN_AREA.y1 + 10)]
        visible = self.row_sequence[self.pos:self.pos + self.viewport]
        for idx, (name, status) in enumerate(visible):
            y = self.ROW_Y[idx]
            items.append(Item(name, 400, y))
            if status:
                items.append(Item(status, 400, y + 29))
        return items

    def scroll(self, delta: int, wait: float = 0.0) -> None:
        self.scroll_calls.append(delta)
        if not self.moves:
            return
        max_pos = max(0, len(self.row_sequence) - self.viewport)
        movement = -delta if self.reverse else delta
        self.pos = max(0, min(max_pos, self.pos + movement))


def install_contact_pages(app, pages: ContactPages) -> None:
    def fake_ocr(screen, rect=None):
        items = pages.current_items()
        if rect is None:
            return list(items)
        return [i for i in items
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr  # type: ignore
    app._trust_scroll_list = pages.scroll  # type: ignore


def contact_seek_rows(ben_index=6, ben_status='在线') -> list[tuple[str, str]]:
    rows = [(f'联系人{i}', '在线') for i in range(10)]
    rows[ben_index] = ('本', ben_status)
    return rows


def test_seek_ben_on_later_viewport_one_click(tmp_path):
    """Ben 在后面视口（实机符号：负 delta 向尾部）=> 扫描找到后恰好一次点击其中心。"""
    app, clicks = make_app(tmp_path)
    pages = ContactPages(contact_seek_rows())
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标已选中'
    assert app.current_agent == '本'
    # 本 index6；step4/reverse 下 pos0→pos4，视口 indices4-8，本 idx2 => y=ROW_Y[2]=600
    assert clicks.points == [(400, 600)], clicks.points
    assert 0 < len(pages.scroll_calls) <= 70
    assert all(abs(d) == 4 for d in pages.scroll_calls)


def test_seek_duplicate_ben_rows_no_click(tmp_path):
    rows = contact_seek_rows()
    rows[7] = ('本', '在线')  # 与 index6 同视口
    app, clicks = make_app(tmp_path)
    pages = ContactPages(rows)
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'duplicate_target_rows'
    assert clicks.points == []


def test_seek_busy_ben_no_click(tmp_path):
    app, clicks = make_app(tmp_path)
    pages = ContactPages(contact_seek_rows(ben_status='联络中...'))
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'target_busy'
    assert clicks.points == []


def test_seek_budget_exhausted_not_found_zero_clicks(tmp_path):
    rows = [(f'联系人{i}', '在线') for i in range(200)]  # 没有 Ben，预算到不了底
    app, clicks = make_app(tmp_path)
    pages = ContactPages(rows)
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标停止'
    assert app.trust_stop_reason.startswith('target_contact_not_found:')
    assert clicks.points == []
    assert len(pages.scroll_calls) <= 70


def test_seek_pause_blocks_scrolls_and_click(tmp_path):
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )
    for state in (ApplicationRunContextStateEnum.PAUSE, ApplicationRunContextStateEnum.STOP):
        app, clicks = make_app(tmp_path / f'seek-{state.name}')
        pages = ContactPages(contact_seek_rows())
        install_contact_pages(app, pages)
        real_screenshot = app.screenshot

        def pause_after_first_frame(state=state, real_screenshot=real_screenshot):
            frame = real_screenshot()
            app.ctx.run_context._run_state = state
            return frame

        app.screenshot = pause_after_first_frame  # type: ignore
        result = app.pick_agent()
        assert result.status == '目标停止'
        assert clicks.points == []
        assert pages.scroll_calls == []


def test_seek_then_invite_preflight_stops_with_only_readonly_clicks(tmp_path):
    """直接核对旧邀请节点：联系人选中后，缺少前置端口时不邀请。"""
    app, clicks = make_app(tmp_path)

    # 2) 切到联系人页（真实证据：选择不跨 tab 保留，重新寻找）
    contact_pages = ContactPages(contact_seek_rows())
    install_contact_pages(app, contact_pages)
    r2 = app.target_ensure_on_list()
    assert r2.status == '目标在列表'
    r3 = app.pick_agent()
    assert r3.status == '目标已选中'

    # 3) 邀约 preflight：端口全 None => 停，零邀约点击（补上选中后的卡片 OCR）
    base_ocr = app._ocr_results
    card_item = Item('本', sc.CARD_NAME_AREA.x1 + 50, sc.CARD_NAME_AREA.y1 + 20)

    def ocr_with_card(screen, rect=None):
        items = base_ocr(screen, None) + [card_item]
        if rect is None:
            return items
        return [i for i in items
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = ocr_with_card  # type: ignore
    app.trust_ports = TrustPorts()
    r4 = app.target_click_invite()
    assert r4.status == '目标停止'
    assert app.trust_stop_reason == 'invite_gates_unavailable'

    # 总输入：只选中联系人，没有邀约区点击
    assert len(clicks.points) == 1
    for x, y in clicks.points:
        assert not (sc.INVITE_BTN_AREA.x1 <= x <= sc.INVITE_BTN_AREA.x2
                    and sc.INVITE_BTN_AREA.y1 <= y <= sc.INVITE_BTN_AREA.y2)


# ─── 目标行在视口底边、状态行读不到：bounded nudge（实机 2026-11-28 09:19 证据）───

class NudgeContactPages(ContactPages):
    """底边行无状态的脚本：nudge(-1) 把列表内容向上推 40px/次（实机小步滚动），
    被底栏遮住的状态行因此进入 LIST_AREA 变得可读 —— 遮挡是几何自然结果，
    不是手工删状态行。revealable=False 时状态行永不渲染（模拟始终读不到）。"""

    NUDGE_PIXELS = 40

    def __init__(self, row_sequence, revealable=True, **kw):
        super().__init__(row_sequence, **kw)
        self.revealable = revealable
        self.nudges = 0

    def current_items(self) -> list[Item]:
        items = [Item('剩余邀约 1/3', sc.REMAIN_AREA.x1 + 10, sc.REMAIN_AREA.y1 + 10)]
        offset = self.NUDGE_PIXELS * self.nudges
        visible = self.row_sequence[self.pos:self.pos + self.viewport]
        for idx, (name, status) in enumerate(visible):
            y = self.ROW_Y[idx] - offset
            items.append(Item(name, 400, y))
            if status and (self.revealable or not name.startswith('本')):
                items.append(Item(status, 400, y + 29))
        return items

    def scroll(self, delta: int, wait: float = 0.0) -> None:
        if delta == -1:
            # nudge 小步：只推像素，不换页（计数供断言）
            self.nudges += 1
            self.scroll_calls.append(delta)
            return
        super().scroll(delta, wait)


def nudge_rows() -> list[tuple[str, str]]:
    # 本·比格 在 index0：初始视口底边行（简化：直接放在视口末位 idx4）
    rows = [(f'联系人{i}', '在线') for i in range(8)]
    rows[4] = ('本·比格', '在线')
    return rows


def test_nudge_reveals_available_one_click(tmp_path):
    """(a) 底边行状态读不到，nudge 一次后 reveals 在线 => 恰好一次点击（新位置）。"""
    app, clicks = make_app(tmp_path)
    pages = NudgeContactPages(nudge_rows())
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标已选中'
    assert len(clicks.points) == 1
    assert clicks.points[0][0] == 400
    nudge_scrolls = [d for d in pages.scroll_calls if d == -1]
    assert len(nudge_scrolls) == 1


def test_nudge_reveals_busy_zero_clicks(tmp_path):
    """(b) nudge 后 reveals 联络中 => target_busy，零点击。"""
    app, clicks = make_app(tmp_path)
    pages = NudgeContactPages(nudge_rows(), revealable=True)
    # 联络中变体：把行状态直接改成联络中
    pages.row_sequence[4] = ('本·比格', '联络中...')
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'target_busy'
    assert clicks.points == []


def test_nudge_never_reveals_status_unreadable(tmp_path):
    """(c) 2 次 nudge 后仍读不到 => target_status_unreadable，零点击，恰好 2 次 nudge。"""
    app, clicks = make_app(tmp_path)
    pages = NudgeContactPages(nudge_rows(), revealable=False)
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'target_status_unreadable'
    assert clicks.points == []
    nudge_scrolls = [d for d in pages.scroll_calls if d == -1]
    assert len(nudge_scrolls) == 2


def test_nudge_pause_blocks(tmp_path):
    """(d) nudge 前 PAUSE => 零 nudge 零点击。"""
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )
    app, clicks = make_app(tmp_path)
    pages = NudgeContactPages(nudge_rows())
    install_contact_pages(app, pages)
    # scan 完成后、nudge 前暂停：用 scroll hook 在第一次 nudge 前设置暂停
    real_scroll = pages.scroll

    def scroll_then_pause(delta, wait=0.0):
        if delta == -1:
            app.ctx.run_context._run_state = ApplicationRunContextStateEnum.PAUSE
        real_scroll(delta, wait)

    app._trust_scroll_list = scroll_then_pause  # type: ignore
    result = app.pick_agent()
    assert result.status == '目标停止'
    assert clicks.points == []
    nudge_scrolls = [d for d in pages.scroll_calls if d == -1]
    assert len(nudge_scrolls) <= 1  # 最多一次（阻断点）
    assert len(clicks.points) == 0


def test_real_evidence_bottom_edge_case(tmp_path):
    """(e) 实机帧几何：本·比格 在 y845（底边，无状态行），全部联系人 y892。
    SYNTHETIC 扩展：nudge 后状态行出现 => 选中并点击。"""
    rows = [
        ('安东·伊万诺夫', '在线'),
        ('联系人甲', '在线'),
        ('联系人乙', '在线'),
        ('联系人丙', '在线'),
        ('本·比格', '在线'),  # 视口末位 = 底边（实机 y845 无状态行）
        ('联系人丁', '在线'),
    ]
    app, clicks = make_app(tmp_path)
    pages = NudgeContactPages(rows)
    install_contact_pages(app, pages)
    result = app.pick_agent()
    assert result.status == '目标已选中'
    assert app.current_agent == '本·比格'
    assert len(clicks.points) == 1


# ═══ 事故 2026-11-28 安全闸门：待回复禁输入 / 世界正身份 / 转移确认 ═══

FIXTURES = Path(__file__).parent / 'fixtures'


def load_fixture_items(name: str) -> list[Item]:
    data = json.loads((FIXTURES / name).read_text(encoding='utf-8'))
    return [Item(i['text'], i['x'], i['y']) for i in data['ocr']]


@pytest.mark.parametrize('fixture', [
    'live_hud_schedule_view_ocr.json',
    'live_ben_lumina_square_schedule_ocr.json',
])
def test_selected_real_schedule_binds_observed_ben_route(tmp_path, monkeypatch, fixture):
    items = load_fixture_items(fixture)
    app, clicks = make_app(tmp_path, ocr_items=items)

    def unexpected_input(*args, **kwargs):
        pytest.fail('schedule check must not transport or scroll')

    monkeypatch.setattr('knock_knock_mac.app.Transport', unexpected_input)
    app._trust_scroll_list = unexpected_input
    assert app.transport_to_video_store().status == '目标模式'
    selected = app._read_selected_schedule(app.screenshot()).entries[0]
    assert selected.character == '本'
    assert selected.destination == BEN_LUMINA_SQUARE.destination
    assert app.target_check_schedule().status == '目标停止'
    assert app._trust_profile is BEN_LUMINA_SQUARE
    assert app.trust_stop_reason == 'identity_unknown'
    assert not clicks.points


def test_selected_schedule_does_not_mix_rows(tmp_path):
    items = [item for item in load_fixture_items('live_hud_schedule_view_ocr.json')
             if item.data != '[信赖]猫与狗与邦布与熊']
    items.append(Item('[信赖]' + BEN.title, 1230, 720))
    app, clicks = make_app(tmp_path, ocr_items=items)
    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'schedule_unreadable'
    assert not clicks.points


@pytest.mark.parametrize(('character', 'title', 'area', 'place', 'reason'), [
    ('本', '新约会', '测试街区', '测试地点', 'schedule_event_unsupported'),
    ('安东', BEN_LUMINA_SQUARE.title, '光映广场', '观景看台', 'schedule_different'),
    ('本', BEN_LUMINA_SQUARE.title, '光映广场', '电影院', 'schedule_destination_unverified'),
])
def test_selected_schedule_reads_event_data_before_route_validation(
        tmp_path, character, title, area, place, reason):
    items = load_fixture_items('live_ben_lumina_square_schedule_ocr.json')
    replacements = {
        BEN_LUMINA_SQUARE.title: title,
        '[信赖]' + BEN_LUMINA_SQUARE.title: '[信赖]' + title,
        '和本在光映广场的「观景看台』见面': f'和{character}在{area}的「{place}」见面',
    }
    items = [Item(replacements.get(item.data, item.data), item.x, item.y) for item in items]
    app, clicks = make_app(tmp_path, ocr_items=items)
    assert app._read_selected_schedule(app.screenshot()).entries == (
        ScheduleEntry(character, title, '', destination=(area, place)),
    )
    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == reason
    assert not clicks.points


def test_square_appointment_keeps_pending_and_requires_map_point(tmp_path, monkeypatch):
    app, clicks = make_app(tmp_path)
    store_of(app).mark_invite_unconfirmed(BEN)
    route = BEN_LUMINA_SQUARE
    store_of(app).mark_invite_unconfirmed(route)
    entry = ScheduleEntry('本', route.title, '上午', '12-03', destination=route.destination)
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (entry,), False),
        travel_gate=lambda entry: True,
    )

    def unexpected_transport(*args, **kwargs):
        pytest.fail('no verified Transport point for this route')

    monkeypatch.setattr('knock_knock_mac.app.Transport', unexpected_transport)
    assert app.target_check_schedule().status == '需赴约'
    assert app._trust_profile is route
    assert app._trust_key == appointment_key(route, entry.date_text, entry.time_text)
    assert store_of(app).invite_possibly_sent(BEN)
    assert store_of(app).invite_possibly_sent(route)
    assert app.target_travel().status == '目标停止'
    assert app.trust_stop_reason == 'transport_destination_unverified'
    assert not clicks.points


def test_switching_ben_events_keeps_completed_appointments_separate(tmp_path):
    app, clicks = make_app(tmp_path)
    square = BEN_LUMINA_SQUARE
    square_key = appointment_key(square, '12-03', '上午')
    store_of(app).put(AppointmentRecord(square_key, square.character_id, square.event_id,
                                        '上午', Stage.COMPLETED, 0))
    store_of(app).mark_invite_unconfirmed(square)
    selected = iter((
        ScheduleEntry('本', square.title, '上午', '12-03', destination=square.destination),
        ScheduleEntry('本', BEN.title, '上午', '12-03', destination=BEN.destination),
    ))
    app.trust_ports = TrustPorts(
        read_schedule=lambda frame: ScheduleObservation(True, (next(selected),), False),
    )

    assert app.target_check_schedule().status == '目标停止'
    assert app.trust_stop_reason == 'already_completed'
    assert app._trust_profile is square
    assert store_of(app).invite_possibly_sent(square)
    assert app.target_check_schedule().status == '需赴约'
    assert app._trust_profile is BEN
    assert app._trust_key == appointment_key(BEN, '12-03', '上午')
    assert app._trust_key != square_key
    assert not clicks.points


def app_with_items(tmp_path, items: list[Item]):
    app, clicks = make_app(tmp_path, ocr_items=items)
    return app, clicks


INVITE_FIXTURES = [
    'live_ben_invite_step1_openings_ocr.json',
    'live_ben_invite_step2_phrasing_ocr.json',
    'live_ben_invite_step3_destination_no_target_ocr.json',
    'live_ben_invite_step4_diverted_ocr.json',
]


@pytest.mark.parametrize('fixture', INVITE_FIXTURES)
def test_pending_reply_blocks_start_node(tmp_path, fixture):
    """真实事故帧：开始节点识别到 knock knock 内 REPLY => 停止，零点击。"""
    app, clicks = app_with_items(tmp_path, load_fixture_items(fixture))
    result = app.transport_to_video_store()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'pending_invite_dialogue'
    assert clicks.points == []
    assert (1425, 892) not in clicks.points


@pytest.mark.parametrize('fixture', INVITE_FIXTURES)
def test_pending_reply_blocks_invoke(tmp_path, fixture):
    app, clicks = app_with_items(tmp_path, load_fixture_items(fixture))
    result = app.invoke_knock_knock()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'pending_invite_dialogue'
    assert clicks.points == []


@pytest.mark.parametrize('fixture', INVITE_FIXTURES)
def test_pending_reply_blocks_check_schedule(tmp_path, fixture):
    app, clicks = app_with_items(tmp_path, load_fixture_items(fixture))
    result = app.target_check_schedule()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'pending_invite_dialogue'
    assert clicks.points == []


def test_kk_open_no_pending_skips_transport(tmp_path):
    """knock knock 开着但无 REPLY：跳过 Transport，不停止。"""
    items = [Item('knock knock', 458, 155)]
    app, clicks = app_with_items(tmp_path, items)
    result = app.transport_to_video_store()
    assert result.status != '目标停止'
    assert clicks.points == []


def test_world_not_identified_zero_clicks(tmp_path):
    """世界帧但身份识别失败 => world_not_identified，零点击。"""
    app, clicks = app_with_items(tmp_path, load_fixture_items('live_world_ocr.json'))
    app.config.trust_learn_enabled = True
    app._is_world_screen = lambda screen: False  # type: ignore
    result = app.invoke_knock_knock()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'world_not_identified'
    assert clicks.points == []


def test_world_identified_clicks_once_then_needs_confirmation(tmp_path):
    """正身份 => 恰好一次 '...' 点击；确认不到 knock knock => open_not_confirmed，无第二次点击。"""
    app, clicks = app_with_items(tmp_path, load_fixture_items('live_world_ocr.json'))
    app.config.trust_learn_enabled = True
    app._is_world_screen = lambda screen: True  # type: ignore
    real_sleep(0)
    result = app.invoke_knock_knock()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'open_not_confirmed'
    assert clicks.points == [(1425, 892)]


def test_pending_frame_never_gets_world_click(tmp_path):
    """悬空 DM 帧一直不变（X 关不掉的事故场景）：多少次重入都不发世界入口点击。"""
    app, clicks = app_with_items(tmp_path, load_fixture_items(INVITE_FIXTURES[2]))
    app._is_world_screen = lambda screen: True  # type: ignore
    for _ in range(3):
        result = app.invoke_knock_knock()
        assert result.status == '目标停止'
    assert clicks.points == []


def test_dm_proof_fails_with_reply_text(tmp_path):
    """DM 文本含 REPLY/[回复] => 缺席证明不成立（走真实 _inspect_target_dm 路径）。"""
    assert 'REPLY' in KnockKnockApp.DM_APPOINTMENT_MARKERS
    assert '[回复]' in KnockKnockApp.DM_APPOINTMENT_MARKERS
    # DM 有结尾标记但同时挂着 [回复]（悬空回复）=> 证明失败
    items = [Item('knock knock', 458, 155),
             Item('以上为最新', 900, 500), Item('[回复]', 400, 600)]
    app, clicks = app_with_items(tmp_path, items)
    # 唯一别名行已在视口（模拟 scan 停在本行之后）
    app._trust_last_items = [OcrItem(text='本', x=400, y=300)]
    # 无 REPLY 标签 => 点击放行，然后 DM 文本含 [回复] => 证明 False
    proof = app._inspect_target_dm(BEN.contact_names,
                                   (sc.LIST_AREA.x1, sc.LIST_AREA.y1, sc.LIST_AREA.x2, sc.LIST_AREA.y2))
    assert proof is False


def test_pending_reply_blocks_dm_inspect_click(tmp_path):
    """查看 Ben 会话前一刻有 REPLY 悬空 => 零点击、不证明。"""
    items = [Item('knock knock', 458, 155), Item('REPLY', 854, 725)]
    app, clicks = app_with_items(tmp_path, items)
    app._trust_last_items = [OcrItem(text='本', x=400, y=300)]
    proof = app._inspect_target_dm(BEN.contact_names,
                                   (sc.LIST_AREA.x1, sc.LIST_AREA.y1, sc.LIST_AREA.x2, sc.LIST_AREA.y2))
    assert proof is False
    assert clicks.points == []


def test_reply_node_destination_absent_zero_clicks(tmp_path):
    """step3 真实帧：目的地步无目标锚点 => destination_option_absent，零点击。"""
    items = load_fixture_items('live_ben_invite_step3_destination_no_target_ocr.json')
    app, clicks = app_with_items(tmp_path, items)
    app._find_option_bars = lambda screen: [(700, 700, 1500, 740), (700, 760, 1500, 800)]  # type: ignore
    result = app.target_choose_reply()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'destination_option_absent'
    assert clicks.points == []


@pytest.mark.parametrize('fixture', INVITE_FIXTURES[:2])
def test_reply_node_neutral_steps_not_evidenced(tmp_path, fixture):
    """step1/step2 开场/措辞步：插件绝不自主点击 => invite_step_not_evidenced。"""
    items = load_fixture_items(fixture)
    app, clicks = app_with_items(tmp_path, items)
    app._find_option_bars = lambda screen: [(700, 700, 1500, 740), (700, 760, 1500, 800)]  # type: ignore
    result = app.target_choose_reply()
    assert result.status == '目标停止'
    assert app.trust_stop_reason == 'invite_step_not_evidenced'
    assert clicks.points == []


def test_reply_node_diverted_zero_clicks(tmp_path):
    """step4 跑偏帧：同样绝不点任何选项。"""
    items = load_fixture_items('live_ben_invite_step4_diverted_ocr.json')
    app, clicks = app_with_items(tmp_path, items)
    app._find_option_bars = lambda screen: [(700, 700, 1500, 740), (700, 760, 1500, 800)]  # type: ignore
    result = app.target_choose_reply()
    assert result.status == '目标停止'
    assert clicks.points == []


def real_sleep(_seconds):
    return None


# ═══ 联系人页 macOS 滚轮缩放（HID 单位）：只在 _seek_target_row 里，扫描 + 底边 nudge ═══

def _platform(monkeypatch, name):
    import types

    import knock_knock_mac.app as appmod
    monkeypatch.setattr(appmod, 'sys', types.SimpleNamespace(platform=name))


def _controller_recorded_pages(app, rows):
    """联系人页脚本分页 + 控制器级记录：_trust_scroll_list 原样调用 controller.scroll(down, point)，
    这里把「实际控制器参数」记下来，并把 ±0.2/±4 都当作原来的 4 行一步来换页。"""
    pages = ContactPages(rows)
    install_contact_pages(app, pages)
    del app._trust_scroll_list  # 还原真实的 _trust_scroll_list：断言的是实际 controller 参数
    rec: list[tuple] = []

    def ctl_scroll(down, point):
        rec.append((down, point.x, point.y))
        pages.scroll(4 if down > 0 else -4)
        return True

    app.ctx.controller.scroll = ctl_scroll
    return pages, rec


def test_seek_darwin_scan_sends_one_signed_hid_unit(tmp_path, monkeypatch):
    _platform(monkeypatch, 'darwin')
    app, clicks = make_app(tmp_path)
    pages, rec = _controller_recorded_pages(app, contact_seek_rows())
    result = app.pick_agent()
    assert result.status == '目标已选中'
    assert rec and all(abs(d) == 0.2 for d, _x, _y in rec)
    assert any(d == -0.2 for d, _x, _y in rec) and any(d == 0.2 for d, _x, _y in rec)   # 符号保留
    assert all((x, y) == (sc.LIST_SCROLL_POINT.x, sc.LIST_SCROLL_POINT.y) for _d, x, y in rec)
    assert len(rec) <= 70 and len(clicks.points) == 1


def test_seek_non_darwin_scan_unchanged(tmp_path, monkeypatch):
    _platform(monkeypatch, 'win32')
    app, clicks = make_app(tmp_path)
    pages, rec = _controller_recorded_pages(app, contact_seek_rows())
    assert app.pick_agent().status == '目标已选中'
    assert rec and all(abs(d) == 4 for d, _x, _y in rec)


def _stub_scan_and_rows(monkeypatch, app, first_status, second_status):
    """scan_list 直接返回 stopped_on_target（不滚动）；行读取：第一次状态读不到，nudge 后第二次可读。"""
    import knock_knock_mac.app as appmod
    from knock_knock_mac.app import AgentRow
    from knock_knock_mac.trust.list_scan import ScanResult

    def fake_scan(read, scroll, **kw):
        read()
        return ScanResult(False, 'stopped_on_target', (), 0, False, False, False, (), 0)

    monkeypatch.setattr(appmod, 'scan_list', fake_scan)
    seq = iter([first_status, second_status, second_status])
    app._read_agent_rows = lambda frame: [AgentRow('本', Point(400, 840), next(seq))]
    app._on_contacts_positive = lambda *a, **k: True


@pytest.mark.parametrize('platform,expected', [('darwin', [-0.2]), ('win32', [-1])])
def test_seek_nudge_scale_only_on_darwin(tmp_path, monkeypatch, platform, expected):
    _platform(monkeypatch, platform)
    app, clicks = make_app(tmp_path)
    _stub_scan_and_rows(monkeypatch, app, '', '在线')
    sent: list = []
    app._trust_scroll_list = lambda down, wait=0.0: sent.append(down)  # type: ignore
    row, reason = app._seek_target_row()
    assert reason is None and row is not None
    assert sent == expected                       # 底边 nudge 的符号保留，darwin 单 HID 单位


def test_seek_darwin_paused_sends_no_input(tmp_path, monkeypatch):
    from one_dragon.base.operation.application.application_run_context import (
        ApplicationRunContextStateEnum,
    )
    _platform(monkeypatch, 'darwin')
    app, clicks = make_app(tmp_path)
    pages, rec = _controller_recorded_pages(app, contact_seek_rows())
    app.ctx.run_context._run_state = ApplicationRunContextStateEnum.PAUSE
    row, reason = app._seek_target_row()
    assert rec == [] and clicks.points == []
    # 回调自身也守卫：暂停时直接调用 _seek 内部滚动不会发输入（由 allow_scroll + scroll_cb 双重保证）


def test_generic_trust_scroll_list_passes_value_through(tmp_path):
    app, clicks = make_app(tmp_path)
    calls: list = []
    app.ctx.controller.scroll = lambda down, point: calls.append((down, point))
    app._trust_scroll_list(0.2)
    app._trust_scroll_list(-3)
    assert calls == [(0.2, sc.LIST_SCROLL_POINT), (-3, sc.LIST_SCROLL_POINT)]   # 通用滚动不缩放
