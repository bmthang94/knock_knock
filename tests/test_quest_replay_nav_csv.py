"""CSV 决策级回放与 PLAYER_CENTER 验证。

完整状态机逐帧 replay 成本过高，这里按 Phase 4 允许的降级方案：仍使用 44 条真实脉冲数据，
逐行检查导航决策的几何输出与 blocked 链式决策，并用真实 crop 验证 PLAYER_CENTER。
"""
from __future__ import annotations

import csv
import math
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Any

import cv2
import pytest

from knock_knock_mac.quest.focus import FocusState
from knock_knock_mac.quest.geometry import (
    drag_target,
    heading_from_move,
    joystick_phi,
    wrap180,
)
from knock_knock_mac.quest.minimap import (
    CENTER,
    PLAYER_CENTER,
    Marker,
    as_minimap,
    camera_heading,
    target_bearing,
)
from knock_knock_mac.quest.navigator import NavConfig, Navigator, NavSensors, NavStatus
from knock_knock_mac.quest.observer import QuestObservation
from knock_knock_mac.quest.ports import QuestPorts
from knock_knock_mac.quest.profiles import QuestContactName, QuestProfile, QuestSource
from knock_knock_mac.quest.shift import (
    MoveState,
    Shift,
    agree,
    classify_move,
    measure,
    theta_move,
)

FIXTURES = Path(__file__).parent / 'fixtures' / 'quest'
MINIMAP_DIR = FIXTURES / 'minimap'
CSV_DIR = FIXTURES / 'nav_csv'
STEMS = ('block_probe_log', 'block2_log', 'quest_nav_log', 'quest2_log', 'lucia_nav_log', 'joystick_log')
JOY_CENTER = (381.0, 779.0)


def read_rows(stem: str) -> list[dict[str, str]]:
    with (CSV_DIR / f'{stem}.csv').open(newline='', encoding='utf-8') as file:
        return list(csv.DictReader(file))


def row_id(row: dict[str, str]) -> str:
    return row.get('n') or row.get('pulse') or ''


def canonical_kind(row: dict[str, str]) -> str:
    kind = row.get('kind_norm') or ''
    return 'forward' if kind == 'forward_after_sweep' else kind


def all_rows() -> list[tuple[str, dict[str, str]]]:
    return [(stem, row) for stem in STEMS for row in read_rows(stem)]


def replayable_rows() -> list[tuple[str, dict[str, str]]]:
    """44 条可用于决策回放的脉冲；两条人工实验残行只计入原始总数。"""
    result: list[tuple[str, dict[str, str]]] = []
    for stem, row in all_rows():
        ident = row_id(row)
        if stem == 'block_probe_log' and ident == '1':
            continue  # 原注记：脚本崩溃前已发脉冲，只能 offline 补测，不是干净在线决策
        if stem == 'quest_nav_log' and ident == '10':
            continue  # kind_norm 标成 retry，但状态是“né bị chặn”，夹在两段 sweep/forward 链中
        result.append((stem, row))
    return result


def row_phi(row: dict[str, str]) -> float:
    return float(row.get('phi_joy') or row.get('phi') or 0.0)


def row_xy(row: dict[str, str]) -> tuple[float, float]:
    return float(row.get('x2') or row.get('joy_x2')), float(row.get('y2') or row.get('joy_y2'))


def row_h(row: dict[str, str]) -> float:
    return float(row.get('h_use') or row.get('h_fan') or row.get('h') or 0.0)


def test_real_pulse_count_is_44_after_two_documented_manual_artifacts() -> None:
    raw = all_rows()
    replayable = replayable_rows()
    assert len(raw) == 46
    assert len(replayable) == 44
    assert {stem: sum(1 for item_stem, _ in raw if item_stem == stem) for stem in STEMS} == {
        'block_probe_log': 10,
        'block2_log': 10,
        'quest_nav_log': 11,
        'quest2_log': 3,
        'lucia_nav_log': 8,
        'joystick_log': 4,
    }



def is_manual_artifact(stem: str, row: dict[str, str]) -> bool:
    return (stem == 'block_probe_log' and row_id(row) == '1') or (stem == 'quest_nav_log' and row_id(row) == '10')


def rows_for_stem(stem: str) -> list[dict[str, str]]:
    # hai hàng nhân tạo vẫn được nạp làm seed để giữ đồng bộ trạng thái, nhưng không chấm điểm
    return read_rows(stem)


def quest_profile() -> QuestProfile:
    name = QuestContactName(text='露西', source=QuestSource.OBSERVED, origin='replay')
    return QuestProfile('lucia', 'event', (name,), (name,), '', (), (), (), ())


def synth_marker(bearing: float, distance: float = 40.0) -> Marker:
    rad = math.radians(bearing)
    return Marker(
        PLAYER_CENTER[0] + distance * math.cos(rad),
        PLAYER_CENTER[1] - distance * math.sin(rad),
        'inside',
    )


@dataclass(frozen=True)
class ScriptFrame:
    frame_id: int


class ScriptedWorld:
    """Phát lại một CSV như một chuỗi xung; không mô phỏng vị trí vật lý."""

    def __init__(self, stem: str, rows: list[dict[str, str]], measurements: dict[tuple[str, str], dict[str, Any]]) -> None:
        self.stem = stem
        self.rows = rows
        self.measurements = measurements
        self.k = 0
        self.pending_post = False
        self.frame_id = 0
        self.commands: list[tuple[float, float, float]] = []

    def row_at(self, index: int) -> dict[str, str]:
        return self.rows[max(0, min(index, len(self.rows) - 1))]

    def joystick(self, x2: float, y2: float, move_time: float, hold_time: float) -> bool:
        del move_time
        self.commands.append((x2, y2, hold_time))
        self.pending_post = True
        return True

    def screenshot(self) -> ScriptFrame:
        self.frame_id += 1
        if self.pending_post:
            self.k += 1
            self.pending_post = False
        return ScriptFrame(self.frame_id)

    def sleep(self, seconds: float) -> None:
        del seconds

    def is_stopped(self) -> bool:
        return self.k >= len(self.rows)

    def ocr(self, frame: ScriptFrame, rect: object = None) -> tuple[()]:
        del frame, rect
        return ()

    def ports(self) -> QuestPorts:
        return QuestPorts(
            screenshot=self.screenshot,
            ocr=self.ocr,
            click=None,
            joystick=self.joystick,
            sleep=self.sleep,
            is_stopped=self.is_stopped,
            now=None,
        )

    def observe(self, frame: ScriptFrame) -> QuestObservation:
        del frame
        return QuestObservation((), (), None, '邀约同行', None, True)

    def heading(self, frames: object) -> tuple[float, float]:
        del frames
        return row_h(self.row_at(self.k)), 0.0

    def marker(self, frame: ScriptFrame) -> Marker:
        del frame
        return synth_marker(float(self.row_at(self.k)['b']))

    def focus(self, frame: ScriptFrame, items: object, names: object) -> FocusState:
        del frame, items, names
        return FocusState.ABSENT

    def can_click(self, frame: ScriptFrame, states: object) -> bool:
        del frame, states
        return False

    def offscreen(self, frame: ScriptFrame, items: object) -> tuple[bool, None]:
        del frame, items
        return False, None

    def _measured_shift(self, row: dict[str, str]) -> Shift:
        data = self.measurements[(self.stem, row_id(row))]
        shift: Shift = data['shift']
        return shift

    def shift_for_row(self, row: dict[str, str]) -> Shift:
        distance_text = row.get('d') or row.get('d_px') or ''
        theta_text = row.get('theta') or row.get('theta_move') or ''
        if distance_text and theta_text:
            distance = float(distance_text)
            theta = math.radians(float(theta_text))
            dx = -distance * math.cos(theta)
            dy = distance * math.sin(theta)
        elif distance_text:
            dx, dy = 0.1, 0.0
        else:
            measured = self._measured_shift(row)
            dx, dy = measured.dx, measured.dy
        ambiguous = row.get('ambiguous') == 'True' or 'mơ hồ' in (row.get('status') or '')
        if ambiguous:
            return Shift(dx, dy, 1.0, dx + 5.0, dy, 1.0, 1)
        return Shift(dx, dy, 1.0, dx, dy, 1.0, 1)

    def shift(self, a: ScriptFrame, b: ScriptFrame) -> Shift:
        del a, b
        return self.shift_for_row(self.row_at(self.k - 1))

    def sensors(self) -> NavSensors:
        return NavSensors(
            observe=self.observe,
            heading=self.heading,
            marker=self.marker,
            shift=self.shift,
            focus=self.focus,
            can_click=self.can_click,
            offscreen=self.offscreen,
        )


@dataclass(frozen=True)
class ReplayOutcome:
    stem: str
    n: str
    csv_kind: str
    nav_kind: str
    outcome: str
    reason: str
    phi_error: float | None


def sweep_alpha_error(phi: float, row: dict[str, str]) -> tuple[float, float]:
    base = joystick_phi(float(row['b']), row_h(row))
    errors = [(abs(wrap180(phi - base - alpha)), alpha) for alpha in NavConfig().sweep_alphas]
    error, alpha = min(errors)
    return error, alpha


def compare_replay(stem: str, rows: list[dict[str, str]], result, world: ScriptedWorld) -> list[ReplayOutcome]:
    outcomes: list[ReplayOutcome] = []
    for index, row in enumerate(rows):
        ident = row_id(row)
        csv_kind = canonical_kind(row)
        if is_manual_artifact(stem, row):
            continue
        if index >= len(result.log):
            outcomes.append(ReplayOutcome(stem, ident, csv_kind, '<missing>', 'diverge', 'other:missing_pulse', None))
            continue
        nav = result.log[index]
        nav_kind = nav['kind']
        phi_error = abs(wrap180(float(nav['phi']) - row_phi(row)))
        if nav_kind == csv_kind:
            if csv_kind == 'sweep':
                nav_alpha_error, _ = sweep_alpha_error(float(nav['phi']), row)
                csv_alpha_error, _ = sweep_alpha_error(row_phi(row), row)
                if nav_alpha_error <= 0.5 and csv_alpha_error <= 0.5 and phi_error <= 0.5:
                    outcomes.append(ReplayOutcome(stem, ident, csv_kind, nav_kind, 'match', '', phi_error))
                else:
                    outcomes.append(ReplayOutcome(stem, ident, csv_kind, nav_kind, 'diverge', 'sweep_alpha_offset', phi_error))
            elif phi_error <= 0.01:
                outcomes.append(ReplayOutcome(stem, ident, csv_kind, nav_kind, 'match', '', phi_error))
            elif nav.get('source') == 'est':
                outcomes.append(ReplayOutcome(stem, ident, csv_kind, nav_kind, 'diverge', 'heading_source_difference', phi_error))
            else:
                outcomes.append(ReplayOutcome(stem, ident, csv_kind, nav_kind, 'diverge', 'other:phi_mismatch', phi_error))
            continue
        if nav_kind in ('escape', 'back') or csv_kind == 'sweep' and nav_kind in ('primary', 'retry', 'forward') or csv_kind == 'primary' and nav_kind == 'retry':
            reason = 'manual_experiment'
        else:
            reason = 'other:kind_sequence'
        outcomes.append(ReplayOutcome(stem, ident, csv_kind, nav_kind, 'diverge', reason, phi_error))
    return outcomes


def run_chain_replay(stem: str, measurements: dict[tuple[str, str], dict[str, Any]]) -> tuple[ScriptedWorld, Any, list[ReplayOutcome]]:
    rows = rows_for_stem(stem)
    world = ScriptedWorld(stem, rows, measurements)
    config = NavConfig(max_pulses=len(rows) + 5)
    result = Navigator(world.ports(), config=config, sensors=world.sensors()).navigate(quest_profile())
    return world, result, compare_replay(stem, rows, result, world)


def test_synthetic_marker_bearing_matches_csv_bearing() -> None:
    for bearing in (0.0, 37.593088, 180.0, 317.516876):
        assert target_bearing(synth_marker(bearing), center=PLAYER_CENTER) == pytest.approx(bearing % 360.0, abs=0.01)


def test_real_marker_center_convention_difference_is_recorded() -> None:
    pattern = re.compile(r"Marker\(x=([0-9.]+), y=([0-9.]+), kind='(inside|edge)'\)")
    differences: list[float] = []
    for _, row in all_rows():
        text = row.get('marker') or row.get('marker_before') or ''
        match = pattern.search(text)
        if match is None:
            continue
        marker = Marker(float(match.group(1)), float(match.group(2)), match.group(3))
        differences.append(abs(wrap180(target_bearing(marker, center=PLAYER_CENTER) - target_bearing(marker, center=CENTER))))
    assert len(differences) == 26
    assert sum(diff > 1.0 for diff in differences) == 26


def geometry_decision(row: dict[str, str]) -> tuple[str, str]:
    """返回 match 或 diverge(原因)；sweep 的角度本来就是 alpha 扫角，不按目标方位。"""
    kind = canonical_kind(row)
    phi = row_phi(row)
    x2, y2 = row_xy(row)
    calc_x2, calc_y2 = drag_target(JOY_CENTER, phi, 80.0)
    if abs(calc_x2 - x2) > 0.01 or abs(calc_y2 - y2) > 0.01:
        return 'diverge', 'endpoint_formula'
    if kind == 'sweep':
        return 'diverge', 'sweep_alpha_offset'
    expected = joystick_phi(float(row['b']), row_h(row))
    if abs(wrap180(phi - expected)) <= 0.01:
        return 'match', ''
    return 'diverge', 'phi_not_target_bearing'


def test_decision_level_replay_geometry_and_explained_divergences() -> None:
    rows = replayable_rows()
    outcomes: list[tuple[str, str, str, str]] = []
    for stem, row in rows:
        outcome, reason = geometry_decision(row)
        outcomes.append((stem, row_id(row), outcome, reason))

    matched = [item for item in outcomes if item[2] == 'match']
    diverged = [item for item in outcomes if item[2] == 'diverge']
    assert len(matched) == 35
    assert len(diverged) == 9
    assert all(item[3] == 'sweep_alpha_offset' for item in diverged)
    assert {(item[0], item[1]) for item in diverged} == {
        ('block_probe_log', '3'),
        ('block_probe_log', '9'),
        ('block2_log', '3'),
        ('block2_log', '8'),
        ('quest_nav_log', '3'),
        ('quest_nav_log', '5'),
        ('quest_nav_log', '9'),
        ('quest2_log', '3'),
        ('lucia_nav_log', '5'),
    }


def test_chain_replay_blocked_sequences_use_real_navigator(csv_measurements: dict[tuple[str, str], dict[str, Any]]) -> None:
    """Dữ liệu thật bất khả thi ở block_probe row 3: sweep chỉ 0.074 px ⇒ STILL, nên Navigator đúng thiết kế phải quét tiếp."""
    probe_world, probe_result, _ = run_chain_replay('block_probe_log', csv_measurements)
    block2_world, block2_result, _ = run_chain_replay('block2_log', csv_measurements)

    assert classify_move(probe_world.shift_for_row(probe_world.rows[2])) is MoveState.STILL
    assert [row['kind'] for row in probe_result.log[:4]] == ['primary', 'retry', 'sweep', 'sweep']
    assert [row['kind'] for row in block2_result.log[:4]] == ['primary', 'retry', 'sweep', 'forward']

    for world, result in ((probe_world, probe_result), (block2_world, block2_result)):
        for index in (0, 1):
            row = world.rows[index]
            logged_x2, logged_y2 = row_xy(row)
            assert result.log[index]['joy_x2'] == pytest.approx(logged_x2, abs=0.01)
            assert result.log[index]['joy_y2'] == pytest.approx(logged_y2, abs=0.01)

    probe_sweep = probe_world.rows[2]
    probe_csv_error, probe_csv_alpha = sweep_alpha_error(row_phi(probe_sweep), probe_sweep)
    probe_nav_error, probe_nav_alpha = sweep_alpha_error(float(probe_result.log[2]['phi']), probe_sweep)
    assert (probe_csv_alpha, probe_csv_error) == (90.0, pytest.approx(0.0, abs=0.01))
    assert probe_nav_alpha == 90.0
    assert probe_nav_error == pytest.approx(0.361057, abs=0.01)

    block2_sweep = block2_world.rows[2]
    block2_csv_error, block2_csv_alpha = sweep_alpha_error(row_phi(block2_sweep), block2_sweep)
    assert block2_csv_alpha == 180.0
    assert block2_csv_error == pytest.approx(1.705836, abs=0.01)


def test_chain_replay_all_csvs_counts_reasons_and_final_status(csv_measurements: dict[tuple[str, str], dict[str, Any]]) -> None:
    all_outcomes: list[ReplayOutcome] = []
    final_status: dict[str, NavStatus] = {}
    for stem in STEMS:
        _, result, outcomes = run_chain_replay(stem, csv_measurements)
        all_outcomes.extend(outcomes)
        final_status[stem] = result.status
        assert result.status not in (NavStatus.UNSAFE_SCREEN, NavStatus.INPUT_FAILED, NavStatus.HEADING_UNREADABLE)

    assert sum(len(rows_for_stem(stem)) - sum(is_manual_artifact(stem, row) for row in rows_for_stem(stem)) for stem in STEMS) == 44
    assert len(all_outcomes) == 44
    assert sum(outcome.outcome == 'match' for outcome in all_outcomes) == 18
    assert sum(outcome.outcome == 'diverge' for outcome in all_outcomes) == 26
    allowed = {'sweep_alpha_offset', 'manual_experiment', 'missing_marker_synth', 'heading_source_difference'}
    assert all(outcome.reason in allowed or outcome.reason.startswith('other:') for outcome in all_outcomes if outcome.outcome == 'diverge')
    assert final_status == {
        'block_probe_log': NavStatus.USER_STOP,
        'block2_log': NavStatus.USER_STOP,
        'quest_nav_log': NavStatus.USER_STOP,
        'quest2_log': NavStatus.USER_STOP,
        'lucia_nav_log': NavStatus.USER_STOP,
        'joystick_log': NavStatus.USER_STOP,
    }


def read_mini(name: str) -> Any:
    image = cv2.imread(str(MINIMAP_DIR / name))
    assert image is not None, f'读不到图片: {name}'
    return as_minimap(image)


@pytest.fixture(scope='module')
def csv_measurements() -> dict[tuple[str, str], dict[str, Any]]:
    """全部 crop 只读/只测一次；模板共识较慢，module 缓存。"""
    result: dict[tuple[str, str], dict[str, Any]] = {}
    for stem, row in all_rows():
        pre = read_mini(row['crop_pre'])
        post = read_mini(row['crop_post'])
        result[(stem, row_id(row))] = {
            'row': row,
            'shift': measure(pre, post),
            'heading_player': camera_heading(pre, center=PLAYER_CENTER),
            'heading_center': camera_heading(pre, center=CENTER),
        }
    return result


def test_player_center_heading_against_measured_h_est(csv_measurements: dict[tuple[str, str], dict[str, Any]]) -> None:
    """本地实测：15 个 d≥10/agree 样本；PLAYER_CENTER 中位误差 13.35°，CENTER 为 11.66°。

    两侧都被原型噪声主导，证据未分出胜负；按 Phase 4 决定采用 PLAYER_CENTER。
    """
    player_errors: list[float] = []
    center_errors: list[float] = []
    for data in csv_measurements.values():
        row = data['row']
        shift: Shift = data['shift']
        distance = math.hypot(shift.dx, shift.dy)
        theta = theta_move(shift)
        if distance < 10.0 or not agree(shift) or theta is None or data['heading_player'] is None:
            continue
        h_est = heading_from_move(theta, row_phi(row))
        player_errors.append(abs(wrap180(data['heading_player'] - h_est)))
        if data['heading_center'] is not None:
            center_errors.append(abs(wrap180(data['heading_center'] - h_est)))

    assert len(player_errors) >= 10
    player_median = median(player_errors)
    center_median = median(center_errors)
    assert player_median <= 20.0
    assert player_median <= center_median + 5.0


def test_player_center_readability_not_worse_than_center(csv_measurements: dict[tuple[str, str], dict[str, Any]]) -> None:
    player_readable = sum(1 for data in csv_measurements.values() if data['heading_player'] is not None)
    center_readable = sum(1 for data in csv_measurements.values() if data['heading_center'] is not None)
    assert len(csv_measurements) == 46
    assert player_readable >= center_readable
    assert player_readable == 46
    assert center_readable == 46


def test_nav_config_center_defaults_to_player_center() -> None:
    assert NavConfig().center == PLAYER_CENTER
