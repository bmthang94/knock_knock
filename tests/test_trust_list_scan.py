"""扫表算法测试：方向无关、以移动/重叠/两端证据判断完整性。纯 python。"""
from __future__ import annotations

from knock_knock_mac.trust.list_scan import scan_list


class ViewportList:
    """脚本化列表视口。positive delta 默认向列表尾部移动；reverse=True 反转符号。"""

    def __init__(self, rows, viewport=3, reverse=False, never_moves=False,
                 stall_first_scroll=False, preview_overrides=None):
        self.all_rows = list(rows)
        self.viewport = viewport
        self.reverse = reverse
        self.never_moves = never_moves
        self.stall_first_scroll = stall_first_scroll
        self.preview_overrides = preview_overrides or {}
        self.pos = 0
        self.scroll_calls = []
        self.read_count = 0

    def read(self):
        self.read_count += 1
        out = []
        for name, preview in self.all_rows[self.pos:self.pos + self.viewport]:
            out.append((name, self.preview_overrides.get((self.pos, name), preview)))
        return out

    def scroll(self, delta):
        self.scroll_calls.append(delta)
        if self.never_moves:
            return
        if self.stall_first_scroll and len(self.scroll_calls) == 1:
            return
        movement = -delta if self.reverse else delta
        max_pos = max(0, len(self.all_rows) - self.viewport)
        self.pos = max(0, min(max_pos, self.pos + movement))


def rows(*names):
    return [(name, 'preview-' + name) for name in names]


def names_of(scan_rows):
    return [name for name, _preview in scan_rows]


def test_scan_complete_when_positive_scrolls_down():
    vp = ViewportList(rows('a', 'b', 'c', 'd', 'e', 'f', 'g'), viewport=3)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.complete is True
    assert result.reason == 'complete'
    assert result.moved is True
    assert result.end_a_reached is True and result.end_b_reached is True
    assert names_of(result.rows) == ['a', 'b', 'c', 'd', 'e', 'f', 'g']
    assert result.scrolls <= 14
    assert result.trace


def test_scan_complete_when_scroll_sign_is_reversed():
    # macOS/PlayCover 滚轮符号未验证：'+'先往上（已在顶端不动），'-'再往下扫完。
    vp = ViewportList(rows('a', 'b', 'c', 'd', 'e', 'f', 'g'), viewport=3, reverse=True)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.complete is True
    assert result.reason == 'complete'
    assert names_of(result.rows) == ['a', 'b', 'c', 'd', 'e', 'f', 'g']


def test_single_viewport_list_is_not_complete_without_movement():
    vp = ViewportList(rows('a', 'b'), viewport=5)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.complete is False
    assert result.reason == 'not_moved'
    assert result.moved is False


def test_broken_scroll_never_moves_is_not_complete():
    vp = ViewportList(rows('a', 'b', 'c', 'd', 'e', 'f', 'g'), viewport=3, never_moves=True)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.complete is False
    assert result.reason == 'not_moved'


def test_jump_without_overlap_is_gap():
    vp = ViewportList(rows('a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'), viewport=3)
    result = scan_list(vp.read, vp.scroll, step=4, max_scrolls=14, stable_reads=2)
    assert result.complete is False
    assert result.reason == 'gap'
    assert result.moved is True


def test_budget_exhausted_before_first_end_is_budget():
    vp = ViewportList(rows(*[f'r{i}' for i in range(30)]), viewport=3)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=3, stable_reads=2)
    assert result.complete is False
    assert result.reason == 'budget'
    assert result.scrolls == 3


def test_budget_after_only_one_end_is_one_end():
    # 到第一端需要 4 次滚动（2 次移动 + 2 次稳定）；预算 5 次时反向只走了一步。
    vp = ViewportList(rows('a', 'b', 'c', 'd', 'e', 'f', 'g'), viewport=3)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=5, stable_reads=2)
    assert result.complete is False
    assert result.reason == 'one_end'
    assert result.end_a_reached != result.end_b_reached


def test_initial_read_none_is_unreadable_without_scroll():
    calls = []
    result = scan_list(lambda: None, lambda d: calls.append(d))
    assert result.complete is False
    assert result.reason == 'unreadable'
    assert result.scrolls == 0
    assert calls == []


def test_mid_scan_read_none_is_unreadable():
    vp = ViewportList(rows('a', 'b', 'c', 'd'), viewport=3)
    original_read = vp.read

    def flaky_read():
        if vp.scroll_calls:
            return None
        return original_read()

    result = scan_list(flaky_read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.complete is False
    assert result.reason == 'unreadable'
    assert result.scrolls == 1


def test_allow_scroll_false_blocks_before_any_scroll():
    vp = ViewportList(rows('a', 'b', 'c', 'd'), viewport=3)
    result = scan_list(vp.read, vp.scroll, allow_scroll=lambda: False)
    assert result.complete is False
    assert result.reason == 'blocked'
    assert result.scrolls == 0
    assert vp.scroll_calls == []


def test_rows_union_first_seen_order_and_latest_preview():
    base = rows('x', 'a', 'b', 'c', 'd', 'e')
    # 第一次滚动后 OCR 预览更新；union 保留首次顺序、采用最新预览。
    vp = ViewportList(base, viewport=4)
    original_read = vp.read

    def read_with_updated_preview():
        current = original_read()
        if not vp.scroll_calls:
            return current
        return [(name, 'preview-a-new' if name == 'a' else preview)
                for name, preview in current]

    result = scan_list(read_with_updated_preview, vp.scroll, step=1, max_scrolls=14, stable_reads=2)
    assert result.complete is True
    assert names_of(result.rows) == ['x', 'a', 'b', 'c', 'd', 'e']
    assert dict(result.rows)['a'] == 'preview-a-new'
    assert any('preview updated' in line and 'a' in line for line in result.trace)


def test_duplicate_names_collapse_in_union():
    vp = ViewportList(rows('a', 'a', 'b', 'c', 'd'), viewport=3)
    result = scan_list(vp.read, vp.scroll, step=1, max_scrolls=14, stable_reads=2)
    assert result.complete is True
    assert names_of(result.rows) == ['a', 'b', 'c', 'd']


def test_single_transient_unchanged_read_is_not_an_end():
    # 第一次滚轮没推动、下一次又移动：stable_reads=2 不能把一次抖动当列表末端。
    vp = ViewportList(rows('a', 'b', 'c', 'd', 'e', 'f'), viewport=3,
                      stall_first_scroll=True)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.complete is True
    assert names_of(result.rows) == ['a', 'b', 'c', 'd', 'e', 'f']


# ─── 实机证据回归（2026-11-28 PlayCover 真跑）───

import json as _json
from pathlib import Path as _Path

from knock_knock_mac.trust.chat_list import (
    ScheduleEntryAccumulator,
    parse_chat_rows,
)
from knock_knock_mac.trust.decisions import OcrItem
from knock_knock_mac.trust.list_scan import (
    TRUST_SCAN_MAX_SCROLLS,
    TRUST_SCAN_STEP,
    is_junk_name,
    scan_list,
)

_FIXTURES = _Path(__file__).parent / 'fixtures'
_LIST_AREA = (300, 330, 660, 860)
_TITLE_AREA = (330, 110, 700, 200)


class ScriptedScan:
    """按序回放视口：views[i] 是第 i 次读取（0=initial，之后每次滚动一读）。"""

    def __init__(self, views):
        self.views = [list(v) for v in views]
        self.read_count = 0
        self.scroll_calls: list[int] = []

    def read(self):
        view = self.views[min(self.read_count, len(self.views) - 1)]
        self.read_count += 1
        return list(view)

    def scroll(self, delta):
        self.scroll_calls.append(delta)


def _real_fixture_rows():
    data = _json.loads((_FIXTURES / 'live_chat_tab_ocr.json').read_text(encoding='utf-8'))
    items = [OcrItem(it['text'], it['x'], it['y']) for it in data['ocr']]
    return parse_chat_rows(items, _LIST_AREA, _TITLE_AREA)


def test_pending_entry_survives_later_cutoff_view():
    """DEFECT-1 回归：第一视口（真实 fixture 行）有 南宫羽/[待办]大富翁南宫羽；
    后续 SYNTHETIC 视口里该行被边缘裁切、预览为空。最终条目必须仍有这条待办。"""
    real_rows = _real_fixture_rows()
    assert ('南宫羽', '[待办]大富翁南宫羽') in real_rows
    cut_view = [('南宫羽', ''), ('丽娜', '[图片]'), ('苍角', ''), ('杂项', '')]  # SYNTHETIC 裁切视图
    views = [real_rows, real_rows, real_rows, cut_view, cut_view, cut_view]
    scan = ScriptedScan(views)
    acc = ScheduleEntryAccumulator()
    result = scan_list(scan.read, scan.scroll, on_view=acc.add_rows)
    assert result.complete is True  # 两端稳定 + 移动过 + 签名不同
    titles = {(e.character, e.title) for e in acc.entries}
    assert ('南宫羽', '大富翁南宫羽') in titles


def test_constants_cover_40_rows_with_real_observed_sign():
    """实机观察的符号：正 delta 在顶端是 no-op，负 delta 揭示后面的行。
    40 行列表在新常量预算内必须扫完。"""
    vp = ViewportList(rows(*[f'r{i}' for i in range(40)]), viewport=5, reverse=True)
    result = scan_list(
        vp.read, vp.scroll,
        step=TRUST_SCAN_STEP, max_scrolls=TRUST_SCAN_MAX_SCROLLS, stable_reads=2,
    )
    assert result.complete is True
    assert result.first_moving_sign == -1
    assert result.scrolls <= 45
    assert len(result.rows) == 40


def test_first_moving_sign_positive_when_positive_moves():
    vp = ViewportList(rows('a', 'b', 'c', 'd', 'e', 'f', 'g'), viewport=3)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.first_moving_sign == 1


def test_first_moving_sign_zero_when_never_moves():
    vp = ViewportList(rows('a', 'b'), viewport=5, never_moves=True)
    result = scan_list(vp.read, vp.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.first_moving_sign == 0


def test_name_variant_overlap_no_false_gap():
    """克垃蕾→克拉蕾 的 OCR 变体作为相邻视口唯一重叠，不构成 gap。"""
    v0 = [('x', ''), ('克垃蕾', ''), ('y', '')]
    moved = [('克拉蕾', ''), ('z', ''), ('w', '')]  # 唯一重叠是变体名
    views = [v0, v0, v0, moved, moved, moved]
    scan = ScriptedScan(views)
    result = scan_list(scan.read, scan.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.moved is True
    assert result.complete is True, f'变体不应造成 gap: {result.reason}'


def test_junk_only_overlap_is_gap():
    """相邻不同视口只共享 junk 名（[图片]/…开头）不算重叠。"""
    assert is_junk_name('[图片]')
    assert is_junk_name('…别乱跑，我马上来找')
    assert is_junk_name('...continued')
    assert not is_junk_name('南宫羽')
    v0 = [('甲甲', ''), ('[图片]', ''), ('乙乙', '')]
    moved = [('[图片]', ''), ('丙丙', ''), ('丁丁', '')]  # 唯一共享是 junk
    views = [v0, v0, v0, moved, moved, moved]
    scan = ScriptedScan(views)
    result = scan_list(scan.read, scan.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.complete is False
    assert result.reason == 'gap'


def test_junk_excluded_from_signature_stability():
    """只有 junk 行变化的视口不算移动。"""
    v0 = [('a', ''), ('b', ''), ('c', '')]
    noisy = [('a', ''), ('[图片]', ''), ('b', ''), ('c', '')]  # junk 插入但非 junk 签名相同
    views = [v0, noisy, noisy, noisy, noisy, noisy, noisy, noisy]
    scan = ScriptedScan(views)
    result = scan_list(scan.read, scan.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.moved is False
    assert result.reason == 'not_moved'


def test_unreachable_end_never_complete():
    vp = ViewportList(rows(*[f'r{i}' for i in range(200)]), viewport=5, reverse=True)
    result = scan_list(vp.read, vp.scroll, step=TRUST_SCAN_STEP, max_scrolls=10, stable_reads=2)
    assert result.complete is False
    assert result.reason in ('budget', 'one_end')


def test_real_log_replay_20261128():
    """真实日志回放：2026-11-28 08:17 的 15 个视口（budget 14 中途耗尽）。
    断言：移动过、first_moving_sign=-1、待办条目保留、无 false gap、不 complete。"""
    data = _json.loads((_FIXTURES / 'live_chat_scan_trace_20261128.json').read_text(encoding='utf-8'))
    # 除第一视口的真实待办行外，其余行预览为空（日志只有名字）
    views = []
    for i, names in enumerate(data['viewports']):
        view = []
        for name in names:
            if name == '-empty-':
                continue
            preview = ''
            if i == 0 and name == '南宫羽':
                preview = '[待办]大富翁南宫羽'  # 真实 fixture 里该行确有此预览
            view.append((name, preview))
        views.append(view)
    scan = ScriptedScan(views)
    acc = ScheduleEntryAccumulator()
    result = scan_list(scan.read, scan.scroll, step=2, max_scrolls=14, stable_reads=2, on_view=acc.add_rows)
    assert result.moved is True
    assert result.first_moving_sign == -1
    assert result.complete is False
    assert result.reason in ('budget', 'one_end')
    assert result.reason != 'gap', f'真实轨迹不应有 false gap: {result.trace}'
    titles = {(e.character, e.title) for e in acc.entries}
    assert ('南宫羽', '大富翁南宫羽') in titles


# ─── 第二次实机扫描回归（2026-11-28 08:28）───

from knock_knock_mac.trust.chat_list import done_titles_from_rows
from knock_knock_mac.trust.list_scan import TRUST_SCAN_STABLE_READS


def test_junk_single_char_no_preview_not_movement():
    """DEFECT(a) 回归：initial 的 junk '0'（图标 OCR，无预览）在第一次 +scroll 后消失，
    不得算 moved。静止脚本列表 => not_moved，first_moving_sign 0。"""
    v0 = [('0', ''), ('南宫羽', 'x'), ('丽娜', 'y'), ('苍角', 'z')]
    v1 = [('南宫羽', 'x'), ('丽娜', 'y'), ('苍角', 'z')]  # '0' 消失但列表没动
    views = [v0] + [v1] * 8
    scan = ScriptedScan(views)
    result = scan_list(scan.read, scan.scroll, step=3, max_scrolls=45, stable_reads=2)
    assert result.moved is False
    assert result.reason == 'not_moved'
    assert result.first_moving_sign == 0


def test_single_char_name_with_preview_counts():
    """真实单字角色名 哲 有预览 => 算行；它消失构成移动。"""
    v0 = [('哲', '请店长稍等'), ('aaa', 'x')]
    v1 = [('aaa', 'x')]
    views = [v0, v1, v1, v1, v0, v0, v0, v0]
    scan = ScriptedScan(views)
    result = scan_list(scan.read, scan.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.moved is True


def test_ascii_digit_symbol_single_char_never_counts_even_with_preview():
    """纯 ASCII 数字/符号的单字名即使有预览也永远不算行。"""
    v0 = [('0', '有预览也不行'), ('aaa', 'x')]
    v1 = [('aaa', 'x')]
    views = [v0] + [v1] * 8
    scan = ScriptedScan(views)
    result = scan_list(scan.read, scan.scroll, step=2, max_scrolls=14, stable_reads=2)
    assert result.moved is False


def test_scan_constants_are_evidence_calibrated():
    assert TRUST_SCAN_STEP == 4
    assert TRUST_SCAN_MAX_SCROLLS == 70
    assert TRUST_SCAN_STABLE_READS == 2


def test_stop_when_halts_on_target_viewport():
    """stop_when 命中 => 立即停止，reason stopped_on_target，永不 complete，之后零滚动。"""
    v0 = [('a', ''), ('b', '')]
    v1 = [('b', ''), ('c', '')]
    v2 = [('c', ''), ('本', '')]  # Ben 别名出现
    v3 = [('本', ''), ('d', '')]
    views = [v0, v0, v0, v1, v2, v3, v3, v3]
    scan = ScriptedScan(views)
    seen = []

    def stop_when(rows):
        seen.append([n for n, _ in rows])
        return any(n == '本' for n, _ in rows)

    result = scan_list(scan.read, scan.scroll, step=2, max_scrolls=45, stable_reads=2,
                       stop_when=stop_when)
    assert result.complete is False
    assert result.reason == 'stopped_on_target'
    # 命中后不再滚动：命中视口之后没有更多 read/scroll
    assert scan.read_count == len(seen)
    last = scan.scroll_calls[-1] if scan.scroll_calls else None
    # 命中发生在 v2（第 4 次 read），之后不允许再有滚动
    count_at_hit = seen.index(['c', '本']) + 1
    assert scan.read_count == count_at_hit


def test_stop_when_on_initial_viewport_zero_scrolls():
    v0 = [('本', ''), ('a', '')]
    scan = ScriptedScan([v0, v0, v0])
    result = scan_list(scan.read, scan.scroll, stop_when=lambda rows: any(n == '本' for n, _ in rows))
    assert result.reason == 'stopped_on_target'
    assert result.scrolls == 0
    assert scan.scroll_calls == []


def test_done_marker_recognition_not_entry():
    rows = [
        ('凯撒', '[已办]繁星之下'),
        ('耀嘉音', '【已办】逃跑纪念品'),
        ('南宫羽', '[待办]大富翁南宫羽'),
        ('丽娜', '[图片]'),
    ]
    done = done_titles_from_rows(rows)
    assert ('凯撒', '繁星之下') in done
    assert ('耀嘉音', '逃跑纪念品') in done
    assert len(done) == 2
    # [已办] 绝不是待办条目
    from knock_knock_mac.trust.chat_list import entries_from_rows
    entries = entries_from_rows(rows)
    assert len(entries) == 1
    assert entries[0].character == '南宫羽'


def test_real_log_replay2_20261128():
    """第二次真实扫描回放：46 视口、45 滚动、budget 耗尽 mid-list。
    断言：本 出现、条目为空、无 false gap、永不 complete、first_moving_sign=-1
    （junk '0' 被排除后不再有伪移动）。"""
    data = _json.loads((_FIXTURES / 'live_chat_scan_trace2_20261128.json').read_text(encoding='utf-8'))
    assert any('本' in v for v in data['viewports'])
    views = [[(n, '') for n in v if n != '-empty-'] for v in data['viewports']]
    scan = ScriptedScan(views)
    acc = ScheduleEntryAccumulator()
    result = scan_list(scan.read, scan.scroll, step=3, max_scrolls=45, stable_reads=2,
                       on_view=acc.add_rows)
    assert result.complete is False
    assert result.reason != 'gap', f'真实轨迹不应有 false gap: {[t for t in result.trace]}'
    assert result.first_moving_sign == -1
    assert acc.entries == ()
