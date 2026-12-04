"""同伴任务导航的二维假世界：确定性、不读图、不真实睡眠。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from knock_knock_mac.quest.focus import FocusState
from knock_knock_mac.quest.geometry import wrap180, wrap360
from knock_knock_mac.quest.minimap import PLAYER_CENTER, Marker
from knock_knock_mac.quest.navigator import NavSensors
from knock_knock_mac.quest.observer import QuestObservation
from knock_knock_mac.quest.ports import QuestPorts
from knock_knock_mac.quest.shift import Shift
from knock_knock_mac.trust.decisions import OcrItem

JOY_CENTER = (381.0, 779.0)


@dataclass(frozen=True)
class Rect:
    """实心障碍矩形，世界坐标单位约等于小地图像素。"""

    x1: float
    y1: float
    x2: float
    y2: float

    def contains(self, x: float, y: float, pad: float = 0.8) -> bool:
        return self.x1 - pad <= x <= self.x2 + pad and self.y1 - pad <= y <= self.y2 + pad


@dataclass(frozen=True)
class SimFrame:
    """一次截图时的世界快照。"""

    world: SimWorld
    x: float
    y: float
    heading: float
    facing: float
    npc_x: float
    npc_y: float
    time: float
    mode: str
    marker_visible: bool
    frame_id: int


@dataclass
class SimWorld:
    """小型二维世界。角度 0=东，逆时针为正；y 向南。"""

    player_x: float = 0.0
    player_y: float = 0.0
    npc_x: float = 80.0
    npc_y: float = 0.0
    heading: float = 0.0
    facing: float = 0.0
    walls: list[Rect] = field(default_factory=list)
    npc_route: list[tuple[float, float]] = field(default_factory=list)
    npc_speed: float = 0.0
    drop_first: bool = False
    inertia: bool = False
    heading_noise: float = 0.0
    heading_outliers: bool = False
    foreign_after_calls: int | None = None
    stop_after_calls: int | None = None
    force_input_failure: bool = False
    label_mode: str = 'normal'
    level_mismatch: bool = False
    offscreen_meters: float | None = None
    marker_gaps: list[tuple[float, float]] = field(default_factory=list)
    label_without_marker: bool = False
    time: float = 0.0
    mode: str = 'world'
    player_radius: float = 0.8
    sliding: bool = True
    camera_drift: float = 0.25
    move_scale: float = 1.0

    joystick_calls: int = 0
    dropped_calls: list[int] = field(default_factory=list)
    frame_counter: int = 0
    heading_reads: int = 0
    heading_bias: float = 0.0
    heading_bias_reads: int = 0
    previous_move_dx: float = 0.0
    previous_move_dy: float = 0.0
    route_index: int = 0

    def capture(self) -> SimFrame:
        self.frame_counter += 1
        return SimFrame(
            world=self,
            x=self.player_x,
            y=self.player_y,
            heading=self.heading,
            facing=self.facing,
            npc_x=self.npc_x,
            npc_y=self.npc_y,
            time=self.time,
            mode=self.mode,
            marker_visible=self.marker_visible(),
            frame_id=self.frame_counter,
        )

    def marker_visible(self) -> bool:
        return not any(start <= self.time < end for start, end in self.marker_gaps)

    def advance_time(self, seconds: float) -> None:
        end_time = self.time + seconds
        step = 0.05
        steps = max(1, math.ceil(seconds / step))
        for _ in range(steps):
            dt = min(step, end_time - self.time)
            if dt <= 0.0:
                break
            self.time += dt
            self._move_npc(dt)

    def _move_npc(self, dt: float) -> None:
        if not self.npc_route or self.route_index >= len(self.npc_route) or self.npc_speed <= 0.0:
            return
        target_x, target_y = self.npc_route[self.route_index]
        dx = target_x - self.npc_x
        dy = target_y - self.npc_y
        dist = math.hypot(dx, dy)
        if dist < 0.05:
            self.route_index += 1
            return
        travel = min(dist, self.npc_speed * dt)
        self.npc_x += dx / dist * travel
        self.npc_y += dy / dist * travel

    def blocked(self, x: float, y: float) -> bool:
        return any(rect.contains(x, y, self.player_radius) for rect in self.walls)

    def _slide_step(self, dx: float, dy: float) -> tuple[float, float]:
        nx = self.player_x + dx
        ny = self.player_y + dy
        if not self.blocked(nx, ny):
            return dx, dy
        if not self.sliding:
            return 0.0, 0.0
        if not self.blocked(self.player_x + dx, self.player_y):
            return dx, 0.0
        if not self.blocked(self.player_x, self.player_y + dy):
            return 0.0, dy
        return 0.0, 0.0

    def _move_player(self, dx: float, dy: float) -> tuple[float, float]:
        distance = math.hypot(dx, dy)
        if distance <= 0.0:
            return 0.0, 0.0
        steps = max(1, math.ceil(distance / 0.5))
        total_x = 0.0
        total_y = 0.0
        for _ in range(steps):
            moved_x, moved_y = self._slide_step(dx / steps, dy / steps)
            self.player_x += moved_x
            self.player_y += moved_y
            total_x += moved_x
            total_y += moved_y
            if moved_x == 0.0 and moved_y == 0.0:
                break
        return total_x, total_y

    def joystick(self, x2: float, y2: float, move_time: float, hold_time: float) -> bool:
        """按真实公式反解 phi；世界移动方向为 ``heading + phi``。"""
        self.joystick_calls += 1
        if self.force_input_failure:
            return False
        dx_drag = x2 - JOY_CENTER[0]
        dy_drag = y2 - JOY_CENTER[1]
        phi = math.degrees(math.atan2(-dx_drag, -dy_drag))
        radius_fraction = min(1.0, math.hypot(dx_drag, dy_drag) / 80.0)
        self.advance_time(move_time + hold_time)
        dropped = self.drop_first and self.joystick_calls == 1
        if dropped:
            self.dropped_calls.append(self.joystick_calls)
        else:
            theta = wrap360(self.heading + phi)
            speed = 31.0 * (hold_time / 0.9) * radius_fraction * self.move_scale
            dx = speed * math.cos(math.radians(theta))
            dy = -speed * math.sin(math.radians(theta))
            if self.inertia:
                dx += 0.2 * self.previous_move_dx
                dy += 0.2 * self.previous_move_dy
            npc_dx = self.npc_x - self.player_x
            npc_dy = self.npc_y - self.player_y
            npc_dist = math.hypot(npc_dx, npc_dy)
            if npc_dist > 0.1:
                toward = (dx * npc_dx + dy * npc_dy) / npc_dist
                if toward > 0.0 and npc_dist - toward < 5.0:
                    scale = max(0.0, (npc_dist - 5.0) / toward)
                    dx *= scale
                    dy *= scale
            old_heading = self.heading
            moved_x, moved_y = self._move_player(dx, dy)
            self.previous_move_dx = moved_x
            self.previous_move_dy = moved_y
            self.facing = theta
            self.heading = wrap360(self.heading + self.camera_drift * wrap180(theta - self.heading))
            if self.heading_outliers and abs(wrap180(theta - old_heading)) > 60.0:
                self.heading_bias = 70.0
                self.heading_bias_reads = 1
        if self.foreign_after_calls is not None and self.joystick_calls >= self.foreign_after_calls:
            self.mode = 'dialogue'
        return True

    def screenshot(self) -> SimFrame:
        return self.capture()

    def sleep(self, seconds: float) -> None:
        self.advance_time(seconds)

    def is_stopped(self) -> bool:
        return self.stop_after_calls is not None and self.joystick_calls >= self.stop_after_calls

    def ocr(self, frame: SimFrame, rect: tuple[int, int, int, int] | None = None) -> tuple[OcrItem, ...]:
        del frame, rect
        return ()

    def click(self, x: int, y: int, wait: float) -> bool:
        del x, y, wait
        return True

    def now(self) -> float:
        return self.time

    def ports(self) -> QuestPorts:
        return QuestPorts(
            screenshot=self.screenshot,
            ocr=self.ocr,
            click=self.click,
            joystick=self.joystick,
            sleep=self.sleep,
            is_stopped=self.is_stopped,
            now=self.now,
        )

    def observe(self, frame: SimFrame) -> QuestObservation:
        if frame.mode == 'dialogue':
            return QuestObservation(
                items=(OcrItem(text='……', x=500, y=880),),
                option_icon_rows=(),
                continue_arrow=(1500, 930),
                tracker_text=None,
                toast_text=None,
                hud_accompany=False,
            )
        items: tuple[OcrItem, ...] = ()
        dx = frame.npc_x - frame.x
        dy = frame.npc_y - frame.y
        dist = math.hypot(dx, dy)
        bearing = math.degrees(math.atan2(-dy, dx)) % 360.0 if dist else frame.heading
        relative = wrap180(bearing - frame.heading)
        if dist <= 28.0 and abs(relative) <= 105.0:
            # 与 camera.py 的 19.5 px/deg 一致：相对镜头向左为正，屏幕 x 向左减小。
            x = max(260.0, min(1440.0, 960.0 - relative * 19.5))
            items = (OcrItem(text='露西', x=x, y=500.0),)
        return QuestObservation(
            items=items,
            option_icon_rows=(),
            continue_arrow=None,
            tracker_text='邀约同行',
            toast_text=None,
            hud_accompany=True,
        )

    def marker(self, frame: SimFrame) -> Marker | None:
        if not frame.marker_visible:
            return None
        dx = frame.npc_x - frame.x
        dy = frame.npc_y - frame.y
        dist = math.hypot(dx, dy)
        if dist <= 0.0:
            mx = my = 0.0
        else:
            scale = min(1.0, 61.5 / dist)
            mx = dx * scale
            my = dy * scale
        x = PLAYER_CENTER[0] + mx
        y = PLAYER_CENTER[1] + my
        return Marker(x=x, y=y, kind='inside' if dist < 62.0 else 'edge')

    def heading_sensor(self, frames: tuple[SimFrame, ...] | list[SimFrame]) -> tuple[float, float] | None:
        if not frames:
            return None
        self.heading_reads += 1
        noise_pattern = (-0.6, 0.4, -0.2, 0.8, -0.4, 0.6)
        noise = self.heading_noise * noise_pattern[(self.heading_reads - 1) % len(noise_pattern)] if self.heading_noise else 0.0
        bias = 0.0
        if self.heading_bias_reads > 0:
            bias = self.heading_bias
            self.heading_bias_reads -= 1
        return wrap360(frames[-1].heading + noise + bias), 0.0

    def shift_sensor(self, a: SimFrame, b: SimFrame) -> Shift:
        dx = -(b.x - a.x)
        dy = -(b.y - a.y)
        return Shift(dx, dy, 1.0, dx, dy, 1.0, 1)

    def focus_state(self, frame: SimFrame, items: object, names: object) -> FocusState:
        del items, names
        if self.label_mode == 'absent':
            return FocusState.ABSENT
        dx = frame.npc_x - frame.x
        dy = frame.npc_y - frame.y
        dist = math.hypot(dx, dy)
        if dist > 28.0:
            return FocusState.ABSENT
        if self.level_mismatch:
            return FocusState.ABSENT
        bearing = math.degrees(math.atan2(-dy, dx)) % 360.0
        if abs(wrap180(bearing - frame.heading)) > 105.0:
            return FocusState.ABSENT
        if self.label_mode == 'plain':
            return FocusState.PLAIN
        if abs(wrap180(bearing - frame.facing)) <= 45.0:
            return FocusState.ARROWS
        return FocusState.PLAIN

    def can_click(self, frame: SimFrame, states: object) -> bool:
        del frame
        values = list(states)
        return len(values) >= 2 and values[-1] is FocusState.ARROWS and values[-2] is FocusState.ARROWS

    def offscreen(self, frame: SimFrame, items: object) -> tuple[bool, float | None]:
        del frame, items
        if self.offscreen_meters is not None:
            return True, self.offscreen_meters
        if self.level_mismatch:
            return True, 4.2
        return False, None

    def sensors(self) -> NavSensors:
        return NavSensors(
            observe=self.observe,
            heading=self.heading_sensor,
            marker=self.marker,
            shift=self.shift_sensor,
            focus=self.focus_state,
            can_click=self.can_click,
            offscreen=self.offscreen,
        )
