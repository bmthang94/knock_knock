"""chat_list 日程读取器测试：用真实 PlayCover 捕获 fixture（lead 提供，不可编辑）。

纯 python（system python3 可跑）。fixture 是 2026-11-27 实机 OCR 全帧结果。
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from knock_knock_mac.trust.chat_list import parse_chat_list_schedule
from knock_knock_mac.trust.decisions import (
    OcrItem,
    ScheduleState,
    StartAction,
    classify_schedule,
    decide_start,
)
from knock_knock_mac.trust.profiles import BEN
from knock_knock_mac.trust.progress import appointment_key

FIXTURES = Path(__file__).parent / 'fixtures'
# 与 knock_knock_mac/screen.py 的 LIST_AREA/TITLE_AREA 一致（实机标定值）
LIST_AREA = (300, 330, 660, 860)
TITLE_AREA = (330, 110, 700, 200)


def load(name: str) -> list[OcrItem]:
    data = json.loads((FIXTURES / name).read_text(encoding='utf-8'))
    return [OcrItem(it['text'], it['x'], it['y']) for it in data['ocr']]


def parse(items):
    return parse_chat_list_schedule(items, LIST_AREA, TITLE_AREA)


def test_real_chat_tab_one_entry():
    obs = parse(load('live_chat_tab_ocr.json'))
    assert obs is not None
    assert obs.readable is True
    assert obs.empty_confirmed is False  # 可见行读取绝不能证明缺席
    assert len(obs.entries) == 1
    entry = obs.entries[0]
    assert entry.character == '南宫羽'
    assert entry.title == '大富翁南宫羽'
    assert entry.time_text == ''
    assert entry.date_text == ''


def test_real_contacts_tab_is_none():
    assert parse(load('live_contacts_tab_ocr.json')) is None


def test_real_world_is_none():
    assert parse(load('live_world_ocr.json')) is None


def test_classify_real_chat_tab_different_for_ben():
    obs = parse(load('live_chat_tab_ocr.json'))
    state = classify_schedule(BEN, obs)
    assert state == ScheduleState.DIFFERENT
    decision = decide_start(BEN, state, 1, None, False)
    assert decision.action == StartAction.STOP
    assert decision.reason == 'schedule_different'


def test_ben_entry_synthetic_extension():
    # dy 33 会超出 list_area(y2=860)：把 Ben 行放在更高位置（替换丽娜行）
    items = [
        it for it in load('live_chat_tab_ocr.json')
        if it.text not in ('丽娜', '[图片]')
    ]
    items.append(OcrItem('本', 406, 486))
    items.append(OcrItem('[待办]唱针和鱼子酱罐头', 470, 519))  # SYNTHETIC dy=33
    obs = parse(items)
    assert obs is not None
    ben_entries = [
        e for e in obs.entries
        if e.character == '本' and '唱针和鱼子酱罐头' in e.title
    ]
    assert len(ben_entries) == 1
    entry = ben_entries[0]
    # 日期/时间在列表里读不到 => 身份不明 => 不能续跑/出行
    assert entry.date_text == '' and entry.time_text == ''
    assert appointment_key(BEN, entry.date_text, entry.time_text) is None


def test_truncated_preview_no_title_match():
    """截断的预览 '[待办]唱针和鱼…' 不含完整标题 => 不匹配（失败关闭）。"""
    items = [
        it for it in load('live_chat_tab_ocr.json')
        if it.text not in ('丽娜', '[图片]')
    ]
    items.append(OcrItem('本', 406, 486))
    items.append(OcrItem('[待办]唱针和鱼…', 470, 519))  # SYNTHETIC 截断
    obs = parse(items)
    entry = [e for e in obs.entries if e.character == '本'][0]
    assert '唱针和鱼子酱罐头' not in entry.title
    state = classify_schedule(BEN, obs)
    assert state == ScheduleState.DIFFERENT


def test_row_order_shuffled_same_result():
    items = load('live_chat_tab_ocr.json')
    shuffled = list(items)
    random.Random(42).shuffle(shuffled)
    obs1 = parse(items)
    obs2 = parse(shuffled)
    assert obs1 is not None and obs2 is not None
    assert [(e.character, e.title) for e in obs1.entries] == [
        (e.character, e.title) for e in obs2.entries]


def test_midtext_daiban_not_entry():
    """预览中间含'待办'二字但不是标记开头 => 不算约会条目。"""
    items = [
        it for it in load('live_chat_tab_ocr.json')
        if it.text not in ('丽娜', '[图片]')
    ]
    items.append(OcrItem('本', 406, 486))
    items.append(OcrItem('下次待办事情再说', 470, 519))  # SYNTHETIC
    obs = parse(items)
    assert all(e.character != '本' for e in obs.entries)


def test_items_outside_list_area_ignored():
    """list_area 外的[待办]文字不产生条目（右侧面板里也可能有类似文字）。"""
    items = load('live_chat_tab_ocr.json')
    items.append(OcrItem('[待办]唱针和鱼子酱罐头', 1200, 500))  # SYNTHETIC 区域外
    obs = parse(items)
    assert len(obs.entries) == 1
    assert obs.entries[0].character == '南宫羽'


def test_fullwidth_marker_variant():
    """全角括号变体【待办】也认。"""
    items = [
        it for it in load('live_chat_tab_ocr.json')
        if it.text not in ('丽娜', '[图片]')
    ]
    items.append(OcrItem('本', 406, 486))
    items.append(OcrItem('【待办】唱针和鱼子酱罐头', 470, 519))  # SYNTHETIC 变体
    obs = parse(items)
    assert any(e.character == '本' for e in obs.entries)
