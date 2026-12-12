"""同伴任务画面分类：只根据观察证据分类；证据冲突时 UNKNOWN。"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from enum import Enum

from ..trust.decisions import OcrItem
from ..trust.textnorm import contains, normalize
from .observer import QuestObservation


class QuestScreen(str, Enum):
    """同伴任务能区分的画面身份。"""

    CONTACT_LIST = 'contact_list'
    CARD = 'card'
    INVITE_CONFIRM = 'invite_confirm'
    LOADING = 'loading'
    WORLD_PLAIN = 'world_plain'
    WORLD_COMPANION = 'world_companion'
    WORLD_FREE = 'world_free'
    DIALOGUE = 'dialogue'
    CHOICE = 'choice'
    INTERTITLE = 'intertitle'
    EXIT_PANEL = 'exit_panel'
    EXIT_CONFIRM = 'exit_confirm'
    PAUSE_MENU = 'pause_menu'
    SCHEDULE_LIST = 'schedule_list'
    MAP_GOTO = 'map_goto'
    STORY_SKIP_CONFIRM = 'story_skip_confirm'
    TRUST_REWARDS = 'trust_rewards'
    REWARD_POPUP = 'reward_popup'
    NOTICE_POPUP = 'notice_popup'
    UNKNOWN = 'unknown'


@dataclass(frozen=True)
class ScreenOverlays:
    """不改变画面身份的覆盖层证据。"""

    trust_toast_kind: str | None = None

    def trust_toast(self, kind: str | None = None) -> bool:
        """查询 Trust toast 覆盖层；kind 为空时只问是否存在。"""
        if kind is None:
            return self.trust_toast_kind is not None
        return self.trust_toast_kind == kind


def _joined(items: tuple[OcrItem, ...]) -> str:
    return ''.join(normalize(item.text) for item in items)


_ROW_CENTERS = (466, 555, 650)


def _row_index(y: int) -> int | None:
    for index, center in enumerate(_ROW_CENTERS):
        if abs(y - center) <= 25:
            return index
    return None


def _row_band(y: int) -> bool:
    return _row_index(y) is not None


def _merge_row_fragments(items: tuple[OcrItem, ...]) -> tuple[OcrItem, ...]:
    """合并同一选项行内被 OCR 横向拆开的相邻文字；顺序按 x 坐标，绝不跨行合并。"""
    if len(items) <= 1:
        return items
    ordered = sorted(items, key=lambda item: (item.x, item.y))
    text = ''.join(item.text for item in ordered)
    weights = [max(len(item.text), 1) for item in ordered]
    x = round(sum(item.x * weight for item, weight in zip(ordered, weights)) / sum(weights))
    y = round(sum(item.y for item in ordered) / len(ordered))
    return (OcrItem(text=text, x=x, y=y),)


def _raw_options_on_row(items: tuple[OcrItem, ...], row_y: int) -> tuple[OcrItem, ...]:
    return tuple(
        item for item in items
        if 1420 <= item.x <= 1840 and abs(item.y - row_y) <= 23 and normalize(item.text)
    )


def _row_area_has_text(items: tuple[OcrItem, ...], row_y: int) -> bool:
    """选项按钮附近是否还有任何非空 OCR；用于判断空行是真的不可读，还是有文字漏检。"""
    return any(
        1380 <= item.x <= 1900 and abs(item.y - row_y) <= 25 and normalize(item.text)
        for item in items
    )


def _options_on_row(items: tuple[OcrItem, ...], row_y: int) -> tuple[OcrItem, ...]:
    return _merge_row_fragments(_raw_options_on_row(items, row_y))


def choice_rows_valid(observation: QuestObservation) -> bool:
    """每一行模板都必须落在规定行高；最多允许一行完全不可读，且必须至少一行可读。"""
    rows = tuple(row for row in observation.option_icon_rows if _row_band(row))
    if not rows or len(rows) != len(observation.option_icon_rows):
        return False
    indices = tuple(_row_index(row) for row in sorted(rows))
    if len(set(indices)) != len(indices):
        return False
    # 三行布局是 466/564/662 自上而下连续排列；不允许只有顶部孤立行，
    # 也不允许上+中却缺底部的错位结构。单行 555/650 保留旧的宽容行为。
    if indices[0] == 0 and len(indices) == 1:
        return False
    if any(right - left != 1 for left, right in zip(indices, indices[1:])):
        return False
    if len(indices) > 1 and indices[-1] != len(_ROW_CENTERS) - 1:
        return False
    readable = 0
    unreadable = 0
    for row in rows:
        if len(_options_on_row(observation.items, row)) == 1:
            readable += 1
        elif not _row_area_has_text(observation.items, row):
            unreadable += 1
        else:
            return False
    return readable >= 1 and unreadable <= 1


def choice_options(observation: QuestObservation) -> tuple[OcrItem, ...]:
    """提取有效选项文字；行外文字（店招、HUD、对话）全部忽略。"""
    if not choice_rows_valid(observation):
        return ()
    result: list[OcrItem] = []
    for row in sorted(observation.option_icon_rows):
        result.extend(_options_on_row(observation.items, row))
    return tuple(result)


def _toast_kind(text: str | None) -> str | None:
    if text is None:
        return None
    if contains(text, '信赖度等阶提升'):
        return 'rank_up'
    if contains(text, '信赖度大幅提升'):
        return 'greatly_increased'
    if contains(text, '信赖度提升'):
        return 'increased'
    return None


def _has_right_anchor(items: tuple[OcrItem, ...], anchor: str) -> bool:
    return any(item.x >= 1000 and contains(item.text, anchor) for item in items)


def _is_bottom_dialogue_text(item: OcrItem) -> bool:
    return 830 <= item.y <= 930 and 250 <= item.x <= 1500


def _is_intertitle_text(item: OcrItem) -> bool:
    return 430 <= item.y <= 650 and 300 <= item.x <= 1500


def schedule_trust_entries(items: tuple[OcrItem, ...]) -> list[OcrItem]:
    """提取日程列表里的 Trust 任务条目；只匹配行首信赖标记。"""
    result: list[OcrItem] = []
    for item in items:
        if re.match(r'^\s*[\[【『「]?\s*信赖\s*[\]】』」]', item.text):
            result.append(item)
    return result


def schedule_tab_active(frame: object) -> bool:
    """从画面颜色判断右上“日程”页签是否点亮；无有效图像时返回 False。"""
    import cv2

    shape = getattr(frame, 'shape', None)
    if shape is None or len(shape) != 3 or shape[0] < 110 or shape[1] < 1820:
        return False
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    def score(region: tuple[int, int, int, int]) -> tuple[float, float]:
        x1, y1, x2, y2 = region
        crop = hsv[y1:y2, x1:x2]
        bright = crop[(crop[:, :, 1] > 60) & (crop[:, :, 2] > 80)]
        if len(bright) < 20:
            return 0.0, 0.0
        yellow = ((bright[:, 0] >= 18) & (bright[:, 0] <= 45)).mean()
        return float(bright[:, 2].mean()), float(yellow)

    schedule_brightness, schedule_yellow = score((1570, 25, 1795, 95))
    inactive = [
        score((1035, 25, 1195, 95)),
        score((1300, 25, 1500, 95)),
    ]
    inactive_brightness = max(value[0] for value in inactive)
    return schedule_yellow >= 0.25 and schedule_brightness >= inactive_brightness + 25


def skip_task_name(items: tuple[OcrItem, ...]) -> str | None:
    """从“是否跳过「任务」的剧情”标题中提取任务名。"""
    for item in items:
        if not contains(item.text, '是否跳过') or not contains(item.text, '剧情'):
            continue
        match = re.search(r'是否跳过[「『【\[](.+?)[」』】\]]的?剧情', item.text)
        if match:
            return match.group(1)
        match = re.search(r'是否跳过(.+?)的?剧情', normalize(item.text))
        if match:
            return match.group(1)
    return None


def reward_rows(items: tuple[OcrItem, ...], frame: object | None = None) -> list[dict[str, object]]:
    """提取信赖奖励行；有画面证据时才把无状态文字的候选行标成 claimable。"""
    labels = [item for item in items if normalize(item.text).startswith('提升信赖至')]
    rows: list[dict[str, object]] = []
    for label in sorted(labels, key=lambda item: item.y):
        state_y = label.y + 100
        state = 'unknown'
        if any(contains(item.text, '未完成') and 1180 <= item.x <= 1350 and abs(item.y - state_y) <= 40 for item in items):
            state = 'not_done'
        elif any(contains(item.text, '已领取') and 1180 <= item.x <= 1350 and abs(item.y - state_y) <= 40 for item in items):
            state = 'claimed'
        elif frame is not None and reward_row_claimable(frame, label.y):
            state = 'claimable'
        rows.append({'label': label.text, 'y': label.y, 'state': state})
    return rows


def reward_row_claimable(frame: object, row_y: int) -> bool:
    """检查奖励行右侧是否有暗底亮黄“领取”按钮。"""
    import cv2

    shape = getattr(frame, 'shape', None)
    if shape is None or len(shape) != 3:
        return False
    x1, y1, x2, y2 = 1192, row_y + 53, 1348, row_y + 145
    if x1 < 0 or y1 < 0 or x2 > shape[1] or y2 > shape[0]:
        return False
    hsv = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2HSV)
    yellow = ((hsv[:, :, 0] >= 18) & (hsv[:, :, 0] <= 45) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 130)).sum()
    dark = (hsv[:, :, 2] < 70).sum()
    return int(yellow) >= 250 and int(dark) >= 5000



def notice_body_text(items: tuple[OcrItem, ...]) -> str | None:
    """通知弹窗正文：模态带里居中长句（y 450-620，宽 >= 200），无则 None。"""
    candidates = [
        item for item in items
        if 430 <= item.y <= 600 and 800 <= item.x <= 1120 and len(item.text) >= 10
        and '信赖' not in item.text and not item.text.lstrip().startswith(('[', '【', '「', '『'))
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda item: len(item.text)).text


def notice_confirm_visible(frame: object) -> bool:
    """通知弹窗唯一「确认」按钮的画面证据：实测按钮区 (920,620)-(1030,710) 有足量白色文字像素。"""
    import cv2

    shape = getattr(frame, 'shape', None)
    if shape is None or len(shape) != 3:
        return False
    crop = frame[620:710, 920:1030]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    bright = ((hsv[:, :, 1] < 90) & (hsv[:, :, 2] > 150)).sum()
    return int(bright) >= 100


def held_skip_visible(items: tuple[OcrItem, ...], frame: object = None) -> bool:
    """右上角长按中的「跳过」 pill：OCR 读到 跳过 文本（x >= 1600, y <= 160）。"""
    return any(
        contains(item.text, '跳过') and item.x >= 1600 and item.y <= 160
        for item in items
    )


def story_menu_visible(items: tuple[OcrItem, ...]) -> bool:
    """右上角常态「菜单」 pill：OCR 读到 菜单 文本（x >= 1600, y <= 200）。"""
    return any(
        contains(item.text, '菜单') and item.x >= 1600 and item.y <= 200
        for item in items
    )


def classify(observation: QuestObservation) -> tuple[QuestScreen, ScreenOverlays]:
    """分类一帧。toast 是覆盖层，不参与互斥画面判断。"""
    items = observation.items
    joined = _joined(items)
    overlays = ScreenOverlays(trust_toast_kind=_toast_kind(observation.toast_text))

    contact_header = any('knockknock' in normalize(item.text) for item in items)
    card_anchors = (
        (_has_right_anchor(items, '赴约对象') and _has_right_anchor(items, '开始邀约同行'))
        or (_has_right_anchor(items, '邀约') and _has_right_anchor(items, '密友同行'))
    )
    contact_list = contact_header
    card = contact_header and card_anchors
    invite_confirm = '发出邀约同行' in joined or ('是否向' in joined and '邀约同行' in joined)
    exit_confirm = '是否结束与' in joined and '同行邀约' in joined
    # 自由同行 HUD 左上角偶尔也能 OCR 出很小的“退出同行”。它只是打开面板的入口，
    # 不是面板里的按钮；面板身份必须有 ACCOMPANY LOG/跟随开关这类结构证据。
    exit_panel_structure = any(
        contains(item.text, '代理人是否跟随')
        or 'accompanylog' in normalize(item.text)
        for item in items
    )
    exit_panel = exit_panel_structure
    loading = 'nowloading' in joined or 'bangboonet' in joined

    pause_labels = {
        '更多', '勘域编队', '邮件', '设置', '公告', '成就', '绳网', '仓库', '代理人', '商城', '丽都城募', '调频'
    }
    normalized_pause_labels = {normalize(label) for label in pause_labels}
    bottom_labels = {
        normalize(item.text) for item in items
        if item.y > 1000 and normalize(item.text) in normalized_pause_labels
    }
    pause_menu = len(bottom_labels) >= 6 and normalize('绳网') in bottom_labels

    schedule_tabs = all(any(item.y < 120 and contains(item.text, tab) for item in items) for tab in ('推送', '情报板', '日程'))
    schedule_stop = any(380 <= item.x <= 560 and 880 <= item.y <= 930 and contains(item.text, '停止追踪') for item in items)
    schedule_filter = any(1050 <= item.x <= 1200 and 160 <= item.y <= 240 and contains(item.text, '全部') for item in items)
    schedule_list = schedule_tabs and (schedule_stop or schedule_filter)

    map_goto = (
        any(1650 <= item.x <= 1850 and 820 <= item.y <= 900 and contains(item.text, '前往') for item in items)
        and any(1380 <= item.x <= 1540 and 820 <= item.y <= 900 and contains(item.text, '停止追踪') for item in items)
        and any(160 <= item.y <= 210 and item.x >= 1350 for item in items)
        and not schedule_tabs
    )
    story_skip_confirm = (
        any(450 <= item.y <= 720 and contains(item.text, '是否跳过') and contains(item.text, '剧情') for item in items)
        and any(450 <= item.y <= 720 and contains(item.text, '取消') for item in items)
        and any(450 <= item.y <= 720 and contains(item.text, '确认') for item in items)
    )
    trust_rewards = (
        any(430 <= item.x <= 560 and 175 <= item.y <= 218 and contains(item.text, '信赖奖励') for item in items)
        and any(normalize(item.text).startswith('提升信赖至') for item in items)
    )
    reward_popup = (
        any(880 <= item.x <= 1040 and 340 <= item.y <= 440 and contains(item.text, '获得') for item in items)
        and any(900 <= item.x <= 1060 and 730 <= item.y <= 830 and contains(item.text, '确认') for item in items)
        and not any(contains(item.text, '信赖奖励') for item in items)
    )
    notice_body = notice_body_text(items)
    notice_popup = (
        notice_body is not None
        and observation.continue_arrow is None
        and not contact_header
        and not card_anchors
        and not story_skip_confirm
        and not reward_popup
        and not any(contains(item.text, '取消') for item in items)
        and not any(contains(item.text, '是否') for item in items)
        and not any(880 <= item.x <= 1040 and 340 <= item.y <= 440 and contains(item.text, '获得') for item in items)
        # The companion HUD rules out a modal; world signs can resemble its text.
        and not observation.hud_accompany
    )

    if loading:
        # Ignore spurious continue-arrow matches on the full-screen loading view.
        observation = replace(observation, continue_arrow=None)

    has_choice_rows = bool(observation.option_icon_rows)
    valid_choice = has_choice_rows and choice_rows_valid(observation)
    intertitle = (
        observation.continue_arrow is not None
        and not observation.hud_accompany
        and any(_is_intertitle_text(item) for item in items)
        and not any(_is_bottom_dialogue_text(item) for item in items)
    )
    bottom_dialogue_text = any(_is_bottom_dialogue_text(item) for item in items)
    if observation.hud_accompany:
        # 世界 HUD 仍可见时，底部文字只能是景物/标牌 OCR；对话和幕间都在 HUD 消失后判定。
        bottom_dialogue_text = False
    arrow_only_dialogue = (
        observation.continue_arrow is not None
        and observation.continue_arrow[0] >= 1450
        and observation.continue_arrow[1] >= 910
        and not observation.hud_accompany
    )
    dialogue = (
        observation.continue_arrow is not None
        and not valid_choice
        and not intertitle
        and (bottom_dialogue_text or arrow_only_dialogue)
    )

    contactish = contact_list or card_anchors
    dialogish = valid_choice or intertitle or dialogue
    trustish = pause_menu or schedule_list or map_goto or story_skip_confirm or trust_rewards or reward_popup or notice_popup
    if loading and (contactish or dialogish or invite_confirm or exit_confirm or exit_panel or trustish):
        return QuestScreen.UNKNOWN, overlays
    if contactish and (dialogish or exit_panel or trustish):
        return QuestScreen.UNKNOWN, overlays
    if exit_panel and (dialogish or trustish):
        return QuestScreen.UNKNOWN, overlays
    if has_choice_rows and not valid_choice and not loading:
        return QuestScreen.UNKNOWN, overlays
    if card_anchors and not contact_header and not (invite_confirm or loading):
        return QuestScreen.UNKNOWN, overlays

    trust_screens = sum((pause_menu, schedule_list, map_goto, story_skip_confirm, trust_rewards, reward_popup, notice_popup))
    if trust_screens > 1 or (trustish and (dialogish or invite_confirm or exit_confirm or exit_panel)):
        return QuestScreen.UNKNOWN, overlays

    if loading:
        return QuestScreen.LOADING, overlays
    if exit_confirm:
        return QuestScreen.EXIT_CONFIRM, overlays
    if invite_confirm:
        return QuestScreen.INVITE_CONFIRM, overlays
    if pause_menu:
        return QuestScreen.PAUSE_MENU, overlays
    if schedule_list:
        return QuestScreen.SCHEDULE_LIST, overlays
    if map_goto:
        return QuestScreen.MAP_GOTO, overlays
    if story_skip_confirm:
        return QuestScreen.STORY_SKIP_CONFIRM, overlays
    if trust_rewards:
        return QuestScreen.TRUST_REWARDS, overlays
    if reward_popup:
        return QuestScreen.REWARD_POPUP, overlays
    if notice_popup:
        return QuestScreen.NOTICE_POPUP, overlays
    if exit_panel:
        return QuestScreen.EXIT_PANEL, overlays
    if card:
        return QuestScreen.CARD, overlays
    if contact_list:
        return QuestScreen.CONTACT_LIST, overlays
    if valid_choice:
        return QuestScreen.CHOICE, overlays
    if intertitle:
        return QuestScreen.INTERTITLE, overlays
    if dialogue:
        return QuestScreen.DIALOGUE, overlays

    if observation.hud_accompany:
        if observation.tracker_text is not None and contains(observation.tracker_text, '自由同行'):
            return QuestScreen.WORLD_FREE, overlays
        return QuestScreen.WORLD_COMPANION, overlays
    if observation.tracker_text is not None or items:
        return QuestScreen.WORLD_PLAIN, overlays
    return QuestScreen.UNKNOWN, overlays

def on_contacts_tab(items: tuple) -> bool:
    """Require explicit contact-tab evidence from its counter or list label."""
    return any(
        contains(item.text, '剩余邀约') or contains(item.text, '全部联系人')
        for item in items
    )


def on_message_tab_rows(states: tuple) -> bool:
    """Recognize message rows by their pending or completed card state."""
    return any(str(getattr(st, 'value', st)) in ('pending', 'done') for st in states)
