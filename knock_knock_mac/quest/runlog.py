"""同伴任务运行日志：ghi-trước JSONL writer、读取、resume 决策和 run_logged 包装。

每个 run 一个 ``quest_runs/<run_id>.jsonl``：intent 在输入发出前 fsync，
result 在 ack 后补写。文件只能追加写坏尾部，读取侧按行容错。
"""
from __future__ import annotations

import json
import os
import re
import time
import zlib
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Mapping

from ..trust.textnorm import equals
from .errors import REASON_GROUPS, ReasonCode, ReasonGroup
from .invite import tracker_owner
from .observer import QuestObservation, build_observation
from .ports import QuestPorts
from .profiles import QuestProfile, QuestStepKind
from .progress import LockConflict, LockState, ProgressUnreadable, QuestProgressStore
from .screens import QuestScreen, choice_options, classify


@dataclass(frozen=True)
class RunResult:
    """单个任务一次的最终结果或停手原因。"""

    run_id: str
    character_id: str
    event_id: str
    status: ReasonCode
    warnings: tuple[ReasonCode, ...] = ()
    legacy_run_id: str | None = None


@dataclass(frozen=True)
class RunSummary:
    """一次插件运行内全部任务结果的汇总。"""

    run_id: str
    results: tuple[RunResult, ...]
    dry_run: bool = False
    perception_probe: bool = False


# ---------------------------------------------------------------- writer

_RUN_ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')


class RunlogUnwritable(OSError):
    """运行日志不可写；一旦落锁，之后所有写入都立即失败。"""


def _jsonable(value: Any) -> Any:
    """Enum 转 value、Path 转字符串，容器递归；其余原样交给 json。"""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


class RunLogWriter:
    """一行一条 JSON 的追加 writer；每行 flush + fsync。"""

    def __init__(
        self,
        path: Path,
        run_id: str,
        *,
        fsync_fn: Callable[[int], None] = os.fsync,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.path = Path(path)
        self.run_id = run_id
        self._fsync_fn = fsync_fn
        self._clock = clock
        self._file: Any = None
        self._seq = 0
        self.failed = False

    def open(self) -> None:
        """建目录并以追加二进制打开；失败抛 RunlogUnwritable。"""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._file = open(self.path, 'ab')
        except OSError as exc:
            self.failed = True
            raise RunlogUnwritable(f'运行日志不可写: {self.path}') from exc

    def write(self, kind: str, **fields: Any) -> int:
        """写一行并 fsync，返回 seq；任何失败都落锁并抛 RunlogUnwritable。"""
        if self.failed:
            raise RunlogUnwritable(f'运行日志已落锁: {self.path}')
        if self._file is None:
            self.failed = True
            raise RunlogUnwritable(f'运行日志未打开: {self.path}')
        seq = self._seq + 1
        record = {
            'flow': 'quest',
            'seq': seq,
            'ts': self._clock(),
            'run_id': self.run_id,
            'kind': kind,
            **fields,
        }
        try:
            line = json.dumps(_jsonable(record), ensure_ascii=False).encode('utf-8') + b'\n'
            self._file.write(line)
            self._file.flush()
            self._fsync_fn(self._file.fileno())
        except (OSError, ValueError) as exc:
            self.failed = True
            raise RunlogUnwritable(f'运行日志写入失败: {self.path}') from exc
        self._seq = seq
        return seq

    def close(self) -> None:
        """关闭文件；关闭错误不再抛出。"""
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
            self._file = None


# ---------------------------------------------------------------- 路径与清理


def quest_runs_dir(base: Path) -> Path:
    """runlog 目录：``<base>/quest_runs``。"""
    return Path(base) / 'quest_runs'


def quest_run_path(base: Path, run_id: str) -> Path:
    """一个 run 的 jsonl 路径；run_id 含路径字符直接拒绝。"""
    if not _RUN_ID_RE.match(run_id):
        raise ValueError(f'run_id 不合法: {run_id!r}')
    return quest_runs_dir(base) / f'{run_id}.jsonl'


def prune_runs(directory: Path, keep: int = 30, protect: Path | None = None) -> None:
    """按 (mtime_ns, name) 删除超出 keep 的最旧 jsonl 及同名 png；best-effort。"""
    directory = Path(directory)
    protect = Path(protect) if protect is not None else None
    try:
        files = sorted(
            (p for p in directory.glob('*.jsonl') if p.is_file()),
            key=lambda p: (p.stat().st_mtime_ns, p.name),
        )
    except OSError:
        return
    excess = len(files) - keep
    if excess <= 0:
        return
    for path in files:
        if excess <= 0:
            break
        if protect is not None and path == protect:
            continue
        try:
            path.unlink()
            excess -= 1
        except OSError:
            continue
        for png in directory.glob(f'{path.stem}*.png'):
            try:
                png.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------- 读取

@dataclass(frozen=True)
class RunRead:
    """一次 runlog 读取结果；tail_corrupt 表示最后一行被截断。"""

    events: tuple[dict[str, Any], ...]
    tail_corrupt: bool
    skipped: int


def read_run(path: Path) -> RunRead:
    """按行读取 runlog；只保留 flow=quest 的 JSON object，坏行绝不抛出。"""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return RunRead((), False, 0)
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        text = raw.decode('utf-8', errors='replace')
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines = lines[:-1]
    events: list[dict[str, Any]] = []
    skipped = 0
    tail_corrupt = False
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        last = index == len(lines) - 1
        try:
            data = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            if last:
                tail_corrupt = True
            else:
                skipped += 1
            continue
        if not isinstance(data, dict):
            if last:
                tail_corrupt = True
            else:
                skipped += 1
            continue
        if data.get('flow') != 'quest':
            continue
        events.append(data)
    return RunRead(tuple(events), tail_corrupt, skipped)


def _valid_reason(value: Any) -> ReasonCode | None:
    if not isinstance(value, str):
        return None
    try:
        return ReasonCode(value)
    except ValueError:
        return None


def summarize(path: Path) -> RunSummary:
    """只读汇总一个 runlog；优先 run_result 事件，否则由 quest_outcome 重建。"""
    path = Path(path)
    run = read_run(path)
    run_id = ''
    for event in run.events:
        if isinstance(event.get('run_id'), str):
            run_id = event['run_id']
            break
    if not run_id:
        run_id = path.stem
    dry_run = False
    perception_probe = False
    for event in run.events:
        if event.get('kind') == 'run_start':
            dry_run = bool(event.get('dry_run'))
            perception_probe = bool(event.get('perception_probe'))
            break
    result_event = None
    for event in run.events:
        if event.get('kind') == 'run_result':
            result_event = event
    results: list[RunResult] = []
    if result_event is not None:
        if 'dry_run' in result_event and not dry_run:
            dry_run = bool(result_event.get('dry_run'))
        if 'perception_probe' in result_event and not perception_probe:
            perception_probe = bool(result_event.get('perception_probe'))
        raw_results = result_event.get('results')
        if isinstance(raw_results, list):
            for item in raw_results:
                if not isinstance(item, dict):
                    continue
                status = _valid_reason(item.get('status'))
                if status is None:
                    continue
                warnings: list[ReasonCode] = []
                raw_warnings = item.get('warnings')
                if isinstance(raw_warnings, list):
                    for warning in raw_warnings:
                        code = _valid_reason(warning)
                        if code is not None:
                            warnings.append(code)
                legacy = item.get('legacy_run_id')
                results.append(RunResult(
                    str(item.get('run_id') or run_id),
                    str(item.get('character_id') or ''),
                    str(item.get('event_id') or ''),
                    status,
                    tuple(warnings),
                    legacy if isinstance(legacy, str) else None,
                ))
    else:
        for event in run.events:
            if event.get('kind') != 'quest_outcome':
                continue
            status = _valid_reason(event.get('status'))
            if status is None:
                continue
            results.append(RunResult(
                str(event.get('run_id') or run_id),
                str(event.get('character_id') or ''),
                str(event.get('event_id') or ''),
                status,
            ))
    return RunSummary(run_id, tuple(results), dry_run, perception_probe)


def find_resume_source(base: Path, exclude: Path | None = None) -> Path | None:
    """在 quest_runs/ 里找最新未结束的 runlog；已含 run_result 或为空的不算。"""
    directory = quest_runs_dir(base)
    exclude = Path(exclude) if exclude is not None else None
    try:
        files = sorted(
            (p for p in directory.glob('*.jsonl') if p.is_file()),
            key=lambda p: (p.stat().st_mtime_ns, p.name),
        )
    except OSError:
        return None
    candidates: list[Path] = []
    for path in files:
        if exclude is not None and path == exclude:
            continue
        run = read_run(path)
        if not run.events:
            continue
        candidates.append(path)
    if not candidates:
        return None
    newest = candidates[-1]
    run = read_run(newest)
    if any(event.get('kind') == 'run_result' for event in run.events):
        return None
    return newest


# ---------------------------------------------------------------- 截图存档


def mask_uid(frame: Any) -> Any:
    """返回遮住右下角 UID 区 (1380,1010)-(1920,1080) 的副本；不改原图。"""
    import numpy as np

    masked = np.array(frame, copy=True)
    masked[1010:1080, 1380:1920] = 0
    return masked


def save_masked_frame(frame: Any, path: Path) -> bool:
    """遮 UID 后写 png；任何失败返回 False。"""
    try:
        import cv2

        Path(path).parent.mkdir(parents=True, exist_ok=True)
        return bool(cv2.imwrite(str(path), mask_uid(frame)))
    except Exception:
        return False


# ---------------------------------------------------------------- intent 分类


class IntentKind(str, Enum):
    """一次输入意图的种类，resume 决策按它分派。"""

    PULSE = 'pulse'
    ADVANCE = 'advance'
    CLICK_OPTION = 'click_option'
    INVITE = 'invite'
    INVITE_CONFIRM = 'invite_confirm'
    INTERACT = 'interact'
    EXIT_STEP = 'exit_step'
    EXIT_CONFIRM = 'exit_confirm'
    OTHER = 'other'


def classify_intent(screen: QuestScreen | None, label: str | None) -> IntentKind:
    """先按 runner 的点击标签，再按点击时画面分类。"""
    if label == 'interact':
        return IntentKind.INTERACT
    if label in ('exit_hud', 'exit_button'):
        return IntentKind.EXIT_STEP
    if label == 'exit_confirm':
        return IntentKind.EXIT_CONFIRM
    if screen in (QuestScreen.DIALOGUE, QuestScreen.INTERTITLE):
        return IntentKind.ADVANCE
    if screen is QuestScreen.CHOICE:
        return IntentKind.CLICK_OPTION
    if screen is QuestScreen.CARD:
        return IntentKind.INVITE
    if screen is QuestScreen.INVITE_CONFIRM:
        return IntentKind.INVITE_CONFIRM
    return IntentKind.OTHER


def _frame_sig(frame: Any) -> int:
    """画面粗略签名：稀疏采样降位 crc32；失败退回 id。"""
    try:
        import numpy as np

        if isinstance(frame, np.ndarray):
            return zlib.crc32((frame[::48, ::48] >> 4).tobytes())
        return zlib.crc32(repr(frame).encode('utf-8', errors='replace'))
    except Exception:
        return id(frame)


# ---------------------------------------------------------------- QuestRunLog


class QuestRunLog:
    """一个 run 的日志门面：包端口、收 runner 事件、收尾写 run_result。"""

    def __init__(
        self,
        base_dir: Path,
        run_id: str,
        *,
        keep_runs: int = 30,
        fsync_fn: Callable[[int], None] = os.fsync,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.base_dir = Path(base_dir)
        self.run_id = run_id
        self.keep_runs = keep_runs
        self.path = quest_run_path(base_dir, run_id)
        self.writer = RunLogWriter(self.path, run_id, fsync_fn=fsync_fn, clock=clock)
        self._failed = False
        self._intent_seq = 0
        self._pending_ack: tuple[int, int] | None = None  # (intent_id, 点击时签名)
        self._label_hints: dict[tuple[int, int], str] = {}
        self._character_id = ''
        self._event_id = ''
        self._last_frame: Any = None
        self._last_sig = 0
        self._ocr_frame: Any = None
        self._ocr_result: Any = None

    # ------------------------------------------------------------ 基础

    @property
    def failed(self) -> bool:
        return self._failed or self.writer.failed

    @property
    def last_frame(self) -> Any:
        return self._last_frame

    def start(self, dry_run: bool = False, perception_probe: bool = False, resume_from: str | None = None) -> None:
        """清理旧日志、打开本 run 文件并写 run_start；失败抛 RunlogUnwritable。"""
        prune_runs(quest_runs_dir(self.base_dir), self.keep_runs, protect=self.path)
        self.writer.open()
        self.writer.write(
            'run_start',
            dry_run=bool(dry_run),
            perception_probe=bool(perception_probe),
            resume_from=resume_from,
        )

    def _write_safe(self, kind: str, **fields: Any) -> bool:
        """事件写入；失败只落锁不抛出（runner 不该被日志炸死）。"""
        try:
            self.writer.write(kind, **fields)
            return True
        except RunlogUnwritable:
            self._failed = True
            return False

    def close(self) -> None:
        """崩溃路径的收尾：只关文件，不再写任何内容。"""
        self.writer.close()

    # ------------------------------------------------------------ 端口包装

    def wrap_ports(self, ports: QuestPorts) -> QuestPorts:
        """返回包了日志的端口；click/joystick ghi-trước，screenshot 负责 ack。"""
        inner_click = ports.click
        inner_hold = ports.hold
        inner_joystick = ports.joystick
        inner_camera_drag = ports.camera_drag
        inner_screenshot = ports.screenshot
        inner_ocr = ports.ocr

        def event_sink(kind: str, fields: dict[str, Any]) -> bool:
            return self._write_safe(kind, **fields)

        ports.input_context['_event_sink'] = event_sink

        def screenshot() -> Any:
            frame = inner_screenshot()
            self._last_frame = frame
            sig = _frame_sig(frame)
            self._last_sig = sig
            if self._pending_ack is not None and sig != self._pending_ack[1]:
                intent_id = self._pending_ack[0]
                self._write_safe('result', intent_id=intent_id, ok=True, ack='screen_changed')
                self._pending_ack = None
            return frame

        def ocr(frame: Any, rect: Any = None) -> Any:
            result = inner_ocr(frame, rect)
            if rect is None:
                self._ocr_frame = frame
                self._ocr_result = result
            return result

        def click(x: int, y: int, wait: float = 0.0) -> bool:
            if self.failed:
                return False
            if not self._flush_pending('next_input'):
                return False
            intent_id = self._write_input('click', x, y)
            if intent_id is None:
                return False
            ok = bool(inner_click(x, y, wait))
            if not ok:
                self._write_safe('result', intent_id=intent_id, ok=False, ack='port_failed')
                return False
            self._pending_ack = (intent_id, self._last_sig)
            return True

        def hold(x: int, y: int, seconds: float) -> bool:
            if self.failed or inner_hold is None:
                return False
            if not self._flush_pending('next_input'):
                return False
            intent_id = self._write_input('hold', x, y, extra={'hold_s': seconds})
            if intent_id is None:
                return False
            ok = bool(inner_hold(x, y, seconds))
            if not ok:
                self._write_safe('result', intent_id=intent_id, ok=False, ack='port_failed')
                return False
            self._pending_ack = (intent_id, self._last_sig)
            return True

        def joystick(x2: float, y2: float, move_time: float, hold_time: float) -> bool:
            if self.failed:
                return False
            if not self._flush_pending('next_input'):
                return False
            nav_meta = {key: value for key, value in ports.input_context.items() if not key.startswith('_')}
            for key in tuple(ports.input_context):
                if not key.startswith('_'):
                    del ports.input_context[key]
            intent_id = self._write_input(
                'joystick', None, None,
                params=[x2, y2, move_time, hold_time],
                extra=nav_meta,
            )
            if intent_id is None:
                return False
            ports.input_context['_last_intent_id'] = intent_id
            ok = bool(inner_joystick(x2, y2, move_time, hold_time))
            self._write_safe('result', intent_id=intent_id, ok=ok, ack='port')
            return ok

        def camera_drag(dx: int) -> bool:
            if self.failed or inner_camera_drag is None:
                return False
            if not self._flush_pending('next_input'):
                return False
            intent_id = self._write_input('camera_drag', None, None, params=[dx])
            if intent_id is None:
                return False
            ok = bool(inner_camera_drag(dx))
            self._write_safe('result', intent_id=intent_id, ok=ok, ack='port')
            return ok

        return QuestPorts(
            screenshot=screenshot if inner_screenshot is not None else None,
            ocr=ocr if inner_ocr is not None else None,
            click=click if inner_click is not None else None,
            hold=hold if inner_hold is not None else None,
            joystick=joystick if inner_joystick is not None else None,
            camera_drag=camera_drag if inner_camera_drag is not None else None,
            sleep=ports.sleep,
            is_stopped=ports.is_stopped,
            now=ports.now,
            input_context=ports.input_context,
        )

    def _flush_pending(self, ack: str) -> bool:
        """新输入前把未决 ack 补写掉；写失败即落锁返回 False。"""
        if self._pending_ack is None:
            return True
        intent_id = self._pending_ack[0]
        self._pending_ack = None
        return self._write_safe('result', intent_id=intent_id, ok=True, ack=ack)

    def _observation(self) -> QuestObservation | None:
        """用最近一次截图+OCR 重组观察；缺素材返回 None。"""
        if self._last_frame is None:
            return None
        ocr_result = self._ocr_result if self._ocr_frame is self._last_frame else None
        try:
            return build_observation(self._last_frame, ocr_result)
        except Exception:
            return None

    def _write_input(
        self,
        input_kind: str,
        x: int | None,
        y: int | None,
        params: list[float] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> int | None:
        """ghi-trước 一条 intent；失败落锁返回 None（调用方绝不许发输入）。"""
        self._intent_seq += 1
        intent_id = self._intent_seq
        fields: dict[str, Any] = {
            'intent_id': intent_id,
            'input': input_kind,
            'character_id': self._character_id,
            'event_id': self._event_id,
        }
        if input_kind == 'joystick':
            fields['intent_kind'] = IntentKind.PULSE.value
            fields['params'] = list(params or [])
            if extra:
                fields.update(extra)
        else:
            obs = self._observation()
            screen: QuestScreen | None = None
            if obs is not None:
                try:
                    screen = classify(obs)[0]
                except Exception:
                    screen = None
            label = self._label_hints.pop((x, y), None)
            kind = classify_intent(screen, label)
            text = ''
            if obs is not None and x is not None and y is not None and obs.items:
                nearest = min(obs.items, key=lambda item: (item.x - x) ** 2 + (item.y - y) ** 2)
                text = nearest.text[:40]
            options: list[str] = []
            if obs is not None and screen is QuestScreen.CHOICE:
                options = [item.text for item in choice_options(obs)]
            fields.update({
                'intent_kind': kind.value,
                'screen': screen.value if screen is not None else None,
                'x': x,
                'y': y,
                'text': text,
                'label': label,
                'options': options,
            })
            if extra:
                fields.update(extra)
        try:
            self.writer.write('intent', **fields)
        except RunlogUnwritable:
            self._failed = True
            return None
        return intent_id

    # ------------------------------------------------------------ runner 事件

    def on_event(self, kind: str, data: dict[str, Any]) -> None:
        """runner 事件入口；intent 只记标签提示，其余落盘，失败静默落锁。"""
        if kind == 'probe':
            self._write_safe('probe', **{key: value for key, value in data.items() if key != 'run_id'})
            return
        if kind == 'intent' and data.get('dry_run'):
            # dry-run 的 intent 不代表真实输入；立刻补 result，避免 resume 当成未决输入。
            self._intent_seq += 1
            intent_id = self._intent_seq
            if self._write_safe(
                'intent',
                intent_id=intent_id,
                input='none',
                intent_kind=IntentKind.OTHER.value,
                screen=data.get('screen'),
                label=data.get('label'),
                gate=data.get('gate'),
                dry_run=True,
            ):
                self._write_safe('result', intent_id=intent_id, ok=True, ack='dry_run')
            return
        if kind == 'intent':
            x = data.get('x')
            y = data.get('y')
            label = data.get('label')
            if isinstance(x, int) and isinstance(y, int) and isinstance(label, str):
                self._label_hints[(x, y)] = label
            return
        if kind == 'state':
            self._track(data)
            self._write_safe(
                'state',
                character_id=data.get('character_id', ''),
                event_id=data.get('event_id', ''),
                state=data.get('state'),
            )
            return
        if kind == 'checkpoint':
            self._track(data)
            self._write_safe(
                'checkpoint',
                character_id=data.get('character_id', ''),
                event_id=data.get('event_id', ''),
                state=data.get('state'),
                completed=list(data.get('completed') or []),
                main_done=bool(data.get('main_done')),
                trust_seen=bool(data.get('trust_seen')),
            )
            return
        if kind in ('stop', 'result'):
            self._write_safe(
                'quest_outcome',
                character_id=data.get('character_id', ''),
                event_id=data.get('event_id'),
                status=data.get('status'),
                stop_site=data.get('stop_site'),
            )
            return
        if kind == 'entry_decision':
            # Record routing diagnostics without requiring optional fields.
            self._write_safe(
                'entry_decision',
                **{key: value for key, value in data.items() if key != 'run_id'},
            )
            return

    def _track(self, data: Mapping[str, Any]) -> None:
        """从 state/checkpoint 事件更新当前档案身份。"""
        character_id = data.get('character_id')
        event_id = data.get('event_id')
        if isinstance(character_id, str) and character_id:
            self._character_id = character_id
        if isinstance(event_id, str) and event_id:
            self._event_id = event_id

    # ------------------------------------------------------------ 收尾

    def finish(self, summary: RunSummary) -> RunSummary:
        """正常收尾：补 run_end ack、按落锁改写结果、存档停手帧、写 run_result。"""
        if self._pending_ack is not None:
            intent_id = self._pending_ack[0]
            self._pending_ack = None
            self._write_safe('result', intent_id=intent_id, ok=True, ack='run_end')
        results = list(summary.results)
        if self.failed:
            replacement = RunResult(
                results[-1].run_id if results else self.run_id,
                results[-1].character_id if results else '',
                results[-1].event_id if results else '',
                ReasonCode.RUNLOG_UNWRITABLE,
                results[-1].warnings if results else (),
                results[-1].legacy_run_id if results else None,
            )
            if results:
                results[-1] = replacement
            else:
                results.append(RunResult(self.run_id, '', '', ReasonCode.RUNLOG_UNWRITABLE))
        image: str | None = None
        if results:
            group = REASON_GROUPS.get(results[-1].status)
            if group in (ReasonGroup.STOP_FOR_HUMAN, ReasonGroup.CLICK_FORBIDDEN) and self._last_frame is not None:
                image_path = quest_runs_dir(self.base_dir) / f'{self.run_id}-stop.png'
                if save_masked_frame(self._last_frame, image_path):
                    image = str(image_path)
        adjusted = RunSummary(self.run_id, tuple(results), summary.dry_run, summary.perception_probe)
        payload: dict[str, Any] = {
            'results': [
                {
                    'run_id': result.run_id,
                    'character_id': result.character_id,
                    'event_id': result.event_id,
                    'status': result.status,
                    'warnings': list(result.warnings),
                    'legacy_run_id': result.legacy_run_id,
                }
                for result in adjusted.results
            ],
            'dry_run': adjusted.dry_run,
            'perception_probe': adjusted.perception_probe,
        }
        if image is not None:
            payload['image'] = image
        self._write_safe('run_result', **payload)
        self.writer.close()
        return adjusted


# ---------------------------------------------------------------- resume


class ResumeAction(str, Enum):
    """resume 决策动作。"""

    CONTINUE = 'continue'
    STOP = 'stop'


@dataclass(frozen=True)
class ResumeVerdict:
    """一次 resume 决策；STOP 必带 reason。"""

    action: ResumeAction
    reason: ReasonCode | None
    intent_kind: str | None
    character_id: str = ''
    event_id: str = ''
    note: str = ''


def _stop(reason: ReasonCode, intent_kind: str | None, character_id: str = '', event_id: str = '', note: str = '') -> ResumeVerdict:
    return ResumeVerdict(ResumeAction.STOP, reason, intent_kind, character_id, event_id, note)


def _continue(intent_kind: str | None, character_id: str = '', event_id: str = '', note: str = '') -> ResumeVerdict:
    return ResumeVerdict(ResumeAction.CONTINUE, None, intent_kind, character_id, event_id, note)


def _last_event(run: RunRead, kind: str) -> dict[str, Any] | None:
    found = None
    for event in run.events:
        if event.get('kind') == kind:
            found = event
    return found


def _consistency_stop(run: RunRead, store: QuestProgressStore) -> ResumeVerdict | None:
    """对照最后一个 checkpoint 事件与 store；store 只会领先 log，不许矛盾。"""
    from .runner import parse_stage

    checkpoint = _last_event(run, 'checkpoint')
    if checkpoint is None:
        return None
    character_id = str(checkpoint.get('character_id') or '')
    event_id = str(checkpoint.get('event_id') or '')
    try:
        record = store.get(character_id, event_id)
    except ProgressUnreadable:
        return _stop(ReasonCode.PROGRESS_UNREADABLE, None, character_id, event_id)
    if record is None or record.state in (LockState.CLOSED_DONE, LockState.CLOSED_EXPIRED):
        return _stop(ReasonCode.PROGRESS_UNREADABLE, None, character_id, event_id)
    if checkpoint.get('main_done') and not record.main_done:
        return _stop(ReasonCode.PROGRESS_UNREADABLE, None, character_id, event_id)
    _, store_completed = parse_stage(record.stage)
    log_completed = frozenset(str(item) for item in (checkpoint.get('completed') or []))
    if not log_completed <= store_completed:
        return _stop(ReasonCode.PROGRESS_UNREADABLE, None, character_id, event_id)
    return None


def _find_unresolved_intent(run: RunRead) -> dict[str, Any] | None:
    """最后一个没有对应 result 的 intent；都没有则 None。"""
    last_intent: dict[str, Any] | None = None
    resolved: set[Any] = set()
    for event in run.events:
        if event.get('kind') == 'intent':
            last_intent = event
        elif event.get('kind') == 'result':
            resolved.add(event.get('intent_id'))
    if last_intent is None:
        return None
    if last_intent.get('intent_id') in resolved:
        return None
    return last_intent


def _resolve_profile(
    intent: Mapping[str, Any],
    profiles: Mapping[str, QuestProfile],
    store: QuestProgressStore,
) -> QuestProfile | None:
    """resume 锚点匹配的档案：先看 intent.event_id，否则唯一 IN_PROGRESS。"""
    event_id = intent.get('event_id')
    if isinstance(event_id, str) and event_id:
        for profile in profiles.values():
            if profile.event_id == event_id:
                return profile
        return None
    candidates: list[QuestProfile] = []
    for profile in profiles.values():
        try:
            record = store.get(profile.character_id, profile.event_id)
        except ProgressUnreadable:
            raise
        if record is not None and record.state is LockState.IN_PROGRESS:
            candidates.append(profile)
    return candidates[0] if len(candidates) == 1 else None


def _anchor_checkpoint(
    intent: Mapping[str, Any],
    profiles: Mapping[str, QuestProfile],
    store: QuestProgressStore,
) -> ResumeVerdict:
    """CLICK_OPTION 画面已过时按答案文字锚定步骤，写 checkpoint 后继续。"""
    from .dialogue_runner import main_done
    from .runner import QuestState, format_stage, parse_stage

    try:
        profile = _resolve_profile(intent, profiles, store)
    except ProgressUnreadable:
        return _stop(ReasonCode.PROGRESS_UNREADABLE, IntentKind.CLICK_OPTION.value)
    character_id = profile.character_id if profile else ''
    event_id = profile.event_id if profile else ''
    if profile is None:
        return _stop(ReasonCode.COMPANION_UNKNOWN, IntentKind.CLICK_OPTION.value, character_id, event_id)
    text = intent.get('text')
    matches = []
    if isinstance(text, str) and text:
        for step in profile.steps:
            if step.kind is QuestStepKind.ADVANCE:
                continue
            if any(equals(answer.text, text) for answer in step.answers):
                matches.append(step)
    if len(matches) != 1:
        return _stop(ReasonCode.UNKNOWN_CHOICE, IntentKind.CLICK_OPTION.value, character_id, event_id)
    step = matches[0]
    try:
        record = store.get(profile.character_id, profile.event_id)
        if record is None:
            raise LockConflict('没有锁')
        state, completed = parse_stage(record.stage)
        if step.step_id not in completed:
            completed = completed | {step.step_id}
            if state is None:
                state = QuestState.OPENING if step.step_id.startswith('opening_') else QuestState.MAIN
            done = bool(record.main_done) or main_done(profile, completed)
            store.checkpoint(
                profile.character_id, profile.event_id,
                format_stage(state, completed), done, record.trust_seen,
            )
    except LockConflict:
        return _stop(ReasonCode.POSSIBLE_PRIOR_INVITE, IntentKind.CLICK_OPTION.value, character_id, event_id)
    except ProgressUnreadable:
        return _stop(ReasonCode.PROGRESS_UNREADABLE, IntentKind.CLICK_OPTION.value, character_id, event_id)
    return _continue(
        IntentKind.CLICK_OPTION.value, character_id, event_id,
        note=f'anchor_matched:{step.step_id}',
    )


def _invite_verdict(
    intent: Mapping[str, Any],
    obs: QuestObservation,
    screen: QuestScreen,
    profiles: Mapping[str, QuestProfile],
    store: QuestProgressStore,
) -> ResumeVerdict:
    """INVITE/INVITE_CONFIRM 未决：只认 WORLD_COMPANION + tracker 归属。"""
    kind = str(intent.get('intent_kind') or '')
    character_id = str(intent.get('character_id') or '')
    event_id = str(intent.get('event_id') or '')
    if screen is not QuestScreen.WORLD_COMPANION:
        return _stop(ReasonCode.POSSIBLE_PRIOR_INVITE, kind, character_id, event_id)
    owner, _code = tracker_owner(obs, list(profiles.values()))
    if owner is None:
        return _stop(ReasonCode.POSSIBLE_PRIOR_INVITE, kind, character_id, event_id)
    if event_id and owner.event_id != event_id:
        return _stop(ReasonCode.POSSIBLE_PRIOR_INVITE, kind, character_id, event_id)
    try:
        state = store.state(owner.character_id, owner.event_id)
        if state is LockState.INVITE_UNCONFIRMED:
            store.mark_in_progress(owner.character_id, owner.event_id)
            return _continue(kind, owner.character_id, owner.event_id, note='marked_in_progress')
        if state is LockState.IN_PROGRESS:
            return _continue(kind, owner.character_id, owner.event_id, note='already_in_progress')
    except LockConflict:
        return _stop(ReasonCode.POSSIBLE_PRIOR_INVITE, kind, owner.character_id, owner.event_id)
    except ProgressUnreadable:
        return _stop(ReasonCode.PROGRESS_UNREADABLE, kind, owner.character_id, owner.event_id)
    return _stop(ReasonCode.POSSIBLE_PRIOR_INVITE, kind, owner.character_id, owner.event_id)


def plan_resume(
    run: RunRead,
    profiles: Mapping[str, QuestProfile],
    store: QuestProgressStore,
    observe: Callable[[], QuestObservation],
) -> ResumeVerdict:
    """纯决策（除锚点/邀约的 store 写入）；只在需要画面时才调 observe()。"""
    if store.load_error:
        return _stop(ReasonCode.PROGRESS_UNREADABLE, None)
    conflict = _consistency_stop(run, store)
    if conflict is not None:
        return conflict
    intent = _find_unresolved_intent(run)
    if intent is None:
        note = 'no_unresolved_intent'
        if run.tail_corrupt:
            note = f'{note};tail_corrupt'
        return _continue(None, note=note)
    kind_value = str(intent.get('intent_kind') or IntentKind.OTHER.value)
    try:
        kind = IntentKind(kind_value)
    except ValueError:
        kind = IntentKind.OTHER
    character_id = str(intent.get('character_id') or '')
    event_id = str(intent.get('event_id') or '')
    if kind is IntentKind.PULSE:
        return _continue(kind_value, character_id, event_id, note='remeasure')
    if kind in (IntentKind.ADVANCE, IntentKind.OTHER):
        return _continue(kind_value, character_id, event_id, note='reobserve')

    obs = observe()
    screen = classify(obs)[0]

    if kind is IntentKind.CLICK_OPTION:
        if screen is QuestScreen.CHOICE:
            current = sorted(item.text for item in choice_options(obs))
            logged = sorted(str(item) for item in (intent.get('options') or []))
            if current == logged and current:
                return _stop(ReasonCode.UNACKNOWLEDGED_CLICK, kind_value, character_id, event_id)
        return _anchor_checkpoint(intent, profiles, store)
    if kind in (IntentKind.INVITE, IntentKind.INVITE_CONFIRM):
        return _invite_verdict(intent, obs, screen, profiles, store)
    if kind is IntentKind.INTERACT:
        if screen in (QuestScreen.DIALOGUE, QuestScreen.CHOICE, QuestScreen.INTERTITLE):
            return _continue(kind_value, character_id, event_id, note='reobserve')
        if screen in (QuestScreen.WORLD_COMPANION, QuestScreen.WORLD_FREE, QuestScreen.WORLD_PLAIN):
            return _stop(ReasonCode.INTERACT_NO_EFFECT, kind_value, character_id, event_id)
        return _stop(ReasonCode.UNEXPECTED_SCREEN, kind_value, character_id, event_id)
    if kind is IntentKind.EXIT_CONFIRM:
        if screen is QuestScreen.EXIT_CONFIRM:
            return _stop(ReasonCode.UNACKNOWLEDGED_CLICK, kind_value, character_id, event_id)
        if screen in (QuestScreen.LOADING, QuestScreen.WORLD_PLAIN):
            return _continue(kind_value, character_id, event_id, note='apply_exit_rule')
        return _stop(ReasonCode.UNEXPECTED_SCREEN, kind_value, character_id, event_id)
    if kind is IntentKind.EXIT_STEP:
        intent_screen = intent.get('screen')
        if intent_screen is not None and screen.value == intent_screen:
            return _stop(ReasonCode.UNACKNOWLEDGED_CLICK, kind_value, character_id, event_id)
        return _continue(kind_value, character_id, event_id, note='reobserve')
    return _continue(kind_value, character_id, event_id, note='reobserve')


# ---------------------------------------------------------------- run_logged


def run_logged(
    ports: QuestPorts,
    profiles: Mapping[str, QuestProfile],
    store: QuestProgressStore,
    *,
    base_dir: Path,
    run_id: str,
    config: Any = None,
    in_knock_knock: Callable[[Any], bool] | None = None,
    navigate: Any = None,
    keep_runs: int = 30,
    fsync_fn: Callable[[int], None] = os.fsync,
    clock: Callable[[], float] = time.time,
) -> RunSummary:
    """带 runlog 跑一整轮；resume 决策在 runner 之前，异常路径只关文件。"""
    from .runner import QuestConfig, QuestRunner

    cfg = config or QuestConfig()
    log = QuestRunLog(base_dir, run_id, keep_runs=keep_runs, fsync_fn=fsync_fn, clock=clock)

    source: Path | None = None
    source_run: RunRead | None = None
    if not cfg.dry_run and not cfg.perception_probe:
        source = find_resume_source(base_dir, exclude=log.path)
        if source is not None:
            source_run = read_run(source)

    try:
        log.start(
            dry_run=cfg.dry_run,
            perception_probe=cfg.perception_probe,
            resume_from=source.name if source is not None else None,
        )
    except RunlogUnwritable:
        return RunSummary(run_id, (RunResult(run_id, '', '', ReasonCode.RUNLOG_UNWRITABLE),))

    try:
        wrapped = log.wrap_ports(ports)
        runner = QuestRunner(
            wrapped, profiles, store,
            run_id=run_id, config=cfg,
            in_knock_knock=in_knock_knock, navigate=navigate,
            on_event=log.on_event,
        )

        def observe() -> QuestObservation:
            assert wrapped.screenshot is not None and wrapped.ocr is not None
            frame = wrapped.screenshot()
            return build_observation(frame, wrapped.ocr(frame, None))

        skip_run = False
        summary: RunSummary | None = None
        if source_run is not None and source is not None:
            verdict = plan_resume(source_run, profiles, store, observe)
            log._write_safe(
                'resume_decision',
                source=source.name,
                action=verdict.action,
                reason=verdict.reason,
                intent_kind=verdict.intent_kind,
                character_id=verdict.character_id,
                event_id=verdict.event_id,
                note=verdict.note,
                tail_corrupt=source_run.tail_corrupt,
            )
            if verdict.action is ResumeAction.STOP:
                reason = verdict.reason if verdict.reason is not None else ReasonCode.UNEXPECTED_SCREEN
                summary = RunSummary(
                    run_id,
                    (RunResult(run_id, verdict.character_id, verdict.event_id, reason),),
                )
                skip_run = True
        if not skip_run:
            summary = runner.run()
        assert summary is not None
    except BaseException:
        log.close()
        raise
    return log.finish(summary)
