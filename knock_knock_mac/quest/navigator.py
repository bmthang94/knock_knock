"""同伴任务导航状态机：只经五个输入/观察端口驱动游戏，不靠墙钟计时。

``max_seconds`` 比较的是虚拟时钟：所有 ``sleep`` 秒数加上每次摇杆的
``move_time + hold_time``。测试里的假 ``sleep`` 不会真实等待。
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any

from .blocked import BlockKey, BlockedMemory
from .camera import CENTER_TOLERANCE_PX, camera_dx_for_degrees, facing_error_deg
from .errors import ReasonCode
from .focus import FocusState, can_click_interact, interact_lit, interact_lit_score, label_has_arrows, offscreen_indicator
from .geometry import (
    drag_target,
    expected_theta,
    heading_from_move,
    joystick_phi,
    move_progress,
    wrap180,
)
from .minimap import (
    PLAYER_CENTER,
    Marker,
    MarkerStyle,
    camera_heading,
    find_marker,
    heading_median,
    marker_stable,
    player_facing,
    target_bearing,
)
from .focus import find_label
from .minimap import MarkerElevation, read_marker_elevation
from .observer import QuestObservation, build_observation
from .ports import QuestPorts
from .profiles import QuestProfile
from .route import PX_PER_M, RouteDot, find_route_dots, lookahead, order_chain
from .screens import QuestScreen, classify
from .shift import MoveState, Shift, agree, classify_move, measure, theta_move


class NavStatus(str, Enum):
    """导航结束状态。"""

    FOCUSED = 'focused'
    TIMEOUT_NAV = 'timeout_nav'
    USER_STOP = 'user_stop'
    UNSAFE_SCREEN = 'unsafe_screen'
    LOST_TARGET = 'lost_target'
    FOCUS_EXHAUSTED = 'focus_exhausted'
    LEVEL_MISMATCH = 'level_mismatch'
    BLOCKED = 'blocked'
    NO_NET_PROGRESS = 'no_net_progress'
    HEADING_UNREADABLE = 'heading_unreadable'
    INPUT_FAILED = 'input_failed'


STATUS_REASON: dict[NavStatus, ReasonCode | None] = {
    NavStatus.FOCUSED: None,
    NavStatus.TIMEOUT_NAV: ReasonCode.TIMEOUT_NAV,
    NavStatus.USER_STOP: ReasonCode.USER_STOP,
    NavStatus.UNSAFE_SCREEN: ReasonCode.UNSAFE_SCREEN,
    NavStatus.LOST_TARGET: ReasonCode.LOST_TARGET,
    NavStatus.FOCUS_EXHAUSTED: ReasonCode.FOCUS_EXHAUSTED,
    NavStatus.LEVEL_MISMATCH: ReasonCode.LEVEL_MISMATCH,
    NavStatus.BLOCKED: ReasonCode.BLOCKED,
    NavStatus.NO_NET_PROGRESS: ReasonCode.NO_NET_PROGRESS,
    NavStatus.HEADING_UNREADABLE: ReasonCode.HEADING_UNREADABLE,
    NavStatus.INPUT_FAILED: ReasonCode.INPUT_FAILED,
}


FACING_MARKER_MIN_PX = 6.0
FACING_TOL_DEG = 12.0
LABEL_X_LO = 950.0
LABEL_X_HI = 1100.0
LABEL_X_EDGE_LO = 320.0
LABEL_X_EDGE_HI = 1400.0
CLOSE_SERVO_MAX_PULSES = 6


def bearing_drag_dx(error_deg: float) -> int:
    """Convert minimap bearing error to drag pixels using the measured direction.

    A positive drag decreases heading, so positive error requires a left drag.
    The measured model is |deg| ~= 0.57 * (|dx| - 27), clamped to 65–260 px.
    """
    if error_deg == 0.0:
        return 0
    magnitude = abs(error_deg) / 0.57 + 27.0
    magnitude = max(65.0, min(260.0, magnitude))
    return int(round(-magnitude if error_deg > 0 else magnitude))


@dataclass(frozen=True)
class NavConfig:
    """导航参数；默认值来自 Phase 1/3 实测。"""

    joy_center: tuple[float, float] = (381.0, 779.0)
    joy_radius: float = 80.0
    pulse_move: float = 0.1
    pulse_hold: float = 0.9
    settle: float = 0.8
    short_hold: float = 0.25
    nudge_radius: float = 5.0
    moved_px: float = 3.0
    max_pulses: int = 80
    max_seconds: float = 1500.0
    max_no_progress: int = 8
    meters_regress: float = 5.0
    sweep_hold: float = 0.5
    sweep_alphas: tuple[float, ...] = (90.0, -90.0, 45.0, -45.0, 135.0, -135.0, 180.0)
    focus_nudges: tuple[float, ...] = (0.0, 45.0, -45.0, 90.0, -90.0, 180.0)
    max_focus_pulses: int = 14
    close_marker_px: float = 14.0
    center: tuple[float, float] = PLAYER_CENTER
    heading_frames: int = 3
    heading_interval: float = 0.15
    heading_retries: int = 2
    heading_wait: float = 0.3
    max_heading_probes: int = 3
    progress_min: float = 1.5
    no_net_window: int = 12
    no_net_drop: float = 5.0
    escape_forward: int = 3
    escape_min_d: float = 3.0
    h_est_min_d: float = 10.0
    h_est_dev: float = 40.0
    lost_rounds: int = 3
    lost_wait: float = 0.5
    npc_wait_s: float = 10.0
    max_npc_waits: int = 3
    label_zone_px: float = 30.0
    level_min_m: float = 3.0
    max_unstable: int = 3
    escape_enabled: bool = False
    escape_trigger_window: int = 6
    escape_net_m: float = 0.5
    escape_max_mean_m: float = 12.0
    escape_trigger_pulses: int = 8
    escape_drop_m: float = 1.0
    escape_max_cycles: int = 2
    escape_pulse_hold: float = 0.6
    ambiguous_wait: float = 0.3
    max_rounds: int = 400
    absolute_camera_dirs: tuple[float, ...] = (0.0, 90.0, 180.0, -90.0)
    use_route_dots: bool = False
    use_blocked_memory: bool = False
    use_camera_face: bool = False
    allowed_world_screens: tuple[QuestScreen, ...] = (QuestScreen.WORLD_COMPANION,)
    face_before_interact: bool = True
    face_tolerance_deg: float = FACING_TOL_DEG
    face_turn_hold: float = 0.08
    face_max_turns: int = 4
    face_close_m: float = 3.5
    facing_marker_min_px: float = FACING_MARKER_MIN_PX
    label_x_lo: float = LABEL_X_LO
    label_x_hi: float = LABEL_X_HI
    label_x_edge_lo: float = LABEL_X_EDGE_LO
    label_x_edge_hi: float = LABEL_X_EDGE_HI
    close_servo_max_pulses: int = CLOSE_SERVO_MAX_PULSES
    blocked_pulse_px: float = 1.5
    camera_face_min_m: float = 5.0
    camera_bearing_enabled: bool = False
    camera_bearing_max_drags: int = 12
    camera_bearing_min_error_deg: float = 25.0
    feet_center: tuple[float, float] = (960.0, 820.0)
    feet_zone_px: float = 150.0
    marker_style: MarkerStyle = MarkerStyle.VIOLET
    allow_dim_focus_arrow: bool = False
    hold_plausible_focus: bool = False
    close_joy_radius: float | None = None
    marker_gap_rounds: int = 0
    close_camera_bearing_m: float | None = None
    use_lit_interact: bool = False


@dataclass(frozen=True)
class NavResult:
    """一次导航的状态、脉冲数、逐脉冲日志、虚拟耗时和内部信号。"""

    status: NavStatus
    pulses: int
    log: tuple[dict[str, Any], ...]
    elapsed: float
    reason: ReasonCode | None
    signals: tuple[ReasonCode, ...]
    focus_table: tuple[dict[str, Any], ...]
    note: str = ''
    facing_checks: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class NavSensors:
    """可替换的观察/测量函数；None 表示使用真实实现。"""

    observe: Callable[[Any], QuestObservation] | None = None
    heading: Callable[[Sequence[Any]], tuple[float, float] | None] | None = None
    marker: Callable[[Any], Marker | None] | None = None
    shift: Callable[[Any, Any], Shift] | None = None
    focus: Callable[[Any, Sequence[Any], Sequence[str]], FocusState] | None = None
    can_click: Callable[[Any, Sequence[FocusState]], bool] | None = None
    offscreen: Callable[[Any, Sequence[Any]], tuple[bool, float | None]] | None = None
    route: Callable[[Any], list[RouteDot]] | None = None
    elevation: Callable[[Any], MarkerElevation] | None = None
    facing: Callable[[Any], Any] | None = None


@dataclass(frozen=True)
class _Look:
    frame: Any
    obs: QuestObservation
    screen: QuestScreen
    lit_score: float | None = None
    button_lit: bool = False


@dataclass(frozen=True)
class _Round:
    looks: tuple[_Look, ...]
    h_fan: tuple[float, float] | None
    marker: Marker | None
    marker_unstable: bool
    states: tuple[FocusState, ...]
    label_present: bool
    offscreen: tuple[bool, float | None]
    route_dots: tuple[RouteDot, ...] = ()
    elevation: MarkerElevation = MarkerElevation.UNKNOWN
    last_marker: Marker | None = None

    @property
    def last(self) -> _Look:
        return self.looks[-1]


@dataclass(frozen=True)
class _Pulse:
    state: MoveState | None
    shift: Shift | None
    d: float | None
    theta: float | None
    post_frame: Any


class _Stop(Exception):
    """内部停止异常，携带最终状态和说明。"""

    def __init__(self, status: NavStatus, note: str = '') -> None:
        super().__init__(status.value)
        self.status = status
        self.note = note


def escape_triggered(
    history: Sequence[tuple[float | None, bool]],
    pulses: int,
    cfg: NavConfig,
) -> bool:
    """近而无路触发器（抗小地图量化噪声）：取最近 escape_trigger_window 轮
    有 marker 读数的轮（无读数的轮跳过不计），全部满足才触发——

    这些轮都无铭牌；已用脉冲数 >= escape_trigger_pulses；
    前 3 轮均值 - 后 3 轮均值 < escape_net_m（净接近不足，倒退也算）；
    窗口均值 <= escape_max_mean_m（远距离赶路不算「近而无路」）。
    """
    if pulses < cfg.escape_trigger_pulses:
        return False
    readings = [(dist, focus) for dist, focus in history if dist is not None]
    if len(readings) < cfg.escape_trigger_window:
        return False
    tail = readings[-cfg.escape_trigger_window:]
    if any(focus for _dist, focus in tail):
        return False
    distances = [dist for dist, _focus in tail]
    if sum(distances) / len(distances) > cfg.escape_max_mean_m:
        return False
    half = len(distances) // 2
    first_mean = sum(distances[:half]) / half
    last_mean = sum(distances[-half:]) / half
    return first_mean - last_mean < cfg.escape_net_m


class Navigator:
    """同伴任务导航器。只调用 joystick/screenshot/ocr/sleep/is_stopped 五个端口。"""

    def __init__(self, ports: QuestPorts, config: NavConfig | None = None, sensors: NavSensors | None = None) -> None:
        missing = [
            name for name in ('joystick', 'screenshot', 'ocr', 'sleep', 'is_stopped')
            if getattr(ports, name) is None
        ]
        if missing:
            raise ValueError(f'缺少导航端口: {", ".join(missing)}')
        self.ports = ports
        self.cfg = config or NavConfig()
        injected = sensors or NavSensors()
        self.sensors = NavSensors(
            observe=injected.observe or (lambda frame: build_observation(frame, self.ports.ocr(frame, None))),
            heading=injected.heading or (lambda frames: heading_median(frames, center=self.cfg.center)),
            marker=injected.marker or (lambda frame: find_marker(frame, style=self.cfg.marker_style)),
            shift=injected.shift or measure,
            focus=injected.focus or (
                lambda frame, items, names: label_has_arrows(
                    frame, items, names, allow_dim_arrow=self.cfg.allow_dim_focus_arrow,
                )
            ),
            can_click=injected.can_click or can_click_interact,
            offscreen=injected.offscreen or offscreen_indicator,
            route=injected.route or find_route_dots,
            elevation=injected.elevation or read_marker_elevation,
            facing=injected.facing or player_facing,
        )
        self._reset()

    def _reset(self) -> None:
        self.pulses = 0
        self.elapsed = 0.0
        self.log: list[dict[str, Any]] = []
        self.signals: list[ReasonCode] = []
        self.focus_table: list[dict[str, Any]] = []
        self._retry = False
        self._h_est_next: float | None = None
        self._last_h: float | None = None
        self._lost = 0
        self._npc_waits = 0
        self._unstable = 0
        self._no_progress = 0
        self._focus_n = 0
        self._inside_track: list[float | None] = []
        self._best_m: float | None = None
        self._pending_note = ''
        self._blocked = BlockedMemory()
        self._block_key = BlockKey('quest', None, (0, 0))
        self._last_route_bearing: float | None = None
        self._names: tuple[str, ...] = ()
        self.facing_world: float | None = None
        self.last_facing_error: float | None = None
        self.last_target_bearing: float | None = None
        self._face_turns = 0
        self.facing_checks: list[dict[str, Any]] = []
        self._nav_marker: Marker | None = None
        self._route_count = 0
        self._round_index = 0
        self._measure_index = 0
        self._last_inside_marker: tuple[Marker, float, int] | None = None
        self._marker_reference: tuple[Marker, object, int] | None = None
        self._servo_pulses = 0
        self._servo_dir: str | None = None
        self._round_facing: Any = None
        self._last_facing_source = 'none'
        self._last_facing_deg: float | None = None
        self._pulse_facing_source: str | None = None
        self._pulse_facing_error: float | None = None
        self._pulse_servo_dir: str | None = None
        self._escape_history: list[tuple[float | None, bool]] = []
        self._camera_drags = 0
        self._camera_dead_drags = 0
        self._camera_last_heading: float | None = None
        self._bearing_error: float | None = None
        self._escape_phase = 'none'
        self._escape_cycles = 0

    def navigate(self, profile: QuestProfile) -> NavResult:
        """导航到 NPC 取景为止；每次调用都重置全部运行状态。"""
        self._reset()
        names = profile.contact_name_texts
        self._names = tuple(names)
        self._block_key = BlockKey(profile.event_id, None, (0, 0))
        self._blocked.clear()
        status = NavStatus.TIMEOUT_NAV
        note = 'max_rounds'
        try:
            for _ in range(self.cfg.max_rounds):
                self._round_index += 1
                rd = self._measure_round(names)
                self._stop_if_focused(rd)
                initial_marker = rd.marker
                if self.cfg.hold_plausible_focus or rd.last.button_lit:
                    rd = self._settle_focus(rd, names)
                inside_marker = rd.marker if rd.marker is not None and rd.marker.kind == 'inside' else initial_marker
                if inside_marker is not None and inside_marker.kind == 'inside':
                    marker_dist = math.hypot(inside_marker.x - self.cfg.center[0], inside_marker.y - self.cfg.center[1])
                    self._last_inside_marker = (inside_marker, marker_dist, self._round_index)
                if self._coast_marker_gap(rd):
                    continue
                states = rd.states
                arrows = len(states) >= 2 and tuple(states[-2:]) == (FocusState.ARROWS, FocusState.ARROWS)
                if rd.marker is not None and self._camera_bearing_step(rd, rd.marker, close=True):
                    continue
                if rd.marker is not None and states[-1] is not FocusState.ARROWS and self._face_target(rd, rd.marker):
                    continue
                effective_last = states[-1]
                if arrows:
                    self._pending_note = 'interact_missing'
                    effective_last = FocusState.PLAIN

                if rd.marker is None:
                    if rd.marker_unstable and self._unstable < self.cfg.max_unstable:
                        self._unstable += 1
                        continue
                    self._unstable = 0
                    adjacent_hidden = False
                    if rd.label_present and self._last_inside_marker is not None:
                        last_marker, last_dist, last_round = self._last_inside_marker
                        adjacent_hidden = (
                            last_marker.kind == 'inside'
                            and last_dist < self.cfg.label_zone_px * 1.5
                            and self._round_index - last_round <= 2
                        )
                    if adjacent_hidden:
                        assert self._last_inside_marker is not None
                        focus_rd = replace(rd, marker=self._last_inside_marker[0])
                        if self._close_alignment_step(focus_rd, None):
                            continue
                        self._focus_step(focus_rd, names, effective_last)
                        continue
                    npc_seen = rd.label_present or rd.offscreen[0]
                    if npc_seen:
                        self._npc_waits += 1
                        if self._npc_waits > self.cfg.max_npc_waits:
                            raise _Stop(NavStatus.LOST_TARGET, 'marker_absent_npc_seen')
                        self._emit(ReasonCode.WAIT_NPC_SCRIPTED)
                        self._wait(self.cfg.npc_wait_s)
                        continue
                    self._lost += 1
                    if self._lost >= self.cfg.lost_rounds:
                        raise _Stop(NavStatus.LOST_TARGET, 'marker_absent')
                    self._sleep(self.cfg.lost_wait)
                    continue

                self._lost = 0
                self._npc_waits = 0
                self._unstable = 0
                marker = rd.marker
                dist = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1])
                close = marker.kind == 'inside' and dist < self.cfg.close_marker_px
                zone = close or (rd.label_present and marker.kind == 'inside' and dist < self.cfg.label_zone_px)
                if zone:
                    self._retry = False
                    if self._close_alignment_step(rd, marker):
                        continue
                    self._focus_step(rd, names, effective_last)
                else:
                    dist_m = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1]) / PX_PER_M
                    focus_present = states[-1] is not FocusState.ABSENT or rd.label_present
                    if marker.kind == 'inside' and not focus_present:
                        self._escape_history.append((dist_m, False))
                    else:
                        self._escape_history.append((None if marker.kind != 'inside' else dist_m, focus_present))
                    if len(self._escape_history) > self.cfg.escape_trigger_window * 2:
                        self._escape_history = self._escape_history[-self.cfg.escape_trigger_window * 2:]
                    if self._camera_bearing_step(rd, marker):
                        continue
                    if (
                        self.cfg.escape_enabled
                        and self._escape_cycles < self.cfg.escape_max_cycles
                        and escape_triggered(self._escape_history, self.pulses, self.cfg)
                    ):
                        self._near_escape_cycle(rd)
                        continue
                    self._navigate_step(rd)
        except _Stop as stop:
            status = stop.status
            note = stop.note
        counts: dict[str, dict[str, int]] = {}
        for row in self.log:
            kind_counts = counts.setdefault(str(row.get('kind')), {})
            pulse_state = str(row.get('status'))
            kind_counts[pulse_state] = kind_counts.get(pulse_state, 0) + 1
        self._event('nav_stop', {
            'status': status.value,
            'note': note,
            'pulses': self.pulses,
            'pulse_states': counts,
        })
        return NavResult(
            status=status,
            pulses=self.pulses,
            log=tuple(self.log),
            elapsed=self.elapsed,
            reason=STATUS_REASON[status],
            signals=tuple(self.signals),
            focus_table=tuple(self.focus_table),
            note=note,
            facing_checks=tuple(self.facing_checks),
        )

    def _emit(self, reason: ReasonCode) -> None:
        self.signals.append(reason)

    def _guard(self, limits: bool) -> None:
        if self.ports.is_stopped():
            raise _Stop(NavStatus.USER_STOP)
        if limits and (self.pulses >= self.cfg.max_pulses or self.elapsed >= self.cfg.max_seconds):
            raise _Stop(NavStatus.TIMEOUT_NAV, 'limit')

    def _look(self) -> _Look:
        """取一帧世界画面；弱证据的瞬时非世界帧最多复核两次，强对话证据立即停。"""
        last: _Look | None = None
        last_screen = QuestScreen.UNKNOWN
        for attempt in range(3):
            self._guard(False)
            frame = self.ports.screenshot()
            if frame is None:
                raise _Stop(NavStatus.UNSAFE_SCREEN, 'no_frame')
            obs = self.sensors.observe(frame)
            screen, _ = classify(obs)
            if screen in self.cfg.allowed_world_screens:
                score, lit = self._read_lit(frame)
                return _Look(frame, obs, screen, score, lit)
            last = _Look(frame, obs, screen)
            last_screen = screen
            if screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE, QuestScreen.INTERTITLE):
                self.facing_world = None
                raise _Stop(NavStatus.UNSAFE_SCREEN, screen.value)
            if attempt < 2:
                self._sleep(0.3)
        del last
        self.facing_world = None
        raise _Stop(NavStatus.UNSAFE_SCREEN, last_screen.value)

    def _sleep(self, seconds: float) -> None:
        self._guard(False)
        if self.elapsed + seconds > self.cfg.max_seconds:
            raise _Stop(NavStatus.TIMEOUT_NAV, 'limit')
        self.ports.sleep(seconds)
        self.elapsed += seconds

    def _wait(self, seconds: float) -> None:
        remaining = float(seconds)
        for _ in range(math.ceil(max(remaining, 0.0))):
            step = min(1.0, remaining)
            if step <= 0.0:
                break
            self._sleep(step)
            remaining -= step

    def _event(self, kind: str, fields: dict[str, Any]) -> None:
        sink = self.ports.input_context.get('_event_sink')
        if callable(sink):
            sink(kind, fields)

    @staticmethod
    def _marker_fields(marker: Marker | None) -> dict[str, Any] | None:
        if marker is None:
            return None
        return {'x': marker.x, 'y': marker.y, 'kind': marker.kind}

    def _heading_one(self, frame: Any) -> float | None:
        if hasattr(frame, 'heading'):
            return float(frame.heading) % 360.0
        return camera_heading(frame)

    def _send(
        self,
        kind: str,
        h: float,
        b: float | None,
        phi: float,
        radius: float,
        hold: float,
        alpha: float | None = None,
        source: str = '',
    ) -> _Pulse:
        """发送一次摇杆脉冲并测量位移；focus 类脉冲只发送不测量。"""
        self._guard(True)
        pre = self._look()
        if pre.button_lit:
            self._event('interact_check_read', {'phase': 'pre_pulse', 'score': pre.lit_score, 'lit': True})
            pre = self._confirm_lit_read('pre_pulse_confirm')
            if pre.button_lit:
                self._stop_lit()
        x2, y2 = drag_target(self.cfg.joy_center, phi, radius)
        if self.elapsed + self.cfg.pulse_move + hold + self.cfg.settle > self.cfg.max_seconds:
            raise _Stop(NavStatus.TIMEOUT_NAV, 'limit')
        marker = self._nav_marker
        for key in tuple(self.ports.input_context):
            if not key.startswith('_'):
                del self.ports.input_context[key]
        self.ports.input_context.update({
            'nav_kind': kind,
            'alpha': alpha,
            'heading_deg': h,
            'bearing_deg': b,
            'phi_deg': phi,
            'source': source,
            'marker_x': marker.x if marker is not None else None,
            'marker_y': marker.y if marker is not None else None,
            'marker_kind': marker.kind if marker is not None else None,
            'route_dots': self._route_count,
            'facing_source': self._pulse_facing_source,
            'facing_error_deg': self._pulse_facing_error,
            'servo_dir': self._pulse_servo_dir,
        })
        if not self.ports.joystick(x2, y2, self.cfg.pulse_move, hold):
            raise _Stop(NavStatus.INPUT_FAILED, kind)
        self.facing_world = expected_theta(h, phi)
        self.pulses += 1
        self._block_note_pulse()
        self.elapsed += self.cfg.pulse_move + hold
        self._sleep(self.cfg.settle)
        post = self.ports.screenshot()
        lit_ready = self._post_pulse_lit(post, 'post_pulse')

        state: MoveState | None = None
        shift: Shift | None = None
        distance: float | None = None
        theta: float | None = None
        note = ''
        ambiguous_retry = False
        ambiguous_unresolved = False
        if lit_ready:
            note = 'interact_lit_after_pulse'
        elif kind not in ('focus_a', 'focus_b'):
            shift = self.sensors.shift(pre.frame, post)
            state = classify_move(shift)
            if state is MoveState.AMBIGUOUS:
                self._emit(ReasonCode.SHIFT_AMBIGUOUS)
                self._sleep(self.cfg.ambiguous_wait)
                post2 = self.ports.screenshot()
                lit_ready = self._post_pulse_lit(post2, 'post_retry')
                ambiguous_retry = True
                if lit_ready:
                    post = post2
                    state = None
                    shift = None
                    note = 'interact_lit_after_pulse'
                else:
                    shift2 = self.sensors.shift(pre.frame, post2)
                    if classify_move(shift2) is not MoveState.AMBIGUOUS:
                        shift = shift2
                        state = classify_move(shift2)
                        post = post2
                    else:
                        state = MoveState.STILL
                        ambiguous_unresolved = True
                        note = 'ambiguous_twice'
            if shift is not None:
                distance = math.hypot(shift.dx, shift.dy)
                theta = theta_move(shift)
        else:
            note = 'focus_no_measure'
        if self._pending_note:
            note = f'{note};{self._pending_note}' if note else self._pending_note
            self._pending_note = ''
        h_est = heading_from_move(theta, phi) if state is MoveState.MOVED and theta is not None else None
        self.log.append({
            'pulse': self.pulses,
            'kind': kind,
            'h': h,
            'h_est': h_est,
            'b': b,
            'phi': phi,
            'joy_x2': x2,
            'joy_y2': y2,
            'd_px': distance,
            'theta_move': theta,
            'status': state.value if state is not None else 'sent',
            'note': note,
            'hold': hold,
            'radius': radius,
            'alpha': alpha,
            'source': source,
            'facing_world': self.facing_world,
            'target_bearing': self.last_target_bearing,
            'facing_error': self.last_facing_error,
        })
        progress = None
        if state is MoveState.MOVED and distance is not None and theta is not None and b is not None:
            progress = move_progress(distance, theta, b)
        marker_before = self.sensors.marker(pre.frame)
        marker_after = self.sensors.marker(post)
        intent_id = self.ports.input_context.get('_last_intent_id')
        self._event('pulse_outcome', {
            'intent_id': intent_id if isinstance(intent_id, int) else None,
            'pulse_index': self.pulses,
            'nav_kind': kind,
            'state': state.value if state is not None else None,
            'shift_d_px': distance,
            'theta_deg': theta,
            'progress_px': progress,
            'shift_ok': None if state is None else not ambiguous_unresolved,
            'ambiguous_retry': ambiguous_retry,
            'heading_before_deg': h,
            'heading_after_deg': self._heading_one(post),
            'marker_before': self._marker_fields(marker_before),
            'marker_after': self._marker_fields(marker_after),
            'elapsed_s': self.elapsed,
        })
        if lit_ready:
            self._stop_lit()
        return _Pulse(state, shift, distance, theta, post)

    def _coast_marker_gap(self, rd: _Round) -> bool:
        if self.cfg.marker_gap_rounds <= 0:
            return False
        if rd.marker is not None:
            self._marker_reference = (rd.marker, rd.last.frame, self._round_index)
            return False
        if self._marker_reference is None:
            return False
        marker, frame, observed_round = self._marker_reference
        age = self._round_index - observed_round
        if age > self.cfg.marker_gap_rounds:
            return False
        shift = self.sensors.shift(frame, rd.last.frame)
        if (
            classify_move(shift) is not MoveState.STILL
            or math.hypot(shift.dx, shift.dy) > 1.5
            or math.hypot(shift.template_dx, shift.template_dy) > 1.5
        ):
            self._marker_reference = None
            return False
        # Keep the previous marker for diagnostics only: never steer from stale coordinates.
        self._event('marker_gap_hold', {'marker': self._marker_fields(marker), 'age_rounds': age})
        self._sleep(self.cfg.lost_wait)
        return True

    def _read_lit(self, frame: Any) -> tuple[float | None, bool]:
        if not self.cfg.use_lit_interact:
            return None, False
        score = interact_lit_score(frame)
        return score, score is not None and interact_lit(frame, score=score)

    def _stop_lit(self) -> None:
        self._guard(False)
        self._event('interact_confirmed', {'source': 'lit'})
        raise _Stop(NavStatus.FOCUSED, 'facing_unknown' if self.facing_world is None else '')

    def _confirm_lit_read(self, phase: str) -> _Look:
        self._sleep(self.cfg.heading_interval)
        look = self._look()
        self._event('interact_check_read', {'phase': phase, 'score': look.lit_score, 'lit': look.button_lit})
        return look

    def _post_pulse_lit(self, frame: Any, phase: str) -> bool:
        if not self.cfg.use_lit_interact:
            return False
        score, lit = self._read_lit(frame)
        self._event('interact_check_read', {'phase': phase, 'score': score, 'lit': lit})
        if not lit:
            return False
        screen, _ = classify(self.sensors.observe(frame))
        if screen not in self.cfg.allowed_world_screens:
            raise _Stop(NavStatus.UNSAFE_SCREEN, screen.value)
        return self._confirm_lit_read(f'{phase}_confirm').button_lit

    def _stop_if_focused(self, rd: _Round) -> None:
        looks = rd.looks[-2:]
        if len(looks) == 2 and all(look.button_lit for look in looks):
            self._stop_lit()
        states = rd.states[-2:]
        if states == (FocusState.ARROWS, FocusState.ARROWS) and self.sensors.can_click(rd.last.frame, states):
            raise _Stop(NavStatus.FOCUSED, 'facing_unknown' if self.facing_world is None else '')

    def _plausible_focus(self, rd: _Round, names: Sequence[str]) -> bool:
        """ARROWS already signals real proximity; AMBIGUOUS is plausible only when
        the NPC is independently close (fresh inside marker within 1.5 m) or the
        plate sits in the central x band."""
        if not self.cfg.hold_plausible_focus:
            return False
        state = rd.states[-1]
        if state in (FocusState.PLAIN, FocusState.ABSENT):
            return False
        if state is FocusState.ARROWS:
            return True
        marker = rd.last_marker or rd.marker
        label, _ = find_label(rd.last.obs.items, names)
        close_marker = (
            marker is not None and marker.kind == 'inside'
            and math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1]) <= 1.5 * PX_PER_M
        )
        in_band = label is not None and self.cfg.label_x_lo <= label.x <= self.cfg.label_x_hi
        return close_marker or in_band

    def _settle_focus(self, rd: _Round, names: Sequence[str]) -> _Round:
        """Hold position while the focus evidence is plausible but unconfirmed.

        A lit interact button is sufficient to hold position while awaiting
        a second lit read; otherwise the
        state must be plausible per `_plausible_focus`. Three still reads at
        0.4 s either confirm the click, degrade back to normal navigation, or
        stop unresolved. A lone lit reading never steers nor clicks that round.
        """
        if not rd.last.button_lit and not self._plausible_focus(rd, names):
            return rd
        for read in range(3):
            self._event('focus_hold', {
                'state': rd.states[-1].value,
                'read': read + 1,
                'interact_lit': rd.last.button_lit,
            })
            self._sleep(0.4)
            rd = self._measure_round(names, still_from=rd)
            self._stop_if_focused(rd)
            if not rd.last.button_lit and rd.states[-1] in (FocusState.PLAIN, FocusState.ABSENT):
                return rd
        raise _Stop(NavStatus.FOCUS_EXHAUSTED, 'focus_unresolved')

    def _measure_round(self, names: Sequence[str], *, still_from: _Round | None = None) -> _Round:
        self._measure_index += 1
        self._pulse_facing_source = None
        self._pulse_facing_error = None
        self._pulse_servo_dir = None
        looks: list[_Look] = []
        markers: list[Marker | None] = []
        states: list[FocusState] = []
        if still_from is not None:
            keep = max(1, self.cfg.heading_frames - 1)
            looks.extend(still_from.looks[-keep:])
            states.extend(still_from.states[-keep:])
            markers.append(still_from.last_marker)
        reads = 1 if still_from is not None else self.cfg.heading_frames
        for index in range(reads):
            if index:
                self._sleep(self.cfg.heading_interval)
            look = self._look()
            looks.append(look)
            markers.append(self.sensors.marker(look.frame))
            states.append(self.sensors.focus(look.frame, look.obs.items, names))
            if len(looks) >= 2 and looks[-1].button_lit and looks[-2].button_lit:
                break
        frames = tuple(look.frame for look in looks)
        h_fan = self.sensors.heading(frames)
        last_marker = markers[-1]
        unstable = False
        if len(markers) >= 2 and markers[-1] is not None and markers[-2] is not None and marker_stable(markers[-2], markers[-1]):
            marker = last_marker
        elif last_marker is not None:
            marker = None
            unstable = True
        else:
            marker = None
        last = looks[-1]
        route_dots = tuple(self.sensors.route(last.frame)) if self.cfg.use_route_dots else ()
        self._nav_marker = marker
        self._route_count = len(route_dots)
        label, label_ambiguous = find_label(last.obs.items, names)
        marker_distance = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1]) if marker is not None else None
        self._round_facing = self.sensors.facing(last.frame)
        facing_deg, facing_dice, facing_margin, facing_source = self._facing_details(last.frame)
        self._last_facing_deg = facing_deg
        self._last_facing_source = facing_source
        facing_error_round = None
        if marker is not None and facing_deg is not None:
            facing_error_round = wrap180(target_bearing(marker, center=self.cfg.center) - facing_deg)
        arrows_stable = 0
        for state in reversed(states):
            if state is not FocusState.ARROWS:
                break
            arrows_stable += 1
        if self._camera_last_heading is not None and h_fan is not None:
            if abs(wrap180(h_fan[0] - self._camera_last_heading)) < 3.0:
                self._camera_dead_drags += 1
                if self._camera_dead_drags >= 2:
                    self._emit(ReasonCode.WAIT_HEADING)
            else:
                self._camera_dead_drags = 0
            self._camera_last_heading = None
        self._event('nav_round', {
            'round_index': self._measure_index,

            'pulses': self.pulses,
            'marker': self._marker_fields(marker),
            'marker_distance_px': marker_distance,
            'marker_distance_m': None if marker_distance is None else marker_distance / PX_PER_M,
            'label': None if label is None or label_ambiguous else {'x': label.x, 'y': label.y, 'w': label.w, 'h': label.h},
            'focus_state': states[-1].value,
            'arrows_stable_count': arrows_stable,
            'interact_lit_score': last.lit_score,
            'interact_lit': last.button_lit,
            'camera_heading_deg': None if h_fan is None else h_fan[0],
            'facing_world_deg': self.facing_world,
            'facing_deg': facing_deg,
            'facing_dice': facing_dice,
            'facing_margin': facing_margin,
            'facing_error_deg': facing_error_round,
            'facing_source': facing_source,
            'servo_dir': self._servo_dir,
            'route_dots': len(route_dots),
            'escape_phase': self._escape_phase,
            'camera_bearing_error_deg': self._bearing_error,
            'camera_drag_count': self._camera_drags,
        })
        return _Round(
            looks=tuple(looks),
            h_fan=h_fan,
            marker=marker,
            marker_unstable=unstable,
            states=tuple(states),
            label_present=states[-1] is not FocusState.ABSENT,
            offscreen=self.sensors.offscreen(last.frame, last.obs.items),
            route_dots=route_dots,
            elevation=self.sensors.elevation(last.frame) if self.cfg.use_route_dots else MarkerElevation.UNKNOWN,
            last_marker=last_marker,
        )

    def _count_progress(self, kind: str, progress: float) -> None:
        if progress >= self.cfg.progress_min:
            self._no_progress = 0
        elif kind in ('primary', 'retry', 'forward', 'escape'):
            self._no_progress += 1
        if self._no_progress >= self.cfg.max_no_progress:
            raise _Stop(NavStatus.NO_NET_PROGRESS, 'consecutive_no_progress')

    def _goal_bearing(self, rd: _Round, marker: Marker) -> float:
        """目标方位；开关打开时用路线前瞻点，没路线点回退头像方位。"""
        fallback = target_bearing(marker, center=self.cfg.center)
        if not self.cfg.use_route_dots or not rd.route_dots:
            return fallback
        chain = order_chain(
            list(rd.route_dots),
            start=self.cfg.center,
            stair_flag=rd.elevation is MarkerElevation.UP,
            marker=(marker.x, marker.y),
            prev_bearing=self._last_route_bearing,
        )
        target = lookahead(chain, prev_bearing=self._last_route_bearing, stair_flag=rd.elevation is MarkerElevation.UP, start=self.cfg.center)
        if target is None:
            return fallback
        self._last_route_bearing = target.bearing
        return target.bearing

    def _block_note_pulse(self) -> None:
        if self.cfg.use_blocked_memory:
            self._blocked.note_pulse(self._block_key)

    def _camera_bearing_step(self, rd: _Round, marker: Marker, *, close: bool = False) -> bool:
        """Turn toward the marker when enabled and no nameplate is visible.

        Require a stable heading and marker, sufficient distance and bearing
        error, an available drag port, and remaining drag and failure budgets.
        Return True after a drag so this round does not move the joystick.
        """
        if self.ports.camera_drag is None:
            return False
        close_m = self.cfg.close_camera_bearing_m
        if close:
            if close_m is None or marker.kind != 'inside':
                return False
        elif not self.cfg.camera_bearing_enabled:
            return False
        if self._camera_dead_drags >= 2 or self._camera_drags >= self.cfg.camera_bearing_max_drags:
            return False
        if rd.states[-1] is not FocusState.ABSENT:
            return False
        if rd.h_fan is None or rd.marker_unstable:
            return False
        dist_px = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1])
        if close:
            if close_m is None or dist_px < 2.0 or dist_px / PX_PER_M > close_m:
                return False
        elif dist_px / PX_PER_M <= self.cfg.camera_face_min_m:
            return False
        heading = rd.h_fan[0]
        goal = target_bearing(marker, center=self.cfg.center) if close else self._goal_bearing(rd, marker)
        error = wrap180(goal - heading)
        self._bearing_error = error
        if abs(error) <= self.cfg.camera_bearing_min_error_deg:
            return False
        dx = bearing_drag_dx(error)
        if close:
            self._guard(True)
        self._event('camera_bearing', {
            'mode': 'close' if close else 'far',
            'dx': dx,
            'heading_deg': heading,
            'bearing_deg': goal,
            'error_deg': error,
        })
        ok = bool(self.ports.camera_drag(dx))
        self._camera_drags += 1
        self.log.append({
            'pulse': self.pulses,
            'kind': 'camera_bearing',
            'h': heading,
            'h_est': None,
            'b': goal,
            'phi': None,
            'joy_x2': None,
            'joy_y2': None,
            'd_px': None,
            'theta_move': None,
            'status': 'sent' if ok else 'failed',
            'note': f'camera_bearing dx:{dx} error:{error:.1f} heading:{heading:.1f}',
            'hold': 0.0,
            'radius': 0.0,
            'alpha': None,
            'source': 'camera',
            'facing_world': self.facing_world,
            'target_bearing': self.last_target_bearing,
            'facing_error': self.last_target_bearing and error,
        })
        if not ok:
            raise _Stop(NavStatus.INPUT_FAILED, 'camera_drag')
        # A heading change below three degrees counts as an ineffective drag.
        self._camera_last_heading = heading
        self._sleep(0.25)
        return True

    def _camera_face_step(self, rd: _Round, marker: Marker) -> bool:
        """远距离开关面向目标；发了一次镜头拖动返回 True，本轮不推摇杆。"""
        if not self.cfg.use_camera_face or self.ports.camera_drag is None:
            return False
        marker_m = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1]) / PX_PER_M
        if marker_m <= self.cfg.camera_face_min_m:
            return False
        label, _ambiguous = find_label(rd.last.obs.items, self._names)
        if label is None:
            return False
        # 脚下区域不用屏幕向量；继续按小地图方位走，避免贴脸目标造成镜头猛转。
        if math.hypot(label.x - self.cfg.feet_center[0], label.y - self.cfg.feet_center[1]) <= self.cfg.feet_zone_px:
            return False
        if abs(label.x - 960.0) <= CENTER_TOLERANCE_PX:
            return False
        dx = camera_dx_for_degrees(facing_error_deg(float(label.x)))
        ok = bool(self.ports.camera_drag(dx))
        self.log.append({
            'pulse': self.pulses,
            'kind': 'camera_face',
            'h': None,
            'h_est': None,
            'b': None,
            'phi': None,
            'joy_x2': None,
            'joy_y2': None,
            'd_px': None,
            'theta_move': None,
            'status': 'sent' if ok else 'failed',
            'note': f'camera_dx:{dx}',
            'hold': 0.0,
            'radius': 0.0,
            'alpha': None,
            'source': 'camera',
            'facing_world': self.facing_world,
            'target_bearing': self.last_target_bearing,
            'facing_error': self.last_facing_error,
        })
        if not ok:
            raise _Stop(NavStatus.INPUT_FAILED, 'camera_drag')
        self._sleep(0.25)
        return True

    def _plate_fallback_bearing(self, rd: _Round, h: float) -> float | None:
        """marker 与玩家重叠时用名牌屏幕 x 粗估目标方位。"""
        label, _ = find_label(rd.last.obs.items, self._names)
        if label is None:
            return None
        # 这里只需要左/前/右三个粗方向；名牌常被截到屏幕边缘，线性像素换算会严重低估侧后方角度。
        if abs(float(label.x) - 960.0) <= CENTER_TOLERANCE_PX:
            return h % 360.0
        return (h + 90.0 if float(label.x) < 960.0 else h - 90.0) % 360.0

    def _facing_details(self, frame: Any) -> tuple[float | None, float | None, float | None, str]:
        """当前轮的玩家朝向：优先视觉箭头，失败时回退到运动学估计。"""
        reading = self._round_facing if self._round_facing is not None else self.sensors.facing(frame)
        deg = getattr(reading, 'deg', None)
        if deg is None and isinstance(reading, (int, float)):
            deg = float(reading)
        if deg is not None:
            return float(deg) % 360.0, getattr(reading, 'dice', None), getattr(reading, 'margin', None), 'visual'
        if self.facing_world is not None:
            return self.facing_world, None, None, 'estimate'
        return None, None, None, 'none'

    def _close_radius(self, marker: Marker | None, radius: float) -> float:
        walk = self.cfg.close_joy_radius
        if walk is not None and marker is not None and marker.kind == 'inside':
            dist = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1])
            if dist <= 2.0 * PX_PER_M:
                return min(walk, radius)
        return radius

    def _close_alignment_step(self, rd: _Round, marker: Marker | None) -> bool:
        """PLAIN 时的近距面向/名牌伺服；发出一次脉冲才返回 True。"""
        if rd.states[-1] is not FocusState.PLAIN:
            return False
        reading = rd.h_fan
        h = reading[0] if reading is not None else self._last_h
        if h is None:
            return False
        source = 'fan' if reading is not None else 'last'
        facing_deg, _dice, _margin, facing_source = self._facing_details(rd.last.frame)
        label, label_ambiguous = find_label(rd.last.obs.items, self._names)
        if label_ambiguous:
            label = None
        dist = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1]) if marker is not None else None

        if marker is not None and dist is not None and dist >= self.cfg.facing_marker_min_px:
            bearing = target_bearing(marker, center=self.cfg.center)
            error = None if facing_deg is None else wrap180(bearing - facing_deg)
            self.last_target_bearing = bearing
            self.last_facing_error = None if error is None else abs(error)
            if error is None or abs(error) <= self.cfg.face_tolerance_deg:
                return False
            if self._face_turns >= self.cfg.face_max_turns:
                return False
            phi = joystick_phi(bearing, h)
            self._pulse_facing_source = facing_source
            self._pulse_facing_error = error
            self._pulse_servo_dir = 'face'
            self._servo_dir = 'face'
            radius = self._close_radius(marker, self.cfg.joy_radius)
            pulse = self._send('face', h, bearing, phi, radius, self.cfg.face_turn_hold, source=source)
            self._face_turns += 1
            if pulse.state is MoveState.MOVED and pulse.d is not None and pulse.d > 8.0:
                self._face_turns = self.cfg.face_max_turns
            return True

        if label is None or self._servo_pulses >= self.cfg.close_servo_max_pulses:
            return False
        # 贴边/被截断的名牌只能说明 NPC 多半在画面外，左右方向虽可知但伺服幅度不可控。
        if not (self.cfg.label_x_edge_lo < float(label.x) < self.cfg.label_x_edge_hi):
            return False
        if float(label.x) > self.cfg.label_x_hi:
            phi = -90.0
            servo_dir = 'right'
        elif float(label.x) < self.cfg.label_x_lo:
            phi = 90.0
            servo_dir = 'left'
        else:
            self._servo_dir = 'band'
            return False
        self._pulse_facing_source = facing_source
        self._pulse_facing_error = None
        self._pulse_servo_dir = servo_dir
        self._servo_dir = servo_dir
        bearing = (h + phi) % 360.0
        radius = self._close_radius(rd.marker, self.cfg.joy_radius)
        self._send('servo', h, bearing, phi, radius, self.cfg.short_hold, source=source)
        self._servo_pulses += 1
        return True

    def _face_context(self, rd: _Round, marker: Marker, h: float) -> tuple[float | None, float | None, bool]:
        """近距目标方位、面向误差和是否进入面向修正区。"""
        dist_px = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1])
        visible, meters = rd.offscreen
        label, _ = find_label(rd.last.obs.items, self._names)
        close = (
            dist_px <= 25.0
            or (visible and meters is not None and meters <= self.cfg.face_close_m)
            or label is not None
        )
        bearing = target_bearing(marker, center=self.cfg.center)
        # 只有几乎完全重叠、方位向量本身不可靠时才用名牌；5-8 px 的近距离 marker 仍然比粗左右判断准。
        if dist_px < 2.0:
            bearing = self._plate_fallback_bearing(rd, h) or bearing
        facing_deg, _dice, _margin, facing_source = self._facing_details(rd.last.frame)
        self._last_facing_source = facing_source
        error = None if facing_deg is None or bearing is None else abs(wrap180(bearing - facing_deg))
        return bearing, error, close

    def _face_target(self, rd: _Round, marker: Marker) -> bool:
        """近距离开环转向：角色被摇杆推向目标方向，即使被挡也会改变身体朝向。"""
        if not self.cfg.face_before_interact:
            self.last_target_bearing = None
            self.last_facing_error = None
            return False
        # 面向修正不得额外消耗 heading probe；没有现成朝向时先让正常接近流程建立它。
        reading = rd.h_fan
        h = reading[0] if reading is not None else self._last_h
        if h is None:
            self.last_target_bearing = None
            self.last_facing_error = None
            return False
        source = 'fan' if reading is not None else 'last'
        bearing, error, close = self._face_context(rd, marker, h)
        self.last_target_bearing = bearing
        self.last_facing_error = error
        if close:
            if error is None:
                action = 'unknown'
            elif error <= self.cfg.face_tolerance_deg:
                action = 'aligned'
            elif self._face_turns >= self.cfg.face_max_turns:
                action = 'max_turns'
            else:
                action = 'turn'
            self.facing_checks.append({
                'pulse': self.pulses,
                'h': h,
                'facing_world': self.facing_world,
                'facing_deg': self._last_facing_deg,
                'facing_source': self._last_facing_source,
                'target_bearing': bearing,
                'facing_error': error,
                'action': action,
            })
        if not close or bearing is None or error is None or error <= self.cfg.face_tolerance_deg:
            return False
        if self._face_turns >= self.cfg.face_max_turns:
            return False
        phi = joystick_phi(bearing, h)
        radius = self._close_radius(marker, self.cfg.joy_radius)
        pulse = self._send('face', h, bearing, phi, radius, self.cfg.face_turn_hold, source=source)
        self._face_turns += 1
        # 转向脉冲意外走出太远时，下一轮回到正常接近，不继续原地扫角。
        if pulse.state is MoveState.MOVED and pulse.d is not None and pulse.d > 8.0:
            self._face_turns = self.cfg.face_max_turns
        return True

    def _navigate_step(self, rd: _Round) -> None:
        marker = rd.marker
        assert marker is not None
        dist = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1])
        self._inside_track.append(dist if marker.kind == 'inside' else None)
        edge = self.cfg.no_net_window + 1
        if len(self._inside_track) >= edge:
            before = self._inside_track[-edge]
            after = self._inside_track[-1]
            if before is not None and after is not None and before - after < self.cfg.no_net_drop:
                raise _Stop(NavStatus.NO_NET_PROGRESS, 'marker_distance_not_dropping')

        visible, meters = rd.offscreen
        regressed = False
        if visible and meters is not None:
            if self._best_m is None or meters < self._best_m:
                self._best_m = meters
            regressed = meters - self._best_m >= self.cfg.meters_regress

        if self._camera_face_step(rd, marker):
            return
        h, source = self._heading(rd)
        b = self._goal_bearing(rd, marker)
        phi = joystick_phi(b, h)
        kind = 'retry' if self._retry else 'primary'
        marker_m = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1]) / PX_PER_M
        hold = self.cfg.short_hold if self.cfg.use_camera_face and marker_m <= self.cfg.camera_face_min_m else self.cfg.pulse_hold
        pulse = self._send(kind, h, b, phi, self.cfg.joy_radius, hold, source=source)

        if pulse.state is MoveState.MOVED and pulse.theta is not None and pulse.d is not None:
            if self.cfg.use_blocked_memory:
                self._blocked.mark_moved(self._block_key, pulse.theta)
            progress = move_progress(pulse.d, pulse.theta, b)
            if regressed:
                progress = -pulse.d
            self._count_progress(kind, progress)
            self._retry = False
            if (
                kind in ('primary', 'retry')
                and pulse.shift is not None
                and pulse.d >= self.cfg.h_est_min_d
                and agree(pulse.shift)
                and abs(wrap180(pulse.theta - expected_theta(h, phi))) > self.cfg.h_est_dev
            ):
                self._h_est_next = heading_from_move(pulse.theta, phi)
            self._last_h = h if self._h_est_next is None else self._h_est_next
            return

        self._count_progress(kind, 0.0)
        if kind == 'primary':
            self._emit(ReasonCode.PULSE_NOT_MOVED)
            self._retry = True
            return
        self._emit(ReasonCode.PULSE_BLOCKED)
        self._retry = False
        if self.cfg.use_blocked_memory:
            self._blocked.mark_blocked(self._block_key, b)
        self._escape(rd, h, b, phi)

    def _fresh_heading_frames(self) -> tuple[Any, ...]:
        frames: list[Any] = []
        for index in range(self.cfg.heading_frames):
            if index:
                self._sleep(self.cfg.heading_interval)
            frames.append(self._look().frame)
        return tuple(frames)

    def _heading(self, rd: _Round) -> tuple[float, str]:
        if self._h_est_next is not None:
            h = self._h_est_next
            self._h_est_next = None
            self._last_h = h
            return h, 'est'

        reading = rd.h_fan
        for attempt in range(1 + self.cfg.heading_retries):
            if attempt:
                reading = self.sensors.heading(self._fresh_heading_frames())
            if reading is not None:
                h = reading[0]
                self._last_h = h
                return h, 'fan'
            self._emit(ReasonCode.WAIT_HEADING)
            self._sleep(self.cfg.heading_wait)

        for _ in range(self.cfg.max_heading_probes):
            h_guess = self._last_h if self._last_h is not None else 0.0
            b = target_bearing(rd.marker, center=self.cfg.center) if rd.marker is not None else h_guess
            phi = joystick_phi(b, h_guess)
            pulse = self._send('probe', h_guess, b, phi, self.cfg.joy_radius, self.cfg.short_hold, source='probe')
            if (
                pulse.state is MoveState.MOVED
                and pulse.shift is not None
                and agree(pulse.shift)
                and pulse.d is not None
                and pulse.d >= self.cfg.moved_px
                and pulse.theta is not None
            ):
                h = heading_from_move(pulse.theta, phi)
                self._last_h = h
                return h, 'probe'
            reading = self.sensors.heading(self._fresh_heading_frames())
            if reading is not None:
                h = reading[0]
                self._last_h = h
                return h, 'fan'
            self._emit(ReasonCode.WAIT_HEADING)
            self._sleep(self.cfg.heading_wait)
        raise _Stop(NavStatus.HEADING_UNREADABLE, 'probe_exhausted')

    def _escape(self, rd: _Round, h: float, b: float, phi: float) -> None:
        """pulse_blocked 后的扫角、前进、续行与后退流程。"""
        del rd
        phi_base = phi
        escaped = False
        if self.cfg.use_blocked_memory:
            sectors = self._blocked.order_sectors(self._block_key, b)
            attempts = [(wrap180(sector - b), sector) for sector in sectors]
        else:
            attempts = [(alpha, None) for alpha in self.cfg.sweep_alphas]
        for attempt_index, (alpha, sector) in enumerate(attempts):
            if sector is None:
                sweep_phi = wrap180(phi_base + alpha)
            else:
                sweep_phi = joystick_phi(float(sector), h)
            sweep_hold = min(self.cfg.pulse_hold, self.cfg.sweep_hold + 0.1 * attempt_index) if self.cfg.use_blocked_memory else self.cfg.sweep_hold
            sweep = self._send('sweep', h, b, sweep_phi, self.cfg.joy_radius, sweep_hold, alpha=alpha)
            if sweep.state is not MoveState.MOVED:
                if self.cfg.use_blocked_memory:
                    self._blocked.mark_blocked(self._block_key, float(sector if sector is not None else wrap180(b + alpha)))
                continue
            if self.cfg.use_blocked_memory and sweep.theta is not None:
                self._blocked.mark_moved(self._block_key, sweep.theta)
            rd2 = self._measure_round(())
            if rd2.marker is None:
                return
            h2, source2 = self._heading(rd2)
            b2 = target_bearing(rd2.marker, center=self.cfg.center)
            phi2 = joystick_phi(b2, h2)
            forward = self._send('forward', h2, b2, phi2, self.cfg.joy_radius, self.cfg.pulse_hold, source=source2)
            progress = 0.0
            if forward.state is MoveState.MOVED and forward.d is not None and forward.theta is not None:
                progress = move_progress(forward.d, forward.theta, b2)
            self._count_progress('forward', progress)
            if forward.state is not MoveState.MOVED:
                phi_base = phi2
                continue
            for _ in range(self.cfg.escape_forward):
                extra = self._send('escape', h2, b2, phi2, self.cfg.joy_radius, self.cfg.pulse_hold, source='escape')
                extra_progress = 0.0
                if extra.state is MoveState.MOVED and extra.d is not None and extra.theta is not None:
                    extra_progress = move_progress(extra.d, extra.theta, b2)
                self._count_progress('escape', extra_progress)
                if extra.d is None or extra.d < self.cfg.escape_min_d:
                    break
                marker = self.sensors.marker(extra.post_frame)
                if marker is None:
                    break
                dist = math.hypot(marker.x - self.cfg.center[0], marker.y - self.cfg.center[1])
                if marker.kind == 'inside' and dist < 2 * self.cfg.close_marker_px:
                    break
            escaped = True
            return
        if escaped:
            return

        back_phi = wrap180(phi_base + 180.0)
        for _ in range(2):
            self._send('back', h, b, back_phi, self.cfg.joy_radius, self.cfg.pulse_hold, alpha=180.0)
        rd3 = self._measure_round(())
        if rd3.marker is None:
            return
        h3, source3 = self._heading(rd3)
        b3 = target_bearing(rd3.marker, center=self.cfg.center)
        phi3 = joystick_phi(b3, h3)
        final = self._send('forward', h3, b3, phi3, self.cfg.joy_radius, self.cfg.pulse_hold, source=source3)
        progress = 0.0
        if final.state is MoveState.MOVED and final.d is not None and final.theta is not None:
            progress = move_progress(final.d, final.theta, b3)
        self._count_progress('forward', progress)
        if final.state is not MoveState.MOVED:
            raise _Stop(NavStatus.BLOCKED, 'sealed')

    def _near_escape_cycle(self, rd: _Round) -> None:
        """近而无路的有界脱困：每轮最多 3 次扫角脉冲，角度取 (+90, -90, 180)。

        距离较脱困前最小值再降 escape_drop_m 或铭牌出现即成功，历史清零；
        两个 cycle 都失败则回到正常流程（原有的 no_net_progress 停手不变）。
        """
        self._escape_cycles += 1
        self._escape_phase = f'cycle{self._escape_cycles}'
        history_distances = [dist for dist, _focus in self._escape_history if dist is not None]
        pre_min = min(history_distances) if history_distances else None
        succeeded = False
        alphas = (90.0, -90.0, 180.0)
        for alpha in alphas:
            self._guard(True)
            rd_now = self._measure_round(())
            if rd_now.marker is None:
                break
            if rd_now.label_present:
                succeeded = True
                break
            if pre_min is not None:
                now_m = math.hypot(rd_now.marker.x - self.cfg.center[0], rd_now.marker.y - self.cfg.center[1]) / PX_PER_M
                if now_m <= pre_min - self.cfg.escape_drop_m:
                    succeeded = True
                    break
            h, source = self._heading(rd_now)
            b = target_bearing(rd_now.marker, center=self.cfg.center)
            phi = wrap180(joystick_phi(b, h) + alpha)
            self._send('sweep', h, b, phi, self.cfg.joy_radius, self.cfg.escape_pulse_hold, alpha=alpha, source=source)
            rd_after = self._measure_round(())
            if rd_after.label_present:
                succeeded = True
                break
            if rd_after.marker is not None and pre_min is not None:
                after_m = math.hypot(rd_after.marker.x - self.cfg.center[0], rd_after.marker.y - self.cfg.center[1]) / PX_PER_M
                if after_m <= pre_min - self.cfg.escape_drop_m:
                    succeeded = True
                    break
        self._escape_phase = 'none'
        if succeeded:
            self._escape_cycles = 0
            self._escape_history.clear()
            self._no_progress = 0

    def _focus_step(self, rd: _Round, names: Sequence[str], effective_last: FocusState | None = None) -> None:
        """近距离取景：先试相对 NPC 的视角，再试绝对相机方向。"""
        del names
        state = effective_last if effective_last is not None else rd.states[-1]
        if self.focus_table and not self.focus_table[-1].get('after'):
            self.focus_table[-1]['after'] = state.value

        family_a = len(self.cfg.focus_nudges)
        family_b = len(self.cfg.absolute_camera_dirs)
        total = min(family_a + family_b, self.cfg.max_focus_pulses)
        if self._focus_n >= total:
            if (
                state is FocusState.ABSENT
                and rd.offscreen[0]
                and rd.offscreen[1] is not None
                and rd.offscreen[1] > self.cfg.level_min_m
            ):
                raise _Stop(NavStatus.LEVEL_MISMATCH, 'offscreen_level')
            tried = ','.join(str(item.get('alpha_or_dir')) for item in self.focus_table)
            raise _Stop(NavStatus.FOCUS_EXHAUSTED, f'tried:{tried}')

        if state is FocusState.PLAIN:
            self._emit(ReasonCode.FOCUS_PLAIN)
        note = ''
        if state is FocusState.AMBIGUOUS:
            note = 'focus_ambiguous'

        index = self._focus_n
        if index < family_a:
            family = 'A'
            alpha = self.cfg.focus_nudges[index]
            h, source = self._heading(rd)
            marker = rd.marker
            if marker is None:
                return
            b = target_bearing(marker, center=self.cfg.center)
            phi = wrap180(joystick_phi(b, h) + alpha)
            radius = self._close_radius(marker, self.cfg.joy_radius)
            alpha_or_dir: float = alpha
            kind = 'focus_a'
        else:
            family = 'B'
            direction = self.cfg.absolute_camera_dirs[index - family_a]
            h = self._last_h if self._last_h is not None else 0.0
            marker = rd.marker
            b = target_bearing(marker, center=self.cfg.center) if marker is not None else None
            phi = direction
            radius = self._close_radius(marker, self.cfg.nudge_radius)
            alpha_or_dir = direction
            kind = 'focus_b'
            source = 'absolute'
        entry: dict[str, Any] = {
            'family': family,
            'alpha_or_dir': alpha_or_dir,
            'phi': phi,
            'radius': radius,
            'after': '',
        }
        if note:
            entry['note'] = note
        self.focus_table.append(entry)
        self._send(kind, h, b, phi, radius, self.cfg.short_hold, alpha=alpha_or_dir, source=source)
        self._focus_n += 1
