"""knock knock 列表的双向有界扫描（纯 python）。

完整性不靠「视口不动」这一个事实：在 macOS/PlayCover 上滚轮符号和生效性都未验证，
不动的视口既可能是列表末端，也可能是滚动根本没生效。只有同时满足：
1. 至少一次读到视口签名变化（确实移动过）；
2. 正向、反向都到达稳定端；
3. 相邻不同视口至少共享一个行名（OCR 噪声容忍，见下）；
4. 两个稳定端签名不同；
5. 滚动预算未耗尽；
才把扫描视为 complete。短列表如果整个放进一个视口，也因无法区分「无滚动必要」
和「滚动坏了」而不 complete —— 失败关闭。

**实机标定（2026-11-28 PlayCover 真跑）**：正 delta 在顶端是 no-op、负 delta
揭示后面的行（每 -2 约走 1~2 行/5 行视口），列表远长于 14 步。所以默认预算
45 步、步长 3。扫描仍不假设符号：先正后反，哪边移动由 first_moving_sign 记录。

**OCR 噪声容忍**：
- junk 行名（'…'/'...'/'[图片]' 开头的消息残段）不进签名/重叠集合，但保留在原始行里；
- 重叠判断用宽松名字相等：归一化（去空白/括号/标点）后相等，或长度>=3 且仅差一个字符
  （覆盖 克垃蕾/克拉蕾、「牧主人/「牧羊人」这类变体）。仅用于重叠判断，保守。
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Callable

Row = tuple[str, str]

# 实机标定常量：步长/预算/稳定读数（2026-11-28 PlayCover 证据）
# 第二次真跑：step3/45 够不到 60+ 会话的列表底部；step4 每步约走 2 行/5-6 行视口，
# 仍保至少 1 个重叠真名；若产生 gap，overlap 规则会报 'gap' 失败关闭。
TRUST_SCAN_STEP = 4
TRUST_SCAN_MAX_SCROLLS = 70
TRUST_SCAN_STABLE_READS = 2

JUNK_PREFIXES = ('…', '...', '[图片]')


def is_junk_name(name: str) -> bool:
    """消息残段/图片占位被 OCR 当成行名：不是真联系人名。"""
    return name.startswith(JUNK_PREFIXES)


def is_junk_row(name: str, preview: str) -> bool:
    """行级 junk 判断（签名/重叠用）。

    - 前缀 junk（…/.../[图片]）；
    - 单字符纯 ASCII 数字/符号永远不算行（'0','X' 等图标 OCR），即使有预览；
    - 其他单字符名只有带非空预览才算行 —— 真实单字角色名（哲）有预览行，
      图标 OCR（'0','D','日'）没有。实机回归 2026-11-28：'0' 消失曾造成伪移动。
    """
    if is_junk_name(name):
        return True
    if len(name) <= 1 and name.isascii() and not name.isalpha():
        # 纯 ASCII 数字/符号（'0' 等图标 OCR）；字母单字（如测试名）不在此列
        return True
    if len(name) == 1 and preview.strip() == '':
        return True
    return False


def _norm_name(name: str) -> str:
    """去空白/括号/标点，只留字母数字（覆盖 「牧主人 vs 「牧羊人」 的括号噪声）。"""
    return ''.join(ch for ch in name if unicodedata.category(ch)[0] in ('L', 'N'))


def names_loose_equal(a: str, b: str) -> bool:
    """宽松行名相等：归一化后相等，或长度>=3 且仅差一个字符（OCR 单字噪声）。"""
    na, nb = _norm_name(a), _norm_name(b)
    if na == nb:
        return True
    if len(na) >= 3 and len(na) == len(nb):
        diff = sum(1 for x, y in zip(na, nb) if x != y)
        return diff == 1
    return False


def sigs_overlap(sig_a: tuple[str, ...], sig_b: tuple[str, ...]) -> bool:
    return any(names_loose_equal(a, b) for a in sig_a for b in sig_b)


@dataclass(frozen=True)
class ScanResult:
    complete: bool
    reason: str
    rows: tuple[Row, ...]
    scrolls: int
    moved: bool
    end_a_reached: bool
    end_b_reached: bool
    trace: tuple[str, ...]
    first_moving_sign: int = 0  # 第一个使视口变化的滚动 delta 符号：+1/-1；从未移动 0


def _sig(rows: list[Row]) -> tuple[str, ...]:
    return tuple(name for name, preview in rows if not is_junk_row(name, preview))


def _raw_names(rows: list[Row]) -> str:
    names = ','.join(name for name, _p in rows)
    return names if names else '-empty-'


def scan_list(
    read: Callable[[], list[Row] | None],
    scroll: Callable[[int], None],
    *,
    step: int = TRUST_SCAN_STEP,
    max_scrolls: int = TRUST_SCAN_MAX_SCROLLS,
    stable_reads: int = TRUST_SCAN_STABLE_READS,
    allow_scroll: Callable[[], bool] = lambda: True,
    on_view: Callable[[list[Row]], None] | None = None,
    stop_when: Callable[[list[Row]], bool] | None = None,
) -> ScanResult:
    """双向扫描列表。read 返回 None = 当前不是可识别列表；scroll 内自行等待。

    `max_scrolls` 是两个方向共享的总预算。`stable_reads` 是滚动后连续读到
    与前一视口相同签名的次数；一次不动的抖动不构成末端。
    `on_view` 对每次读取（含 initial）回调原始行 —— 调用方用它累积
    正向证据（如待办条目），避免被后续裁切视口冲刷。
    `stop_when` 在每次读取（含 initial）后检查；命中即停止，
    reason='stopped_on_target'，永不 complete —— 用于只读查看目标会话，
    命中后不再有任何滚动。
    
    """
    stable_needed = max(1, stable_reads)
    order: list[str] = []
    previews: dict[str, str] = {}
    trace: list[str] = []

    def collect(current_rows: list[Row]) -> None:
        for name, preview in current_rows:
            if name not in previews:
                order.append(name)
                previews[name] = preview
            elif previews[name] != preview:
                previews[name] = preview
                trace.append(f'preview updated: {name}')

    def finish(complete: bool, reason: str, scrolls: int, moved: bool,
               end_a: bool, end_b: bool, sign: int) -> ScanResult:
        return ScanResult(
            complete=complete,
            reason=reason,
            rows=tuple((name, previews[name]) for name in order),
            scrolls=scrolls,
            moved=moved,
            end_a_reached=end_a,
            end_b_reached=end_b,
            trace=tuple(trace),
            first_moving_sign=sign,
        )

    initial = read()
    if initial is None:
        return finish(False, 'unreadable', 0, False, False, False, 0)
    if on_view is not None:
        on_view(list(initial))
    collect(initial)
    previous_sig = _sig(initial)
    previous_display = _raw_names(initial)
    trace.append(f'initial: {previous_display}')
    if stop_when is not None and stop_when(list(initial)):
        trace.append('stopped_on_target: initial viewport')
        return finish(False, 'stopped_on_target', 0, False, False, False, 0)

    scrolls = 0
    moved = False
    gap = False
    budget_exhausted = False
    first_moving_sign = 0
    end_a_reached = False
    end_b_reached = False
    end_a_sig: tuple[str, ...] = ()
    end_b_sig: tuple[str, ...] = ()

    def phase(delta: int, label: str) -> str:
        nonlocal previous_sig, previous_display, scrolls, moved, gap, budget_exhausted, first_moving_sign
        stable = 0
        while scrolls < max_scrolls:
            if not allow_scroll():
                return 'blocked'
            before = previous_sig
            scroll(delta)
            scrolls += 1
            current = read()
            if current is None:
                return 'unreadable'
            if on_view is not None:
                on_view(list(current))
            collect(current)
            current_sig = _sig(current)
            if stop_when is not None and stop_when(list(current)):
                trace.append(f'{label} scroll {delta:+d}: stopped_on_target')
                return 'stopped_on_target' 
            changed = current_sig != before
            if changed:
                if not moved:
                    first_moving_sign = 1 if delta > 0 else -1
                    trace.append(f'first movement sign: {first_moving_sign:+d}')
                moved = True
                if not sigs_overlap(before, current_sig):
                    gap = True
                stable = 0
            else:
                stable += 1
            current_display = _raw_names(current)
            trace.append(f'{label} scroll {delta:+d}: {previous_display} -> {current_display}')
            previous_display = current_display
            previous_sig = current_sig
            if stable >= stable_needed:
                return 'end'
        budget_exhausted = True
        return 'budget'

    status_a = phase(step, 'A')
    if status_a in ('blocked', 'unreadable', 'stopped_on_target'):
        return finish(False, status_a, scrolls, moved, False, False, first_moving_sign)
    if status_a == 'end':
        end_a_reached = True
        end_a_sig = previous_sig

    if not budget_exhausted:
        status_b = phase(-step, 'B')
        if status_b in ('blocked', 'unreadable', 'stopped_on_target'):
            return finish(False, status_b, scrolls, moved, end_a_reached, False, first_moving_sign)
        if status_b == 'end':
            end_b_reached = True
            end_b_sig = previous_sig

    complete = (
        moved
        and end_a_reached
        and end_b_reached
        and not gap
        and not budget_exhausted
        and end_a_sig != end_b_sig
    )
    if complete:
        reason = 'complete'
    elif not moved:
        # 静止视口绝不是完整性证据：可能本来不需要滚，也可能滚动坏了。
        reason = 'not_moved'
    elif gap:
        reason = 'gap'
    elif budget_exhausted:
        # 预算耗尽前已到一端、另一端未确认时，one_end 比 budget 更具体；
        # 连第一端都没确认时保留 budget。
        reason = 'one_end' if end_a_reached != end_b_reached else 'budget'
    elif not end_a_reached or not end_b_reached or end_a_sig != end_b_sig:
        reason = 'one_end'
    else:
        reason = 'budget'

    return finish(complete, reason, scrolls, moved, end_a_reached, end_b_reached, first_moving_sign)
