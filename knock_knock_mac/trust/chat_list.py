"""knock knock 会话 tab 左侧列表的日程读取器（纯 python，无 OD/cv2/numpy）。

**标定来源**：2026-11-27 本机 PlayCover 实拍帧 OCR（tests/fixtures/live_chat_tab_ocr.json
等三个 fixture）。实测：行 = 名字行 + 下方 33~35px 的预览行；已有约会的预览以
「[待办]」开头；列表底栏是「日常信息」；联系人 tab 有「剩余邀约N/3」而会话 tab 没有。

**能力上限（失败关闭）**：
- 单帧只能读**当前可见行**。列表可能可滚动，可见行读不到 Ben 约会 ≠ 没有 Ben 约会；
  完整性证据由 trust.list_scan 的双向移动扫描给出。
- 约会的日期/时间文字在列表里**看不到**（来源未知，需要更多实拍），
  所以 entry 的 date_text/time_text 恒空 => appointment_key 构造不出 =>
  身份不明，不能续跑/出行。这是设计意图。
"""
from __future__ import annotations

from typing import Sequence

from .decisions import OcrItem, ScheduleEntry, ScheduleObservation
from .textnorm import contains

# 行距标定：预览行在名字行下方 20~55px（实测 33~35px，留 OCR 抖动余量）；
# 预览行比名字行略靠右（实测 dx 55~77），放宽到 150 覆盖长名缩进差异。
PREVIEW_DY_MIN = 20
PREVIEW_DY_MAX = 55
PREVIEW_DX_MAX = 150

# 底栏/标头文字：不是联系人行（归一化后相等或包含即排除）
NON_ROW_TEXTS = ('日常信息', '全部联系人')

# 约会标记：半角/全角括号变体
TODO_MARKERS = ('[待办]', '【待办】')
# 已完成约会标记（实机 2026-11-28 观察：[已办]繁星之下 等）—— 仅证据日志用，绝不是条目
DONE_MARKERS = ('[已办]', '【已办】')


def parse_chat_rows(
    items: Sequence[OcrItem],
    list_area: tuple[int, int, int, int],
    title_area: tuple[int, int, int, int],
    title_keyword: str = 'knock knock',
    remain_keyword: str = '剩余邀约',
) -> list[tuple[str, str]] | None:
    """把全帧 OCR 项解析成会话 tab 可见行；不是会话 tab 返回 None（失败关闭）。

    返回行为 (名字文字, 预览文字)，按 y 顺序；没有预览行的预览为 ''。
    判据（全部满足才是会话 tab）：
    1. title_area 内有含 title_keyword 的项（大小写不敏感）；
    2. 全帧任何位置都没有 remain_keyword（有 = 联系人 tab）；
    3. list_area 里至少能组成一行。
    """
    x1t, y1t, x2t, y2t = title_area
    title_seen = any(
        title_keyword.lower() in item.text.lower()
        and x1t <= item.x <= x2t and y1t <= item.y <= y2t
        for item in items
    )
    if not title_seen:
        return None
    if any(contains(item.text, remain_keyword) for item in items):
        return None

    x1, y1, x2, y2 = list_area
    row_items = [
        item for item in items
        if x1 <= item.x <= x2 and y1 <= item.y <= y2
        and not any(contains(item.text, skip) for skip in NON_ROW_TEXTS)
        and item.text.strip() != ''
    ]
    if len(row_items) == 0:
        return None

    # 贪心组行：按 y 排序；落在上一行名字下方 20~55px 且 |dx|<=150 的是它的预览，
    # 否则开新行。（输入顺序无关，乱序输入同样结果。）
    ordered = sorted(row_items, key=lambda it: it.y)
    rows: list[dict] = []  # {'name': OcrItem, 'preview': OcrItem | None}
    for item in ordered:
        if rows:
            last = rows[-1]
            # 预览只挂在名字行下；已有预览的行不再接第二个预览
            base = last['name']
            dy = item.y - base.y
            dx = abs(item.x - base.x)
            if (last['preview'] is None
                    and PREVIEW_DY_MIN <= dy <= PREVIEW_DY_MAX
                    and dx <= PREVIEW_DX_MAX
                    and item is not base):
                last['preview'] = item
                continue
        rows.append({'name': item, 'preview': None})

    return [
        (
            row['name'].text.strip(),
            row['preview'].text.strip() if row['preview'] is not None else '',
        )
        for row in rows
    ]


def entries_from_rows(rows: Sequence[tuple[str, str]]) -> tuple[ScheduleEntry, ...]:
    """从扫描收集到的 (名字, 预览) 行提取 [待办]/【待办】约会条目。"""
    entries: list[ScheduleEntry] = []
    for name, preview_text in rows:
        text = preview_text.strip()
        marker = next((m for m in TODO_MARKERS if text.startswith(m)), None)
        if marker is None:
            continue
        title = text[len(marker):]
        # 不剥尾部省略号：截断标题不匹配是失败关闭的一部分
        entries.append(ScheduleEntry(
            character=name.strip(),
            title=title,
            time_text='',
            date_text='',
        ))
    return tuple(entries)


def parse_chat_list_schedule(
    items: Sequence[OcrItem],
    list_area: tuple[int, int, int, int],
    title_area: tuple[int, int, int, int],
    title_keyword: str = 'knock knock',
    remain_keyword: str = '剩余邀约',
) -> ScheduleObservation | None:
    """单帧可见行日程观察；不是会话 tab 返回 None（失败关闭）。

    单帧不能证明缺席，所以 empty_confirmed 恒 False；完整性证据由
    trust.list_scan 的双向移动扫描给出。
    """
    rows = parse_chat_rows(items, list_area, title_area, title_keyword, remain_keyword)
    if rows is None:
        return None
    return ScheduleObservation(
        readable=True,
        entries=entries_from_rows(rows),
        empty_confirmed=False,
    )


class ScheduleEntryAccumulator:
    """跨视口累积待办条目：键 (character,title)，首次出现顺序。

    关键保证：之后视口里同一行被边缘裁切（预览空/变化）绝不会删掉
    早前读到的 [待办] 正向证据 —— 累积只加不减。
    """

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], ScheduleEntry] = {}

    def add_rows(self, rows: Sequence[tuple[str, str]]) -> None:
        for entry in entries_from_rows(rows):
            key = (entry.character, entry.title)
            if key not in self._entries:
                self._entries[key] = entry

    @property
    def entries(self) -> tuple[ScheduleEntry, ...]:
        return tuple(self._entries.values())

def done_titles_from_rows(rows: Sequence[tuple[str, str]]) -> tuple[tuple[str, str], ...]:
    """已完成约会（[已办]/【已办】）的 (名字, 标题) —— 只用于证据日志，绝不进 entries。"""
    out: list[tuple[str, str]] = []
    for name, preview_text in rows:
        text = preview_text.strip()
        marker = next((m for m in DONE_MARKERS if text.startswith(m)), None)
        if marker is not None:
            out.append((name.strip(), text[len(marker):]))
    return tuple(out)
