"""同伴任务 runner/replay 测试共享设施。

合成部分（务必阅读）：
- 合成推进帧 = 黑图 + 在 (1543,977) 贴 trust/assets/dialogue-arrow.png 模板，OCR 取自 dialogue_log_*.jsonl。
- 合成选项帧 = 黑图 + 在 (1415,650) 贴 trust/assets/option-icon.png 模板，OCR 按行带坐标现编（仅限南宫羽开场两个 text-only 步骤）。
- 卢西娅退出段 OCR 借自南宫羽实拍（exit_after_exit_click 无姓名；exit 确认框把姓名换成卢西娅·艾洛温）。
- 退出后普通世界 OCR 借 lucia/start.json（tracker 和比利交谈），两角色共用。
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

import knock_knock_mac.quest.dialogue_runner as dialogue_runner_module
import knock_knock_mac.quest.guard as guard_module
import knock_knock_mac.quest.invite as invite_module
import knock_knock_mac.quest.observer as observer_module
import knock_knock_mac.quest.runner as runner_module
import knock_knock_mac.quest.runlog as runlog_module
import knock_knock_mac.quest.trust_task as trust_task_module
from knock_knock_mac.quest.navigator import NavResult, NavStatus
from knock_knock_mac.quest.ports import QuestPorts

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
ASSETS = Path(__file__).parent.parent / 'knock_knock_mac' / 'trust' / 'assets'

_FRAME_CACHE: dict[str, Any] = {}
_OCR_CACHE: dict[str, dict] = {}


def frame(name: str) -> Any:
    """加载帧并常驻，保证 id 稳定供观察缓存命中。"""
    if name not in _FRAME_CACHE:
        image = cv2.imread(str(FIXTURES / 'frames' / name))
        if image is None:
            raise FileNotFoundError(f'Cannot read fixture: {name}')
        _FRAME_CACHE[name] = image
    return _FRAME_CACHE[name]


def ocr(relative: str) -> dict:
    """加载 OCR JSON 并常驻；要改必须先 deepcopy。"""
    if relative not in _OCR_CACHE:
        _OCR_CACHE[relative] = json.loads((FIXTURES / 'ocr' / relative).read_text(encoding='utf-8'))
    return _OCR_CACHE[relative]


def black_frame() -> Any:
    if 'black' not in _FRAME_CACHE:
        _FRAME_CACHE['black'] = np.zeros((1080, 1920, 3), dtype=np.uint8)
    return _FRAME_CACHE['black']


def _paste_center(base: Any, template: Any, cx: int, cy: int) -> Any:
    h, w = template.shape[:2]
    x0, y0 = cx - w // 2, cy - h // 2
    base[y0:y0 + h, x0:x0 + w] = template
    return base


def synth_advance_frame(key: str) -> Any:
    """合成推进帧：黑图 + 继续箭头模板（origin: tổng hợp, không phải ảnh thật）。"""
    cache_key = f'synth_adv_{key}'
    if cache_key not in _FRAME_CACHE:
        template = cv2.imread(str(ASSETS / 'dialogue-arrow.png'))
        _FRAME_CACHE[cache_key] = _paste_center(black_frame().copy(), template, 1543, 977)
    return _FRAME_CACHE[cache_key]


def synth_choice_frame(key: str, rows: tuple[int, ...] = (650,)) -> Any:
    """合成选项帧：黑图 + 选项图标模板（origin: tổng hợp, không phải ảnh thật）。"""
    cache_key = f'synth_choice_{key}'
    if cache_key not in _FRAME_CACHE:
        template = cv2.imread(str(ASSETS / 'option-icon.png'))
        img = black_frame().copy()
        for row in rows:
            _paste_center(img, template, 1415, row)
        _FRAME_CACHE[cache_key] = img
    return _FRAME_CACHE[cache_key]


def jsonl_ocr(character: str, n: int) -> dict:
    """dialogue_log 第 n 行的 OCR  dict（常驻对象）。"""
    cache_key = f'jsonl_{character}_{n}'
    if cache_key not in _OCR_CACHE:
        path = FIXTURES / 'ocr' / f'dialogue_log_{character}.jsonl'
        for line in path.read_text(encoding='utf-8').splitlines():
            entry = json.loads(line)
            if entry['n'] == n:
                _OCR_CACHE[cache_key] = {'ocr_texts': copy.deepcopy(entry['texts'])}
                break
        else:
            raise KeyError(f'{character} jsonl 没有第 {n} 行')
    return _OCR_CACHE[cache_key]


def text_ocr(items: list[tuple[str, int, int, int, int]]) -> dict:
    """按 (text,x,y,w,h) 现编 OCR（origin: chỉ văn bản, tổng hợp）。"""
    return {'ocr_texts': [
        {'text': t, 'x': x, 'y': y, 'width': w, 'height': h} for t, x, y, w, h in items
    ]}


def speaker_item(name: str) -> tuple[str, int, int, int, int]:
    return (name, 918, 731, 82, 37)


def bottom_text(text: str) -> tuple[str, int, int, int, int]:
    return (text, 600, 860, 500, 40)


@pytest.fixture(scope='session', autouse=True)
def cache_build_observation() -> Any:
    """把各模块里的 build_observation 换成按 (id(frame), id(ocr)) 缓存的包装。"""
    real = observer_module.build_observation
    cache: dict[tuple[int, int], Any] = {}
    # Keep strong references so object IDs cannot be reused in this cache.
    # Otherwise, separate test observations can share a stale cache key.
    pinned: list[Any] = []

    def cached(frame_obj: Any, ocr_obj: Any) -> Any:
        key = (id(frame_obj), id(ocr_obj))
        if key not in cache:
            pinned.append((frame_obj, ocr_obj))
            cache[key] = real(frame_obj, ocr_obj)
        return cache[key]

    patcher = pytest.MonkeyPatch()
    for module in (invite_module, guard_module, runner_module, dialogue_runner_module, runlog_module, trust_task_module):
        patcher.setattr(module, 'build_observation', cached)
    yield
    patcher.undo()


def rect_around(x: int, y: int, radius: int) -> tuple[int, int, int, int]:
    return (x - radius, y - radius, x + radius, y + radius)


class ScriptedGame:
    """脚本化游戏：场景 = (帧, OCR)；点击落在转移矩形里就切场景，睡眠推进虚拟时间。"""

    def __init__(self, scenes: dict[str, tuple[Any, dict]], start: str, on_click: Any = None) -> None:
        self.scenes = scenes
        self.scene = start
        self.transitions: dict[str, list[tuple[tuple[int, int, int, int], str]]] = {}
        self.timed: dict[str, tuple[float, str]] = {}
        self.clicks: list[tuple[int, int]] = []
        self.holds: list[tuple[int, int, float]] = []
        self.joystick_calls: list[tuple[float, float, float, float]] = []
        self.screenshot_count = 0
        self.elapsed = 0.0
        self.scene_elapsed = 0.0
        self._stopped = False
        self.on_click = on_click

    def add_transition(self, scene: str, rect: tuple[int, int, int, int], target: str) -> None:
        self.transitions.setdefault(scene, []).append((rect, target))

    def add_timed(self, scene: str, seconds: float, target: str) -> None:
        self.timed[scene] = (seconds, target)

    def _switch(self, target: str) -> None:
        self.scene = target
        self.scene_elapsed = 0.0

    def screenshot(self) -> Any:
        self.screenshot_count += 1
        return self.scenes[self.scene][0]

    def ocr(self, frame_obj: Any, rect: Any = None) -> dict:
        return self.scenes[self.scene][1]

    def click(self, x: int, y: int, wait: float = 0.0) -> bool:
        self.clicks.append((x, y))
        if self.on_click is not None:
            self.on_click(x, y)
        if wait:
            self.sleep(wait)
        for rect, target in self.transitions.get(self.scene, []):
            if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                self._switch(target)
                break
        return True

    def hold(self, x: int, y: int, seconds: float) -> bool:
        """按住输入：与点击同一转移表；单独记录以便断言。"""
        self.clicks.append((x, y))
        self.holds.append((x, y, seconds))
        if self.on_click is not None:
            self.on_click(x, y)
        self.sleep(seconds)
        for rect, target in self.transitions.get(self.scene, []):
            if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                self._switch(target)
                break
        return True

    def joystick(self, x2: float, y2: float, move_time: float, hold_time: float) -> bool:
        self.joystick_calls.append((x2, y2, move_time, hold_time))
        self.sleep(move_time + hold_time)
        return True

    def sleep(self, seconds: float) -> None:
        self.elapsed += seconds
        self.scene_elapsed += seconds
        timed = self.timed.get(self.scene)
        if timed is not None and self.scene_elapsed >= timed[0]:
            self._switch(timed[1])

    def is_stopped(self) -> bool:
        return self._stopped

    def now(self) -> float:
        return self.elapsed

    def ports(self) -> QuestPorts:
        return QuestPorts(
            screenshot=self.screenshot,
            ocr=self.ocr,
            click=self.click,
            hold=self.hold,
            sleep=self.sleep,
            is_stopped=self.is_stopped,
            now=self.now,
            joystick=self.joystick,
        )


def fake_navigate(status: NavStatus = NavStatus.FOCUSED, pulses: int = 2, elapsed: float = 3.0) -> Any:
    """假的 navigate：直接返回 FOCUSED（replay 不验导航，导航有 test_quest_navigator 覆盖）。"""
    reason = None if status is NavStatus.FOCUSED else __import__(
        'knock_knock_mac.quest.navigator', fromlist=['STATUS_REASON'],
    ).STATUS_REASON[status]

    def navigate(profile: Any, config: Any) -> NavResult:
        return NavResult(status, pulses, (), elapsed, reason, (), ())
    return navigate


# ---------------------------------------------------------------- 场景装配

ARROW_RECT = (1500, 940, 1590, 1010)
OPTION_ZONE = (1400, 520, 1900, 700)


def lucia_exit_scenes() -> dict[str, tuple[Any, dict]]:
    """卢西娅退出段场景。面板 OCR 借南宫羽实拍（无姓名）；确认框 OCR 改姓名合成。"""
    confirm = copy.deepcopy(ocr('nangong/exit_after_exit_button.json'))
    for entry in confirm['ocr_texts']:
        if '南宫羽' in entry['text']:
            entry['text'] = '是否结束与卢西娅·艾洛温的同行邀约？'
    return {
        'exit_panel': (frame('L12_accompany_log_panel.png'), ocr('nangong/exit_after_exit_click.json')),
        'exit_confirm': (frame('L13_exit_confirm_box_lucia.png'), confirm),
        'exit_loading': (frame('L14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json')),
        'after_world': (frame('L15_world_after_exit.png'), ocr('lucia/start.json')),
    }


def wire_exit(game: ScriptedGame, free_scene: str, panel_scene: str = 'exit_panel',
              confirm_scene: str = 'exit_confirm', loading_scene: str = 'exit_loading',
              after_scene: str = 'after_world') -> None:
    """接退出段转移：HUD → 面板 → 退出同行 → 确认框 → 确认 → loading → 普通世界。"""
    game.add_transition(free_scene, rect_around(362, 71, 40), panel_scene)
    game.add_transition(panel_scene, rect_around(982, 730, 40), confirm_scene)
    game.add_transition(confirm_scene, rect_around(1149, 648, 40), loading_scene)
    game.add_timed(loading_scene, 2.0, after_scene)


def lucia_invite_scenes() -> dict[str, tuple[Any, dict]]:
    return {
        'world': (frame('L01_world_normal_before_open.png'), ocr('lucia/start.json')),
        'contacts': (frame('L02_contacts_card_lucia_todo.png'), ocr('lucia/contacts.json')),
        'confirm': (frame('L03_invite_confirm_box_lucia.png'), ocr('lucia/start_confirm.json')),
        'loading': (frame('N14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json')),
        'intertitle': (frame('L04_intertitle_arrival.png'), ocr('lucia/world_arrival.json')),
        'world_c': (frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json')),
    }


def wire_lucia_invite(game: ScriptedGame) -> None:
    game.add_transition('world', rect_around(1417, 901, 25), 'contacts')
    game.add_transition('contacts', rect_around(1154, 766, 40), 'confirm')
    game.add_transition('confirm', rect_around(1149, 648, 40), 'loading')
    game.add_timed('loading', 3.0, 'intertitle')
    game.add_transition('intertitle', rect_around(957, 594, 40), 'world_c')


def lucia_dialogue_scenes() -> tuple[dict[str, tuple[Any, dict]], list[str]]:
    """卢西娅压缩对话链（tổng hợp: 一次会话内走完四个步骤，省略走去咖啡店的一段）。"""
    scenes: dict[str, tuple[Any, dict]] = {}
    order: list[str] = []
    chain: list[tuple[str, Any, dict, bool]] = [
        ('d1', synth_advance_frame('l1'), jsonl_ocr('lucia', 1), False),
        ('d2', synth_advance_frame('l2'), jsonl_ocr('lucia', 2), False),
        ('c1', frame('L06_choice_single_option_a.png'), ocr('lucia/dlg03.json'), True),
        ('d3', synth_advance_frame('l4'), jsonl_ocr('lucia', 4), False),
        ('c2', frame('L07_choice_single_option_b.png'), ocr('lucia/dlg06.json'), True),
        ('d4', synth_advance_frame('l10'), jsonl_ocr('lucia', 10), False),
        ('c3', frame('L08_choice_two_options_wait_or_recipe.png'), ocr('lucia/dlg11.json'), True),
        ('d5', synth_advance_frame('l12'), jsonl_ocr('lucia', 12), False),
        ('c4', frame('L09_choice_two_options_coffee_or_sugar.png'), ocr('lucia/dlg15.json'), True),
        ('d6', synth_advance_frame('l16'), jsonl_ocr('lucia', 16), False),
    ]
    for name, fr, oc, _ in chain:
        scenes[f'lg_{name}'] = (fr, oc)
        order.append(f'lg_{name}')
    scenes['world_toast'] = (frame('L10_world_after_dialogue_toast_ocr_only.png'), ocr('lucia/dlg22.json'))
    scenes['free_world'] = (frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json'))
    return scenes, order


def wire_dialogue_chain(game: ScriptedGame, order: list[str], first_from: str, final_target: str) -> None:
    """按顺序接对话链：推进帧点箭头区、选项帧点选项区都进下一场景。"""
    game.add_transition(first_from, rect_around(1577, 803, 40), order[0])
    for index, name in enumerate(order):
        target = order[index + 1] if index + 1 < len(order) else final_target
        game.add_transition(name, ARROW_RECT, target)
        game.add_transition(name, OPTION_ZONE, target)
    game.add_timed(final_target, 2.0, 'free_world')


def lucia_full_game() -> ScriptedGame:
    """卢西娅全流程 replay 游戏：邀约 → 对话 → toast → 自由同行 → 退出 → 普通世界。"""
    scenes = lucia_invite_scenes()
    dialogue, order = lucia_dialogue_scenes()
    scenes.update(dialogue)
    scenes.update(lucia_exit_scenes())
    game = ScriptedGame(scenes, 'world')
    wire_lucia_invite(game)
    wire_dialogue_chain(game, order, 'world_c', 'world_toast')
    wire_exit(game, 'free_world')
    return game
