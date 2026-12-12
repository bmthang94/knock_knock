"""默认关闭 = fork main 基线行为一致（节点网络 + 关键节点行为）。

基线用 `git archive HEAD knock_knock_mac` 解到临时目录，
改名 knock_knock_baseline016 导入；与当前包跑同一组脚本化场景对比。
"""
from __future__ import annotations

import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

OD_ROOT = Path(os.environ.get('OD_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac'))
OD_SRC = OD_ROOT / 'src'
OD_TEST = OD_ROOT / 'zzz-od-test'
for p in (str(OD_SRC), str(OD_TEST)):
    if p not in sys.path:
        sys.path.insert(0, p)
if not OD_SRC.is_dir():
    pytest.skip('missing_prereq', allow_module_level=True)

import numpy as np

from one_dragon.base.geometry.point import Point

from test.conftest import TestContext

CHECKOUT = Path(__file__).parent.parent.resolve()


def _extract_baseline(tmp_path: Path) -> Path:
    archive = tmp_path / 'baseline.tar'
    with open(archive, 'wb') as f:
        subprocess.run(
            ['git', 'archive', 'HEAD', 'knock_knock_mac'],
            cwd=CHECKOUT, stdout=f, check=True,
        )
    dest = tmp_path / 'baseline_src'
    dest.mkdir()
    with tarfile.open(archive) as tf:
        tf.extractall(dest, filter='data')
    renamed = dest / 'knock_knock_baseline016'
    (dest / 'knock_knock_mac').rename(renamed)
    return dest


def _network(module) -> tuple[set, set]:
    """节点名集合 + (to, from, status) 边集合。"""
    nodes, edges = set(), set()
    for name in dir(module.KnockKnockApp):
        func = getattr(module.KnockKnockApp, name, None)
        node = getattr(func, 'operation_node_annotation', None)
        if node is None:
            continue
        nodes.add(node.cn)
        for edge in getattr(func, 'operation_edge_annotation', []):
            edges.add((node.cn, edge.node_from_name, edge.status))
    return nodes, edges


def test_network_is_superset(tmp_path):
    """基线的所有节点和边必须原样存在于当前版本（只允许新增目标节点/边）。"""
    dest = _extract_baseline(tmp_path)
    sys.path.insert(0, str(dest))
    try:
        import knock_knock_baseline016.app as baseline_app
        import knock_knock_mac.app as current_app
        base_nodes, base_edges = _network(baseline_app)
        cur_nodes, cur_edges = _network(current_app)
    finally:
        sys.path.remove(str(dest))
    assert base_nodes <= cur_nodes, f'缺失节点 {base_nodes - cur_nodes}'
    missing_edges = base_edges - cur_edges
    assert not missing_edges, f'缺失边 {missing_edges}'
    # 新增的节点只能是目标节点
    added = cur_nodes - base_nodes
    assert all(n.startswith(('目标-', '学习-', '时钟-', '同行-', '信赖任务-')) for n in added), f'非目标/学习/时钟新增节点 {added}'


def _make_app(module, tmp_path, ocr_items):
    ctx = TestContext()
    from one_dragon.base.operation.application.application_run_context import ApplicationRunContextStateEnum
    ctx.run_context._run_state = ApplicationRunContextStateEnum.RUNNING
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
    app = module.KnockKnockApp(ctx)

    class FakeConfig:
        daily_invite_limit = 3
        max_invite_attempts = 5
        continue_after_trust_full = False
        ben_trust_enabled = False
        ben_trust_period = '上午'

    app.config = FakeConfig()
    clicks = []

    def fake_click(point, wait=0.0, pc_alt=False):
        clicks.append((point.x, point.y))
        return True

    app._click = fake_click
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    app.screenshot = lambda: frame

    def fake_ocr(screen, rect=None):
        if rect is None:
            return list(ocr_items)
        return [i for i in ocr_items
                if rect.x1 <= i.x <= rect.x2 and rect.y1 <= i.y <= rect.y2]

    app._ocr_results = fake_ocr
    app.handle_init()
    return app, clicks


class Item:
    def __init__(self, text, x, y):
        self.data = text
        self.x = x
        self.y = y
        self.center = Point(x, y)


def _scenario_results(module, tmp_path):
    """同一组脚本场景下的状态/点击序列。"""
    from knock_knock_mac import screen as sc
    out = {}
    # invoke：已在 knock knock 界面
    items = [Item('knock knock', sc.TITLE_AREA.x1 + 5, sc.TITLE_AREA.y1 + 5)]
    app, clicks = _make_app(module, tmp_path, items)
    result = app.invoke_knock_knock()
    out['invoke'] = (result.status, list(clicks))

    # pick_agent：一个在线安东
    rows = [
        Item('安东', sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + 10),
        Item('在线', sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + 39),
        Item('剩余邀约 1/3', sc.REMAIN_AREA.x1 + 10, sc.REMAIN_AREA.y1 + 10),
    ]
    app, clicks = _make_app(module, tmp_path, rows)
    result = app.pick_agent()
    out['pick_available'] = (result.status, list(clicks))

    # pick_agent：全部忙碌 => 没有可邀约
    rows = [
        Item('安东', sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + 10),
        Item('联络中', sc.LIST_AREA.x1 + 100, sc.LIST_AREA.y1 + 39),
        Item('剩余邀约 1/3', sc.REMAIN_AREA.x1 + 10, sc.REMAIN_AREA.y1 + 10),
    ]
    app, clicks = _make_app(module, tmp_path, rows)
    app._need_scroll_top = False  # 跳过滚顶，脚本画面不变 => 一页到底
    result = app.pick_agent()
    out['pick_none'] = (result.status, list(clicks))

    # finish：不在 knock knock 界面
    app, clicks = _make_app(module, tmp_path, [])
    app.invite_done = 2
    app.trust_full_count = 1
    result = app.finish()
    out['finish'] = (result.status, list(clicks))
    return out


def test_default_behavior_identical(tmp_path):
    dest = _extract_baseline(tmp_path)
    sys.path.insert(0, str(dest))
    try:
        import knock_knock_baseline016.app as baseline_app
        base_result = _scenario_results(baseline_app, tmp_path / 'b')
    finally:
        sys.path.remove(str(dest))
    import knock_knock_mac.app as current_app
    cur_result = _scenario_results(current_app, tmp_path / 'c')
    assert cur_result == base_result, (
        f'行为差异: {[(k, cur_result[k], base_result[k]) for k in cur_result if cur_result[k] != base_result[k]]}'
    )
    # 目标状态绝不出现在默认模式
    assert cur_result['invoke'][0] == '已唤出，停在会话页'
    assert cur_result['pick_available'][0] == '已选中'
